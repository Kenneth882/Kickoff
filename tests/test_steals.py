"""Steals and Penalties. Tests play through the engine's four operations."""

import random
from dataclasses import replace

import pytest

from game.bots import choose_action
from game.engine import Aim, Claim, Game, Hint, InvalidAction, Pass, Steal
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]


def to_steals(game):
    """Let the current Round run on to its Steal step."""
    while game.view("Ana").step != "steal":
        game.time_up()


def start(count=3, seed=1):
    """A Game at its first Steal step, where everyone still has their Steal."""
    game = Game.start(NAMES[:count], SAMPLE_POOL, seed)
    to_steals(game)
    return game


def choose(game, steals):
    """Everyone chooses: a victim for each thief named here, and a pass for the rest."""
    for player in game.view("Ana").squads:
        if game.view(player).has_steal:
            game.submit(player, Steal(steals[player]) if player in steals else Pass())


def shoot(game, thief, victim, goal):
    """Play the Penalty now in progress, checking who is in it."""
    penalty = game.view(thief).penalty
    assert (penalty.thief, penalty.victim) == (thief, victim)
    game.submit(thief, Aim("left"))
    game.submit(victim, Aim("right" if goal else "left"))


def last_picks(game):
    return {player: squad[-1] for player, squad in game.view("Ana").squads.items()}


def test_a_goal_swaps_the_two_picks_and_a_save_does_not():
    for shot in ("left", "middle", "right"):
        for dive in ("left", "middle", "right"):
            game = start()
            before = last_picks(game)
            choose(game, {"Ana": "Ben"})
            game.submit("Ana", Aim(shot))
            game.submit("Ben", Aim(dive))
            after = last_picks(game)
            if shot == dive:
                assert after == before
            else:
                assert after == {"Ana": before["Ben"], "Ben": before["Ana"], "Cai": before["Cai"]}
            assert game.view("Ana").step == "claim" and game.view("Ana").round == 2
            [settled] = game.view("Cai").steals
            assert (settled.thief, settled.victim) == ("Ana", "Ben")
            assert (settled.shot, settled.dive) == (shot, dive)
            assert settled.outcome == ("save" if shot == dive else "goal")


def test_settled_steals_stay_visible_until_the_next_reveal():
    game = start()
    choose(game, {"Ana": "Ben"})
    shoot(game, "Ana", "Ben", goal=True)
    assert game.view("Ana").steals
    game.time_up()
    while game.view("Ana").step != "reveal":
        game.time_up()
    assert game.view("Ana").steals == ()


def average(game, player):
    squad = game.view("Ana").squads[player]
    return sum(f.overall for f in squad) / len(squad)


def weakest_first(game):
    """Everyone, by Squad average. Ties stay in seat order."""
    return sorted(game.view("Ana").squads, key=lambda player: average(game, player))


def start_with_no_ties(count):
    """A Game some Rounds in, where every Squad's average is different."""
    for seed in range(500):
        game = start(count, seed)
        for _ in range(2):
            game.time_up()
            to_steals(game)
        if len({average(game, p) for p in NAMES[:count]}) == count:
            return game
    raise AssertionError("no such Game")


def test_steals_are_settled_one_at_a_time_weakest_squad_first():
    orders = set()
    for seed in range(30):
        game = start(seed=seed)
        for _ in range(seed % 4):  # so the average differs from the latest Pick
            game.time_up()
            to_steals(game)
        order = weakest_first(game)
        choose(game, {"Ana": "Ben", "Ben": "Cai", "Cai": "Ana"})
        victims = {"Ana": "Ben", "Ben": "Cai", "Cai": "Ana"}
        for thief in order:
            shoot(game, thief, victims[thief], goal=False)
        assert [s.thief for s in game.view("Ana").steals] == order
        orders.add(tuple(order))
    assert len(orders) > 2


def test_a_steal_involving_a_pick_that_already_moved_is_blocked_and_kept():
    game = start_with_no_ties(4)
    first, second, third, fourth = weakest_first(game)
    before = last_picks(game)
    # Same victim, then a victim who was the thief, then a thief who was the victim.
    choose(game, {first: fourth, second: fourth, third: first, fourth: second})
    shoot(game, first, fourth, goal=True)
    assert game.view("Ana").step == "claim"
    assert last_picks(game) == {**before, first: before[fourth], fourth: before[first]}
    settled = game.view("Ana").steals
    assert [s.outcome for s in settled] == ["goal", "blocked", "blocked", "blocked"]
    assert all(s.shot is None and s.dive is None for s in settled[1:])
    assert not game.view(first).has_steal
    assert all(game.view(p).has_steal for p in (second, third, fourth))

    # A Pick counts as moved only in its own Round.
    to_steals(game)
    choose(game, {second: fourth})
    shoot(game, second, fourth, goal=True)


