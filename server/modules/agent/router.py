"""Small deterministic router: it saves an LLM call for obvious task types."""


def resolve_capability(query: str, requested: str = 'auto') -> str:
    requested = (requested or 'auto').strip().lower()
    if requested not in ('', 'auto'):
        return requested
    text = query.lower()
    rules = (
        (('ish', 'vakans', 'job', 'cv', 'lavozim', 'maosh'), 'job_search'),
        (('olx', 'sotib', 'narx', 'mahsulot', 'mashina', 'noutbuk', 'telefon'), 'market_search'),
        (('konfer', 'tadbir', 'seminar', 'grant', 'kurs'), 'event_search'),
        (('yangilik', 'xabar', 'news'), 'news_watch'),
        (('xulosa', 'dayjest', 'qisqa'), 'digest'),
    )
    for keywords, capability in rules:
        if any(keyword in text for keyword in keywords):
            return capability
    return 'web_search'
