from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class DigestCapability(Capability):
    name = 'digest'
    label = 'Qisqa xulosa'
    description = 'Mavzu bo‘yicha turli manbalardan asosiy fikrlarni xulosa qiladi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None):
        return run_deep_search(
            query,
            'mavzu bo‘yicha eng muhim va amaliy yangiliklar hamda asosiy fikrlarni umumlashtirish',
            'asosiy fakt, sana, taʼsir, qarama-qarshi nuqta bo‘lsa u va manba havolasi',
            owner=owner,
            task_id=task_id,
        )