def test_a_save_moves_nothing_so_it_blocks_nobody():
    game = start_with_no_ties(3)
    first, second, third = weakest_first(game)
    choose(game, {first: third, second: third, third: first})
    shoot(game, first, third, goal=False)
    shoot(game, second, third, goal=True)
    assert [s.outcome for s in game.view("Ana").steals] == ["save", "goal", "blocked"]
    assert [game.view(p).has_steal for p in (first, second, third)] == [False, False, True]


@pytest.mark.parametrize("goal", [True, False])
def test_each_player_has_one_steal_per_game(goal):
    game = start()
    choose(game, {"Ana": "Ben"})
    shoot(game, "Ana", "Ben", goal)
    assert not game.view("Ana").has_steal
    to_steals(game)
    assert_rejected(game, "Ana", Steal("Ben"))
    assert_rejected(game, "Ana", Pass())
    # Nobody waits for her: the others passing ends the step.
    choose(game, {})
    assert game.view("Ana").step == "claim"


def test_the_steal_step_is_skipped_once_nobody_has_one_left():
    game = start(count=2)
    choose(game, {"Ana": "Ben", "Ben": "Ana"})
    while game.view("Ana").step == "penalty":
        for player in ("Ana", "Ben"):
            game.submit(player, Aim("left"))
    steps = []
    while game.view("Ana").step != "matchday":
        steps.append(game.view("Ana").step)
        game.time_up()
    assert steps == ["claim", "reveal"] * 10


def test_a_pick_can_be_stolen_in_the_last_round():
    game = start()
    while game.view("Ana").round < 11:
        game.time_up()
        to_steals(game)
    before = last_picks(game)
    choose(game, {"Ana": "Ben"})
    shoot(game, "Ana", "Ben", goal=True)
    assert game.view("Ana").step == "matchday"
    assert last_picks(game)["Ana"] == before["Ben"]
    assert game.view("Ana").picks == last_picks(game)


def test_passing_or_not_choosing_keeps_the_steal():
    game = start()
    game.submit("Ana", Pass())
    game.time_up()
    assert game.view("Ana").step == "claim"
    assert all(game.view(player).has_steal for player in NAMES[:3])


def test_time_up_keeps_the_steals_already_chosen():
    game = start()
    game.submit("Ben", Steal("Cai"))
    game.time_up()
    shoot(game, "Ben", "Cai", goal=True)


@pytest.mark.parametrize("missing", ["Ana", "Ben"])
def test_a_missing_penalty_choice_becomes_a_random_direction(missing):
    directions = set()
    for seed in range(40):
        game = start(seed=seed)
        choose(game, {"Ana": "Ben"})
        game.submit("Ben" if missing == "Ana" else "Ana", Aim("left"))
        game.time_up()
        [settled] = game.view("Ana").steals
        made, random_one = settled.shot, settled.dive
        if missing == "Ana":
            made, random_one = random_one, made
        assert made == "left"
        assert settled.outcome == ("save" if random_one == "left" else "goal")
        directions.add(random_one)
    assert directions == {"left", "middle", "right"}


def everything_visible(game):
    return [game.view(player) for player in game.view("Ana").squads]


def assert_rejected(game, player, action):
    before = everything_visible(game)
    with pytest.raises(InvalidAction):
        game.submit(player, action)
    assert everything_visible(game) == before


