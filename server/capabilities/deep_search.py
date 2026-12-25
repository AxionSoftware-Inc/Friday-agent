"""Generic multi-source discovery engine used by every search capability."""

from capabilities.base import CapabilityResult
from capabilities.web_search import call_gemini


_SEARCH_LANES = (
    ('Keng discovery', 'umumiy qidiruv tizimlari, kataloglar, agregatorlar va foydalanuvchi aytgan platformalar'),
    ('Rasmiy va primary manbalar', 'tashkilot, kompaniya, universitet, davlat yoki mahsulot egasining rasmiy sayti'),
    ('Lokal va niche manbalar', 'hududiy saytlar, jamoalar, professional tarmoqlar, ochiq kanallar va ixtisoslashgan manbalar'),
)


def run_deep_search(query: str, objective: str, fields: str) -> CapabilityResult:
    """Search independent source lanes and merge grounded results.

    Capabilities provide only an output profile. No technology, country, marketplace
    or job-board is hardcoded in this discovery layer.
    """
    summaries: list[str] = []
    sources: list[dict] = []
    seen_urls: set[str] = set()
    for lane, scope in _SEARCH_LANES:
        prompt = (
            'Bu haqiqiy amaliy, ko‘p manbali internet qidiruvi. Pass: ' + lane + '. '
            'Qidiruv yo‘nalishi: ' + scope + '. Foydalanuvchi so‘rovini sinonimlar, '
            'mahalliy tillar va tegishli atamalar bilan kengaytiring. Birinchi 4-5 yoki '
            '10 ta natijada to‘xtamang: imkon qadar bir necha sahifa, turli so‘rovlar va '
            'mos rasmiy sahifalarni tekshiring. Faqat bitta saytga suyanmang. '
            'Maqsad: ' + objective + '. Kerakli maydonlar: ' + fields + '. Natijani '
            'o‘zbek tilida, qisqa lekin aniq bering; tasdiqlanmagan maʼlumotni uydirmang, '
            'eskirgan yoki yopilgan natijani yangidek ko‘rsatmang, manba va bevosita URL’ni '
            'ko‘rsating. So‘rov: ' + query
        )
        summary, found = call_gemini(prompt, use_search=True)
        summaries.append(f'### {lane}\n{summary}')
        for source in found:
            url = str(source.get('url', '')).strip()
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append(source)
    if not summaries:
        raise ValueError('Qidiruv manbalaridan natija olinmadi')
    return CapabilityResult(
        summary='\n\n'.join(summaries),
        sources=sources,
        metadata={'search_lanes': len(_SEARCH_LANES), 'deep_search': True},
    )
