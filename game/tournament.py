"""The Tournament's rules: who plays whom on each matchday, and how the table is ordered.

Plain functions that remember nothing. The engine keeps the scores and decides
when each matchday happens.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

POINTS_FOR_WIN = 3
POINTS_FOR_DRAW = 1


@dataclass(frozen=True)
class Matchday:
    """Who plays whom, before any Match is played."""

    pairs: tuple[tuple[str, str], ...]
    sits_out: str | None  # one Squad when the number of Players is odd


@dataclass(frozen=True)
class MatchResult:
    """One Match's score, with goals in the same order as the Players."""

    players: tuple[str, str]
    goals: tuple[int, int]


@dataclass(frozen=True)
class TableRow:
    """One Squad's record. Everything else in the table follows from these."""

    player: str
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int

    @property
    def played(self) -> int:
        return self.won + self.drawn + self.lost

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against

    @property
    def points(self) -> int:
        return POINTS_FOR_WIN * self.won + POINTS_FOR_DRAW * self.drawn


def make_schedule(players: Sequence[str]) -> tuple[Matchday, ...]:
    """Every matchday of the Tournament, in order. Smaller Games meet more often."""
    if len(players) == 2:
        meetings = 3
    elif len(players) <= 4:
        meetings = 2
    else:
        meetings = 1
    return _round_robin(players) * meetings


def _round_robin(players: Sequence[str]) -> tuple[Matchday, ...]:
    """Everyone meets everyone once, by the circle method.

    Fold the row of seats in half and each seat plays the one opposite. Then keep
    the first seat still, move the others round by one, and fold again. An odd
    number gets an empty seat, and whoever is opposite it sits out.
    """
    seats: list[str | None] = [*players]
    if len(seats) % 2:
        seats.append(None)
    matchdays = []
    for _ in range(len(seats) - 1):
        pairs = []
        sits_out = None
        for one, other in zip(seats[: len(seats) // 2], reversed(seats)):
            if one is None or other is None:
                sits_out = one or other
            else:
                pairs.append((one, other))
        matchdays.append(Matchday(tuple(pairs), sits_out))
        seats = [seats[0], seats[-1], *seats[1:-1]]
    return tuple(matchdays)


def make_table(
    players: Sequence[str],
    results: Sequence[MatchResult],
    shootouts: Sequence[Sequence[str]] = (),
) -> tuple[TableRow, ...]:
    """The table after these results, best Squad first.

    Each shootout lists Squads that were level, in the order they finished it.
    Without one, level Squads stay in the order the Players were given.
    """
    place = {player: i for shootout in shootouts for i, player in enumerate(shootout)}
    rows = [_row(player, results) for player in players]
    rows.sort(key=lambda row: (*_record(row), -place.get(row.player, 0)), reverse=True)
    return tuple(rows)


def level_groups(table: Sequence[TableRow]) -> tuple[tuple[str, ...], ...]:
    """The Squads that only a shootout can separate, one group for each tie."""
    groups = [tuple(row.player for row in rows) for _, rows in groupby(table, key=_record)]
    return tuple(group for group in groups if len(group) > 1)


def _record(row: TableRow) -> tuple[int, int, int]:
    """What the table is ordered by before any shootout, most important first."""
    return row.points, row.goal_difference, row.goals_for


def _row(player: str, results: Sequence[MatchResult]) -> TableRow:
    scores = []  # goals for and against, in each of this Player's Matches
    for result in results:
        if player in result.players:
            mine = result.players.index(player)
            scores.append((result.goals[mine], result.goals[1 - mine]))
    return TableRow(
        player,
        won=sum(ours > theirs for ours, theirs in scores),
        drawn=sum(ours == theirs for ours, theirs in scores),
        lost=sum(ours < theirs for ours, theirs in scores),
        goals_for=sum(ours for ours, _ in scores),
        goals_against=sum(theirs for _, theirs in scores),
    )