def test_invalid_steals_and_directions_are_rejected_and_change_nothing():
    game = Game.start(NAMES[:3], SAMPLE_POOL, seed=1)
    for action in (Steal("Ben"), Pass(), Aim("left")):
        assert_rejected(game, "Ana", action)  # still Claiming
    game.time_up()
    for action in (Steal("Ben"), Pass(), Aim("left")):
        assert_rejected(game, "Ana", action)  # the Reveal
    game.time_up()
    for action in (Steal("Ana"), Steal("Zed"), Aim("left"), Claim(1), Hint()):
        assert_rejected(game, "Ana", action)
    assert_rejected(game, "Zed", Steal("Ana"))
    game.submit("Ana", Steal("Ben"))
    assert_rejected(game, "Ana", Pass())  # already chose
    game.submit("Ben", Pass())
    assert_rejected(game, "Ben", Steal("Ana"))
    game.submit("Cai", Pass())
    assert_rejected(game, "Cai", Aim("left"))  # not in the Penalty
    for action in (Aim("up"), Steal("Ben"), Pass(), Hint()):
        assert_rejected(game, "Ana", action)
    game.submit("Ana", Aim("left"))
    assert_rejected(game, "Ana", Aim("right"))  # already chose


def test_steal_choices_stay_secret():
    for watcher in ("Ben", "Cai"):
        views = []
        for choice in (None, Pass(), Steal("Ben"), Steal("Cai")):
            game = start()
            if choice:
                game.submit("Ana", choice)
                assert game.view("Ana").my_steal == choice
            views.append(game.view(watcher))
        assert all(view == views[0] for view in views)


def test_only_the_thief_and_victim_see_a_penalty_and_neither_sees_the_others_direction():
    for watcher in ("Ana", "Ben", "Cai"):
        views = []
        for direction in (None, "left", "middle", "right"):
            game = start()
            choose(game, {"Ana": "Ben"})
            other = "Ana" if watcher == "Ben" else "Ben"
            if direction:
                game.submit(other, Aim(direction))
                assert game.view(other).penalty.my_direction == direction
            views.append(game.view(watcher))
        assert all(view == views[0] for view in views)
        assert (views[0].penalty is None) == (watcher == "Cai")


def test_steals_still_waiting_stay_secret_during_a_penalty():
    views = []
    for later in ({}, {"second": "first"}, {"second": "third"}):
        game = start_with_no_ties(3)
        rank = dict(zip(("first", "second", "third"), weakest_first(game)))
        choose(game, {
            rank["first"]: rank["third"], **{rank[t]: rank[v] for t, v in later.items()}
        })
        views.append([game.view(rank["first"]), game.view(rank["third"])])
    assert views[0] == views[1] == views[2]


@pytest.mark.parametrize("count", range(2, 9))
def test_every_squad_stays_legal_after_any_steals(count):
    outcomes = set()
    for seed in range(20):
        game, rng = Game.start(NAMES[:count], SAMPLE_POOL, seed), random.Random(seed)
        while game.view("Ana").step != "finished":
            if game.view("Ana").step == "steal":
                choose(game, {
                    p: rng.choice([q for q in NAMES[:count] if q != p])
                    for p in NAMES[:count] if rng.random() < 0.3
                })
            else:
                game.time_up()
            outcomes |= {s.outcome for s in game.view("Ana").steals}
        view = game.view("Ana")
        for squad in view.squads.values():
            assert len(squad) == 11
            for footballer, position in zip(squad, view.position_order):
                assert position in footballer.positions
        drafted = [f.id for squad in view.squads.values() for f in squad]
        assert len(set(drafted)) == 11 * count
    assert outcomes == {"goal", "save", "blocked"}


def test_bots_steal_the_best_pick_but_only_for_a_large_gain():
    # Even ids are worth much more than odd ones, or only a little more.
    for gain, steals_expected in ((10, True), (1, False)):
        pool = [replace(f, overall=80 + gain * (f.id % 2 == 0)) for f in SAMPLE_POOL]
        choices = []
        for seed in range(30):
            game = Game.start(NAMES[:4], pool, seed)
            to_steals(game)
            picks = last_picks(game)
            choice = choose_action(game.view("Ana"), random.Random(seed))
            could_gain = max(p.overall for p in picks.values()) > picks["Ana"].overall
            assert isinstance(choice, Steal) == (steals_expected and could_gain)
            if isinstance(choice, Steal):
                assert picks[choice.victim].overall == 90
            choices.append(type(choice))
        assert Pass in choices and (Steal in choices) == steals_expected


def test_bots_shoot_and_dive_unpredictably():
    for player in ("Ana", "Ben"):
        directions = set()
        for seed in range(30):
            game = start()
            choose(game, {"Ana": "Ben"})
            directions.add(choose_action(game.view(player), random.Random(seed)).direction)
        assert directions == {"left", "middle", "right"}
