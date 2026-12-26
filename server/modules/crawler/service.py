"""Bounded, robots-aware HTTP crawler with SQLite page snapshots."""

from __future__ import annotations

import hashlib
import html
import json
import re
import threading
import time
from contextlib import nullcontext
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field
from html.parser import HTMLParser

import config

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    from playwright.sync_api import sync_playwright
except ImportError:  # HTTP fallback remains available on lightweight deployments.
    PlaywrightError = Exception
    PlaywrightTimeoutError = TimeoutError
    sync_playwright = None

import db
from modules.settings import get_crawler_settings

_SKIP_SCHEMES = ('mailto:', 'tel:', 'javascript:', 'data:')
_SKIP_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.mp4', '.mp3', '.zip', '.exe')
_DROP_TAGS = {'script', 'style', 'noscript', 'svg', 'canvas', 'template'}
_URL_TOKEN_RE = re.compile(r'[^a-z0-9]+', re.I)
_JSON_LD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.I | re.S
)
_BROWSER_SLOT = threading.BoundedSemaphore(max(1, config.CRAWL_BROWSER_CONCURRENCY))


@dataclass
class CrawlPage:
    url: str
    title: str
    content: str
    content_hash: str
    status: int
    changed: bool
    links: list[str] = field(default_factory=list)


