import time

import db


def estimate_tokens(text: str) -> int:
    """Conservative estimate used when the provider does not return usage metadata."""
    return max(0, (len(text or '') + 3) // 4)


def record_usage(
    owner: str,
    operation: str,
    prompt: str = '',
    output: str = '',
    *,
    task_id: int | None = None,
    cache_hit: bool = False,
    used_search: bool = False,
    prompt_tokens_override: int | None = None,
    output_tokens_override: int | None = None,
) -> None:
    prompt_tokens = prompt_tokens_override if prompt_tokens_override is not None else estimate_tokens(prompt)
    output_tokens = output_tokens_override if output_tokens_override is not None else estimate_tokens(output)
    with db.db() as connection:
        connection.execute(
            'INSERT INTO usage(owner,operation,task_id,created,prompt_tokens,output_tokens,total_tokens,cache_hit,used_search) '
            'VALUES(?,?,?,?,?,?,?,?,?)',
            (
                owner,
                operation,
                task_id,
                time.time(),
                prompt_tokens,
                output_tokens,
                prompt_tokens + output_tokens,
                int(cache_hit),
                int(used_search),
            ),
        )


def get_usage(owner: str, days: int = 30) -> dict:
    since = time.time() - max(1, min(days, 365)) * 86400
    with db.db() as connection:
        row = connection.execute(
            'SELECT COUNT(*) AS requests, COALESCE(SUM(prompt_tokens),0) AS prompt_tokens, '
            'COALESCE(SUM(output_tokens),0) AS output_tokens, COALESCE(SUM(total_tokens),0) AS total_tokens, '
            'COALESCE(SUM(cache_hit),0) AS cache_hits FROM usage WHERE owner=? AND created>=?',
            (owner, since),
        ).fetchone()
    from modules.tokens import budget_status

    return {**dict(row), 'days': days, 'budget': budget_status(owner)}
