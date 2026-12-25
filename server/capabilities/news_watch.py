from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class NewsWatchCapability(Capability):
    name = 'news_watch'
    label = 'Yangiliklar kuzatuvi'
    description = 'Tanlangan mavzu bo‘yicha yangi va muhim xabarlarni kuzatadi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'Quyidagi mavzu bo‘yicha so‘nggi muhim yangiliklarni qidiring. Yangi '
            'ma’lumotlarni eski xabarlardan ajrating, voqea sanasini ko‘rsating va '
            'har bir bandga manba havolasini bering. Mish-mish yoki tasdiqlanmagan '
            'xabarlarni aniq belgilamasdan qo‘shmang. 3-5 ta qisqa bandda o‘zbekcha '
            'xulosa qiling. Mavzu: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
