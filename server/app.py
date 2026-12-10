import hashlib
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = os.getenv('AGENT_DB', str(ROOT / 'agent.db'))
KEY = os.getenv('GEMINI_API_KEY', '')
MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')
PORT = int(os.getenv('PORT', '8080'))
LOCK = threading.Lock()


@contextmanager
def db():
    connection = sqlite3.connect(DB, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS tasks (
          id INTEGER PRIMARY KEY, owner TEXT NOT NULL, query TEXT NOT NULL,
          interval_hours INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1,
          next_run REAL NOT NULL, last_run REAL, error TEXT);
        CREATE TABLE IF NOT EXISTS results (
          id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL, owner TEXT NOT NULL,
          summary TEXT NOT NULL, sources TEXT NOT NULL, fingerprint TEXT NOT NULL,
          created REAL NOT NULL, UNIQUE(task_id, fingerprint));''')


def search(query):
    if not KEY:
        raise ValueError('Serverda GEMINI_API_KEY sozlanmagan')
    prompt = ('Internetdan foydalanuvchi uchun hozirgi mos maʼlumotlarni qidiring. '
              'Faqat manbalarga asoslaning, uydirmang. Oʻzbek tilida qisqa tushuntiring. '
              'Har bir natija uchun sana, narx yoki joyni faqat tasdiqlansa ayting. '
              'Mos natija topilmasa aniq ayting. Topshiriq: ' + query)
    payload = json.dumps({'contents': [{'parts': [{'text': prompt}]}],
                          'tools': [{'google_search': {}}]}).encode()
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent',
        data=payload, headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as e:
        raise ValueError(f'Gemini xatosi: HTTP {e.code}; kalit, kvota yoki modelni tekshiring') from e
    candidates = answer.get('candidates', [])
    if not candidates:
        raise ValueError('Gemini javob qaytarmadi')
    candidate = candidates[0]
    summary = '\n'.join(p.get('text', '') for p in candidate.get('content', {}).get('parts', [])).strip()
    sources = []
    for chunk in candidate.get('groundingMetadata', {}).get('groundingChunks', []):
        web = chunk.get('web', {})
        if web.get('uri'):
            sources.append({'title': web.get('title', 'Manba'), 'url': web['uri']})
    if not summary or not sources:
        raise ValueError('Manbali qidiruv natijasi olinmadi; keyinroq qayta urinib ko‘ring')
    return summary, sources


def run_task(task_id):
    with LOCK:
        with db() as c:
            task = c.execute('SELECT * FROM tasks WHERE id=? AND active=1', (task_id,)).fetchone()
            if not task:
                return
            # Claim before making the network call so concurrent triggers cannot overlap.
            c.execute('UPDATE tasks SET next_run=? WHERE id=?', (time.time() + task['interval_hours'] * 3600, task_id))
        try:
            summary, sources = search(task['query'])
            fingerprint = hashlib.sha256('\n'.join(sorted(s['url'] for s in sources)).encode()).hexdigest()
            with db() as c:
                c.execute('INSERT OR IGNORE INTO results(task_id,owner,summary,sources,fingerprint,created) VALUES(?,?,?,?,?,?)',
                          (task_id, task['owner'], summary, json.dumps(sources, ensure_ascii=False), fingerprint, time.time()))
                c.execute('UPDATE tasks SET last_run=?,error=NULL WHERE id=?', (time.time(), task_id))
        except Exception as e:
            with db() as c:
                c.execute('UPDATE tasks SET last_run=?,error=?,next_run=? WHERE id=?',
                          (time.time(), str(e)[:300], time.time() + 3600, task_id))


def scheduler():
    while True:
        with db() as c:
            due = c.execute('SELECT id FROM tasks WHERE active=1 AND next_run<=? ORDER BY next_run', (time.time(),)).fetchall()
        for row in due:
            run_task(row['id'])
        time.sleep(15)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        token = self.headers.get('Authorization', '').removeprefix('Bearer ')
        if len(token) < 32 or len(token) > 200:
            return self.respond(401, {'error': 'Qurilma kaliti kerak'})
        owner = hashlib.sha256(token.encode()).hexdigest()
        path = self.path.split('?')[0].strip('/').split('/')
        if self.command == 'GET' and path == ['tasks']:
            with db() as c:
                rows = c.execute('SELECT id,query,interval_hours,active,next_run,last_run,error FROM tasks WHERE owner=? ORDER BY id DESC', (owner,)).fetchall()
            return self.respond(200, [dict(r) for r in rows])
        if self.command == 'GET' and path == ['results']:
            with db() as c:
                rows = c.execute('SELECT results.id,task_id,query,summary,sources,created FROM results JOIN tasks ON tasks.id=results.task_id WHERE results.owner=? ORDER BY results.id DESC LIMIT 100', (owner,)).fetchall()
            return self.respond(200, [{**dict(r), 'sources': json.loads(r['sources'])} for r in rows])
        if self.command == 'POST' and path == ['tasks']:
            size = int(self.headers.get('Content-Length', '0'))
            if size > 10000:
                return self.respond(413, {'error': 'So‘rov juda uzun'})
            data = json.loads(self.rfile.read(size))
            query, interval = str(data.get('query', '')).strip(), data.get('interval_hours')
            if not 3 <= len(query) <= 2000 or interval not in [12, 24]:
                return self.respond(400, {'error': 'Topshiriq va 12 yoki 24 soatni kiriting'})
            with db() as c:
                cursor = c.execute('INSERT INTO tasks(owner,query,interval_hours,next_run) VALUES(?,?,?,?)', (owner, query, interval, time.time()))
                task_id = cursor.lastrowid
            return self.respond(201, {'id': task_id})
        if len(path) == 3 and path[0] == 'tasks' and path[1].isdigit() and path[2] in ('pause', 'resume', 'run') and self.command == 'POST':
            task_id = int(path[1])
            with db() as c:
                task = c.execute('SELECT active FROM tasks WHERE id=? AND owner=?', (task_id, owner)).fetchone()
                if not task:
                    return self.respond(404, {'error': 'Topilmadi'})
                if path[2] == 'run' and not task['active']:
                    return self.respond(400, {'error': 'Avval topshiriqni yoqing'})
                if path[2] == 'pause':
                    c.execute('UPDATE tasks SET active=0 WHERE id=?', (task_id,))
                else:
                    c.execute('UPDATE tasks SET active=1,next_run=? WHERE id=?', (time.time(), task_id))
            return self.respond(200, {'ok': True})
        return self.respond(404, {'error': 'Topilmadi'})

    def do_GET(self):
        try:
            self.handle_request()
        except Exception:
            self.respond(500, {'error': 'Server xatosi'})

    def do_POST(self):
        try:
            self.handle_request()
        except (ValueError, json.JSONDecodeError):
            self.respond(400, {'error': 'Noto‘g‘ri so‘rov'})
        except Exception:
            self.respond(500, {'error': 'Server xatosi'})


if __name__ == '__main__':
    initialize()
    threading.Thread(target=scheduler, daemon=True).start()
    print(f'Server: http://127.0.0.1:{PORT}', flush=True)
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()
