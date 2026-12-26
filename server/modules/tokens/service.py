"""Central token admission, reservation and provider-usage accounting."""

from __future__ import annotations

import time
import uuid

import config
import db
from modules.settings import get_token_settings
from modules.usage.service import estimate_tokens


class TokenBudgetExceeded(ValueError):
    pass


def _since(days: int) -> float:
    return time.time() - days * 86400


def budget_status(owner: str) -> dict:
    settings = get_token_settings()
    now = time.time()
    with db.db() as connection:
        connection.execute('DELETE FROM token_reservations WHERE expires<=?', (now,))
        usage_day = connection.execute(
            'SELECT COALESCE(SUM(total_tokens),0) AS total FROM usage WHERE owner=? AND created>=?',
            (owner, _since(1)),
        ).fetchone()['total']
        usage_month = connection.execute(
            'SELECT COALESCE(SUM(total_tokens),0) AS total FROM usage WHERE owner=? AND created>=?',
            (owner, _since(30)),
        ).fetchone()['total']
        reserved = connection.execute(
            'SELECT COALESCE(SUM(reserved_tokens),0) AS total FROM token_reservations WHERE owner=? AND expires>?',
            (owner, now),
        ).fetchone()['total']
    return {
        'daily_budget': settings['daily_budget'],
        'monthly_budget': settings['monthly_budget'],
        'daily_used': int(usage_day or 0),
        'monthly_used': int(usage_month or 0),
        'reserved': int(reserved or 0),
        'daily_remaining': max(0, settings['daily_budget'] - int(usage_day or 0) - int(reserved or 0)),
        'monthly_remaining': max(0, settings['monthly_budget'] - int(usage_month or 0) - int(reserved or 0)),
        'max_output': settings['max_output'],
    }


def begin_call(
    owner: str,
    operation: str,
    prompt: str,
    task_id: int | None = None,
    max_output_tokens: int | None = None,
) -> tuple[str | None, int]:
    if not owner:
        return None, estimate_tokens(prompt)
    settings = get_token_settings()
    output_limit = max_output_tokens or settings['max_output']
    output_limit = max(128, min(output_limit, settings['max_output']))
    requested = estimate_tokens(prompt) + output_limit
    reservation_id = uuid.uuid4().hex
    now = time.time()
    with db.db() as connection:
        connection.execute('DELETE FROM token_reservations WHERE expires<=?', (now,))
        day_used = connection.execute(
            'SELECT COALESCE(SUM(total_tokens),0) AS total FROM usage WHERE owner=? AND created>=?',
            (owner, _since(1)),
        ).fetchone()['total']
        month_used = connection.execute(
            'SELECT COALESCE(SUM(total_tokens),0) AS total FROM usage WHERE owner=? AND created>=?',
            (owner, _since(30)),
        ).fetchone()['total']
        reserved = connection.execute(
            'SELECT COALESCE(SUM(reserved_tokens),0) AS total FROM token_reservations WHERE owner=? AND expires>?',
            (owner, now),
        ).fetchone()['total']
        daily_remaining = settings['daily_budget'] - int(day_used or 0) - int(reserved or 0)
        monthly_remaining = settings['monthly_budget'] - int(month_used or 0) - int(reserved or 0)
        if requested > daily_remaining or requested > monthly_remaining:
            raise TokenBudgetExceeded(
                f'Token limiti yetarli emas. Qolgan: kunlik {max(0, daily_remaining)}, '
                f'oylik {max(0, monthly_remaining)}'
            )
        connection.execute(
            'INSERT INTO token_reservations(id,owner,operation,task_id,reserved_tokens,created,expires) '
            'VALUES(?,?,?,?,?,?,?)',
            (reservation_id, owner, operation, task_id, requested, now, now + config.TOKEN_RESERVATION_TTL_SECONDS),
        )
    return reservation_id, requested


def release_call(reservation_id: str | None) -> None:
    if not reservation_id:
        return
    with db.db() as connection:
        connection.execute('DELETE FROM token_reservations WHERE id=?', (reservation_id,))


def finish_call(
    reservation_id: str | None,
    owner: str,
    operation: str,
    prompt: str,
    output: str,
    *,
    task_id: int | None = None,
    used_search: bool = False,
    provider_prompt_tokens: int | None = None,
    provider_output_tokens: int | None = None,
) -> dict:
    from modules.usage.service import record_usage

    release_call(reservation_id)
    prompt_tokens = provider_prompt_tokens if provider_prompt_tokens is not None else estimate_tokens(prompt)
    output_tokens = provider_output_tokens if provider_output_tokens is not None else estimate_tokens(output)
    if owner:
        record_usage(
            owner,
            operation,
            prompt,
            output,
            task_id=task_id,
            used_search=used_search,
            prompt_tokens_override=prompt_tokens,
            output_tokens_override=output_tokens,
        )
    return {'prompt_tokens': prompt_tokens, 'output_tokens': output_tokens, 'total_tokens': prompt_tokens + output_tokens}
