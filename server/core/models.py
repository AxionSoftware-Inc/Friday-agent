"""Typed domain objects shared by orchestration, repositories and presentation."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TaskRecord:
    id: int
    owner: str
    query: str
    capability: str
    interval_hours: int
    active: bool = True


@dataclass
class CrawlDocument:
    url: str
    title: str
    text: str
    content_hash: str
    changed: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)
    links: list[str] = field(default_factory=list)


@dataclass
class ResultItem:
    item_id: str
    title: str = ''
    organization: str = ''
    date: str = ''
    location: str = ''
    price: str = ''
    status: str = ''
    description: str = ''
    url: str = ''
    source: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResultCollection:
    items: list[ResultItem] = field(default_factory=list)
    query: str = ''
    meta: dict[str, Any] = field(default_factory=dict)
    schema: str = 'friday.collection.v2'
    version: int = 2


@dataclass
class Repository:
    """Marker value for dependency injection; concrete repositories implement protocols."""
    name: str
