import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import config
import capabilities.deep_search as deep_search
import db
import scheduler
from capabilities.base import CapabilityResult
from capabilities.deep_search import run_deep_search
from capabilities.registry import REGISTRY
from handler import Handler
from modules.discovery import append_seen_context, remember_sources, unseen_sources
from modules.crawler import crawl
from modules.structured import parse_model_result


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
        self.assertTrue(any(block['type'] == 'table' for block in result['visual']['blocks']))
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
        self.assertIn(runs[0]['status'], ('cached', 'success', 'unchanged'))

    def test_chat_returns_confirmable_monitoring_plan(self):
        with patch('modules.chat.service.call_gemini', return_value=('Qidiruv tayyor.', [])):
            response = self.request('/chat', {
                'message': 'Har kuni menga yangi Python ishlarini qidirib tur',
            })
        self.assertEqual(response['summary'], 'Qidiruv tayyor.')
        self.assertEqual(response['automation']['capability'], 'job_search')
        self.assertEqual(response['automation']['interval_hours'], 24)

    def test_generic_monitoring_plan_supports_holidays(self):
        with patch('modules.chat.service.call_gemini', return_value=('Bayramlar topildi.', [])):
            response = self.request('/chat', {
                'message': 'Har 12 soatda menga yaqin bayramlar va muhim sanalarni qidirib tur',
            })
        self.assertEqual(response['automation']['capability'], 'web_search')
        self.assertEqual(response['automation']['interval_hours'], 12)

    def test_recurring_search_keeps_seen_sources_on_disk(self):
        task_id = self.request('/tasks', {
            'query': 'Python vakansiyalar',
            'capability': 'job_search',
            'interval_hours': 12,
        })['id']
        source = {'title': 'Python backend', 'url': 'https://jobs.example/item/42?utm_source=search'}
        self.assertEqual(unseen_sources(task_id, [source]), [
            {'title': 'Python backend', 'url': 'https://jobs.example/item/42'}
        ])
        remember_sources(task_id, [source])
        self.assertEqual(unseen_sources(task_id, [source]), [])
        self.assertIn('jobs.example/item/42', append_seen_context(task_id, ''))

    def test_crawler_snapshots_pages_and_detects_changes(self):
        task_id = self.request('/tasks', {
            'query': 'universal crawler test',
            'capability': 'web_search',
            'interval_hours': 12,
        })['id']
        state = {'body': '<html><title>First</title><body>Alpha content</body></html>'}

        class SiteHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = state['body'].encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        site = ThreadingHTTPServer(('127.0.0.1', 0), SiteHandler)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        try:
            url = f'http://127.0.0.1:{site.server_port}/item'
            first = crawl(task_id, 'owner', [{'url': url}], 'alpha')
            self.assertEqual(len(first), 1)
            self.assertTrue(first[0].changed)
            second = crawl(task_id, 'owner', [{'url': url}], 'alpha')
            self.assertFalse(second[0].changed)
            with db.db() as connection:
                connection.execute('UPDATE crawl_pages SET fetched_at=0 WHERE task_id=?', (task_id,))
            state['body'] = '<html><title>Updated</title><body>Beta content</body></html>'
            third = crawl(task_id, 'owner', [{'url': url}], 'beta')
            self.assertTrue(third[0].changed)
        finally:
            site.shutdown()
            site.server_close()

    def test_crawler_follows_pagination_chain(self):
        task_id = self.request('/tasks', {
            'query': 'pagination test',
            'capability': 'web_search',
            'interval_hours': 12,
        })['id']

        class PaginationHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                page = self.path.rsplit('/', 1)[-1]
                next_page = {'1': '2', '2': '3'}.get(page)
                link = f'<a href="/page/{next_page}">Next page</a>' if next_page else ''
                body = f'<html><title>Page {page}</title><body>Result {page}{link}</body></html>'.encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                return

        site = ThreadingHTTPServer(('127.0.0.1', 0), PaginationHandler)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        try:
            root = f'http://127.0.0.1:{site.server_port}/page/1'
            pages = crawl(task_id, 'owner', [{'url': root}], 'pagination')
            self.assertEqual([page.title for page in pages[:3]], ['Page 1', 'Page 2', 'Page 3'])
        finally:
            site.shutdown()
            site.server_close()

    def test_crawler_settings_can_be_changed_at_runtime(self):
        defaults = self.request('/crawler-settings')
        self.assertEqual(defaults['max_pages'], 30)
        updated = self.request('/crawler-settings', {
            'max_pages': 45,
            'max_depth': 2,
            'links_per_page': 18,
            'max_bytes': 2_097_152,
            'recheck_hours': 6,
            'timeout_seconds': 30,
        })
        self.assertEqual(updated['max_pages'], 45)
        self.assertEqual(self.request('/crawler-settings')['recheck_hours'], 6)

    def test_settings_snapshot_schema_atomic_update_and_reset(self):
        snapshot = self.request('/settings')
        self.assertEqual(snapshot['version'], 1)
        self.assertIn('crawler', snapshot['sections'])
        self.assertIn('token', snapshot['sections'])

        schema = self.request('/settings/schema')
        crawler_keys = {item['key'] for item in schema['sections']['crawler']}
        self.assertIn('max_pages', crawler_keys)
        self.assertIn('type', schema['sections']['crawler'][0])

        updated = self.request('/settings', {
            'crawler': {'max_pages': 44, 'browser_enabled': False},
            'token': {'max_output': 1024},
        })
        self.assertEqual(updated['sections']['crawler']['max_pages'], 44)
        self.assertFalse(updated['sections']['crawler']['browser_enabled'])
        self.assertEqual(updated['sections']['token']['max_output'], 1024)

        # Validation happens before the transaction: the valid first value is
        # not persisted when the second value is invalid.
        with self.assertRaises(urllib.error.HTTPError):
            self.request('/settings', {'crawler': {'max_pages': 45, 'max_depth': 99}})
        self.assertEqual(self.request('/settings')['sections']['crawler']['max_pages'], 44)

        reset = self.request('/settings/reset', {'section': 'crawler'})
        self.assertEqual(reset['sections']['crawler']['max_pages'], config.CRAWL_MAX_PAGES)
        self.assertEqual(reset['sections']['token']['max_output'], 1024)

    def test_structured_result_and_token_budget_settings(self):
        summary, structured = parse_model_result(
            '{"summary":"Topildi","items":[{"title":"A","organization":"Org","url":"https://example.com/a"}]}',
            [],
        )
        self.assertEqual(summary, 'Topildi')
        self.assertEqual(structured['items'][0]['organization'], 'Org')
        defaults = self.request('/token-settings')
        self.assertEqual(defaults['max_output'], 2048)
        updated = self.request('/token-settings', {
            'daily_budget': 150000,
            'monthly_budget': 3000000,
            'max_output': 4096,
        })
        self.assertEqual(updated['daily_budget'], 150000)
        self.assertEqual(self.request('/usage')['budget']['max_output'], 4096)

    def test_deep_search_reuses_seed_index_without_discovery_calls(self):
        task_id = self.request('/tasks', {
            'query': 'universal cached search',
            'capability': 'web_search',
            'interval_hours': 12,
        })['id']
        with patch('capabilities.deep_search.cached_seeds', return_value=[{'title': 'Seed', 'url': 'https://example.com'}]), \
                patch('capabilities.deep_search.discovery_due', return_value=False), \
                patch.object(deep_search.BROWSER_WORKER, 'crawl', return_value=[]), \
                patch('capabilities.deep_search.call_gemini') as model:
            result = run_deep_search('cached search', 'find current information', 'title and URL', task_id=task_id)
        self.assertEqual(model.call_count, 0)
        self.assertEqual(result.metadata['changed_pages'], 0)

    def test_chat_search_returns_rich_presentation_blocks(self):
        mock_result = CapabilityResult(
            summary='Noutbuklar ro‘yxati',
            sources=[{'title': 'Noutbuk A', 'url': 'https://olx.uz/item/a'}],
        )
        with patch('modules.chat.service.execute', return_value=mock_result):
            response = self.request('/chat', {'message': 'OLXdan noutbuk top'})
        self.assertEqual(response['plan']['action'], 'search_once')
        self.assertTrue(any(block['type'] == 'table' for block in response['visual']['blocks']))

    def test_notifications_only_mark_new_or_changed_results(self):
        task_id = self.request('/tasks', {
            'query': 'AI konferensiyalarini kuzat',
            'capability': 'digest',
            'interval_hours': 24,
        })['id']
        first = CapabilityResult(
            summary='Birinchi xulosa',
            sources=[{'title': 'Source', 'url': 'https://example.com/a'}],
        )
        changed = CapabilityResult(
            summary='Yangilangan xulosa',
            sources=[{'title': 'Source', 'url': 'https://example.com/b'}],
        )
        with patch.object(REGISTRY['digest'], 'run', side_effect=[first, first, changed]), \
                patch('scheduler.get_cached', return_value=None):
            scheduler.run_task(task_id)
            scheduler.run_task(task_id)
            scheduler.run_task(task_id)
        results = self.request('/results')
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]['change_type'], 'updated')
        self.assertEqual(results[1]['change_type'], 'new')
        self.assertEqual(self.request('/runs')[1]['status'], 'unchanged')
        notifications = self.request('/notifications')
        self.assertIn('yangilandi', notifications[0]['title'])


if __name__ == '__main__':
    unittest.main()
