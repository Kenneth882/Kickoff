"""The rules of a Game, as a state machine driven through four operations:
start, submit, time_up and view.

The engine only ever waits. It never prints, sleeps or asks a Player for
anything, so a terminal, a test or a web server can all drive it.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from game.clues import Clue, deal_clues, possible_clues
from game.footballer import Footballer

# One Round for each Position of the 4-3-3, in drafting order.
POSITION_ORDER = ("GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "RW", "ST")
MIN_PLAYERS = 2
MAX_PLAYERS = 8

Step = Literal["claim", "reveal", "finished"]


class InvalidAction(ValueError):
    """The action isn't allowed right now. The Game is unchanged."""


@dataclass(frozen=True)
class Claim:
    """The action of secretly choosing one Footballer by his number on the Board."""

    number: int


@dataclass(frozen=True)
class BoardPlace:
    """One numbered place on the Board. Who is there stays None until the Reveal."""

    number: int
    clue: Clue | None  # None for the Mystery Footballer
    footballer: Footballer | None


@dataclass(frozen=True)
class View:
    """Everything one Player may know right now, and nothing more."""

    player: str
    step: Step
    round: int
    position: str
    position_order: tuple[str, ...]
    board: tuple[BoardPlace, ...]
    my_claim: int | None
    picks: dict[str, Footballer]  # this Round's, empty until the Reveal
    squads: dict[str, tuple[Footballer, ...]]


class Game:
    """Create one with Game.start, not by calling Game directly."""

    def __init__(
        self,
        players: tuple[str, ...],
        boards: list[list[Footballer]],
        clues: list[list[Clue | None]],
        rng: random.Random,
    ) -> None:
        self._players = players
        self._boards = boards
        self._clues = clues  # in the same order as the Boards
        self._rng = rng
        self._round = 0  # counts from 0 here, from 1 in views
        self._step: Step = "claim"
        self._claims: dict[str, int] = {}  # this Round's, by Player
        self._picks: dict[str, Footballer] = {}  # this Round's, by Player
        self._squads: dict[str, list[Footballer]] = {p: [] for p in players}

    @classmethod
    def start(cls, players: Sequence[str], pool: Sequence[Footballer], seed: int) -> "Game":
        """Begin a Game. Raises ValueError if it could not be played to the end."""
        if not MIN_PLAYERS <= len(players) <= MAX_PLAYERS:
            raise ValueError(f"A Game needs {MIN_PLAYERS} to {MAX_PLAYERS} Players")
        if len(set(players)) != len(players):
            raise ValueError("Two Players have the same name")
        if len({f.id for f in pool}) != len(pool):
            raise ValueError("The same Footballer is in the Pool twice")
        for footballer in pool:
            if not possible_clues(footballer):
                raise ValueError(f"There is no Clue for {footballer.name}")
        rng = random.Random(seed)
        boards = _deal_boards(pool, len(players) + 1, rng)
        clues = [deal_clues(board, rng) for board in boards]
        return cls(tuple(players), boards, clues, rng)

    def submit(self, player: str, action: Claim) -> None:
        """Take one Player's action. The step ends once everyone has acted."""
        # Check everything before changing anything, so a rejection has no effect.
        self._check_is_playing(player)
        if self._step != "claim":
            raise InvalidAction("Claims are closed")
        if not isinstance(action, Claim):
            raise InvalidAction("That isn't an action")
        if player in self._claims:
            raise InvalidAction("You have already Claimed this Round")
        if action.number not in range(1, len(self._boards[self._round]) + 1):
            raise InvalidAction("There is no such number on the Board")

        self._claims[player] = action.number
        if len(self._claims) == len(self._players):
            self._resolve_claims()

    def time_up(self) -> None:
        """End the current step, applying the default for anyone who hasn't acted."""
        if self._step == "finished":
            raise InvalidAction("The Game is over")
        if self._step == "claim":
            self._resolve_claims()
        else:
            self._next_round()

    def view(self, player: str) -> View:
        self._check_is_playing(player)
        revealed = self._step != "claim"
        return View(
            player=player,
            step=self._step,
            round=self._round + 1,
            position=POSITION_ORDER[self._round],
            position_order=POSITION_ORDER,
            board=tuple(
                BoardPlace(number, clue, footballer if revealed else None)
                for number, (clue, footballer) in enumerate(
                    zip(self._clues[self._round], self._boards[self._round], strict=True), start=1
                )
            ),
            my_claim=self._claims.get(player),
            picks=dict(self._picks),
            squads={p: tuple(squad) for p, squad in self._squads.items()},
        )

    def _check_is_playing(self, player: str) -> None:
        if player not in self._players:
            raise InvalidAction(f"{player} is not in this Game")

    def _resolve_claims(self) -> None:
        """Give every Player their Pick, then move to the Reveal."""
        board = self._boards[self._round]
        won: dict[str, Footballer] = {}
        leftovers: list[Footballer] = []
        for number, footballer in enumerate(board, start=1):
            # In seat order, so who submitted first never affects the result.
            claimants = [p for p in self._players if self._claims.get(p) == number]
            if claimants:
                # A random claimant wins until Closest Guess exists.
                won[self._rng.choice(claimants)] = footballer
            else:
                leftovers.append(footballer)
        self._rng.shuffle(leftovers)
        for player in self._players:
            pick = won.get(player) or leftovers.pop()
            self._picks[player] = pick
            self._squads[player].append(pick)
        self._step = "reveal"

    def _next_round(self) -> None:
        if self._round + 1 == len(POSITION_ORDER):
            self._step = "finished"
        else:
            self._round += 1
            self._claims = {}
            self._picks = {}
            self._step = "claim"


def _deal_boards(
    pool: Sequence[Footballer], size: int, rng: random.Random
) -> list[list[Footballer]]:
    """One Board per Round, with no Footballer on two of them.

    Scarce Positions are dealt first, so that a Footballer with several
    Positions isn't used up where there are plenty of others.
    """

    def supply(round_: int) -> float:
        position = POSITION_ORDER[round_]
        able = sum(position in f.positions for f in pool)
        return able / POSITION_ORDER.count(position)

    boards: dict[int, list[Footballer]] = {}
    used: set[int] = set()
    for round_ in sorted(range(len(POSITION_ORDER)), key=supply):
        position = POSITION_ORDER[round_]
        eligible = [f for f in pool if position in f.positions and f.id not in used]
        if len(eligible) < size:
            raise ValueError(f"The Pool has too few Footballers for {position}")
        boards[round_] = rng.sample(eligible, size)
        used.update(f.id for f in boards[round_])
    return [boards[round_] for round_ in range(len(POSITION_ORDER))]
