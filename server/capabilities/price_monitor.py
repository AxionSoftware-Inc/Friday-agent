from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class PriceMonitorCapability(Capability):
    name = 'price_monitor'
    label = 'Narx kuzatuvi'
    description = 'Mahsulot yoki xizmat narxlari, chegirmalar va mavjudligini kuzatadi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None):
        return run_deep_search(
            query,
            'mahsulot yoki xizmatning hozirgi narxlari, chegirmalari va mavjudligini turli sotuvchilarda solishtirish',
            'sotuvchi, narx va valyuta, chegirma, mavjudlik, yangilangan sana va bevosita havola',
            owner=owner,
            task_id=task_id,
        )
