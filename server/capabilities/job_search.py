from capabilities.base import Capability
from capabilities.deep_search import run_deep_search


class JobSearchCapability(Capability):
    name = 'job_search'
    label = 'Ish qidirish'
    description = 'Mos yangi vakansiyalarni turli manbalardan topib, taqqoslaydi.'

    def run(self, query: str):
        return run_deep_search(
            query,
            'foydalanuvchiga mos ochiq ish va freelance imkoniyatlarini topish',
            'lavozim, tashkilot, joylashuv yoki remote, tajriba, ko‘nikmalar, maosh bo‘lsa maosh, sana va topshirish havolasi',
        )
