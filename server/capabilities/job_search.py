from capabilities.base import Capability, CapabilityResult
from capabilities.web_search import call_gemini


class JobSearchCapability(Capability):
    name = 'job_search'
    label = 'Ish qidirish'
    description = 'Mos yangi vakansiyalarni kompaniya, joy, maosh va havolasi bilan topadi.'

    def run(self, query: str) -> CapabilityResult:
        prompt = (
            'Quyidagi mezonlarga mos yangi ish vakansiyalarini internetdan qidiring. '
            'O‘zbekiston va foydalanuvchi ko‘rsatgan hududdagi ish saytlarini, LinkedIn, '
            'hh.uz, ish.uz va kompaniyalarning rasmiy sahifalarini tekshiring. 3-7 ta '
            'eng mos vakansiyani bering: lavozim, kompaniya, joylashuv, maosh bo‘lsa '
            'maosh, e’lon sanasi va topshirish havolasi. Yopilgan yoki eskirgan e’lonni '
            'yangi deb ko‘rsatmang. O‘zbek tilida qisqa yozing. So‘rov: ' + query
        )
        summary, sources = call_gemini(prompt, use_search=True)
        return CapabilityResult(summary=summary, sources=sources)
