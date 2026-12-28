"""The rules of a Game, as a state machine driven through four operations:
start, submit, time_up and view.

The engine only ever waits. It never prints, sleeps or asks a Player for
anything, so a terminal, a test or a web server can all drive it.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from game.actions import (
    PERKS,
    Action,
    Aim,
    Claim,
    Direction,
    Guess,
    Hint,
    InvalidAction,
    Pass,
    Peek,
    Perk,
    Steal,
)
from game.boards import deal_boards
from game.closest_guess import contest_set_up
from game.clues import Clue, deal_clues, possible_clues, unseen_clues
from game.footballer import Footballer
from game.match import RATING_STRENGTH, simulate_match
from game.minigames import ContestSetUp, ContestView, Minigame
from game.penalty import Penalty, PenaltyView
from game.tournament import (
    MatchResult,
    TableRow,
    level_groups,
    make_schedule,
    make_table,
)

# One Round for each Position of the 4-3-3, in drafting order.
POSITION_ORDER = ("GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "RW", "ST")
MIN_PLAYERS = 2
MAX_PLAYERS = 8
MAX_PERKS = 3

Step = Literal["claim", "contest", "reveal", "steal", "penalty", "matchday", "finished"]

__all__ = [
    "Action", "Aim", "Claim", "Direction", "Game", "Guess", "Hint", "InvalidAction", "Pass",
    "Peek", "Perk", "PlayedMatchday", "SettledSteal", "Steal", "TournamentView", "View",
]


@dataclass(frozen=True)
class BoardPlace:
    """One numbered place on the Board, as one Player sees it.

    Who is there stays None until the Reveal.
    """

    number: int
    clue: Clue | None  # None for the Mystery Footballer
    peeked: tuple[Clue, ...]  # what this Player's own Peeks showed
    can_peek: bool  # whether this Player could use a Peek here now
    footballer: Footballer | None


@dataclass(frozen=True)
class SettledSteal:
    """How one Steal ended, which everyone may know."""

    thief: str
    victim: str
    # Blocked means one of the two Picks had already moved, so there was no Penalty.
    outcome: Literal["goal", "save", "blocked"]
    shot: Direction | None = None  # None if blocked, like the dive
    dive: Direction | None = None


@dataclass(frozen=True)
class PlayedMatchday:
    """One matchday's scores."""

    results: tuple[MatchResult, ...]
    sits_out: str | None  # one Squad when the number of Players is odd


@dataclass(frozen=True)
class TournamentView:
    """The Tournament so far, which everyone sees alike."""

    matchdays: tuple[PlayedMatchday, ...]  # the latest one last
    total_matchdays: int
    table: tuple[TableRow, ...]  # best Squad first
    # Squads that finished level, in the order their shootout put them.
    shootouts: tuple[tuple[str, ...], ...]
    winner: str | None  # None until the Game is finished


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
    my_perks: tuple[Perk, ...]
    can_hint: bool  # whether this Player could use a Hint now
    contest: ContestView | None  # this Player's Contest, during the contest step
    has_steal: bool  # whether this Player still has their Steal
    my_steal: Steal | Pass | None  # this Player's choice in this Round's Steal step
    penalty: PenaltyView | None  # the Penalty in progress, if this Player is in it
    steals: tuple[SettledSteal, ...]  # the latest, in order, kept until the next Reveal
    picks: dict[str, Footballer]  # this Round's, empty until the Reveal
    squads: dict[str, tuple[Footballer, ...]]
    tournament: TournamentView | None  # None during the draft


