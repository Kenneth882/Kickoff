"""Bots decide from a View, so they can only know what a human in their seat would."""

import random

from game.clues import Clue, Fact
from game.engine import Claim, View

# What a Bot expects of a Footballer when his Clue says nothing about quality.
TYPICAL_RATING = 84.0
# How far a Bot's judgement is usually off, in rating points. Higher means more random Claims.
BOT_ERROR = 2.0

# For facts where more is better: the rating to expect at zero, and the gain for each one.
# Rough fits to the real Pool.
_TRENDS: dict[Fact, tuple[float, float]] = {
    "caps": (81.6, 0.056),
    "international_goals": (83.1, 0.116),
    "transfer_fee": (82.0, 0.052 / 1_000_000),
    "peak_value": (80.4, 0.061 / 1_000_000),
}
_BIG_CLUB_RATING = 86.5
_BIG_CLUBS = {
    "AC Milan", "Arsenal", "FC Barcelona", "FC Bayern München", "Juventus", "Liverpool",
    "Man Utd", "Manchester City", "Paris SG", "Real Madrid",
}


def choose_action(view: View, rng: random.Random) -> Claim | None:
    """The Bot's next action, or None if there is nothing for it to do."""
    if view.step != "claim" or view.my_claim is not None:
        return None
    appeal = {
        place.number: rng.gauss(_expected_rating(place.clue), BOT_ERROR) for place in view.board
    }
    return Claim(max(appeal, key=lambda number: appeal[number]))


def _expected_rating(clue: Clue | None) -> float:
    """How good a fan would guess he is. The Mystery Footballer could be anyone."""
    if clue is None:
        return TYPICAL_RATING
    if clue.fact == "club" and clue.value in _BIG_CLUBS:
        return _BIG_CLUB_RATING
    if clue.fact in _TRENDS and isinstance(clue.value, int):
        at_zero, gain = _TRENDS[clue.fact]
        return at_zero + gain * clue.value
    return TYPICAL_RATING
