from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class NewsWatchCapability(Capability):
    name = 'news_watch'
    label = 'Yangiliklar kuzatuvi'
    description = 'Tanlangan mavzu bo‘yicha yangi va muhim xabarlarni turli manbalardan kuzatadi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None):
        return run_deep_search(
            query,
            'eng so‘nggi, muhim va tasdiqlangan yangiliklarni topish, eski xabarlarni yangi xabarlardan ajratish',
            'voqea sanasi, qisqa mazmun, taʼsir yoki ahamiyat, ishonchli manba va havola',
            owner=owner,
            task_id=task_id,
        )
