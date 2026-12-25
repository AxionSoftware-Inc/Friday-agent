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


def monitoring_plan(message: str) -> dict | None:
    """Detect an explicit recurring request without making an irreversible action."""
    text = message.strip().lower()
    recurring = ('har kuni', 'har 12', 'har 24', 'doimiy', 'muntazam', 'kuzatib tur', 'qidirib tur', 'yangilarini')
    action = (
        'qidir', 'top', 'kuzat', 'monitor', 'yangilik', 'vakans', 'ish', 'olx',
        'konfer', 'bayram', 'holiday', 'sana', 'tadbir', 'eslat', 'xabar',
    )
    if not any(phrase in text for phrase in recurring) or not any(word in text for word in action):
        return None
    interval = 12 if '12' in text else 24
    return {
        'query': message.strip(),
        'capability': resolve_capability(message, 'auto'),
        'interval_hours': interval,
        'label': 'Doimiy monitoringga aylantirish',
    }


def plan_request(message: str) -> dict:
    """Translate a user request into a safe, inspectable command for the runtime."""
    recurring = monitoring_plan(message)
    if recurring:
        return {'action': 'propose_monitoring', **recurring}
    capability = resolve_capability(message, 'auto')
    search_words = (
        'qidir', 'top', 'narx', 'olx', 'vakans', 'yangilik', 'konfer', 'tadbir',
        'bayram', 'holiday', 'sana', 'manba', 'havola',
    )
    if capability != 'web_search' or any(word in message.lower() for word in search_words):
        return {'action': 'search_once', 'capability': capability}
    return {'action': 'chat'}
