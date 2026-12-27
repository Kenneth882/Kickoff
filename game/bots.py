"""Bots decide from a View, so they can only know what a human in their seat would."""

import random
from collections.abc import Sequence

from game.actions import DIRECTIONS
from game.closest_guess import ClosestGuessView, QuestionFact
from game.clues import Clue, Fact
from game.engine import (
    Action,
    Aim,
    BoardPlace,
    Claim,
    Guess,
    Hint,
    Pass,
    Peek,
    Steal,
    View,
)

# What a Bot expects of a Footballer when his Clue says nothing about quality.
TYPICAL_RATING = 84.0
# How far a Bot's judgement is usually off, in rating points. Higher means more random Claims.
BOT_ERROR = 2.0
# How often a Bot uses a Perk when it could. Below 1, so that some are saved for later Rounds.
PEEK_CHANCE = 0.3
HINT_CHANCE = 0.5
# How many rating points better a Pick must be before a Bot spends its only Steal on it.
MIN_STEAL_GAIN = 4

# For facts where more is better: the rating to expect at zero, and the gain for each one.
# Rough fits to the real Pool.
_TRENDS: dict[Fact, tuple[float, float]] = {
    "caps": (81.6, 0.056),
    "international_goals": (83.1, 0.116),
    "transfer_fee": (82.0, 0.052 / 1_000_000),
    "peak_value": (80.4, 0.061 / 1_000_000),
}
# For each question, where a typical answer sits in its range and how widely answers spread,
# both as shares of the range. Rough fits to the real Pool: most counts and fees are low,
# with a few stars far above, and Legends born long ago stretch the years.
_TYPICAL_ANSWERS: dict[QuestionFact, tuple[float, float]] = {
    "height": (0.5, 0.26),
    "birth_year": (0.89, 0.08),
    "caps": (0.18, 0.27),
    "international_goals": (0.03, 0.07),
    "peak_value": (0.21, 0.19),
    "transfer_fee": (0.13, 0.14),
}
_BIG_CLUB_RATING = 86.5
_BIG_CLUBS = {
    "AC Milan", "Arsenal", "FC Barcelona", "FC Bayern München", "Juventus", "Liverpool",
    "Man Utd", "Manchester City", "Paris SG", "Real Madrid",
}


def choose_action(view: View, rng: random.Random) -> Action | None:
    """The Bot's next action, or None if there is nothing for it to do.

    Using a Perk doesn't end its turn, so ask again until it has Claimed or guessed.
    """
    if view.step == "claim" and view.my_claim is None:
        appeal = {
            place.number: rng.gauss(_expected_rating(_clues(place)), BOT_ERROR)
            for place in view.board
        }
        favourite = max(appeal, key=lambda number: appeal[number])
        # A Peek is a second look at the one it was about to Claim.
        if view.board[favourite - 1].can_peek and rng.random() < PEEK_CHANCE:
            return Peek(favourite)
        return Claim(favourite)
    if view.step == "contest" and view.contest and view.contest.my_guess is None:
        if view.can_hint and rng.random() < HINT_CHANCE:
            return Hint()
        clues = _clues(view.board[view.contest.number - 1])
        return Guess(_guess(view.contest, clues, rng))
    if view.step == "steal" and view.has_steal and view.my_steal is None:
        return _steal_or_pass(view)
    if view.penalty and view.penalty.my_direction is None:
        return Aim(rng.choice(DIRECTIONS))
    return None


def _steal_or_pass(view: View) -> Steal | Pass:
    """Go for the best Pick of the Round, if it is worth the risk."""
    best = max(view.picks, key=lambda player: view.picks[player].overall)
    gain = view.picks[best].overall - view.picks[view.player].overall
    return Steal(best) if gain >= MIN_STEAL_GAIN else Pass()


def _clues(place: BoardPlace) -> list[Clue]:
    """Everything this Bot has been told about the Footballer here."""
    return [*([place.clue] if place.clue else []), *place.peeked]


def _guess(contest: ClosestGuessView, clues: Sequence[Clue], rng: random.Random) -> int:
    """A fan's guess: what the Clues suggest about his rating, or what's typical, give or take."""
    question = contest.full_question
    if question.fact == "overall":
        guess = rng.gauss(_expected_rating(clues), BOT_ERROR)
    else:
        width = question.high - question.low
        typical, spread = _TYPICAL_ANSWERS[question.fact]
        guess = rng.gauss(question.low + typical * width, spread * width)
    # A Hint pulls the guess into the narrower range, which can only bring it nearer.
    return min(max(round(guess), contest.question.low), contest.question.high)


def _expected_rating(clues: Sequence[Clue]) -> float:
    """How good a fan would guess he is. With no telling Clue, he could be anyone."""
    ratings = [rating for clue in clues if (rating := _suggested_rating(clue)) is not None]
    return sum(ratings) / len(ratings) if ratings else TYPICAL_RATING


def _suggested_rating(clue: Clue) -> float | None:
    """The rating this Clue points to, or None if it says nothing about quality."""
    if clue.fact == "club" and clue.value in _BIG_CLUBS:
        return _BIG_CLUB_RATING
    if clue.fact in _TRENDS and isinstance(clue.value, int):
        at_zero, gain = _TRENDS[clue.fact]
        return at_zero + gain * clue.value
    return None
