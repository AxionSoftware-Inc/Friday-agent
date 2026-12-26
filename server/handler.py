import hashlib
import json
import logging
import time
from http.server import BaseHTTPRequestHandler

import config
import db
import scheduler
from capabilities import list_capabilities
from modules.memory import delete_memory, list_memory, set_memory
from modules.notifications import result_event
from modules.chat import ask
from modules.tasks import create_task, delete_task, list_tasks, task_action
from modules.tools import list_tools
from modules.visual import result_card
from modules.usage import get_usage
from modules.settings import (
    get_crawler_settings,
    get_settings,
    get_settings_schema,
    get_token_settings,
    reset_settings,
    update_crawler_settings,
    update_token_settings,
    update_settings,
)

logger = logging.getLogger(__name__)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authenticate(self):
        token = self.headers.get('Authorization', '').removeprefix('Bearer ')
        if len(token) < 32 or len(token) > 200:
            self.respond(401, {'error': 'Qurilma kaliti kerak'})
            return None
        return hashlib.sha256(token.encode()).hexdigest()

    def handle_request(self):
        path = self.path.split('?')[0].strip('/').split('/')
        if self.command == 'GET' and path == ['health']:
            return self.respond(200, {'status': 'ok', 'model': config.MODEL})
        if self.command == 'GET' and path == ['capabilities']:
            return self.respond(200, list_capabilities())
        if self.command == 'GET' and path == ['tools']:
            return self.respond(200, list_tools())

        owner = self._authenticate()
        if owner is None:
            return

        if self.command == 'GET' and path == ['settings']:
            return self.respond(200, get_settings())

        if self.command == 'GET' and path == ['settings', 'schema']:
            return self.respond(200, get_settings_schema())

        if self.command == 'POST' and path == ['settings']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 20000:
                return self.respond(413, {'error': 'Sozlamalar juda uzun'})
            try:
                data = json.loads(self.rfile.read(size))
                return self.respond(200, update_settings(data))
            except (ValueError, json.JSONDecodeError) as error:
                return self.respond(400, {'error': str(error)})

        if self.command == 'POST' and path == ['settings', 'reset']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 2000:
                return self.respond(413, {'error': 'Sozlamalar juda uzun'})
            try:
                data = json.loads(self.rfile.read(size) or b'{}')
                section = data.get('section') if isinstance(data, dict) else None
                return self.respond(200, reset_settings(section))
            except (ValueError, json.JSONDecodeError) as error:
                return self.respond(400, {'error': str(error)})

        if self.command == 'GET' and path == ['crawler-settings']:
            return self.respond(200, get_crawler_settings())

        if self.command == 'POST' and path == ['crawler-settings']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'Sozlamalar juda uzun'})
            data = json.loads(self.rfile.read(size))
            try:
                return self.respond(200, update_crawler_settings(data))
            except ValueError as error:
                return self.respond(400, {'error': str(error)})

        if self.command == 'GET' and path == ['token-settings']:
            return self.respond(200, get_token_settings())

        if self.command == 'POST' and path == ['token-settings']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'Token sozlamalari juda uzun'})
            data = json.loads(self.rfile.read(size))
            try:
                return self.respond(200, update_token_settings(data))
            except ValueError as error:
                return self.respond(400, {'error': str(error)})

        if self.command == 'GET' and path == ['tasks']:
            return self.respond(200, list_tasks(owner))

        if self.command == 'GET' and path == ['results']:
            with db.db() as c:
                rows = c.execute(
                    'SELECT results.id,task_id,query,tasks.capability,summary,sources,structured,change_type,created '
                    'FROM results JOIN tasks ON tasks.id=results.task_id '
                    'WHERE results.owner=? ORDER BY results.id DESC LIMIT 100',
                    (owner,),
                ).fetchall()
            payload = []
            for row in rows:
                item = {
                    **dict(row),
                    'sources': json.loads(row['sources']),
                    'structured': json.loads(row['structured'] or '{}'),
                }
                item['visual'] = result_card(item)
                payload.append(item)
            return self.respond(200, payload)

        if self.command == 'GET' and path == ['notifications']:
            with db.db() as c:
                rows = c.execute(
                    'SELECT results.id,task_id,query,tasks.capability,summary,sources,structured,change_type,created '
                    'FROM results JOIN tasks ON tasks.id=results.task_id '
                    'WHERE results.owner=? ORDER BY results.id DESC LIMIT 100',
                    (owner,),
                ).fetchall()
            events = []
            for row in rows:
                item = dict(row)
                item['sources'] = json.loads(item.get('sources') or '[]')
                item['structured'] = json.loads(item.get('structured') or '{}')
                events.append(result_event(item))
            return self.respond(200, events)

        if self.command == 'GET' and path == ['memory']:
            return self.respond(200, list_memory(owner))

        if self.command == 'GET' and path == ['usage']:
            return self.respond(200, get_usage(owner))

        if self.command == 'GET' and path == ['runs']:
            with db.db() as c:
                rows = c.execute(
                    'SELECT runs.id,task_id,started,finished,status,error,result_id,prompt_tokens,output_tokens,cache_hit '
                    'FROM runs WHERE owner=? ORDER BY id DESC LIMIT 100',
                    (owner,),
                ).fetchall()
            return self.respond(200, [dict(row) for row in rows])

        if self.command == 'POST' and path == ['chat']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 20000:
                return self.respond(413, {'error': 'Xabar juda uzun'})
            data = json.loads(self.rfile.read(size))
            message = str(data.get('message', '')).strip()
            if len(message) < 1:
                return self.respond(400, {'error': 'Xabar bo‘sh bo‘lmasin'})
            try:
                return self.respond(200, ask(owner, message))
            except ValueError as error:
                return self.respond(502, {'error': str(error)})

        if self.command == 'POST' and path == ['tasks']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'So‘rov juda uzun'})
            data = json.loads(self.rfile.read(size))
            query, interval = str(data.get('query', '')).strip(), data.get('interval_hours')
            capability = str(data.get('capability', 'web_search')).strip() or 'web_search'
            try:
                task_id = create_task(owner, query, capability, interval)
            except ValueError as error:
                return self.respond(400, {'error': str(error)})
            return self.respond(201, {'id': task_id})

        if self.command == 'POST' and path == ['memory']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'So‘rov juda uzun'})
            data = json.loads(self.rfile.read(size))
            try:
                memory_id = set_memory(
                    owner,
                    str(data.get('key', '')),
                    str(data.get('value', '')),
                    str(data.get('kind', 'preference')),
                )
            except ValueError as error:
                return self.respond(400, {'error': str(error)})
            return self.respond(201, {'id': memory_id})

        if self.command == 'DELETE' and len(path) == 2 and path[0] == 'tasks' and path[1].isdigit():
            task_id = int(path[1])
            if not delete_task(owner, task_id):
                return self.respond(404, {'error': 'Topilmadi'})
            return self.respond(200, {'ok': True})

        if self.command == 'DELETE' and len(path) == 2 and path[0] == 'memory' and path[1].isdigit():
            if not delete_memory(owner, int(path[1])):
                return self.respond(404, {'error': 'Topilmadi'})
            return self.respond(200, {'ok': True})

        if len(path) == 3 and path[0] == 'tasks' and path[1].isdigit() and path[2] in ('pause', 'resume', 'run') and self.command == 'POST':
            task_id = int(path[1])
            ok, message = task_action(owner, task_id, path[2])
            if not ok:
                return self.respond(
                    404 if message == 'Topilmadi' else 400,
                    {'error': message},
                )
            if path[2] == 'run':
                if not scheduler.submit_task(task_id):
                    return self.respond(429, {'error': 'Worker queue band; keyinroq urinib ko‘ring'})
            return self.respond(200, {'ok': True})

        return self.respond(404, {'error': 'Topilmadi'})

    def _safe_handle(self, allow_bad_request=False):
        try:
            self.handle_request()
        except (ValueError, json.JSONDecodeError) as e:
            if allow_bad_request:
                self.respond(400, {'error': 'Noto‘g‘ri so‘rov'})
            else:
                logger.exception('Request error: %s', e)
                self.respond(500, {'error': 'Server xatosi'})
        except Exception:
            logger.exception('Unhandled server error')
            self.respond(500, {'error': 'Server xatosi'})

    def do_GET(self):
        self._safe_handle()

    def do_POST(self):
        self._safe_handle(allow_bad_request=True)

    def do_DELETE(self):
        self._safe_handle()
