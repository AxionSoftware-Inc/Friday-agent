"""Small no-key web-search fallback used when Gemini grounding is rate limited.

The primary search path is Gemini's Google Search grounding.  Free keys can hit
the grounding quota while ordinary model calls still work, so the agent needs a
second, read-only way to discover public URLs.  This module only collects search
result links; pages are still fetched and analysed by the normal crawler.
"""

from __future__ import annotations

import base64
import html
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser


class _DuckDuckGoParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = set(str(attributes.get('class', '')).split())
        if tag == 'a' and 'result__a' in classes:
            self._current = {'url': attributes.get('href', ''), 'title': ''}
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == 'a' and self._current and self._in_title:
            self.results.append(self._current)
            self._current = None
            self._in_title = False

    def handle_data(self, data):
        if self._current is not None and self._in_title:
            self._current['title'] += data


class _BingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results: list[dict[str, str]] = []
        self._in_result = False
        self._in_heading = False
        self._current: dict[str, str] | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = set(str(attributes.get('class', '')).split())
        if tag == 'li' and 'b_algo' in classes:
            self._in_result = True
        elif tag == 'h2' and self._in_result:
            self._in_heading = True
        elif tag == 'a' and self._in_heading:
            self._current = {'url': attributes.get('href', ''), 'title': ''}

    def handle_endtag(self, tag):
        if tag == 'a' and self._current and self._in_heading:
            self.results.append(self._current)
            self._current = None
        elif tag == 'h2':
            self._in_heading = False
        elif tag == 'li' and self._in_result:
            self._in_result = False

    def handle_data(self, data):
        if self._current is not None:
            self._current['title'] += data


def _brave_results(markup: str) -> list[dict[str, str]]:
    """Extract Brave's server-rendered result URLs from its serialized state."""
    values = re.findall(r'url:\\?"(https?://[^"\\]+)', markup or '')
    results = []
    seen: set[str] = set()
    for raw in values:
        destination = _destination(raw)
        if not destination or destination in seen:
            continue
        seen.add(destination)
        host = urllib.parse.urlsplit(destination).netloc
        results.append({'title': host, 'url': destination})
    return results

def _destination(raw_url: str) -> str:
    value = html.unescape(str(raw_url or '').strip())
    if value.startswith('//'):
        value = 'https:' + value
    parsed = urllib.parse.urlsplit(value)
    if parsed.netloc.endswith('duckduckgo.com'):
        target = urllib.parse.parse_qs(parsed.query).get('uddg', [''])[0]
        value = urllib.parse.unquote(target)
    elif parsed.netloc.endswith('bing.com') and parsed.path.startswith('/ck/a'):
        encoded = urllib.parse.parse_qs(parsed.query).get('u', [''])[0]
        if encoded.startswith('a1'):
            encoded = encoded[2:]
        try:
            padding = '=' * (-len(encoded) % 4)
            value = base64.urlsafe_b64decode(encoded + padding).decode('utf-8', errors='ignore')
        except (ValueError, UnicodeError):
            value = ''
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return ''
    # Search-result redirect links are not useful crawler seeds themselves.
    if parsed.netloc.endswith('duckduckgo.com'):
        return ''
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path or '/', parsed.query, ''))


def search_web(query: str, limit: int = 12) -> list[dict[str, str]]:
    """Return public result URLs from DuckDuckGo's HTML endpoint.

    It deliberately has no API key and no browser automation.  The caller owns
    the subsequent robots-aware crawling and AI analysis steps.
    """
    query = str(query or '').strip()
    if not query:
        return []
    # Bing treats literal `+` as part of the query in this endpoint; `%20`
    # produces the normal space-separated search expression.
    encoded_query = urllib.parse.quote(query)
    endpoints = (
        ('https://search.brave.com/search?q=' + encoded_query, None),
        ('https://www.bing.com/search?q=' + encoded_query, _BingParser),
        ('https://html.duckduckgo.com/html/?q=' + encoded_query, _DuckDuckGoParser),
    )
    parser = None
    for url, parser_type in endpoints:
        request = urllib.request.Request(
            url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml;q=0.9',
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                markup = response.read(2 * 1024 * 1024).decode('utf-8', errors='replace')
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        if parser_type is None:
            found = _brave_results(markup)
            if found:
                parser = found
                break
            continue
        candidate = parser_type()
        candidate.feed(markup)
        if candidate.results:
            parser = candidate
            break
    if parser is None:
        return []

    results: list[dict[str, str]] = []
    seen: set[str] = set()
    items = parser if isinstance(parser, list) else parser.results
    for item in items:
        destination = _destination(item.get('url', ''))
        if not destination or destination in seen:
            continue
        seen.add(destination)
        results.append({'title': ' '.join(item.get('title', '').split()) or destination, 'url': destination})
        if len(results) >= max(1, int(limit)):
            break
    return results
