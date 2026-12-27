"""Penalty, the Minigame for Steals: the thief picks where to shoot, the victim where to dive.

Matching directions are a save, and the victim wins. Anything else is a goal,
and the thief wins. A missing direction becomes a random one.
"""

import random
from dataclasses import dataclass

from game.actions import DIRECTIONS, Aim, Direction, InvalidAction
from game.minigames import Minigame


@dataclass(frozen=True)
class PenaltyView:
    """What the thief or the victim may know about their Penalty."""

    thief: str
    victim: str
    my_direction: Direction | None


class Penalty(Minigame[PenaltyView]):
    """One Penalty in progress."""

    def __init__(self, thief: str, victim: str) -> None:
        self.thief = thief
        self.victim = victim
        self._directions: dict[str, Direction] = {}

    @property
    def players(self) -> tuple[str, ...]:
        return (self.thief, self.victim)

    def collect(self, player: str, choice: object) -> None:
        if not isinstance(choice, Aim):
            raise InvalidAction("Only a direction counts in a Penalty")
        if player not in self.players:
            raise InvalidAction("You aren't in this Penalty")
        if player in self._directions:
            raise InvalidAction("You have already chosen a direction")
        if choice.direction not in DIRECTIONS:
            raise InvalidAction("Choose left, middle or right")
        self._directions[player] = choice.direction

    def can_hint(self, player: str) -> bool:
        return False

    def give_hint(self, player: str, rng: random.Random) -> None:
        raise InvalidAction("A Hint is no use in a Penalty")

    def everyone_has_chosen(self) -> bool:
        return len(self._directions) == len(self.players)

    def resolve(self, rng: random.Random) -> str:
        for player in self.players:
            if player not in self._directions:
                self._directions[player] = rng.choice(DIRECTIONS)
        return self.victim if self.shot == self.dive else self.thief

    @property
    def shot(self) -> Direction:
        """Where the thief shot. Only known for certain once the Penalty is resolved."""
        return self._directions[self.thief]

    @property
    def dive(self) -> Direction:
        """Where the victim dived. Only known for certain once the Penalty is resolved."""
        return self._directions[self.victim]

    def view(self, player: str) -> PenaltyView:
        return PenaltyView(self.thief, self.victim, self._directions.get(player))
