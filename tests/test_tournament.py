"""The schedule and the table, tested directly with made-up scores."""

from collections import Counter
from itertools import combinations

import pytest

from game.tournament import MatchResult, level_groups, make_schedule, make_table

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]


@pytest.mark.parametrize(
    "count, matchdays, meetings",
    [(2, 3, 3), (3, 6, 2), (4, 6, 2), (5, 5, 1), (6, 5, 1), (7, 7, 1), (8, 7, 1)],
)
def test_everyone_meets_equally_often_in_as_few_matchdays_as_possible(count, matchdays, meetings):
    players = NAMES[:count]
    schedule = make_schedule(players)
    assert len(schedule) == matchdays
    met = Counter(frozenset(pair) for matchday in schedule for pair in matchday.pairs)
    assert met == {frozenset(pair): meetings for pair in combinations(players, 2)}


@pytest.mark.parametrize("count", range(2, 9))
def test_everyone_plays_each_matchday_except_one_squad_when_the_number_is_odd(count):
    players = NAMES[:count]
    sat_out = Counter()
    for matchday in make_schedule(players):
        busy = [player for pair in matchday.pairs for player in pair]
        if count % 2:
            busy.append(matchday.sits_out)
            sat_out[matchday.sits_out] += 1
        else:
            assert matchday.sits_out is None
        assert sorted(busy) == players
    assert len(set(sat_out.values())) <= 1  # nobody sits out more than anybody else


def table(scores, shootouts=()):
    """The table after these scores, each written like "Ana 2-1 Ben"."""
    results = []
    for score in scores:
        one, goals, other = score.split()
        results.append(MatchResult((one, other), tuple(map(int, goals.split("-")))))
    players = sorted({player for result in results for player in result.players})
    return make_table(players, results, shootouts)


def order(rows):
    return [row.player for row in rows]


def test_the_table_adds_up_each_squads_results():
    rows = {row.player: row for row in table(["Ana 3-1 Ben", "Cai 2-2 Ana", "Ben 0-1 Cai"])}
    ana, ben = rows["Ana"], rows["Ben"]
    assert (ana.played, ana.won, ana.drawn, ana.lost) == (2, 1, 1, 0)
    assert (ana.goals_for, ana.goals_against, ana.goal_difference, ana.points) == (5, 3, 2, 4)
    assert (ben.played, ben.won, ben.drawn, ben.lost) == (2, 0, 0, 2)
    assert (ben.goals_for, ben.goals_against, ben.goal_difference, ben.points) == (1, 4, -3, 0)


def test_points_come_before_goal_difference():
    # Ben has two narrow wins. Ana has one huge one.
    assert order(table(["Ana 9-0 Cai", "Ben 1-0 Ana", "Ben 1-0 Cai"])) == ["Ben", "Ana", "Cai"]


def test_goal_difference_comes_before_goals_scored():
    # Both have 3 points. Ana scored more, but Ben's difference is better.
    assert order(table(["Ana 5-4 Cai", "Ben 2-0 Dee"]))[:2] == ["Ben", "Ana"]


def test_goals_scored_separates_equal_points_and_goal_difference():
    assert order(table(["Ana 1-0 Cai", "Ben 3-2 Dee"])) == ["Ben", "Ana", "Dee", "Cai"]


def test_a_shootout_separates_squads_level_on_everything():
    scores = ["Ana 1-0 Cai", "Ben 1-0 Dee"]
    assert level_groups(table(scores)) == (("Ana", "Ben"), ("Cai", "Dee"))
    rows = table(scores, shootouts=[("Ben", "Ana"), ("Cai", "Dee")])
    assert order(rows) == ["Ben", "Ana", "Cai", "Dee"]


def test_squads_separated_by_goals_need_no_shootout():
    assert level_groups(table(["Ana 1-0 Cai", "Ben 3-2 Dee"])) == ()
