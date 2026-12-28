"""The Match simulator: two Squads in, one score out.

Each Squad's expected goals come from its attack against the other's defence.
The goals it really scores are a random Poisson draw around that number, which
is where upsets come from.
"""

import math
import random
from collections.abc import Sequence

from game.footballer import Footballer

# How strongly ratings affect results. At 0 every Match is pure luck, and the higher it is
# the more surely the better Squad wins. A starting value, to be tuned in issue #11.
RATING_STRENGTH = 0.1
# What each Squad expects to score when attack and defence are equal.
TYPICAL_GOALS = 1.4
# Keeps scores believable, however lopsided the Match or high the strength.
MAX_EXPECTED_GOALS = 8.0

# How much each Position counts towards attack and towards defence.
_WEIGHTS: dict[str, tuple[float, float]] = {
    "GK": (0, 3),
    "LB": (0, 2),
    "CB": (0, 2),
    "RB": (0, 2),
    "CM": (1, 1),
    "LW": (3, 0),
    "RW": (3, 0),
    "ST": (3, 0),
}


def simulate_match(
    one: Sequence[Footballer],
    other: Sequence[Footballer],
    positions: Sequence[str],
    rng: random.Random,
    rating_strength: float = RATING_STRENGTH,
) -> tuple[int, int]:
    """The goals each Squad scores. Both Squads fill the positions in the order given."""
    one_attack, one_defence = _attack_and_defence(one, positions)
    other_attack, other_defence = _attack_and_defence(other, positions)
    return (
        _poisson(_expected_goals(one_attack - other_defence, rating_strength), rng),
        _poisson(_expected_goals(other_attack - one_defence, rating_strength), rng),
    )


def _attack_and_defence(
    squad: Sequence[Footballer], positions: Sequence[str]
) -> tuple[float, float]:
    """Two weighted averages of overall ratings, by the Positions they were drafted for."""
    ratings = [footballer.overall for footballer in squad]
    attack_weights, defence_weights = zip(*(_WEIGHTS[position] for position in positions))
    return (
        math.sumprod(ratings, attack_weights) / sum(attack_weights),
        math.sumprod(ratings, defence_weights) / sum(defence_weights),
    )


def _expected_goals(advantage: float, rating_strength: float) -> float:
    """Each point of advantage multiplies the goals by the same amount, so never below zero."""
    # Capped before the exponential, which would overflow for an extreme strength.
    limit = math.log(MAX_EXPECTED_GOALS / TYPICAL_GOALS)
    return TYPICAL_GOALS * math.exp(min(rating_strength * advantage, limit))


def _poisson(expected: float, rng: random.Random) -> int:
    """A random count that averages `expected`, by Knuth's method.

    Multiply random numbers together until the product drops below e^-expected.
    How many it took, less one, follows a Poisson distribution.
    """
    threshold = math.exp(-expected)
    count = 0
    product = rng.random()
    while product > threshold:
        count += 1
        product *= rng.random()
    return count
