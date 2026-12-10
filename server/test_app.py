import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import app


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        app.DB = str(Path(self.temp.name) / 'test.db')
        app.initialize()
        self.server = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:' + str(self.server.server_port)
        self.token = 'a' * 64

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def request(self, path, data=None, token=None):
        headers = {'Authorization': 'Bearer ' + (token or self.token), 'Content-Type': 'application/json'}
        request = urllib.request.Request(self.base + path, data=json.dumps(data).encode() if data is not None else None, headers=headers)
        with urllib.request.urlopen(request) as response:
            return json.load(response)

    def test_task_results_dedup_and_isolation(self):
        task_id = self.request('/tasks', {'query': 'Physics conferences', 'interval_hours': 24})['id']
        with patch.object(app, 'search', return_value=('Result', [{'title': 'Source', 'url': 'https://example.com'}])):
            app.run_task(task_id)
            app.run_task(task_id)
        self.assertEqual(len(self.request('/results')), 1)
        self.assertEqual(self.request('/tasks', token='b' * 64), [])
        self.assertEqual(self.request('/results', token='b' * 64), [])
        self.request(f'/tasks/{task_id}/pause', {})
        self.assertEqual(self.request('/tasks')[0]['active'], 0)
        self.request(f'/tasks/{task_id}/resume', {})
        self.assertEqual(self.request('/tasks')[0]['active'], 1)

    def test_error_is_recorded(self):
        task_id = self.request('/tasks', {'query': 'Physics conferences', 'interval_hours': 12})['id']
        with patch.object(app, 'search', side_effect=ValueError('No key')):
            app.run_task(task_id)
        self.assertEqual(self.request('/tasks')[0]['error'], 'No key')


if __name__ == '__main__':
    unittest.main()
