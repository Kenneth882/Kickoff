"""What a Player can submit to the engine, and the error for one it won't take."""

from dataclasses import dataclass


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


Action = Claim | Guess
