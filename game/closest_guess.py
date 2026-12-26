"""Closest Guess, the Minigame for Contests: each Player guesses a number about the Footballer.

The nearest guess wins, and the earlier of two equally near ones. The question
is about a fact nobody in the Contest has been shown, and comes with the range
of that fact across the whole Pool, so the true answer is always inside it.
A Hint gives one Player a range half as wide, with the answer still inside.
"""

import math
import random
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal, get_args

from game.actions import Guess, InvalidAction
from game.clues import Fact
from game.footballer import Footballer

QuestionFact = Literal[
    "overall", "height", "birth_year", "caps", "international_goals", "peak_value", "transfer_fee",
]
# Money is asked in millions of euros, so guesses stay short.
_QUESTIONS: dict[QuestionFact, str] = {
    "overall": "What is his overall rating?",
    "height": "How tall is he, in cm?",
    "birth_year": "In what year was he born?",
    "caps": "How many international caps does he have?",
    "international_goals": "How many international goals has he scored?",
    "peak_value": "What was his peak market value, in millions of euros?",
    "transfer_fee": "What was his biggest transfer fee, in millions of euros?",
}
_Ranges = Mapping[QuestionFact, tuple[int, int]]


@dataclass(frozen=True)
class Question:
    """What the Players in a Contest are asked, and the range their guesses must be in."""

    fact: QuestionFact
    text: str
    low: int
    high: int


@dataclass(frozen=True)
class ClosestGuessView:
    """What one Player in the Contest may know about it."""

    number: int  # the contested Footballer's place on the Board
    players: tuple[str, ...]
    question: Question  # with this Player's own range, narrower after a Hint
    my_guess: int | None
    hinted: bool  # whether this Player has used a Hint here
    can_hint: bool  # whether a Hint would do anything for this Player now


def contest_set_up(
    pool: Sequence[Footballer],
) -> Callable[[int, tuple[str, ...], Footballer, Collection[str], random.Random], "ClosestGuess"]:
    """How to set up a Contest in a Game with this Pool, so the engine never sees the ranges.

    Raises ValueError if Clues and Peeks could leave nothing to ask about some Footballer,
    so that a Game fails before it starts and never in the middle.
    """
    ranges = _question_ranges(pool)
    for footballer in pool:
        # The worst case: between them, the Players in a Contest have seen every Clue.
        if not _askable(footballer, get_args(Fact), ranges):
            raise ValueError(f"Clues could leave no question to ask about {footballer.name}")

    def set_up(
        number: int,
        players: tuple[str, ...],
        footballer: Footballer,
        known_facts: Collection[str],
        rng: random.Random,
    ) -> ClosestGuess:
        return ClosestGuess.set_up(number, players, footballer, known_facts, ranges, rng)

    return set_up


def _question_ranges(pool: Sequence[Footballer]) -> dict[QuestionFact, tuple[int, int]]:
    """The lowest and highest answer to each question across the Pool, as whole numbers."""
    ranges: dict[QuestionFact, tuple[int, int]] = {}
    for fact in _QUESTIONS:
        answers = [a for f in pool if (a := _answer(f, fact)) is not None]
        if answers:
            ranges[fact] = (math.floor(min(answers)), math.ceil(max(answers)))
    return ranges


class ClosestGuess:
    """One Contest in progress, for a Footballer several Players Claimed. Create one with set_up."""

    def __init__(
        self, number: int, players: tuple[str, ...], question: Question, answer: float
    ) -> None:
        self._number = number
        self._players = players
        self._question = question
        self._answer = answer
        self._guesses: dict[str, int] = {}  # in the order they came
        self._hinted: dict[str, Question] = {}  # the narrower question, by Player

    @classmethod
    def set_up(
        cls,
        number: int,
        players: tuple[str, ...],
        footballer: Footballer,
        known_facts: Collection[str],
        ranges: _Ranges,
        rng: random.Random,
    ) -> "ClosestGuess":
        """A Contest about something true of him that none of its Players has been shown."""
        # Never empty: contest_set_up checked that Clues can't use up every question.
        fact = rng.choice(_askable(footballer, known_facts, ranges))
        low, high = ranges[fact]
        answer = _answer(footballer, fact)
        assert answer is not None
        return cls(number, players, Question(fact, _QUESTIONS[fact], low, high), answer)

    @property
    def players(self) -> tuple[str, ...]:
        return self._players

    def collect(self, player: str, choice: object) -> None:
        if not isinstance(choice, Guess):
            raise InvalidAction("Only a Guess counts in a Contest")
        if player not in self._players:
            raise InvalidAction("You aren't in this Contest")
        if player in self._guesses:
            raise InvalidAction("You have already guessed")
        question = self._question_for(player)
        if not question.low <= choice.value <= question.high:
            raise InvalidAction(f"Guess from {question.low} to {question.high}")
        self._guesses[player] = choice.value

    def give_hint(self, player: str, rng: random.Random) -> None:
        if player in self._guesses:
            raise InvalidAction("You have already guessed")
        if player in self._hinted:
            raise InvalidAction("You have already used a Hint in this Contest")
        if not self._can_hint(player):
            raise InvalidAction("The range is already as narrow as it gets")
        self._hinted[player] = _narrowed(self._question, self._answer, rng)

    def _can_hint(self, player: str) -> bool:
        wide_enough = self._question.high - self._question.low > 1
        return wide_enough and player not in self._guesses and player not in self._hinted

    def _question_for(self, player: str) -> Question:
        return self._hinted.get(player, self._question)

    def everyone_has_chosen(self) -> bool:
        return len(self._guesses) == len(self._players)

    def resolve(self, rng: random.Random) -> str:
        if not self._guesses:
            return rng.choice(self._players)
        # min keeps the first of equals, and the guesses are in the order they came.
        return min(self._guesses, key=lambda p: abs(self._guesses[p] - self._answer))

    def view(self, player: str) -> ClosestGuessView:
        return ClosestGuessView(
            self._number,
            self._players,
            self._question_for(player),
            self._guesses.get(player),
            hinted=player in self._hinted,
            can_hint=self._can_hint(player),
        )


def _narrowed(question: Question, answer: float, rng: random.Random) -> Question:
    """The same question with half the range, placed at random around the answer.

    Centring it on the answer would give the answer away.
    """
    width = math.ceil((question.high - question.low) / 2)
    lowest = max(question.low, math.ceil(answer) - width)
    highest = min(question.high - width, math.floor(answer))
    low = rng.randint(lowest, highest)
    return replace(question, low=low, high=low + width)


def _askable(
    footballer: Footballer, known_facts: Collection[str], ranges: _Ranges
) -> list[QuestionFact]:
    """The questions that could be asked about him, given what has been shown."""
    return [
        fact for fact in _QUESTIONS
        if fact not in known_facts and fact in ranges and _answer(footballer, fact) is not None
    ]


def _answer(footballer: Footballer, fact: QuestionFact) -> float | None:
    """The true answer, or None when it isn't known or isn't worth asking."""
    f = footballer
    match fact:
        case "overall":
            return f.overall
        case "height":
            return f.height_cm
        case "birth_year":
            return int(f.birthdate[:4]) if f.birthdate else None
        case "caps":
            return f.caps
        case "international_goals":
            # Goalkeepers hardly score, so it would be an easy question.
            return None if "GK" in f.positions else f.international_goals
        case "peak_value":
            return None if f.peak_value_eur is None else f.peak_value_eur / 1_000_000
        case "transfer_fee":
            fee = f.biggest_transfer
            return None if fee is None else fee.fee_eur / 1_000_000