class _BrowserSession:
    def __init__(self, timeout_seconds: int):
        self.timeout_ms = timeout_seconds * 1000
        self.playwright = None
        self.browser = None
        self.context = None

    def __enter__(self):
        if not sync_playwright:
            return None
        _BROWSER_SLOT.acquire()
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=True)
            self.context = self.browser.new_context(
                user_agent='FridayAgentCrawler/1.0 (+local-agent; respects robots.txt)',
                java_script_enabled=True,
                viewport={'width': 1440, 'height': 900},
            )
            return self
        except Exception:
            self.close()
            return None

    def fetch(self, url: str, wait_ms: int) -> tuple[str, str, str]:
        if not self.context:
            raise RuntimeError('Browser session unavailable')
        page = self.context.new_page()
        try:
            response = page.goto(url, wait_until='domcontentloaded', timeout=self.timeout_ms)
            page.wait_for_timeout(max(0, wait_ms))
            # Bounded scrolling triggers lazy-loaded cards without an unbounded crawl.
            for _ in range(3):
                page.evaluate('window.scrollTo(0, Math.min(document.body.scrollHeight, window.scrollY + 1800))')
                page.wait_for_timeout(min(400, max(0, wait_ms // 2)))
            # Only non-destructive expansion controls are clicked. Navigation and
            # purchase/login buttons are deliberately never auto-clicked.
            for _ in range(3):
                expanded = page.evaluate(
                    """() => {
                      const rx = /(load more|show more|view more|see more|ko['’`]?proq|yana ko['’`]?rish)/i;
                      const node = [...document.querySelectorAll('button,[role="button"]')]
                        .find(el => rx.test((el.innerText || '').trim()) && !el.disabled);
                      if (!node) return false;
                      node.click();
                      return true;
                    }"""
                )
                if not expanded:
                    break
                page.wait_for_timeout(max(250, wait_ms))
            rendered_html = page.content()
            try:
                rendered_text = page.locator('body').inner_text(timeout=self.timeout_ms)
            except Exception:
                rendered_text = ''
            content_type = response.headers.get('content-type', '') if response else 'text/html'
            return rendered_html, rendered_text, content_type
        finally:
            page.close()

    def close(self):
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        finally:
            self.context = None
            self.browser = None
            self.playwright = None
            if sync_playwright:
                try:
                    _BROWSER_SLOT.release()
                except ValueError:
                    pass

    def __exit__(self, *_args):
        self.close()


class _HTMLExtractor(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title = ''
        self._in_title = False
        self._skip_depth = 0
        self._text: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _DROP_TAGS:
            self._skip_depth += 1
        if tag == 'title' and not self._skip_depth:
            self._in_title = True
        if tag != 'a' or self._skip_depth:
            return
        href = dict(attrs).get('href', '')
        if not href or href.lower().startswith(_SKIP_SCHEMES):
            return
        absolute = urllib.parse.urljoin(self.base_url, href)
        normalized = normalize_url(absolute)
        if normalized:
            self.links.append(normalized)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == 'title':
            self._in_title = False
        if tag in _DROP_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth:
            return
        text = re.sub(r'\s+', ' ', html.unescape(data)).strip()
        if not text:
            return
        if self._in_title:
            self.title = (self.title + ' ' + text).strip()
        else:
            self._text.append(text)

    def result(self) -> tuple[str, str, list[str]]:
        content = re.sub(r'\s+', ' ', ' '.join(self._text)).strip()
        return self.title[:500], content[:120000], list(dict.fromkeys(self.links))


def normalize_url(url: str) -> str:
    raw = str(url or '').strip()
    if not raw or raw.lower().startswith(_SKIP_SCHEMES):
        return ''
    try:
        parsed = urllib.parse.urlsplit(raw)
    except ValueError:
        return ''
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return ''
    path = parsed.path or '/'
    if path.lower().endswith(_SKIP_EXTENSIONS):
        return ''
    query = urllib.parse.urlencode([
        (key, value) for key, value in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in {'fbclid', 'gclid', 'ref', 'utm_campaign', 'utm_medium', 'utm_source'}
    ], doseq=True)
    return urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path.rstrip('/') or '/', query, ''))


def _robots(url: str, cache: dict[str, urllib.robotparser.RobotFileParser], timeout: int):
    parsed = urllib.parse.urlsplit(url)
    origin = f'{parsed.scheme}://{parsed.netloc}'
    if origin not in cache:
        parser = urllib.robotparser.RobotFileParser()
        robots_url = origin + '/robots.txt'
        parser.set_url(robots_url)
        try:
            request = urllib.request.Request(
                robots_url,
                headers={'User-Agent': 'FridayAgentCrawler/1.0'},
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                parser.parse(response.read(256 * 1024).decode('utf-8', errors='replace').splitlines())
        except Exception:
            # A missing/unreachable robots file does not make public HTTP crawling fail.
            parser.parse([])
        cache[origin] = parser
    return cache[origin]


def _link_score(url: str, query: str) -> int:
    haystack = url.lower()
    tokens = [token for token in _URL_TOKEN_RE.split(query.lower()) if len(token) > 2]
    score = sum(token in haystack for token in tokens)
    if re.search(r'([?&](page|p|offset|start)=\d+|/page/\d+|/p/\d+)', haystack):
        score += 6
    if re.search(r'(next|older|archive|more|sahifa|keyingi|oldingi)', haystack):
        score += 4
    return score


def _is_pagination_link(url: str) -> bool:
    value = url.lower()
    return bool(re.search(
        r'([?&](page|p|offset|start|from)=\d+|/page/\d+|/p/\d+|/(next|older|archive)(/|$))',
        value,
    ))


def _json_ld_text(markup: str) -> str:
    fragments = []
    for raw in _JSON_LD_RE.findall(markup or '')[:12]:
        try:
            value = json.loads(html.unescape(raw.strip()))
            fragments.append(json.dumps(value, ensure_ascii=False))
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
    return ' '.join(fragments)


def _metadata_text(markup: str) -> str:
    values = []
    for name, content in re.findall(
        r'<meta[^>]+(?:name|property)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']',
        markup or '', re.I,
    ):
        if name.lower() in {'description', 'og:title', 'og:description', 'twitter:title', 'twitter:description'}:
            values.append(f'{name}: {html.unescape(content)}')
    return ' '.join(values)


def _save_page(task_id: int | None, owner: str, page: CrawlPage, etag: str | None, last_modified: str | None):
    if not task_id:
        return
    now = time.time()
    with db.db() as connection:
        connection.execute(
            'INSERT INTO crawl_pages(task_id,owner,url,title,content,content_hash,etag,last_modified,status,fetched_at,links) '
            'VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(task_id,url) DO UPDATE SET '
            'title=excluded.title,content=excluded.content,content_hash=excluded.content_hash,etag=excluded.etag, '
            'last_modified=excluded.last_modified,status=excluded.status,fetched_at=excluded.fetched_at,links=excluded.links',
            (task_id, owner, page.url, page.title, page.content, page.content_hash, etag, last_modified,
             page.status, now, json.dumps(page.links, ensure_ascii=False)),
        )


def _fetch(task_id: int | None, owner: str, url: str, query: str, robots_cache: dict, settings: dict, browser=None) -> CrawlPage | None:
    now = time.time()
    previous = None
    if task_id:
        with db.db() as connection:
            previous = connection.execute(
                'SELECT title,content,content_hash,etag,last_modified,status,fetched_at,links '
                'FROM crawl_pages WHERE task_id=? AND url=?', (task_id, url),
            ).fetchone()
    if previous and now - previous['fetched_at'] < settings['recheck_hours'] * 3600:
        return CrawlPage(url, previous['title'], previous['content'], previous['content_hash'],
                         previous['status'], False, json.loads(previous['links'] or '[]'))
    if not _robots(url, robots_cache, settings['timeout_seconds']).can_fetch('FridayAgentCrawler/1.0', url):
        return None
    headers = {
        'User-Agent': 'FridayAgentCrawler/1.0 (+local-agent; respects robots.txt)',
        'Accept': 'text/html,application/xhtml+xml;q=0.9,text/plain;q=0.6',
    }
    if previous and previous['etag']:
        headers['If-None-Match'] = previous['etag']
    if previous and previous['last_modified']:
        headers['If-Modified-Since'] = previous['last_modified']
    if browser:
        try:
            rendered_html, rendered_text, content_type = browser.fetch(url, settings['browser_wait_ms'])
            parser = _HTMLExtractor(url)
            parser.feed(rendered_html)
            title, parsed_content, links = parser.result()
            content = re.sub(r'\s+', ' ', rendered_text or parsed_content).strip()
            extras = ' '.join(filter(None, (_metadata_text(rendered_html), _json_ld_text(rendered_html))))
            if extras:
                content = f'{content} {extras}'.strip()
            digest = hashlib.sha256((title + '\n' + content).encode('utf-8')).hexdigest()
            page = CrawlPage(url, title or url, content[:120000], digest, 200,
                             not previous or previous['content_hash'] != digest, links)
            _save_page(task_id, owner, page, None, None)
            return page
        except (PlaywrightError, PlaywrightTimeoutError, TimeoutError, RuntimeError, ValueError):
            # A site can fail browser rendering while still being readable over HTTP.
            pass
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=settings['timeout_seconds']) as response:
            status = int(getattr(response, 'status', 200) or 200)
            content_type = response.headers.get('Content-Type', '').lower()
            if content_type and 'html' not in content_type and 'text/plain' not in content_type:
                return None
            raw = response.read(settings['max_bytes'] + 1)
            if len(raw) > settings['max_bytes']:
                raw = raw[:settings['max_bytes']]
            charset = response.headers.get_content_charset() or 'utf-8'
            decoded = raw.decode(charset, errors='replace')
            if 'html' in content_type or not content_type:
                parser = _HTMLExtractor(url)
                parser.feed(decoded)
                title, content, links = parser.result()
                extras = ' '.join(filter(None, (_metadata_text(decoded), _json_ld_text(decoded))))
                if extras:
                    content = f'{content} {extras}'.strip()
            else:
                title, content, links = '', re.sub(r'\s+', ' ', decoded).strip()[:120000], []
            digest = hashlib.sha256((title + '\n' + content).encode('utf-8')).hexdigest()
            page = CrawlPage(url, title or url, content, digest, status, not previous or previous['content_hash'] != digest, links)
            _save_page(task_id, owner, page, response.headers.get('ETag'), response.headers.get('Last-Modified'))
            return page
    except urllib.error.HTTPError as error:
        if error.code == 304 and previous:
            if task_id:
                with db.db() as connection:
                    connection.execute('UPDATE crawl_pages SET fetched_at=? WHERE task_id=? AND url=?', (now, task_id, url))
            return CrawlPage(url, previous['title'], previous['content'], previous['content_hash'], 304, False, json.loads(previous['links'] or '[]'))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    return None


def crawl(task_id: int | None, owner: str, seeds: list[dict], query: str) -> list[CrawlPage]:
    """Fetch seed pages and a bounded set of same-site links, returning snapshots."""
    queue: list[tuple[str, int]] = []
    seen: set[str] = set()
    for source in seeds or []:
        url = normalize_url(source.get('url', ''))
        if url and url not in seen:
            seen.add(url)
            queue.append((url, 0))
    pages: list[CrawlPage] = []
    robots_cache: dict = {}
    settings = get_crawler_settings()
    browser_context = _BrowserSession(settings['timeout_seconds']) if settings.get('browser_enabled', True) else None
    with browser_context if browser_context else nullcontext() as browser:
        while queue and len(pages) < max(1, settings['max_pages']):
            url, depth = queue.pop(0)
            page = _fetch(task_id, owner, url, query, robots_cache, settings, browser)
            if not page:
                continue
            pages.append(page)
            if depth >= max(0, settings['max_depth']):
                continue
            origin = urllib.parse.urlsplit(url).netloc
            candidates = sorted(page.links, key=lambda item: _link_score(item, query), reverse=True)
            # Pagination is part of the requested result set, not an ordinary
            # navigation link. Keep it ahead of unrelated links and do not let
            # links_per_page=1 hide page 2/page 3 from the crawl.
            pagination = [link for link in candidates if _is_pagination_link(link)]
            regular = [link for link in candidates if not _is_pagination_link(link)]
            added_regular = 0
            for link in pagination + regular:
                if urllib.parse.urlsplit(link).netloc != origin or link in seen:
                    continue
                seen.add(link)
                # Pagination remains on the current crawl depth so page 2 -> page 3
                # chains are followed until max_pages, while unrelated site links
                # still obey the normal depth limit.
                queue.append((link, depth if _is_pagination_link(link) else depth + 1))
                if not _is_pagination_link(link):
                    added_regular += 1
                if added_regular >= max(1, settings['links_per_page']):
                    break
    return pages
