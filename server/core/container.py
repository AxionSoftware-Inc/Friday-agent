"""Composition root for dependency injection."""

from dataclasses import dataclass

from modules.queue import build_task_queue
from repositories import build_repository
from services.browser_worker import BrowserWorkerService


@dataclass
class AppContainer:
    repository: object
    task_queue: object
    browser_worker: BrowserWorkerService


def build_container() -> AppContainer:
    return AppContainer(
        repository=build_repository(),
        task_queue=build_task_queue(),
        browser_worker=BrowserWorkerService(),
    )
