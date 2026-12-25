import json
import urllib.error
import urllib.request

import config


def search(query):
    if not config.KEY:
        raise ValueError('Serverda GEMINI_API_KEY sozlanmagan')
    prompt = (
        'Internetdan foydalanuvchi uchun hozirgi mos maʼlumotlarni qidiring. '
        'Faqat manbalarga asoslaning, uydirmang. Oʻzbek tilida qisqa tushuntiring. '
        'Har bir natija uchun sana, narx yoki joyni faqat tasdiqlansa ayting. '
        'Mos natija topilmasa aniq ayting. Topshiriq: ' + query
    )
    payload = json.dumps({
        'contents': [{'parts': [{'text': prompt}]}],
        'tools': [{'google_search': {}}],
    }).encode()
    req = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{config.MODEL}:generateContent',
        data=payload,
        headers={'Content-Type': 'application/json', 'x-goog-api-key': config.KEY},
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            answer = json.load(response)
    except urllib.error.HTTPError as e:
        raise ValueError(f'Gemini xatosi: HTTP {e.code}; kalit, kvota yoki modelni tekshiring') from e

    candidates = answer.get('candidates', [])
    if not candidates:
        raise ValueError('Gemini javob qaytarmadi')
    candidate = candidates[0]
    summary = '\n'.join(p.get('text', '') for p in candidate.get('content', {}).get('parts', [])).strip()
    sources = []
    for chunk in candidate.get('groundingMetadata', {}).get('groundingChunks', []):
        web = chunk.get('web', {})
        if web.get('uri'):
            sources.append({'title': web.get('title', 'Manba'), 'url': web['uri']})
    if not summary or not sources:
        raise ValueError('Manbali qidiruv natijasi olinmadi; keyinroq qayta urinib ko‘ring')
    return summary, sources
