"""The rules of a Game, as a state machine driven through four operations:
start, submit, time_up and view.

The engine only ever waits. It never prints, sleeps or asks a Player for
anything, so a terminal, a test or a web server can all drive it.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from game.actions import Action, Claim, Guess, InvalidAction
from game.boards import deal_boards
from game.closest_guess import ClosestGuess, Ranges, question_ranges
from game.clues import Clue, deal_clues, possible_clues
from game.footballer import Footballer
from game.minigames import Minigame, MinigameView

# One Round for each Position of the 4-3-3, in drafting order.
POSITION_ORDER = ("GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "RW", "ST")
MIN_PLAYERS = 2
MAX_PLAYERS = 8
# The Minigame that settles Contests. Another one with the same set_up could replace it.
CONTEST_MINIGAME = ClosestGuess

Step = Literal["claim", "contest", "reveal", "finished"]

__all__ = ["Action", "Claim", "Game", "Guess", "InvalidAction", "View"]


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
    contest: MinigameView | None  # this Player's Contest, during the contest step
    picks: dict[str, Footballer]  # this Round's, empty until the Reveal
    squads: dict[str, tuple[Footballer, ...]]


class Game:
    """Create one with Game.start, not by calling Game directly."""

    def __init__(
        self,
        players: tuple[str, ...],
        boards: list[list[Footballer]],
        clues: list[list[Clue | None]],
        ranges: Ranges,
        rng: random.Random,
    ) -> None:
        self._players = players
        self._boards = boards
        self._clues = clues  # in the same order as the Boards
        self._ranges = ranges  # of the answers in Closest Guess
        self._rng = rng
        self._round = 0  # counts from 0 here, from 1 in views
        self._step: Step = "claim"
        self._claims: dict[str, int] = {}  # this Round's, by Player
        self._won: dict[str, Footballer] = {}  # this Round's unopposed Claims, by Player
        self._contests: dict[int, Minigame] = {}  # this Round's, by Board number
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
        boards = deal_boards(pool, POSITION_ORDER, len(players) + 1, rng)
        clues = [deal_clues(board, rng) for board in boards]
        return cls(tuple(players), boards, clues, question_ranges(pool), rng)

    def submit(self, player: str, action: Action) -> None:
        """Take one Player's action. The step ends once everyone needed has acted."""
        # Check everything before changing anything, so a rejection has no effect.
        self._check_is_playing(player)
        if self._step == "claim":
            self._claim(player, action)
        elif self._step == "contest":
            contest = self._contest_of(player)
            if contest is None:
                raise InvalidAction("You aren't in a Contest")
            contest.collect(player, action)
            if all(c.everyone_has_chosen() for c in self._contests.values()):
                self._resolve_contests()
        else:
            raise InvalidAction("There is nothing to do until the next Round")

    def _claim(self, player: str, action: Action) -> None:
        if not isinstance(action, Claim):
            raise InvalidAction("Only a Claim counts now")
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
        elif self._step == "contest":
            self._resolve_contests()
        else:
            self._next_round()

    def view(self, player: str) -> View:
        self._check_is_playing(player)
        revealed = self._step not in ("claim", "contest")
        contest = self._contest_of(player)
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
            contest=contest.view(player) if contest else None,
            picks=dict(self._picks),
            squads={p: tuple(squad) for p, squad in self._squads.items()},
        )

    def _contest_of(self, player: str) -> Minigame | None:
        return next((c for c in self._contests.values() if player in c.players), None)

    def _check_is_playing(self, player: str) -> None:
        if player not in self._players:
            raise InvalidAction(f"{player} is not in this Game")

    def _resolve_claims(self) -> None:
        """Give unopposed Claims their Footballer, then hold a Contest for each of the rest."""
        board = self._boards[self._round]
        for number, footballer in enumerate(board, start=1):
            # In seat order, so who submitted first never affects the result.
            claimants = tuple(p for p in self._players if self._claims.get(p) == number)
            if len(claimants) == 1:
                self._won[claimants[0]] = footballer
            elif claimants:
                clue = self._clues[self._round][number - 1]
                known = {clue.fact} if clue else set()
                self._contests[number] = CONTEST_MINIGAME.set_up(
                    number, claimants, footballer, known, self._ranges, self._rng
                )
        if self._contests:
            self._step = "contest"
        else:
            self._give_picks()

    def _resolve_contests(self) -> None:
        board = self._boards[self._round]
        for number, contest in self._contests.items():  # in Board order
            self._won[contest.resolve(self._rng)] = board[number - 1]
        self._contests = {}
        self._give_picks()

    def _give_picks(self) -> None:
        """Give everyone without a Footballer a random leftover, then move to the Reveal."""
        won_ids = {f.id for f in self._won.values()}
        leftovers = [f for f in self._boards[self._round] if f.id not in won_ids]
        self._rng.shuffle(leftovers)
        for player in self._players:
            pick = self._won.get(player) or leftovers.pop()
            self._picks[player] = pick
            self._squads[player].append(pick)
        self._won = {}
        self._step = "reveal"

    def _next_round(self) -> None:
        if self._round + 1 == len(POSITION_ORDER):
            self._step = "finished"
        else:
            self._round += 1
            self._claims = {}
            self._picks = {}
            self._step = "claim"
