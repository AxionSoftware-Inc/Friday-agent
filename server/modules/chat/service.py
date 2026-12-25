from capabilities.web_search import call_gemini
import config
from modules.memory import get_context
from modules.usage import record_usage


def ask(owner: str, message: str) -> dict:
    prompt = (
        'Siz Friday nomli shaxsiy AI yordamchisiz. Foydalanuvchiga aniq, foydali va '
        'qisqa javob bering. O‘zbek tilida yozing, kerak bo‘lsa Markdown ishlating. '
        'Agar so‘rov doimiy kuzatuvni talab qilsa, foydalanuvchiga uni monitoring task '
        'sifatida yaratish mumkinligini ayting.\n\n'
        f'Foydalanuvchi xotirasi:\n{get_context(owner) or "(xotira yo‘q)"}\n\n'
        f'Foydalanuvchi: {message.strip()}'
    )
    prompt = prompt[:config.MAX_PROMPT_CHARS]
    summary, sources = call_gemini(prompt, use_search=False)
    record_usage(owner, 'chat', prompt, summary, used_search=False)
    return {'summary': summary, 'sources': sources}
