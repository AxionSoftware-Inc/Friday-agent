from capabilities.web_search import call_gemini
import config
from modules.memory import get_context
from modules.usage import record_usage
from modules.agent import monitoring_plan, plan_request
from modules.tools import execute
from modules.visual import result_card


def ask(owner: str, message: str) -> dict:
    plan = plan_request(message)
    context = get_context(owner)
    if plan['action'] == 'search_once':
        result = execute(plan['capability'], message, context=context, owner=owner)
        capability = result.metadata.get('capability', plan['capability'])
        visual = result_card({
            'capability': capability,
            'query': message,
            'summary': result.summary,
            'sources': result.sources,
            'structured': result.structured,
        })
        if not result.metadata.get('usage_recorded'):
            record_usage(owner, 'chat_search', message + context, result.summary, used_search=True)
        return {
            'summary': result.summary,
            'sources': result.sources,
            'structured': result.structured,
            'visual': visual,
            'automation': None,
            'plan': plan,
        }
    prompt = (
        'Siz Friday nomli shaxsiy AI yordamchisiz. Foydalanuvchiga aniq, foydali va '
        'qisqa javob bering. O‘zbek tilida yozing, kerak bo‘lsa Markdown ishlating. '
        'Agar so‘rov doimiy kuzatuvni talab qilsa, foydalanuvchiga uni monitoring task '
        'sifatida yaratish mumkinligini ayting.\n\n'
        f'Foydalanuvchi xotirasi:\n{context or "(xotira yo‘q)"}\n\n'
        f'Foydalanuvchi: {message.strip()}'
    )
    prompt = prompt[:config.MAX_PROMPT_CHARS]
    summary, sources = call_gemini(prompt, use_search=False, owner=owner, operation='chat')
    return {
        'summary': summary,
        'sources': sources,
        'structured': {'schema': 'friday.collection.v2', 'version': 2, 'type': 'collection', 'items': [], 'meta': {'count': 0}},
        'automation': monitoring_plan(message),
        'visual': result_card({
            'capability': 'web_search',
            'query': message,
            'summary': summary,
            'sources': sources,
            'structured': {'schema': 'friday.collection.v2', 'version': 2, 'type': 'collection', 'items': [], 'meta': {'count': 0}},
        }),
        'plan': plan,
    }
