from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class DigestCapability(Capability):
    name = 'digest'
    label = 'Qisqa xulosa'
    description = 'Mavzu bo‘yicha asosiy yangiliklar va muhim nuqtalarni qisqa dayjest qiladi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'Quyidagi mavzu bo‘yicha eng muhim yangiliklar va asosiy fikrlarni '
            '3-5 ta qisqa bandda (bullet points) oʻzbek tilida jamlang. '
            'Faqat tasdiqlangan manbalarga tayaning. Mavzu: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
