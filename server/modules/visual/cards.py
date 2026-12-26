_CARD_TYPES = {
    'market_search': ('product', 'Mahsulot topildi', 'shopping_bag', '#6758E8'),
    'price_monitor': ('price', 'Narx kuzatuvi', 'sell', '#E58B24'),
    'job_search': ('job', 'Ish topildi', 'work', '#2584D8'),
    'event_search': ('event', 'Tadbir topildi', 'event', '#D14E93'),
    'news_watch': ('news', 'Yangi xabar', 'notifications', '#22A883'),
    'digest': ('digest', 'Qisqa xulosa', 'summarize', '#6758E8'),
    'web_search': ('search', 'Friday topdi', 'search', '#6758E8'),
}


def _sources(value) -> list[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _items(value) -> list[dict]:
    if isinstance(value, dict) and isinstance(value.get('items'), list):
        return [item for item in value['items'] if isinstance(item, dict)]
    return []


def _cell(item: dict, *keys) -> str:
    for key in keys:
        value = item.get(key)
        if value not in (None, ''):
            return str(value)
    return ''


def _blocks(result: dict, sources: list[dict]) -> list[dict]:
    capability = result.get('capability', 'web_search')
    blocks = [{'type': 'text', 'text': result.get('summary', '')}]
    items = _items(result.get('structured'))
    if capability in {'market_search', 'price_monitor', 'job_search', 'event_search'} and sources:
        label = {
            'market_search': 'Topilgan variantlar',
            'price_monitor': 'Narx manbalari',
            'job_search': 'Vakansiya manbalari',
            'event_search': 'Tadbir manbalari',
        }[capability]
        rows = items or sources
        blocks.append({
            'type': 'table',
            'title': label,
            'columns': ['Nomi', 'Tashkilot/Sotuvchi', 'Sana/Joy', 'Narx', 'Havola'],
            'rows': [
                {
                    'cells': [
                        _cell(item, 'title', 'name') or 'Natija',
                        _cell(item, 'organization', 'company', 'seller', 'source'),
                        _cell(item, 'date', 'location'),
                        _cell(item, 'price', 'salary'),
                        _cell(item, 'url'),
                    ]
                }
                for item in rows[:12]
            ],
        })
    videos = [source for source in sources if 'youtube.com' in str(source.get('url', '')) or 'youtu.be' in str(source.get('url', ''))]
    if videos:
        blocks.append({
            'type': 'video',
            'items': [
                {'title': source.get('title', 'Video'), 'url': source.get('url', '')}
                for source in videos[:4]
            ],
        })
    if sources and capability not in {'market_search', 'price_monitor', 'job_search', 'event_search'}:
        blocks.append({
            'type': 'links',
            'items': [
                {'title': source.get('title', 'Manba'), 'url': source.get('url', '')}
                for source in sources[:6]
            ],
        })
    if items and capability not in {'market_search', 'price_monitor', 'job_search', 'event_search'}:
        blocks.append({
            'type': 'table',
            'title': 'Strukturali natijalar',
            'columns': ['Nomi', 'Tashkilot', 'Sana/Joy', 'Havola'],
            'rows': [
                {
                    'cells': [
                        _cell(item, 'title', 'name') or 'Natija',
                        _cell(item, 'organization', 'company', 'source'),
                        _cell(item, 'date', 'location'),
                        _cell(item, 'url'),
                    ]
                }
                for item in items[:12]
            ],
        })
    return blocks


def result_card(result: dict) -> dict:
    kind, label, icon, accent = _CARD_TYPES.get(
        result.get('capability', 'web_search'), _CARD_TYPES['web_search']
    )
    sources = _sources(result.get('sources'))
    return {
        'kind': kind,
        'label': label,
        'icon': icon,
        'accent': accent,
        'title': result.get('query', ''),
        'blocks': _blocks(result, sources),
    }
