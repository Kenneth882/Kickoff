"""Dealing the Boards: a mix of stars, solid names and weaker Footballers for each Round.

Stars and weaker Footballers are judged against the whole Pool at the same
Position: a star is in its top fifth by overall rating, a weaker Footballer
in its bottom fifth, and everyone else is solid.
"""

import math
import random
from collections.abc import Sequence

from game.footballer import Footballer

_FIFTHS = 5  # a star is in the top fifth at his Position, a weaker Footballer in the bottom one


def deal_boards(
    pool: Sequence[Footballer], positions: Sequence[str], size: int, rng: random.Random
) -> list[list[Footballer]]:
    """One Board of `size` per Position, in the same order, with no Footballer on two of them.

    Raises ValueError if the Pool has too few Footballers for a Position.
    Scarce Positions are dealt first, so that a Footballer with several
    Positions isn't used up where there are plenty of others.
    """

    def supply(round_: int) -> float:
        position = positions[round_]
        able = sum(position in f.positions for f in pool)
        return able / positions.count(position)

    boards: dict[int, list[Footballer]] = {}
    used: set[int] = set()
    for round_ in sorted(range(len(positions)), key=supply):
        position = positions[round_]
        eligible = [f for f in pool if position in f.positions and f.id not in used]
        if len(eligible) < size:
            raise ValueError(f"The Pool has too few Footballers for {position}")
        boards[round_] = _deal_board(pool, position, eligible, size, rng)
        used.update(f.id for f in boards[round_])
    return [boards[round_] for round_ in range(len(positions))]


def _deal_board(
    pool: Sequence[Footballer],
    position: str,
    eligible: list[Footballer],
    size: int,
    rng: random.Random,
) -> list[Footballer]:
    star_cutoff, weak_cutoff = _cutoffs(pool, position)
    stars = [f for f in eligible if f.overall >= star_cutoff]
    weaker = [f for f in eligible if f.overall <= weak_cutoff and f.overall < star_cutoff]
    solid = [f for f in eligible if weak_cutoff < f.overall < star_cutoff]
    stars_and_weaker_each = 1 if size <= 5 else 2

    board = _draw(stars, stars_and_weaker_each, rng)
    board += _draw(weaker, stars_and_weaker_each, rng)
    board += _draw(solid, size - len(board), rng)
    # Anyone fills the rest when a group has run short.
    on_board = {f.id for f in board}
    board += _draw([f for f in eligible if f.id not in on_board], size - len(board), rng)
    rng.shuffle(board)  # or the stars would always be first
    return board


def _cutoffs(pool: Sequence[Footballer], position: str) -> tuple[int, int]:
    """The lowest star rating and the highest weaker rating at a Position."""
    ratings = sorted((f.overall for f in pool if position in f.positions), reverse=True)
    fifth = math.ceil(len(ratings) / _FIFTHS)
    return ratings[fifth - 1], ratings[-fifth]


def _draw(group: list[Footballer], count: int, rng: random.Random) -> list[Footballer]:
    """Up to `count` different Footballers from the group, the famous ones more likely.

    Fame is the weight, so nobody's chance is zero. Each Footballer gets the
    key u ** (1 / fame) for a uniform u, and the highest keys are drawn: this
    is weighted sampling without replacement (Efraimidis and Spirakis).
    """
    keys = {f.id: rng.random() ** (1 / f.fame) for f in group}
    return sorted(group, key=lambda f: keys[f.id], reverse=True)[:count]
