from __future__ import annotations

import urllib.parse


_CARD_TYPES = {
    'market_search': ('product', 'Mahsulot topildi', 'shopping_bag', '#6758E8'),
    'price_monitor': ('price', 'Narx kuzatuvi', 'sell', '#E58B24'),
    'job_search': ('job', 'Ish topildi', 'work', '#2584D8'),
    'event_search': ('event', 'Tadbir topildi', 'event', '#D14E93'),
    'news_watch': ('news', 'Yangi xabar', 'notifications', '#22A883'),
    'digest': ('digest', 'Qisqa xulosa', 'summarize', '#6758E8'),
    'web_search': ('search', 'Friday topdi', 'search', '#6758E8'),
}

_MEDIA_EXTENSIONS = {
    'image': {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif', '.bmp'},
    'video': {'.mp4', '.webm', '.mov', '.m4v', '.mkv'},
    'audio': {'.mp3', '.wav', '.m4a', '.ogg', '.flac', '.aac'},
    'file': {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.csv', '.zip', '.rar', '.7z', '.txt'},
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


def _youtube_id(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    host = parsed.netloc.lower()
    if host in {'youtu.be', 'www.youtu.be'}:
        return parsed.path.strip('/').split('/')[0]
    if 'youtube.com' in host:
        if parsed.path == '/watch':
            return urllib.parse.parse_qs(parsed.query).get('v', [''])[0]
        if parsed.path.startswith('/shorts/'):
            return parsed.path.split('/')[2]
        if parsed.path.startswith('/embed/'):
            return parsed.path.split('/')[2]
    return ''


def _media_kind(item: dict, url: str) -> str:
    declared = str(item.get('media_type') or item.get('kind') or item.get('type') or '').lower()
    if declared in {'image', 'video', 'audio', 'file', 'link'}:
        return declared
    mime = str(item.get('mime_type') or item.get('mime') or '').lower()
    if mime.startswith('image/'):
        return 'image'
    if mime.startswith('video/'):
        return 'video'
    if mime.startswith('audio/'):
        return 'audio'
    host = urllib.parse.urlsplit(url).netloc.lower()
    if 'youtube.' in host or host in {'youtu.be', 'vimeo.com', 'www.vimeo.com'}:
        return 'video'
    suffix = urllib.parse.urlsplit(url).path.lower().rsplit('.', 1)
    extension = f'.{suffix[-1]}' if len(suffix) == 2 else ''
    for kind, extensions in _MEDIA_EXTENSIONS.items():
        if extension in extensions:
            return kind
    return 'link'


def _domain(url: str) -> str:
    try:
        return urllib.parse.urlsplit(url).netloc.removeprefix('www.')
    except ValueError:
        return ''


def _source_cards(sources: list[dict], items: list[dict]) -> list[dict]:
    """Create a stable, renderer-friendly card model for every source."""
    cards = []
    for index, source in enumerate(sources):
        item = items[index] if index < len(items) else {}
        if not isinstance(item, dict):
            item = {}
        url = _cell(item, 'url', 'link', 'href') or _cell(source, 'url', 'link', 'href')
        title = _cell(item, 'title', 'name') or _cell(source, 'title') or 'Manba'
        thumbnail = _cell(item, 'thumbnail', 'thumbnail_url', 'image_url', 'image', 'poster') or _cell(
            source, 'thumbnail', 'thumbnail_url', 'image_url', 'image', 'poster'
        )
        media_type = _cell(item, 'media_type', 'kind') or _cell(source, 'media_type', 'kind', 'type')
        kind = _media_kind({**source, **item, 'media_type': media_type}, url)
        video_id = _youtube_id(url)
        if kind == 'video' and not thumbnail and video_id:
            thumbnail = f'https://img.youtube.com/vi/{video_id}/hqdefault.jpg'
        if kind == 'image' and not thumbnail and url.startswith(('http://', 'https://')):
            thumbnail = url
        cards.append({
            'title': title,
            'url': url,
            'kind': kind,
            'domain': _domain(url),
            'description': _cell(item, 'description', 'snippet', 'summary') or _cell(
                source, 'description', 'snippet', 'summary'
            ),
            'thumbnail': thumbnail,
            'mime': _cell(item, 'mime', 'mime_type') or _cell(source, 'mime', 'mime_type'),
            'file_name': _cell(item, 'file_name', 'filename') or _cell(source, 'file_name', 'filename'),
            'size': _cell(item, 'size', 'file_size') or _cell(source, 'size', 'file_size'),
        })
    # Structured items can contain media that did not have a matching source.
    for item in items[len(cards):]:
        if not isinstance(item, dict):
            continue
        url = _cell(item, 'url', 'link', 'href')
        if not url:
            continue
        kind = _media_kind(item, url)
        thumbnail = _cell(item, 'thumbnail', 'thumbnail_url', 'image_url', 'image', 'poster')
        if kind == 'image' and not thumbnail and url.startswith(('http://', 'https://')):
            thumbnail = url
        cards.append({
            'title': _cell(item, 'title', 'name') or 'Natija',
            'url': url,
            'kind': kind,
            'domain': _domain(url),
            'description': _cell(item, 'description', 'snippet', 'summary'),
            'thumbnail': thumbnail,
            'mime': _cell(item, 'mime', 'mime_type'),
            'file_name': _cell(item, 'file_name', 'filename'),
            'size': _cell(item, 'size', 'file_size'),
        })
    return cards


def _blocks(result: dict, sources: list[dict]) -> list[dict]:
    capability = result.get('capability', 'web_search')
    blocks = [{'type': 'text', 'text': result.get('summary', '')}]
    items = _items(result.get('structured'))
    cards = _source_cards(sources, items)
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
    if cards:
        blocks.append({
            'type': 'source_grid',
            'title': 'Manbalar va fayllar',
            'items': cards[:18],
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
