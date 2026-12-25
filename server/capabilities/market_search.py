from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class MarketSearchCapability(Capability):
    name = 'market_search'
    label = 'OLX / do‘kon qidiruvi'
    description = 'OLX va onlayn do‘konlardan aniq mahsulot, narx va havolalarni qidiradi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'OLX Uzbekistan va boshqa ishonchli mahalliy onlayn do‘konlardan quyidagi '
            'mahsulotni qidiring. Foydalanuvchi aniq sayt aytsa, o‘sha saytni birinchi '
            'o‘ringa qo‘ying. 3-7 ta eng mos variantni qisqa ro‘yxat qiling: mahsulot, '
            'narx va valyuta, holati, joylashuvi, e’lon sanasi va to‘g‘ridan-to‘g‘ri '
            'havolasi. Faqat manbada bor ma’lumotni yozing, narx yoki havolani '
            'uydirmang. O‘zbek tilida yozing. So‘rov: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
