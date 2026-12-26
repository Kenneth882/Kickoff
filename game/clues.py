"""Clues: short facts shown on the Board in place of a Footballer's name and ratings."""

import random
import re
import unicodedata
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Literal

from game.footballer import Footballer

Fact = Literal[
    "club", "nationality", "transfer_fee", "peak_value", "caps", "international_goals",
    "birth_city", "birth_year", "height", "strongest_skill",
]
# The facts a casual fan can read. The others need more knowledge.
EASIER_FACTS: frozenset[Fact] = frozenset({"club", "nationality", "transfer_fee", "peak_value"})


@dataclass(frozen=True)
class Clue:
    """One fact, as text for humans and as a value for Bots."""

    fact: Fact
    value: str | int
    text: str


def possible_clues(footballer: Footballer) -> list[Clue]:
    """Every Clue that is true of him and doesn't name him. An unknown fact gives no Clue."""
    f = footballer
    clues = []
    if f.club is not None:
        clues.append(Clue("club", f.club, f"{'Played' if f.legend else 'Plays'} for {f.club}"))
    if f.nationality is not None:
        clues.append(Clue("nationality", f.nationality, f"Nationality: {f.nationality}"))
    if f.biggest_transfer is not None:
        fee, club = f.biggest_transfer.fee_eur, f.biggest_transfer.to_club
        clues.append(Clue("transfer_fee", fee, f"Biggest transfer: {_euros(fee)} to {club}"))
    if f.peak_value_eur is not None:
        value = f.peak_value_eur
        clues.append(Clue("peak_value", value, f"Peak market value: {_euros(value)}"))
    if f.caps is not None:
        clues.append(Clue("caps", f.caps, f"International caps: {f.caps}"))
    if f.international_goals is not None and "GK" not in f.positions:
        goals = f.international_goals
        clues.append(Clue("international_goals", goals, f"International goals: {goals}"))
    if f.birth_city is not None:
        clues.append(Clue("birth_city", f.birth_city, f"Birthplace: {f.birth_city}"))
    if f.birthdate is not None:
        # Not his age, which would be out of date by the time someone plays.
        year = int(f.birthdate[:4])
        clues.append(Clue("birth_year", year, f"Year of birth: {year}"))
    if f.height_cm is not None:
        clues.append(Clue("height", f.height_cm, f"Height: {f.height_cm} cm"))
    best = max(f.ratings.values(), default=None)
    strongest = [skill for skill, rating in f.ratings.items() if rating == best]
    if len(strongest) == 1:
        # Only which skill it is, because ratings stay hidden until the Reveal.
        clues.append(Clue("strongest_skill", strongest[0], f"Strongest skill: {strongest[0]}"))
    return [clue for clue in clues if not _words(f.name) & _words(clue.text)]


def deal_clues(board: Sequence[Footballer], rng: random.Random) -> list[Clue | None]:
    """One Clue for each Footballer on the Board, except None for the Mystery Footballer.

    Half are easier and half harder, as far as the known facts allow.
    """
    places = list(range(len(board)))
    rng.shuffle(places)
    _mystery, *others = places
    easier_first = rng.randrange(2)  # who gets the extra one when the number is odd
    clues: list[Clue | None] = [None] * len(board)
    for i, place in enumerate(others):
        possible = possible_clues(board[place])
        want_easier = i % 2 == easier_first
        wanted = [clue for clue in possible if (clue.fact in EASIER_FACTS) == want_easier]
        clues[place] = rng.choice(wanted or possible)
    return clues


def unseen_clues(footballer: Footballer, seen: Collection[Clue]) -> list[Clue]:
    """The Clues about him that would tell someone who has seen these something new."""
    return [clue for clue in possible_clues(footballer) if clue not in seen]


def _euros(amount: int) -> str:
    """In millions, like €57.7m."""
    return f"€{round(amount / 1_000_000, 2):g}m"


def _words(text: str) -> set[str]:
    """The words in a text, ignoring capitals and accents."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return set(re.findall(r"\w+", plain.casefold()))
