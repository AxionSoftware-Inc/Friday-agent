"""Queue abstraction: Redis in production, bounded in-process fallback locally."""

from __future__ import annotations

import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, Queue
from typing import Callable

import config

logger = logging.getLogger(__name__)


class InProcessTaskQueue:
    def __init__(self, workers: int, max_queue: int):
        self.executor = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix='agent-worker')
        self.slots = threading.BoundedSemaphore(max(1, max_queue))

    def submit(self, task_id: int, handler: Callable[[int], None]) -> bool:
        if not self.slots.acquire(blocking=False):
            return False

        def run():
            try:
                handler(task_id)
            finally:
                self.slots.release()

        self.executor.submit(run)
        return True

    def start_consumer(self, handler, stop_event):
        return None


class RedisTaskQueue:
    def __init__(self, url: str, name: str):
        import redis

        self.client = redis.Redis.from_url(url, decode_responses=True)
        self.name = name
        self.client.ping()

    def submit(self, task_id: int, handler) -> bool:
        self.client.rpush(self.name, json.dumps({'task_id': task_id}))
        return True

    def start_consumer(self, handler, stop_event):
        while not stop_event.is_set():
            try:
                item = self.client.blpop(self.name, timeout=1)
                if item:
                    handler(int(json.loads(item[1])['task_id']))
            except Exception:
                logger.exception('Redis queue consumer error')
                stop_event.wait(2)


def build_task_queue():
    if config.REDIS_URL:
        try:
            return RedisTaskQueue(config.REDIS_URL, config.REDIS_QUEUE_NAME)
        except Exception:
            logger.warning('Redis unavailable; using in-process task queue', exc_info=True)
    return InProcessTaskQueue(config.MAX_CONCURRENT_RUNS, config.MAX_QUEUED_RUNS)
