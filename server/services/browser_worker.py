"""Application service boundary for browser crawling."""

from modules.crawler import crawl


class BrowserWorkerService:
    def crawl(self, task_id: int | None, owner: str, seeds: list[dict], query: str):
        return crawl(task_id, owner, seeds, query)
