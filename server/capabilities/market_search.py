from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class MarketSearchCapability(Capability):
    name = 'market_search'
    label = 'Mahsulot qidiruvi'
    description = 'Mahsulot va xizmatlarni turli bozorlar hamda do‘konlardan taqqoslaydi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None):
        return run_deep_search(
            query,
            'foydalanuvchi izlayotgan mahsulot yoki xizmatning amaldagi mos variantlarini topish',
            'nomi, sotuvchi yoki do‘kon, narx va valyuta, holati, joylashuvi, mavjudligi, sana va bevosita havola',
            owner=owner,
            task_id=task_id,
        )
