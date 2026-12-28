"""Normalize model output into a stable, UI-friendly collection schema."""

import json
import hashlib
import re


_ALIASES = {
    'title': ('title', 'name', 'position', 'role', 'product', 'event'),
    'organization': ('organization', 'company', 'employer', 'seller', 'organizer', 'source'),
    'date': ('date', 'posted_date', 'published_at', 'start_date', 'deadline'),
    'location': ('location', 'city', 'place', 'address', 'remote'),
    'price': ('price', 'salary', 'cost', 'amount'),
    'status': ('status', 'availability', 'state'),
    'description': ('description', 'summary', 'snippet', 'text'),
    'url': ('url', 'link', 'href', 'apply_url'),
    'thumbnail': ('thumbnail', 'thumbnail_url', 'poster'),
    'image_url': ('image_url', 'image', 'imageUrl'),
    'media_type': ('media_type', 'mediaType', 'kind'),
    'mime_type': ('mime_type', 'mime'),
    'file_name': ('file_name', 'filename'),
    'file_size': ('file_size', 'size'),
}


def _clean_json(raw: str) -> str:
    text = str(raw or '').strip()
    fenced = re.search(r'```(?:json)?\s*(.*?)```', text, re.S | re.I)
    return fenced.group(1).strip() if fenced else text


def _text(value) -> str:
    if value is None:
        return ''
    if isinstance(value, dict):
        return str(value.get('name') or value.get('title') or value.get('value') or '').strip()
    if isinstance(value, list):
        return ', '.join(_text(item) for item in value if _text(item))
    return str(value).strip()


def _normalize_item(item: dict, index: int, sources: list[dict]) -> dict:
    result = {}
    consumed = set()
    for canonical, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in item and _text(item[alias]):
                result[canonical] = _text(item[alias])
                consumed.add(alias)
                break
    if not result.get('url') and index < len(sources):
        result['url'] = _text(sources[index].get('url'))
    if not result.get('title') and index < len(sources):
        result['title'] = _text(sources[index].get('title')) or 'Natija'
    identity = result.get('url') or result.get('title') or f'item-{index}'
    result['item_id'] = hashlib.sha256(identity.lower().encode()).hexdigest()[:16]
    result['source'] = {
        'title': _text(sources[index].get('title')) if index < len(sources) else '',
        'url': _text(sources[index].get('url')) if index < len(sources) else result.get('url', ''),
    }
    extras = item.get('attributes') if isinstance(item.get('attributes'), dict) else {}
    for key, value in item.items():
        if key not in consumed and key not in _ALIASES and key not in {'item_id', 'source', 'attributes'}:
            extras[key] = value
    result['attributes'] = extras
    return result


def _collection(items: list[dict], sources: list[dict]) -> dict:
    normalized = [_normalize_item(item, index, sources) for index, item in enumerate(items)]
    return {
        'schema': 'friday.collection.v2',
        'version': 2,
        'type': 'collection',
        'items': normalized,
        'meta': {'count': len(normalized), 'source_count': len(sources)},
    }


def parse_model_result(raw: str, sources: list[dict]) -> tuple[str, dict]:
    """Parse strict JSON when available, with a safe source-backed fallback."""
    try:
        value = json.loads(_clean_json(raw))
    except (TypeError, ValueError, json.JSONDecodeError):
        value = None
    if isinstance(value, dict):
        summary = str(value.get('summary', '')).strip()
        items = value.get('items', [])
        if isinstance(items, list):
            normalized = [item for item in items if isinstance(item, dict)]
            if normalized:
                return summary or 'Natijalar', _collection(normalized, sources)
    fallback = [
        {
            'title': source.get('title', 'Manba'),
            'url': source.get('url', ''),
            'source': source.get('title', 'Manba'),
        }
        for source in sources
    ]
    return str(raw or '').strip(), _collection(fallback, sources)
