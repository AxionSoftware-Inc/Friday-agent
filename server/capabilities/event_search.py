from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class EventSearchCapability(Capability):
    name = 'event_search'
    label = 'Tadbirlar va konferensiyalar'
    description = 'Konferensiya, kurs, grant va tadbirlarni sana va ro‘yxatdan o‘tish havolasi bilan topadi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'Quyidagi mavzu va hududga mos keladigan yaqinlashayotgan konferensiya, '
            'seminar, kurs, grant yoki tadbirlarni internetdan qidiring. 3-7 ta natijani '
            'bering: nomi, tashkilotchi, sana, shahar yoki onlayn format, narxi bo‘lsa '
            'narxi va ro‘yxatdan o‘tish havolasi. O‘tib ketgan tadbirlarni qo‘shmang. '
            'Faqat tasdiqlangan manbalarga tayaning. O‘zbek tilida yozing. So‘rov: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
