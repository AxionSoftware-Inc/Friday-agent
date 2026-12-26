import logging
import threading
from http.server import ThreadingHTTPServer

import config
import scheduler
from core.container import build_container
from capabilities.deep_search import configure_browser_worker
from handler import Handler

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)
logger = logging.getLogger(__name__)


def main():
    container = build_container()
    container.repository.initialize()
    scheduler.configure(container)
    configure_browser_worker(container.browser_worker)
    stop_event = threading.Event()
    threading.Thread(target=scheduler.scheduler, args=(stop_event,), daemon=True).start()
    if config.REDIS_URL:
        threading.Thread(
            target=scheduler.start_queue_consumer,
            args=(stop_event,),
            daemon=True,
            name='redis-task-consumer',
        ).start()
    server = ThreadingHTTPServer(('0.0.0.0', config.PORT), Handler)
    logger.info('Server listening on http://127.0.0.1:%s', config.PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info('Shutting down server...')
        stop_event.set()
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
