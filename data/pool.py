"""Load the Pool that data/build_footballers.py wrote.

This is the only place that knows both the file and the game's Footballer.
"""

import json
from pathlib import Path
from typing import Any

from game.footballer import Footballer, Transfer

POOL_FILE = Path(__file__).resolve().parent / "footballers.json"


def load_pool(path: Path = POOL_FILE) -> tuple[Footballer, ...]:
    """Every Footballer in the file. Raises FileNotFoundError if it hasn't been built."""
    return tuple(_to_footballer(row) for row in json.loads(path.read_text(encoding="utf-8")))


def _to_footballer(row: dict[str, Any]) -> Footballer:
    move = row["biggest_transfer"]
    transfer = Transfer(move["fee_eur"], move["from"], move["to"], move["year"]) if move else None
    return Footballer(
        **{**row, "positions": tuple(row["positions"]), "biggest_transfer": transfer}
    )
