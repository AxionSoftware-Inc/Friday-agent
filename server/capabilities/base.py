from dataclasses import dataclass, field


@dataclass
class CapabilityResult:
    summary: str
    sources: list[dict] = field(default_factory=list)
    structured: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)


class Capability:
    name: str = 'base'
    label: str = 'Asosiy'
    description: str = ''

    def run(self, query: str, *, owner: str = '', task_id: int | None = None) -> CapabilityResult:
        raise NotImplementedError
