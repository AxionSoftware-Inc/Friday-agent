import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Local secrets live in server/.env, which is ignored by Git.
ENV_FILE = ROOT / '.env'
if ENV_FILE.exists():
    for raw_line in ENV_FILE.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        name, value = line.split('=', 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))

DB = os.getenv('AGENT_DB', str(ROOT / 'agent.db'))
KEY = os.getenv('GEMINI_API_KEY', '')
MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
PORT = int(os.getenv('PORT', '8080'))
SCHEDULER_INTERVAL = int(os.getenv('SCHEDULER_INTERVAL', '15'))
