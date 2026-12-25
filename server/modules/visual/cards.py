_CARD_TYPES = {
    'market_search': ('product', 'Mahsulot topildi', 'shopping_bag', '#6758E8'),
    'price_monitor': ('price', 'Narx kuzatuvi', 'sell', '#E58B24'),
    'job_search': ('job', 'Ish topildi', 'work', '#2584D8'),
    'event_search': ('event', 'Tadbir topildi', 'event', '#D14E93'),
    'news_watch': ('news', 'Yangi xabar', 'notifications', '#22A883'),
    'digest': ('digest', 'Qisqa xulosa', 'summarize', '#6758E8'),
    'web_search': ('search', 'Friday topdi', 'search', '#6758E8'),
}


def result_card(result: dict) -> dict:
    kind, label, icon, accent = _CARD_TYPES.get(
        result.get('capability', 'web_search'), _CARD_TYPES['web_search']
    )
    return {
        'kind': kind,
        'label': label,
        'icon': icon,
        'accent': accent,
        'title': result.get('query', ''),
    }
