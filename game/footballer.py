"""The Footballer format every dataset is converted to."""

from collections.abc import Mapping
from dataclasses import dataclass, field

LOWEST_FAME = 1


@dataclass(frozen=True)
class Transfer:
    """One move between clubs."""

    fee_eur: int
    from_club: str
    to_club: str
    year: int


@dataclass(frozen=True)
class Footballer:
    """The first four fields are required. The rest are facts, None when unknown."""

    id: int
    name: str
    overall: int
    positions: tuple[str, ...]  # natural one first
    # Six stats for outfield Footballers, or five goalkeeping ones. Dicts can't be hashed.
    ratings: Mapping[str, int] = field(default_factory=dict, hash=False)
    fame: int = LOWEST_FAME  # up to 5
    legend: bool = False  # a past great or recent retiree: his club is the one he is best known for
    club: str | None = None
    league: str | None = None
    nationality: str | None = None
    birthdate: str | None = None  # like 2000-09-12
    age: int | None = None  # on the dataset's snapshot date, and None for legends
    birth_city: str | None = None
    birth_country: str | None = None
    height_cm: int | None = None
    foot: str | None = None
    caps: int | None = None
    international_goals: int | None = None
    peak_value_eur: int | None = None
    biggest_transfer: Transfer | None = None
    peak_edition: str | None = None  # the source of his ratings
