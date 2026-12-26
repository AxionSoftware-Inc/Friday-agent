from __future__ import annotations

from typing import Any, Callable, Protocol


class TaskQueue(Protocol):
    def submit(self, task_id: int, handler: Callable[[int], None]) -> bool: ...
    def start_consumer(self, handler: Callable[[int], None], stop_event: Any) -> None: ...


class BrowserWorker(Protocol):
    def crawl(self, task_id: int | None, owner: str, seeds: list[dict], query: str) -> list[Any]: ...


class Repository(Protocol):
    def initialize(self) -> None: ...
    def health(self) -> bool: ...
