# Production architecture seams

Friday Agent local mode remains zero-setup, while production dependencies can be enabled through environment variables.

## Dependency injection

`server/core/container.py` is the composition root. It wires the repository, task queue and browser worker. Business modules depend on protocols in `server/core/protocols.py`, not on concrete infrastructure.

## Queue

- No `REDIS_URL`: bounded in-process `ThreadPoolExecutor` queue.
- `REDIS_URL=redis://...`: Redis list queue and a consumer worker.
- `MAX_CONCURRENT_RUNS` and `MAX_QUEUED_RUNS` protect the process from overload.

## Repositories

- Default: WAL-tuned SQLite repository.
- `DATABASE_URL=postgresql://...`: PostgreSQL repository adapter and health check are selected by the container. Install `psycopg[binary]` and apply the production schema/migrations before switching an existing deployment.

## Browser worker

`server/services/browser_worker.py` is the application boundary around Playwright crawling. It can later be moved to a separate worker process without changing capabilities or the agent runtime.

## Domain models

`server/core/models.py` contains typed task, crawl document and universal result collection models. The public result schema is documented in [structured.md](structured.md).
