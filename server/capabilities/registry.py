from capabilities.digest import DigestCapability
from capabilities.event_search import EventSearchCapability
from capabilities.job_search import JobSearchCapability
from capabilities.market_search import MarketSearchCapability
from capabilities.news_watch import NewsWatchCapability
from capabilities.price_monitor import PriceMonitorCapability
from capabilities.web_search import WebSearchCapability

_CAPABILITIES = [
    WebSearchCapability(),
    PriceMonitorCapability(),
    DigestCapability(),
    MarketSearchCapability(),
    JobSearchCapability(),
    EventSearchCapability(),
    NewsWatchCapability(),
]

REGISTRY = {cap.name: cap for cap in _CAPABILITIES}


def get_capability(name: str):
    return REGISTRY.get(name)


def list_capabilities() -> list[dict]:
    return [
        {'name': cap.name, 'label': cap.label, 'description': cap.description}
        for cap in _CAPABILITIES
    ]
