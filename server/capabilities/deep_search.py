"""Generic discovery + direct crawler engine with token-aware scheduling."""

from __future__ import annotations

import logging

import config
from capabilities.base import CapabilityResult
from capabilities.web_search import call_gemini
from modules.crawler import cached_seeds, discovery_due, save_discovery
from modules.search_engine import search_web
from services.browser_worker import BrowserWorkerService
from modules.structured import parse_model_result
from modules.settings import get_crawler_settings


_SEARCH_LANES = (
    ('Keng discovery', 'umumiy qidiruv tizimlari, kataloglar, agregatorlar va foydalanuvchi aytgan platformalar'),
    ('Rasmiy va primary manbalar', 'tashkilot, kompaniya, universitet, davlat yoki mahsulot egasining rasmiy sayti'),
    ('Lokal va niche manbalar', 'hududiy saytlar, jamoalar, professional tarmoqlar, ochiq kanallar va ixtisoslashgan manbalar'),
)
BROWSER_WORKER = BrowserWorkerService()
logger = logging.getLogger(__name__)


def configure_browser_worker(worker) -> None:
    global BROWSER_WORKER
    BROWSER_WORKER = worker


def _evidence(pages) -> str:
    chunks = []
    for page in pages[:6]:
        chunks.append(f'URL: {page.url}\nSarlavha: {page.title}\nMatn: {page.content[:4000]}')
    return '\n\n---\n\n'.join(chunks)[:24000]


def _merge_seeds(*groups: list[dict]) -> list[dict]:
    merged = []
    seen = set()
    for group in groups:
        for source in group or []:
            url = str(source.get('url', '')).strip()
            if url and url not in seen:
                seen.add(url)
                merged.append(source)
    return merged


def _analyze_pages(pages, query: str, objective: str, fields: str, owner: str, task_id: int | None) -> CapabilityResult:
    sources = [
        {'title': page.title, 'url': page.url, 'content_hash': page.content_hash}
        for page in pages
    ]
    analysis_prompt = (
        'Quyidagi to‘g‘ridan-to‘g‘ri yuklangan web sahifalar asosida foydalanuvchi '
        'so‘roviga javob tayyorlang. Maqsad: ' + objective + '. Natijada kerakli '
        'maydonlar: ' + fields + '. Faqat berilgan sahifa matnlariga tayaning; '
        'qarama-qarshi yoki yetishmagan maʼlumotni aniq belgilang. Dublikatlarni '
        'birlashtiring. Faqat quyidagi JSON formatini qaytaring: '
        '{"summary":"qisqa xulosa","items":[{"title":"...","organization":"...",'
        '"date":"...","location":"...","price":"...","status":"...",'
            '"description":"...","url":"...","media_type":"link|video|image|file|audio",'
            '"thumbnail":"","image_url":"","mime_type":"","file_name":"","file_size":""}]}.'
            ' Nomaʼlum maydonni bo‘sh qoldiring. Media URL yoki thumbnail faqat sahifada aniq '
            'ko‘rsatilgan bo‘lsa qaytaring. '
        'So‘rov: ' + query + '\n\n' + _evidence(pages)
    )
    raw, _ = call_gemini(
        analysis_prompt[:config.MAX_PROMPT_CHARS * 2],
        use_search=False,
        owner=owner,
        operation='analysis',
        task_id=task_id,
    )
    summary, structured = parse_model_result(raw, sources)
    return CapabilityResult(
        summary=summary,
        sources=sources,
        structured=structured,
        metadata={
            'crawler_pages': len(pages),
            'changed_pages': len(pages),
            'usage_recorded': bool(owner),
        },
    )


def _unchanged(page_count: int, owner: str) -> CapabilityResult:
    return CapabilityResult(
        summary='Yangi yoki o‘zgargan ochiq sahifa topilmadi; avvalgi natijalar qayta tahlil qilinmadi.',
        sources=[],
        structured={'schema': 'friday.collection.v2', 'version': 2, 'type': 'collection', 'items': [], 'meta': {'count': 0}},
        metadata={'crawler_pages': page_count, 'changed_pages': 0, 'usage_recorded': bool(owner)},
    )


