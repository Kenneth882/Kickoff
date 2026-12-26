"""Bots decide from a View, so they can only know what a human in their seat would."""

import random

from game.closest_guess import Question, QuestionFact
from game.clues import Clue, Fact
from game.engine import Action, Claim, Guess, View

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
    """The Bot's next action, or None if there is nothing for it to do."""
    if view.step == "claim" and view.my_claim is None:
        appeal = {
            place.number: rng.gauss(_expected_rating(place.clue), BOT_ERROR)
            for place in view.board
        }
        return Claim(max(appeal, key=lambda number: appeal[number]))
    if view.step == "contest" and view.contest and view.contest.my_guess is None:
        clue = view.board[view.contest.number - 1].clue
        return Guess(_guess(view.contest.question, clue, rng))
    return None


def _guess(question: Question, clue: Clue | None, rng: random.Random) -> int:
    """A fan's guess: what the Clue suggests about his rating, or what's typical, give or take."""
    if question.fact == "overall":
        guess = rng.gauss(_expected_rating(clue), BOT_ERROR)
    else:
        width = question.high - question.low
        typical, spread = _TYPICAL_ANSWERS[question.fact]
        guess = rng.gauss(question.low + typical * width, spread * width)
    return min(max(round(guess), question.low), question.high)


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
