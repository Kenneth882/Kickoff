"""What a Player can submit to the engine, and the error for one it won't take."""

from dataclasses import dataclass
from typing import Literal

Perk = Literal["peek", "hint"]
PERKS: tuple[Perk, ...] = ("peek", "hint")

Direction = Literal["left", "middle", "right"]
DIRECTIONS: tuple[Direction, ...] = ("left", "middle", "right")


class InvalidAction(ValueError):
    """The action isn't allowed right now. The Game is unchanged."""


@dataclass(frozen=True)
class Claim:
    """The action of secretly choosing one Footballer by his number on the Board."""

    number: int


@dataclass(frozen=True)
class Guess:
    """The action of answering the question in a Closest Guess Contest."""

    value: int


@dataclass(frozen=True)
class Peek:
    """The action of using a Peek on one Footballer by his number on the Board."""

    number: int


@dataclass(frozen=True)
class Hint:
    """The action of using a Hint in this Player's Contest."""


@dataclass(frozen=True)
class Steal:
    """The action of secretly choosing whose Pick to try to Steal."""

    victim: str


@dataclass(frozen=True)
class Pass:
    """The action of choosing not to Steal this Round."""


@dataclass(frozen=True)
class Aim:
    """The action of choosing where to shoot, or where to dive, in a Penalty."""

    direction: Direction


Action = Claim | Guess | Peek | Hint | Steal | Pass | Aim
