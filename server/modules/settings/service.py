"""Typed, atomic runtime settings.

Settings are kept in SQLite instead of process globals so a server restart does
not lose the operator's choices. The public API exposes one snapshot/schema;
the old crawler/token endpoints remain as compatibility wrappers.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import config
import db


@dataclass(frozen=True)
class SettingSpec:
    key: str
    section: str
    kind: str
    default: Any
    label: str
    description: str
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] = ()

    def public(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            'key': self.key,
            'type': self.kind,
            'default': self.default,
            'label': self.label,
            'description': self.description,
        }
        if self.minimum is not None:
            value['min'] = self.minimum
        if self.maximum is not None:
            value['max'] = self.maximum
        if self.choices:
            value['choices'] = list(self.choices)
        return value


_SPECS: tuple[SettingSpec, ...] = (
    SettingSpec('max_pages', 'crawler', 'int', config.CRAWL_MAX_PAGES, 'Maksimal sahifa', 'Bitta taskda ko‘riladigan maksimal sahifalar soni.', 1, 500),
    SettingSpec('max_depth', 'crawler', 'int', config.CRAWL_MAX_DEPTH, 'Qidiruv chuqurligi', 'Seed sahifadan nechta link darajasigacha yurish.', 0, 3),
    SettingSpec('max_bytes', 'crawler', 'int', config.CRAWL_MAX_BYTES, 'Maksimal sahifa hajmi', 'Bitta sahifadan olinadigan maksimal bayt.', 262_144, 5_242_880),
    SettingSpec('links_per_page', 'crawler', 'int', config.CRAWL_LINKS_PER_PAGE, 'Har sahifadagi linklar', 'Pagination’dan tashqari navbatga olinadigan linklar.', 1, 50),
    SettingSpec('recheck_hours', 'crawler', 'int', max(1, config.CRAWL_RECHECK_SECONDS // 3600), 'Qayta tekshirish', 'Keshlangan sahifani qayta tekshirish oralig‘i, soat.', 1, 168),
    SettingSpec('timeout_seconds', 'crawler', 'int', config.CRAWL_TIMEOUT_SECONDS, 'Timeout', 'Har bir sahifa so‘rovining maksimal vaqti.', 5, 60),
    SettingSpec('browser_enabled', 'crawler', 'bool', bool(config.CRAWL_BROWSER_ENABLED), 'Browser render', 'JavaScript bilan render bo‘ladigan sahifalarni Chromium orqali ochish.', choices=('true', 'false')),
    SettingSpec('browser_wait_ms', 'crawler', 'int', config.CRAWL_BROWSER_WAIT_MS, 'JS kutish', 'Sahifa ochilgach JavaScript render uchun kutish, millisekund.', 0, 5000),
    SettingSpec('discovery_recheck_hours', 'crawler', 'int', config.DISCOVERY_RECHECK_HOURS, 'Manbalarni qayta izlash', 'Gemini discovery pass’ni qayta ishlatish oralig‘i, soat.', 1, 168),
    SettingSpec('daily_budget', 'token', 'int', config.TOKEN_DAILY_BUDGET, 'Kunlik token limiti', 'Bir qurilma egasi uchun kunlik maksimal token.', 1_000, 10_000_000),
    SettingSpec('monthly_budget', 'token', 'int', config.TOKEN_MONTHLY_BUDGET, 'Oylik token limiti', 'Bir qurilma egasi uchun oylik maksimal token.', 10_000, 100_000_000),
    SettingSpec('max_output', 'token', 'int', config.TOKEN_MAX_OUTPUT, 'AI javob limiti', 'Bitta Gemini javobining maksimal output tokeni.', 128, 16_384),
)

_BY_SECTION = {
    section: tuple(spec for spec in _SPECS if spec.section == section)
    for section in ('crawler', 'token')
}


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in {'1', 'true', 'yes', 'on'}:
        return True
    if isinstance(value, str) and value.strip().lower() in {'0', 'false', 'no', 'off'}:
        return False
    raise ValueError('boolean qiymat true yoki false bo‘lishi kerak')


def _coerce(spec: SettingSpec, raw: Any) -> Any:
    if spec.kind == 'bool':
        return _parse_bool(raw)
    if spec.kind == 'int':
        if isinstance(raw, bool):
            raise ValueError(f'{spec.key} son bo‘lishi kerak')
        try:
            value = int(raw)
        except (TypeError, ValueError) as error:
            raise ValueError(f'{spec.key} son bo‘lishi kerak') from error
        if spec.minimum is not None and value < spec.minimum:
            raise ValueError(f'{spec.key} {spec.minimum} dan kichik bo‘lmasin')
        if spec.maximum is not None and value > spec.maximum:
            raise ValueError(f'{spec.key} {spec.maximum} dan katta bo‘lmasin')
        return value
    value = str(raw).strip()
    if spec.choices and value not in spec.choices:
        raise ValueError(f'{spec.key} ruxsat etilgan qiymatdan tanlanishi kerak')
    return value


def _encode(value: Any) -> str:
    return '1' if value is True else '0' if value is False else str(value)


def _read_section(section: str) -> dict[str, Any]:
    specs = _BY_SECTION[section]
    values = {spec.key: spec.default for spec in specs}
    with db.db() as connection:
        rows = connection.execute(
            'SELECT key,value FROM runtime_settings WHERE key LIKE ?',
            (f'{section}.%',),
        ).fetchall()
    by_key = {spec.key: spec for spec in specs}
    for row in rows:
        key = row['key'].removeprefix(f'{section}.')
        spec = by_key.get(key)
        if spec is None:
            continue
        try:
            values[key] = _coerce(spec, row['value'])
        except ValueError:
            values[key] = spec.default
    return values


def get_crawler_settings() -> dict[str, Any]:
    return _read_section('crawler')


def get_token_settings() -> dict[str, Any]:
    return _read_section('token')


def get_settings() -> dict[str, Any]:
    return {
        'version': 1,
        'sections': {
            'crawler': get_crawler_settings(),
            'token': get_token_settings(),
        },
    }


def get_settings_schema() -> dict[str, Any]:
    return {
        'version': 1,
        'sections': {
            section: [spec.public() for spec in specs]
            for section, specs in _BY_SECTION.items()
        },
    }


def _validate_section(section: str, payload: Any) -> list[tuple[SettingSpec, Any]]:
    if not isinstance(payload, dict):
        raise ValueError(f'{section} sozlamalari object bo‘lishi kerak')
    specs = {spec.key: spec for spec in _BY_SECTION[section]}
    validated: list[tuple[SettingSpec, Any]] = []
    for key, raw in payload.items():
        spec = specs.get(str(key))
        if spec is None:
            raise ValueError(f'Noma’lum sozlama: {section}.{key}')
        validated.append((spec, _coerce(spec, raw)))
    return validated


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate every value first, then commit all changes atomically."""
    if not isinstance(payload, dict):
        raise ValueError('Sozlamalar object bo‘lishi kerak')
    updates: list[tuple[SettingSpec, Any]] = []
    for section, values in payload.items():
        if section not in _BY_SECTION:
            raise ValueError(f'Noma’lum sozlamalar bo‘limi: {section}')
        updates.extend(_validate_section(section, values))
    token_values = get_token_settings()
    for spec, value in updates:
        if spec.section == 'token':
            token_values[spec.key] = value
    if token_values['monthly_budget'] < token_values['daily_budget']:
        raise ValueError('monthly_budget daily_budget dan kichik bo‘lmasin')
    now = time.time()
    with db.db() as connection:
        for spec, value in updates:
            connection.execute(
                'INSERT INTO runtime_settings(key,value,updated) VALUES(?,?,?) '
                'ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated',
                (f'{spec.section}.{spec.key}', _encode(value), now),
            )
    return get_settings()


def update_crawler_settings(payload: dict[str, Any]) -> dict[str, Any]:
    return update_settings({'crawler': payload})['sections']['crawler']


def update_token_settings(payload: dict[str, Any]) -> dict[str, Any]:
    return update_settings({'token': payload})['sections']['token']


def reset_settings(section: str | None = None) -> dict[str, Any]:
    if section is not None and section not in _BY_SECTION:
        raise ValueError(f'Noma’lum sozlamalar bo‘limi: {section}')
    sections = (section,) if section else tuple(_BY_SECTION)
    with db.db() as connection:
        for name in sections:
            connection.execute('DELETE FROM runtime_settings WHERE key LIKE ?', (f'{name}.%',))
    return get_settings()
