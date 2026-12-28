"""The Match simulator, tested directly over many Matches."""

import random

import pytest

from game.engine import POSITION_ORDER
from game.footballer import Footballer
from game.match import simulate_match

FORWARDS, DEFENDERS = {"LW", "RW", "ST"}, {"GK", "LB", "CB", "RB"}


def squad(rating, better=(), by=10):
    """Eleven Footballers with this rating, or more at the better Positions."""
    return [
        Footballer(i, f"F{i}", rating + (by if position in better else 0), (position,))
        for i, position in enumerate(POSITION_ORDER)
    ]


def play(one, other, strength=None, matches=2000):
    rng = random.Random(1)
    settings = {} if strength is None else {"rating_strength": strength}
    return [simulate_match(one, other, POSITION_ORDER, rng, **settings) for _ in range(matches)]


def win_rate(scores):
    return sum(ours > theirs for ours, theirs in scores) / len(scores)


def average_goals(scores):
    return tuple(sum(goals) / len(scores) for goals in zip(*scores))


def test_a_much_stronger_squad_wins_more_often_but_not_always():
    scores = play(squad(90), squad(82))
    assert 0.55 < win_rate(scores) < 0.97
    assert any(ours < theirs for ours, theirs in scores)


def test_equal_squads_are_equally_likely_to_win():
    scores = play(squad(85), squad(85))
    lost = sum(ours < theirs for ours, theirs in scores) / len(scores)
    assert win_rate(scores) == pytest.approx(lost, abs=0.05)


def test_rating_strength_runs_from_pure_luck_to_near_certainty():
    strong, weak = squad(90), squad(82)
    no_effect = play(strong, weak, strength=0)
    assert no_effect == play(weak, strong, strength=0)
    rates = [win_rate(play(strong, weak, strength)) for strength in (0, 0.05, 0.2, 100)]
    assert rates == sorted(rates)
    assert rates[-1] > 0.99


def test_forwards_help_score_and_defenders_help_stop_goals():
    plain = squad(82)
    base_for, base_against = average_goals(play(plain, plain))
    attack_for, attack_against = average_goals(play(squad(82, FORWARDS), plain))
    defence_for, defence_against = average_goals(play(squad(82, DEFENDERS), plain))
    midfield_for, midfield_against = average_goals(play(squad(82, {"CM"}), plain))
    assert attack_for > base_for + 0.2 and attack_against == pytest.approx(base_against, abs=0.15)
    assert defence_against < base_against - 0.2 and defence_for == pytest.approx(base_for, abs=0.15)
    assert midfield_for > base_for + 0.1 and midfield_against < base_against - 0.1


def test_the_drafted_position_counts_rather_than_the_natural_one():
    # The same Footballers in the same places, but each one's natural Position is elsewhere.
    natural = squad(82, FORWARDS)
    elsewhere = [Footballer(f.id, f.name, f.overall, ("GK", *f.positions)) for f in natural]
    assert play(natural, squad(82)) == play(elsewhere, squad(82))
