from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class PriceMonitorCapability(Capability):
    name = 'price_monitor'
    label = 'Narx kuzatuvi'
    description = 'Mahsulot yoki xizmat narxlarini, chegirmalar va mavjudligini kuzatadi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'Foydalanuvchi uchun quyidagi mahsulot yoki xizmatning hozirgi narxlari, '
            'chegirmalari va qayerda sotilayotganini internetdan qidiring. '
            'Narxlarni aniq valyuta bilan (so‘m, USD va h.k.) va do‘kon nomini ko‘rsating. '
            'Faqat tasdiqlangan manbalarga asoslaning, oʻzbek tilida qisqa yozing. '
            'So‘rov: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
