from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class EventSearchCapability(Capability):
    name = 'event_search'
    label = 'Tadbirlar va konferensiyalar'
    description = 'Konferensiya, kurs, grant va tadbirlarni turli manbalardan topadi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None):
        return run_deep_search(
            query,
            'yaqinlashayotgan, hali o‘tib ketmagan mos tadbir, konferensiya, kurs yoki grantlarni topish',
            'nomi, tashkilotchi, sana, joy yoki onlayn format, narxi, deadline va ro‘yxatdan o‘tish havolasi',
            owner=owner,
            task_id=task_id,
        )