class Game:
    """Create one with Game.start, not by calling Game directly."""

    def __init__(
        self,
        players: tuple[str, ...],
        boards: list[list[Footballer]],
        clues: list[list[Clue | None]],
        set_up_contest: ContestSetUp,
        rng: random.Random,
        rating_strength: float,
    ) -> None:
        self._players = players
        self._boards = boards
        self._clues = clues  # in the same order as the Boards
        self._set_up_contest = set_up_contest
        self._rng = rng
        self._rating_strength = rating_strength
        self._round = 0  # counts from 0 here, from 1 in views
        self._step: Step = "claim"
        self._claims: dict[str, int] = {}  # this Round's, by Player
        self._perks: dict[str, list[Perk]] = {p: list(PERKS) for p in players}
        # This Round's Peeks: the Clues each Player was shown, by Board number.
        self._peeked: dict[str, dict[int, list[Clue]]] = {p: {} for p in players}
        self._won: dict[str, Footballer] = {}  # this Round's unopposed Claims, by Player
        self._contests: dict[int, Minigame[ContestView]] = {}  # this Round's, by Board number
        self._picks: dict[str, Footballer] = {}  # this Round's, by Player
        self._squads: dict[str, list[Footballer]] = {p: [] for p in players}
        self._have_steal = set(players)  # lasts the whole Game
        self._steal_choices: dict[str, Steal | Pass] = {}  # this Round's, by Player
        self._waiting_steals: list[tuple[str, str]] = []  # thief and victim, next one first
        self._penalty: Penalty | None = None
        self._moved: set[str] = set()  # whose Pick has been swapped this Round
        self._settled_steals: list[SettledSteal] = []
        self._schedule = make_schedule(players)
        self._matchdays: list[PlayedMatchday] = []  # only those played so far
        self._shootouts: tuple[tuple[str, ...], ...] = ()

    @classmethod
    def start(
        cls,
        players: Sequence[str],
        pool: Sequence[Footballer],
        seed: int,
        rating_strength: float = RATING_STRENGTH,
    ) -> "Game":
        """Begin a Game. Raises ValueError if it could not be played to the end.

        The rating strength is how much better Squads are favoured in Matches.
        """
        if not MIN_PLAYERS <= len(players) <= MAX_PLAYERS:
            raise ValueError(f"A Game needs {MIN_PLAYERS} to {MAX_PLAYERS} Players")
        if len(set(players)) != len(players):
            raise ValueError("Two Players have the same name")
        if len({f.id for f in pool}) != len(pool):
            raise ValueError("The same Footballer is in the Pool twice")
        for footballer in pool:
            if not possible_clues(footballer):
                raise ValueError(f"There is no Clue for {footballer.name}")
        # The only place the engine names the Minigame that settles Contests.
        set_up_contest = contest_set_up(pool)
        rng = random.Random(seed)
        boards = deal_boards(pool, POSITION_ORDER, len(players) + 1, rng)
        clues = [deal_clues(board, rng) for board in boards]
        return cls(tuple(players), boards, clues, set_up_contest, rng, rating_strength)

    def submit(self, player: str, action: Action) -> None:
        """Take one Player's action. The step ends once everyone needed has acted."""
        # Check everything before changing anything, so a rejection has no effect.
        self._check_is_playing(player)
        if self._step == "claim":
            if isinstance(action, Peek):
                self._peek(player, action)
            else:
                self._claim(player, action)
        elif self._step == "contest":
            contest = self._contest_of(player)
            if contest is None:
                raise InvalidAction("You aren't in a Contest")
            if isinstance(action, Hint):
                self._hint(player, contest)
            else:
                contest.collect(player, action)
                if all(c.everyone_has_chosen() for c in self._contests.values()):
                    self._resolve_contests()
        elif self._step == "steal":
            self._choose_steal(player, action)
        elif self._step == "penalty":
            assert self._penalty
            self._penalty.collect(player, action)
            if self._penalty.everyone_has_chosen():
                self._resolve_penalty()
        else:
            raise InvalidAction("There is nothing to do right now")

    def _claim(self, player: str, action: Action) -> None:
        if not isinstance(action, Claim):
            raise InvalidAction("Only a Claim counts now")
        if player in self._claims:
            raise InvalidAction("You have already Claimed this Round")
        self._check_is_on_board(action.number)

        self._claims[player] = action.number
        if len(self._claims) == len(self._players):
            self._resolve_claims()

    def _peek(self, player: str, action: Peek) -> None:
        if player in self._claims:
            raise InvalidAction("You have already Claimed this Round")
        self._check_holds(player, "peek")
        self._check_is_on_board(action.number)
        unseen = self._unseen_clues(player, action.number)
        if not unseen:
            raise InvalidAction("There is nothing more to learn about him")

        self._perks[player].remove("peek")
        self._peeked[player].setdefault(action.number, []).append(self._rng.choice(unseen))

    def _hint(self, player: str, contest: Minigame[ContestView]) -> None:
        self._check_holds(player, "hint")
        contest.give_hint(player, self._rng)
        self._perks[player].remove("hint")

    def _choose_steal(self, player: str, action: Action) -> None:
        if not isinstance(action, Steal | Pass):
            raise InvalidAction("Only a Steal or a pass counts now")
        if player not in self._have_steal:
            raise InvalidAction("You have already used your Steal")
        if player in self._steal_choices:
            raise InvalidAction("You have already chosen this Round")
        if isinstance(action, Steal):
            self._check_is_playing(action.victim)
            if action.victim == player:
                raise InvalidAction("You can't Steal from yourself")

        self._steal_choices[player] = action
        if self._steal_choices.keys() == self._have_steal:
            self._resolve_steal_choices()

    def _seen_clues(self, player: str, number: int) -> list[Clue]:
        """The Clues this Player has been shown about the Footballer at this number."""
        clue = self._clues[self._round][number - 1]
        return [*([clue] if clue else []), *self._peeked[player].get(number, [])]

    def _unseen_clues(self, player: str, number: int) -> list[Clue]:
        footballer = self._boards[self._round][number - 1]
        return unseen_clues(footballer, self._seen_clues(player, number))

    def time_up(self) -> None:
        """End the current step, applying the default for anyone who hasn't acted."""
        if self._step == "finished":
            raise InvalidAction("The Game is over")
        if self._step == "claim":
            self._resolve_claims()
        elif self._step == "contest":
            self._resolve_contests()
        elif self._step == "reveal":
            if self._have_steal:
                self._step = "steal"
            else:
                self._next_round()
        elif self._step == "steal":
            self._resolve_steal_choices()
        elif self._step == "matchday":
            if len(self._matchdays) < len(self._schedule):
                self._play_matchday()
            else:
                self._finish()
        else:
            self._resolve_penalty()

    def view(self, player: str) -> View:
        self._check_is_playing(player)
        revealed = self._step not in ("claim", "contest")
        contest = self._contest_of(player)
        may_peek = (
            self._step == "claim" and player not in self._claims and "peek" in self._perks[player]
        )
        return View(
            player=player,
            step=self._step,
            round=self._round + 1,
            position=POSITION_ORDER[self._round],
            position_order=POSITION_ORDER,
            board=tuple(
                BoardPlace(
                    number,
                    clue,
                    peeked=tuple(self._peeked[player].get(number, [])),
                    can_peek=may_peek and bool(self._unseen_clues(player, number)),
                    footballer=footballer if revealed else None,
                )
                for number, (clue, footballer) in enumerate(
                    zip(self._clues[self._round], self._boards[self._round], strict=True), start=1
                )
            ),
            my_claim=self._claims.get(player),
            my_perks=tuple(self._perks[player]),
            can_hint=(
                contest is not None and "hint" in self._perks[player] and contest.can_hint(player)
            ),
            contest=contest.view(player) if contest else None,
            has_steal=player in self._have_steal,
            my_steal=self._steal_choices.get(player),
            penalty=(
                self._penalty.view(player)
                if self._penalty and player in self._penalty.players
                else None
            ),
            steals=tuple(self._settled_steals),
            picks=dict(self._picks),
            squads={p: tuple(squad) for p, squad in self._squads.items()},
            tournament=self._tournament_view() if self._matchdays else None,
        )

    def _contest_of(self, player: str) -> Minigame[ContestView] | None:
        return next((c for c in self._contests.values() if player in c.players), None)

    def _check_is_playing(self, player: str) -> None:
        if player not in self._players:
            raise InvalidAction(f"{player} is not in this Game")

    def _check_is_on_board(self, number: int) -> None:
        if number not in range(1, len(self._boards[self._round]) + 1):
            raise InvalidAction("There is no such number on the Board")

    def _check_holds(self, player: str, perk: Perk) -> None:
        if perk not in self._perks[player]:
            raise InvalidAction(f"You have no {perk.capitalize()} left")

    def _resolve_claims(self) -> None:
        """Give unopposed Claims their Footballer, then hold a Contest for each of the rest."""
        board = self._boards[self._round]
        for number, footballer in enumerate(board, start=1):
            # In seat order, so who submitted first never affects the result.
            claimants = tuple(p for p in self._players if self._claims.get(p) == number)
            if len(claimants) == 1:
                self._won[claimants[0]] = footballer
            elif claimants:
                known = {clue.fact for p in claimants for clue in self._seen_clues(p, number)}
                self._contests[number] = self._set_up_contest(
                    number, claimants, footballer, known, self._rng
                )
        if self._contests:
            self._step = "contest"
        else:
            self._give_picks()

    def _resolve_contests(self) -> None:
        board = self._boards[self._round]
        for number, contest in self._contests.items():  # in Board order
            winner = contest.resolve(self._rng)
            self._won[winner] = board[number - 1]
            for player in contest.players:
                if player != winner and len(self._perks[player]) < MAX_PERKS:
                    self._perks[player].append(self._rng.choice(PERKS))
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
        self._settled_steals = []
        self._step = "reveal"

    def _resolve_steal_choices(self) -> None:
        """Line up the Steals to be settled one at a time. No choice counts as a pass."""
        self._waiting_steals = [
            (thief, choice.victim)
            for thief in sorted(self._players, key=self._squad_average)  # ties in seat order
            if isinstance(choice := self._steal_choices.get(thief), Steal)
        ]
        self._next_steal()

    def _next_steal(self) -> None:
        """Hold the Penalty for the next Steal that isn't blocked, or end the Round."""
        while self._waiting_steals:
            thief, victim = self._waiting_steals.pop(0)
            if self._moved.isdisjoint((thief, victim)):
                self._penalty = Penalty(thief, victim)
                self._step = "penalty"
                return
            self._settled_steals.append(SettledSteal(thief, victim, "blocked"))
        self._next_round()

    def _squad_average(self, player: str) -> float:
        squad = self._squads[player]
        return sum(f.overall for f in squad) / len(squad)

    def _resolve_penalty(self) -> None:
        penalty = self._penalty
        assert penalty
        thief, victim = penalty.thief, penalty.victim
        is_goal = penalty.resolve(self._rng) == thief
        if is_goal:
            self._swap_picks(thief, victim)
        self._have_steal.remove(thief)
        self._settled_steals.append(
            SettledSteal(thief, victim, "goal" if is_goal else "save", penalty.shot, penalty.dive)
        )
        self._penalty = None
        self._next_steal()

    def _swap_picks(self, thief: str, victim: str) -> None:
        picks = self._picks
        picks[thief], picks[victim] = picks[victim], picks[thief]
        for player in (thief, victim):
            self._squads[player][-1] = picks[player]
            self._moved.add(player)

    def _next_round(self) -> None:
        if self._round + 1 == len(POSITION_ORDER):
            self._play_matchday()
        else:
            self._round += 1
            self._claims = {}
            self._peeked = {p: {} for p in self._players}
            self._picks = {}
            self._steal_choices = {}
            self._moved = set()
            self._step = "claim"

    def _play_matchday(self) -> None:
        """Play the next matchday's Matches. Later ones wait, so nobody can see them early."""
        matchday = self._schedule[len(self._matchdays)]
        results = tuple(
            MatchResult(
                (one, other),
                simulate_match(
                    self._squads[one],
                    self._squads[other],
                    POSITION_ORDER,
                    self._rng,
                    self._rating_strength,
                ),
            )
            for one, other in matchday.pairs
        )
        self._matchdays.append(PlayedMatchday(results, matchday.sits_out))
        self._step = "matchday"

    def _finish(self) -> None:
        """Hold a shootout for each group of level Squads, once, and end the Game."""
        # Every order is equally likely: a shootout is luck, whatever the ratings.
        self._shootouts = tuple(
            tuple(self._rng.sample(group, len(group))) for group in level_groups(self._table())
        )
        self._step = "finished"

    def _table(self) -> tuple[TableRow, ...]:
        results = [result for matchday in self._matchdays for result in matchday.results]
        return make_table(self._players, results, self._shootouts)

    def _tournament_view(self) -> TournamentView:
        table = self._table()
        return TournamentView(
            matchdays=tuple(self._matchdays),
            total_matchdays=len(self._schedule),
            table=table,
            shootouts=self._shootouts,
            winner=table[0].player if self._step == "finished" else None,
        )
