"""The shape every Minigame has, so the engine can run one without knowing its rules.

A Minigame is set up for some Players, collects one choice from each, then
resolves to a winner. Before choosing, a Player may use a Hint, if the
Minigame has a use for one. Setting up differs from one Minigame to the next, so
it is each Minigame's own function; the rest is this interface.
"""

import random
from collections.abc import Callable, Collection
from typing import Protocol

from game.closest_guess import ClosestGuessView
from game.footballer import Footballer

# What a Player in a Contest sees of it. A new Minigame for Contests adds its own view here.
ContestView = ClosestGuessView


class Minigame[ViewT](Protocol):
    """One Minigame in progress. ViewT is what its Players see of it."""

    @property
    def players(self) -> tuple[str, ...]:
        """Who is playing it."""

    def collect(self, player: str, choice: object) -> None:
        """Take one Player's choice. Raises InvalidAction, changing nothing, if it isn't valid."""

    def can_hint(self, player: str) -> bool:
        """Whether a Hint would do anything for this Player now. Holding one is checked elsewhere."""

    def give_hint(self, player: str, rng: random.Random) -> None:
        """Make it easier for one Player. Raises InvalidAction, changing nothing, if it can't."""

    def everyone_has_chosen(self) -> bool:
        """Whether it can be resolved without waiting for time to run out."""

    def resolve(self, rng: random.Random) -> str:
        """The winner, even if nobody chose anything."""

    def view(self, player: str) -> ViewT:
        """What one of its Players may know about it."""


# Sets up a Contest from the Board number, its Players, the Footballer and the facts they
# have been shown. The engine holds one of these, so it never knows which Minigame it runs.
ContestSetUp = Callable[
    [int, tuple[str, ...], Footballer, Collection[str], random.Random], Minigame[ContestView]
]
