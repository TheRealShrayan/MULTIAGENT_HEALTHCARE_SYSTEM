
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Action(str, Enum):
    ALLOW = "allow"
    BLOCK = "block"
    ESCALATE = "escalate"


@dataclass
class Decision:
    action: Action
    reason: str
    details: dict[str, Any] | None = None

    @property
    def allowed(self) -> bool:
        return self.action == Action.ALLOW
