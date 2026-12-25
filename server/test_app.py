import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import config
import db
import scheduler
from capabilities.base import CapabilityResult
from capabilities.registry import REGISTRY
from handler import Handler


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        config.DB = str(Path(self.temp.name) / 'test.db')
        db.initialize()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:' + str(self.server.server_port)
        self.token = 'a' * 64

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def request(self, path, data=None, token=None, method=None):
        headers = {'Authorization': 'Bearer ' + (token or self.token), 'Content-Type': 'application/json'}
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.base + path, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req) as response:
            return json.load(response)

    def test_health_and_capabilities(self):
        with urllib.request.urlopen(self.base + '/health') as response:
            self.assertEqual(json.load(response)['status'], 'ok')
        with urllib.request.urlopen(self.base + '/capabilities') as response:
            caps = json.load(response)
        self.assertEqual(
            {c['name'] for c in caps},
            {
                'web_search',
                'price_monitor',
                'digest',
                'market_search',
                'job_search',
                'event_search',
                'news_watch',
            },
        )

    def test_task_results_dedup_and_isolation(self):
        task_id = self.request('/tasks', {
            'query': 'Physics conferences',
            'capability': 'digest',
            'interval_hours': 24,
        })['id']
        mock_res = CapabilityResult(summary='Result', sources=[{'title': 'Source', 'url': 'https://example.com'}])
        with patch.object(REGISTRY['digest'], 'run', return_value=mock_res):
            scheduler.run_task(task_id)
            scheduler.run_task(task_id)
        results = self.request('/results')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['capability'], 'digest')
        self.assertEqual(self.request('/tasks', token='b' * 64), [])
        self.assertEqual(self.request('/results', token='b' * 64), [])
        self.request(f'/tasks/{task_id}/pause', {})
        self.assertEqual(self.request('/tasks')[0]['active'], 0)
        self.request(f'/tasks/{task_id}/resume', {})
        self.assertEqual(self.request('/tasks')[0]['active'], 1)

    def test_delete_task_cascades_results(self):
        task_id = self.request('/tasks', {'query': 'Physics conferences', 'interval_hours': 24})['id']
        mock_res = CapabilityResult(summary='Result', sources=[{'title': 'Source', 'url': 'https://example.com'}])
        with patch.object(REGISTRY['web_search'], 'run', return_value=mock_res):
            scheduler.run_task(task_id)
        self.assertEqual(len(self.request('/results')), 1)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.request(f'/tasks/{task_id}', token='b' * 64, method='DELETE')
        self.assertEqual(ctx.exception.code, 404)
        self.request(f'/tasks/{task_id}', method='DELETE')
        self.assertEqual(self.request('/tasks'), [])
        self.assertEqual(self.request('/results'), [])

    def test_error_is_recorded(self):
        task_id = self.request('/tasks', {'query': 'Physics conferences', 'interval_hours': 12})['id']
        with patch.object(REGISTRY['web_search'], 'run', side_effect=ValueError('No key')):
            scheduler.run_task(task_id)
        self.assertEqual(self.request('/tasks')[0]['error'], 'No key')

    def test_modules_memory_tools_visual_notifications(self):
        tools = self.request('/tools')
        self.assertEqual(len(tools), 7)
        self.assertIn('input_schema', tools[0])

        memory_id = self.request('/memory', {
            'key': 'location',
            'value': 'Toshkent',
            'kind': 'preference',
        })['id']
        self.assertEqual(self.request('/memory')[0]['value'], 'Toshkent')

        task_id = self.request('/tasks', {
            'query': 'New jobs',
            'capability': 'job_search',
            'interval_hours': 24,
        })['id']
        mock_res = CapabilityResult(
            summary='Backend developer',
            sources=[{'title': 'Source', 'url': 'https://example.com/job'}],
        )
        with patch.object(REGISTRY['job_search'], 'run', return_value=mock_res):
            scheduler.run_task(task_id)
        result = self.request('/results')[0]
        self.assertEqual(result['visual']['kind'], 'job')
        self.assertEqual(self.request('/notifications')[0]['type'], 'result')
        self.request(f'/memory/{memory_id}', method='DELETE')

    def test_agentic_runtime_cache_usage_and_auto_router(self):
        task_id = self.request('/tasks', {
            'query': 'Menga yangi Python ish vakansiyalarini top',
            'capability': 'auto',
            'interval_hours': 12,
        })['id']
        mock_res = CapabilityResult(
            summary='Python developer vakansiyasi',
            sources=[{'title': 'Vakansiya', 'url': 'https://example.com/job'}],
        )
        with patch.object(REGISTRY['job_search'], 'run', return_value=mock_res) as run:
            scheduler.run_task(task_id)
            scheduler.run_task(task_id)
            self.assertEqual(run.call_count, 1)
        task = self.request('/tasks')[0]
        self.assertEqual(task['run_count'], 2)
        self.assertEqual(task['failure_count'], 0)
        self.assertGreaterEqual(self.request('/usage')['cache_hits'], 1)
        runs = self.request('/runs')
        self.assertEqual(len(runs), 2)
        self.assertIn(runs[0]['status'], ('cached', 'success'))


if __name__ == '__main__':
    unittest.main()
