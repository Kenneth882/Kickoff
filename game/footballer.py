"""The Footballer format every dataset is converted to."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Footballer:
    id: int
    name: str
    overall: int
    positions: tuple[str, ...]
