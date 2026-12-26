"""Tests deal Boards through deal_boards, the one way Boards are made.

A star is in the top fifth of the Pool at his Position by overall rating,
and a weaker Footballer is in the bottom fifth.
"""

import math
import random
from collections import Counter
from dataclasses import replace

import pytest

from game.boards import deal_boards
from game.engine import POSITION_ORDER as POSITIONS
from game.footballer import Footballer
from game.sample_pool import SAMPLE_POOL

SEEDS = range(200)


def fifth_cutoffs(pool, position):
    """The lowest star rating and the highest weaker rating at a Position."""
    ratings = sorted((f.overall for f in pool if position in f.positions), reverse=True)
    fifth = math.ceil(len(ratings) / 5)
    return ratings[fifth - 1], ratings[-fifth]


@pytest.mark.parametrize("size", range(3, 10))
def test_every_board_has_a_star_and_a_weaker_footballer(size):
    for seed in SEEDS:
        boards = deal_boards(SAMPLE_POOL, POSITIONS, size, random.Random(seed))
        for position, board in zip(POSITIONS, boards, strict=True):
            star, weak = fifth_cutoffs(SAMPLE_POOL, position)
            assert any(f.overall >= star for f in board), (seed, position)
            assert any(f.overall <= weak for f in board), (seed, position)


@pytest.mark.parametrize("size", [3, 9])
def test_the_order_of_a_board_does_not_give_away_the_stars(size):
    best_places = Counter()
    for seed in SEEDS:
        for board in deal_boards(SAMPLE_POOL, POSITIONS, size, random.Random(seed)):
            best = max(board, key=lambda f: (f.overall, f.id))  # one of them, if tied
            best_places[board.index(best)] += 1
    # Every place should hold the best Footballer about equally often.
    expected = len(SEEDS) * len(POSITIONS) / size
    assert all(0.7 * expected < best_places[i] < 1.3 * expected for i in range(size))


def test_famous_footballers_appear_more_often_but_nobody_is_left_out():
    # Every other Footballer is famous, at every rating.
    pool = [replace(f, fame=5 if f.id % 2 else 1) for f in SAMPLE_POOL]
    appearances = Counter({f.id: 0 for f in pool})
    for seed in SEEDS:
        for board in deal_boards(pool, POSITIONS, 3, random.Random(seed)):
            appearances.update(f.id for f in board)
    famous = sum(appearances[f.id] for f in pool if f.fame == 5)
    unknown = sum(appearances[f.id] for f in pool if f.fame == 1)
    assert famous > 2 * unknown
    assert min(appearances.values()) > 0


def test_a_full_game_never_runs_out_when_footballers_play_several_positions():
    # The three best RBs can also play LB, so LB's stars may already be gone.
    pool = [
        replace(f, positions=("RB", "LB")) if "RB" in f.positions and f.overall >= 93 else f
        for f in SAMPLE_POOL
    ] + [Footballer(900 + i, f"Extra {i}", 70, ("LB",)) for i in range(3)]
    for seed in SEEDS:
        boards = deal_boards(pool, POSITIONS, 9, random.Random(seed))
        drafted = [f.id for board in boards for f in board]
        assert len(drafted) == len(set(drafted)) == 99
        for position, board in zip(POSITIONS, boards, strict=True):
            assert all(position in f.positions for f in board)
