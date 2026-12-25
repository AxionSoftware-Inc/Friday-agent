import hashlib
import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler

import config
import db
import scheduler
from capabilities import get_capability, list_capabilities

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

        owner = self._authenticate()
        if owner is None:
            return

        if self.command == 'GET' and path == ['tasks']:
            with db.db() as c:
                rows = c.execute(
                    'SELECT id,query,capability,interval_hours,active,next_run,last_run,error FROM tasks WHERE owner=? ORDER BY id DESC',
                    (owner,),
                ).fetchall()
            return self.respond(200, [dict(r) for r in rows])

        if self.command == 'GET' and path == ['results']:
            with db.db() as c:
                rows = c.execute(
                    'SELECT results.id,task_id,query,tasks.capability,summary,sources,created '
                    'FROM results JOIN tasks ON tasks.id=results.task_id '
                    'WHERE results.owner=? ORDER BY results.id DESC LIMIT 100',
                    (owner,),
                ).fetchall()
            return self.respond(200, [{**dict(r), 'sources': json.loads(r['sources'])} for r in rows])

        if self.command == 'POST' and path == ['tasks']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'So‘rov juda uzun'})
            data = json.loads(self.rfile.read(size))
            query, interval = str(data.get('query', '')).strip(), data.get('interval_hours')
            capability = str(data.get('capability', 'web_search')).strip() or 'web_search'
            if not 3 <= len(query) <= 2000 or interval not in [12, 24]:
                return self.respond(400, {'error': 'Topshiriq va 12 yoki 24 soatni kiriting'})
            if get_capability(capability) is None:
                return self.respond(400, {'error': 'Noto‘g‘ri imkoniyat turi'})
            with db.db() as c:
                cursor = c.execute(
                    'INSERT INTO tasks(owner,query,capability,interval_hours,next_run) VALUES(?,?,?,?,?)',
                    (owner, query, capability, interval, time.time()),
                )
                task_id = cursor.lastrowid
            return self.respond(201, {'id': task_id})

        if self.command == 'DELETE' and len(path) == 2 and path[0] == 'tasks' and path[1].isdigit():
            task_id = int(path[1])
            with db.db() as c:
                cursor = c.execute('DELETE FROM tasks WHERE id=? AND owner=?', (task_id, owner))
                if cursor.rowcount == 0:
                    return self.respond(404, {'error': 'Topilmadi'})
            return self.respond(200, {'ok': True})

        if len(path) == 3 and path[0] == 'tasks' and path[1].isdigit() and path[2] in ('pause', 'resume', 'run') and self.command == 'POST':
            task_id = int(path[1])
            with db.db() as c:
                task = c.execute('SELECT active FROM tasks WHERE id=? AND owner=?', (task_id, owner)).fetchone()
                if not task:
                    return self.respond(404, {'error': 'Topilmadi'})
                if path[2] == 'run' and not task['active']:
                    return self.respond(400, {'error': 'Avval topshiriqni yoqing'})
                if path[2] == 'pause':
                    c.execute('UPDATE tasks SET active=0 WHERE id=?', (task_id,))
                else:
                    c.execute('UPDATE tasks SET active=1,next_run=? WHERE id=?', (time.time(), task_id))
            if path[2] == 'run':
                threading.Thread(target=scheduler.run_task, args=(task_id,), daemon=True).start()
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
