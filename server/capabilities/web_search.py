import json
import urllib.error
import urllib.request

import config
from capabilities.base import Capability, CapabilityResult
from modules.settings import get_token_settings
from modules.tokens import begin_call, finish_call, release_call


def call_gemini(
    prompt: str,
    use_search: bool = True,
    *,
    owner: str = '',
    operation: str = 'model',
    task_id: int | None = None,
    max_output_tokens: int | None = None,
) -> tuple[str, list[dict]]:
    if not config.KEY:
        raise ValueError('Serverda GEMINI_API_KEY sozlanmagan')
    prompt = prompt[:config.MAX_PROMPT_CHARS * 2]
    output_limit = min(max_output_tokens or get_token_settings()['max_output'], get_token_settings()['max_output'])
    reservation_id, _ = begin_call(owner, operation, prompt, task_id, output_limit)
    body: dict = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {
            'maxOutputTokens': output_limit
        },
    }
    if use_search:
        body['tools'] = [{'google_search': {}}]
    payload = json.dumps(body).encode()
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{config.MODEL}:generateContent',
        data=payload,
        headers={'Content-Type': 'application/json', 'x-goog-api-key': config.KEY},
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as e:
        release_call(reservation_id)
        raise ValueError(f'Gemini xatosi: HTTP {e.code}; kalit, kvota yoki modelni tekshiring') from e
    except Exception:
        release_call(reservation_id)
        raise

    candidates = answer.get('candidates', [])
    if not candidates:
        release_call(reservation_id)
        raise ValueError('Gemini javob qaytarmadi')
    candidate = candidates[0]
    summary = '\n'.join(
        p.get('text', '') for p in candidate.get('content', {}).get('parts', [])
    ).strip()
    sources = []
    for chunk in candidate.get('groundingMetadata', {}).get('groundingChunks', []):
        web = chunk.get('web', {})
        if web.get('uri'):
            sources.append({'title': web.get('title', 'Manba'), 'url': web['uri']})
    if not summary:
        release_call(reservation_id)
        raise ValueError('Javob olinmadi; keyinroq qayta urinib ko‘ring')
    if use_search and not sources:
        release_call(reservation_id)
        raise ValueError('Manbali qidiruv natijasi olinmadi; keyinroq qayta urinib ko‘ring')
    usage = answer.get('usageMetadata', {})
    finish_call(
        reservation_id,
        owner,
        operation,
        prompt,
        summary,
        task_id=task_id,
        used_search=use_search,
        provider_prompt_tokens=usage.get('promptTokenCount'),
        provider_output_tokens=usage.get('candidatesTokenCount'),
    )
    return summary, sources


class WebSearchCapability(Capability):
    name = 'web_search'
    label = 'Internet qidiruv'
    description = 'Google Search orqali eng so‘nggi maʼlumotlarni manbalari bilan topadi.'

    def run(self, query: str, *, owner: str = '', task_id: int | None = None) -> CapabilityResult:
        from capabilities.deep_search import run_deep_search

        return run_deep_search(
            query,
            'foydalanuvchining so‘roviga amaliy va hozirgi javob beradigan maʼlumotlarni topish',
            'asosiy faktlar, sana yoki narx bo‘lsa u, manba nomi va bevosita havola',
            owner=owner,
            task_id=task_id,
        )
