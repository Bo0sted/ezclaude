"""What ezclaude sets up today, and what it only lists for now."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    name: str
    summary: str
    implemented: bool = False


CODE = Feature("Code", "Coding sessions in the desktop app", implemented=True)

FEATURES = (
    CODE,
    Feature("Chat", "Conversations in the desktop app"),
    Feature("Cowork", "Longer tasks that run in a virtual machine"),
    Feature("Terminal CLI", "The claude command for the terminal"),
)

NOT_IMPLEMENTED = tuple(item for item in FEATURES if not item.implemented)