def run_deep_search(query: str, objective: str, fields: str, *, owner: str = '', task_id: int | None = None) -> CapabilityResult:
    """Reuse cached seeds first; run expensive discovery only when it is due."""
    settings = get_crawler_settings()
    cached = cached_seeds(task_id) if task_id else []
    discovery_needed = not cached or not task_id or discovery_due(task_id, settings['discovery_recheck_hours'])

    if cached and not discovery_needed:
        pages = BROWSER_WORKER.crawl(task_id, owner, cached, query)
        changed = [page for page in pages if page.changed and page.content]
        return _analyze_pages(changed, query, objective, fields, owner, task_id) if changed else _unchanged(len(pages), owner)

    discovery_summaries: list[str] = []
    discovered: list[dict] = []
    discovery_errors: list[str] = []
    for lane, scope in _SEARCH_LANES:
        prompt = (
            'Compact URL discovery pass: ' + lane + '. Yo‘nalish: ' + scope + '. '
            'So‘rovni sinonimlar va mahalliy tillar bilan kengaytiring. Faqat yangi va '
            'amaliy manbalarni tanlang. Javobni 12 tagacha seed URL va har biriga qisqa '
            'nom ko‘rinishida bering, uzun xulosa yozmang. Maqsad: ' + objective + '. So‘rov: ' + query
        )
        try:
            summary, found = call_gemini(
                prompt,
                use_search=True,
                owner=owner,
                operation='discovery',
                task_id=task_id,
                max_output_tokens=768,
            )
        except Exception as error:
            logger.warning('Discovery pass %s failed; continuing with other sources: %s', lane, error)
            discovery_errors.append(str(error)[:160])
            # Google Search grounding has a separate quota from ordinary model
            # calls.  Once it returns 429, stop spending three more calls and
            # use the no-key public search fallback below.
            if 'HTTP 429' in str(error):
                break
            continue
        discovery_summaries.append(summary[:1200])
        discovered.extend(found)

    if not discovered:
        fallback = search_web(query, limit=min(settings['max_pages'], 12))
        if fallback:
            logger.info('Using public search fallback; discovered %s URLs', len(fallback))
            discovered.extend(fallback)
        else:
            discovery_errors.append('Public search fallback natija qaytarmadi')

    seeds = _merge_seeds(cached, discovered)
    if task_id:
        save_discovery(task_id, seeds)
    pages = BROWSER_WORKER.crawl(task_id, owner, seeds, query) if seeds else []
    changed = [page for page in pages if page.changed and page.content]
    if changed:
        return _analyze_pages(changed, query, objective, fields, owner, task_id)
    if pages:
        return _unchanged(len(pages), owner)
    if discovery_errors and not seeds:
        # A free Gemini key can temporarily exhaust only the Search grounding
        # quota.  Keep the chat usable by asking the ordinary model for a
        # clearly-labelled best-effort answer instead of returning a server
        # error.  It never invents links and tells the user that live sources
        # were unavailable.
        try:
            fallback_prompt = (
                'Internet qidiruvi vaqtincha mavjud emas. Foydalanuvchiga quyidagi '
                'so‘rov bo‘yicha umumiy, ehtiyotkor va foydali yo‘l-yo‘riq bering. '
                'Hozirgi faktlar, ish eʼlonlari, narxlar yoki havolalarni uydirmang; '
                'aniq tasdiqlanmagan narsani shunday belgilang. O‘zbek tilida yozing. '
                'So‘rov: ' + query
            )
            summary, _ = call_gemini(
                fallback_prompt[:config.MAX_PROMPT_CHARS],
                use_search=False,
                owner=owner,
                operation='search_fallback',
                task_id=task_id,
            )
            summary += '\n\n_Eslatma: jonli qidiruv kvotasi vaqtincha band; keyingi urinishda manbalar bilan qayta tekshiriladi._'
            return CapabilityResult(
                summary=summary,
                sources=[],
                structured={'schema': 'friday.collection.v2', 'version': 2, 'type': 'collection', 'items': [], 'meta': {'count': 0}},
                metadata={'crawler_pages': 0, 'fallback': True, 'discovery_errors': discovery_errors, 'usage_recorded': bool(owner)},
            )
        except Exception as error:
            logger.warning('Model-only search fallback failed: %s', error)
        return CapabilityResult(
            summary='Manbalarni qidirish vaqtincha cheklangan; task keyingi siklda avtomatik qayta urinadi.',
            sources=[],
            structured={'schema': 'friday.collection.v2', 'version': 2, 'type': 'collection', 'items': [], 'meta': {'count': 0}},
            metadata={'crawler_pages': 0, 'discovery_errors': discovery_errors, 'usage_recorded': bool(owner)},
        )
    return CapabilityResult(
        summary='\n\n'.join(discovery_summaries),
        sources=seeds,
        structured={
            'schema': 'friday.collection.v2',
            'version': 2,
            'type': 'collection',
            'items': [{'title': source.get('title', 'Manba'), 'url': source.get('url', '')} for source in seeds],
            'meta': {'count': len(seeds), 'source_count': len(seeds)},
        },
        metadata={'crawler_pages': 0, 'crawler_fallback': True, 'usage_recorded': bool(owner)},
    )
