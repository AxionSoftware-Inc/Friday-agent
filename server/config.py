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
DATABASE_URL = os.getenv('DATABASE_URL', '')
REDIS_URL = os.getenv('REDIS_URL', '')
REDIS_QUEUE_NAME = os.getenv('REDIS_QUEUE_NAME', 'friday:tasks')
KEY = os.getenv('GEMINI_API_KEY', '')
MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
PORT = int(os.getenv('PORT', '8080'))
SCHEDULER_INTERVAL = int(os.getenv('SCHEDULER_INTERVAL', '15'))
MAX_CONCURRENT_RUNS = int(os.getenv('MAX_CONCURRENT_RUNS', '2'))
MAX_QUEUED_RUNS = int(os.getenv('MAX_QUEUED_RUNS', '200'))
TASK_LEASE_SECONDS = int(os.getenv('TASK_LEASE_SECONDS', '600'))
RETRY_BASE_SECONDS = int(os.getenv('RETRY_BASE_SECONDS', '900'))
RETRY_MAX_SECONDS = int(os.getenv('RETRY_MAX_SECONDS', '86400'))
CACHE_TTL_SECONDS = int(os.getenv('CACHE_TTL_SECONDS', '1800'))
MAX_MEMORY_CHARS = int(os.getenv('MAX_MEMORY_CHARS', '4000'))
MAX_PROMPT_CHARS = int(os.getenv('MAX_PROMPT_CHARS', '12000'))
CRAWL_MAX_PAGES = int(os.getenv('CRAWL_MAX_PAGES', '30'))
CRAWL_MAX_DEPTH = int(os.getenv('CRAWL_MAX_DEPTH', '1'))
CRAWL_MAX_BYTES = int(os.getenv('CRAWL_MAX_BYTES', '1048576'))
CRAWL_LINKS_PER_PAGE = int(os.getenv('CRAWL_LINKS_PER_PAGE', '12'))
CRAWL_RECHECK_SECONDS = int(os.getenv('CRAWL_RECHECK_SECONDS', '43200'))
CRAWL_TIMEOUT_SECONDS = int(os.getenv('CRAWL_TIMEOUT_SECONDS', '20'))
CRAWL_BROWSER_ENABLED = os.getenv('CRAWL_BROWSER_ENABLED', 'true').strip().lower() not in {'0', 'false', 'no'}
CRAWL_BROWSER_WAIT_MS = int(os.getenv('CRAWL_BROWSER_WAIT_MS', '700'))
CRAWL_BROWSER_CONCURRENCY = int(os.getenv('CRAWL_BROWSER_CONCURRENCY', '2'))
DISCOVERY_RECHECK_HOURS = int(os.getenv('DISCOVERY_RECHECK_HOURS', '48'))
TOKEN_DAILY_BUDGET = int(os.getenv('TOKEN_DAILY_BUDGET', '100000'))
TOKEN_MONTHLY_BUDGET = int(os.getenv('TOKEN_MONTHLY_BUDGET', '2000000'))
TOKEN_MAX_OUTPUT = int(os.getenv('TOKEN_MAX_OUTPUT', '2048'))
TOKEN_RESERVATION_TTL_SECONDS = int(os.getenv('TOKEN_RESERVATION_TTL_SECONDS', '1800'))
