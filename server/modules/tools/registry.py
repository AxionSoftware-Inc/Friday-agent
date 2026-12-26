from capabilities import get_capability, list_capabilities
import config
from modules.agent import resolve_capability


def list_tools() -> list[dict]:
    """Return the model-facing tool catalog without exposing secrets."""
    return [
        {
            **capability,
            'kind': 'search',
            'input_schema': {
                'type': 'object',
                'properties': {'query': {'type': 'string'}},
                'required': ['query'],
            },
        }
        for capability in list_capabilities()
    ]


def execute(name: str, query: str, context: str = '', *, owner: str = '', task_id: int | None = None):
    resolved = resolve_capability(query, name)
    capability = get_capability(resolved)
    if capability is None:
        raise ValueError('Noma’lum tool')
    full_query = query.strip()
    if context.strip():
        full_query += '\nFoydalanuvchi xotirasi:\n' + context.strip()
    full_query = full_query[:config.MAX_PROMPT_CHARS]
    result = capability.run(full_query, owner=owner, task_id=task_id)
    result.metadata.update({'capability': resolved, 'query_chars': len(full_query)})
    return result
