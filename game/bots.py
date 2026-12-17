"""Bots decide from a View, so they can only know what a human in their seat would."""

import random

from game.engine import Claim, View


def choose_action(view: View, rng: random.Random) -> Claim | None:
    """The Bot's next action, or None if there is nothing for it to do."""
    if view.step != "claim" or view.my_claim is not None:
        return None
    # A random Claim, until there are Clues to read.
    return Claim(rng.choice(view.board).number)
