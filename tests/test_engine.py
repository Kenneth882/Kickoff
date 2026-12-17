"""Tests play through the engine's four operations: start, submit, time_up, view."""

import random
from dataclasses import replace

import pytest

from game.bots import choose_action
from game.engine import Claim, Game, InvalidAction
from game.footballer import Footballer
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]
SPEC_ORDER = ["GK", "LB", "CB", "CB", "RB", "CDM", "CM", "CAM", "LW", "RW", "ST"]


def assert_full_legal_squads(game, players):
    squads = game.view(players[0]).squads
    assert list(squads) == players
    for squad in squads.values():
        assert len(squad) == 11
        for footballer, position in zip(squad, SPEC_ORDER):
            assert position in footballer.positions
    drafted = [f.id for squad in squads.values() for f in squad]
    assert len(set(drafted)) == len(drafted)


@pytest.mark.parametrize("count", range(2, 9))
def test_game_where_nobody_acts_still_finishes(count):
    players = NAMES[:count]
    game = Game.start(players, SAMPLE_POOL, seed=1)
    positions = []
    for _ in range(11):
        assert game.view("Ana").step == "claim"
        positions.append(game.view("Ana").position)
        game.time_up()
        assert game.view("Ana").step == "reveal"
        game.time_up()
    assert game.view("Ana").step == "finished"
    assert positions == SPEC_ORDER
    assert_full_legal_squads(game, players)


def start(count=3, seed=1, pool=SAMPLE_POOL):
    return Game.start(NAMES[:count], pool, seed)


def claim_all(game, claims):
    for player, number in claims.items():
        game.submit(player, Claim(number))


def revealed(game):
    """Board number -> Footballer, as shown at the Reveal."""
    return {place.number: place.footballer for place in game.view("Ana").board}


def picks(game):
    """Player -> Footballer, checked against the Squads they were added to."""
    view = game.view("Ana")
    assert view.picks == {player: squad[-1] for player, squad in view.squads.items()}
    return view.picks


def test_unopposed_claims_succeed_once_everyone_has_claimed():
    game = start()
    claim_all(game, {"Ana": 2, "Ben": 4})
    assert game.view("Ana").step == "claim"
    claim_all(game, {"Cai": 1})
    assert game.view("Ana").step == "reveal"
    board = revealed(game)
    assert picks(game) == {"Ana": board[2], "Ben": board[4], "Cai": board[1]}


def test_contested_footballer_goes_to_a_random_claimant_and_losers_get_leftovers():
    winners, leftovers = set(), set()
    for seed in range(30):
        game = start(seed=seed)
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        board, got = revealed(game), picks(game)
        assert got["Cai"] == board[3]
        [winner] = [p for p in ("Ana", "Ben") if got[p] == board[2]]
        loser = "Ben" if winner == "Ana" else "Ana"
        leftovers.add(next(n for n, f in board.items() if f == got[loser]))
        winners.add(winner)
    assert winners == {"Ana", "Ben"}
    assert leftovers == {1, 4}


def test_time_up_keeps_claims_made_and_gives_the_rest_leftovers():
    leftovers = set()
    for seed in range(30):
        game = start(seed=seed)
        claim_all(game, {"Ben": 3})
        game.time_up()
        board, got = revealed(game), picks(game)
        assert got["Ben"] == board[3]
        leftovers.add(next(n for n, f in board.items() if f == got["Ana"]))
    assert leftovers == {1, 2, 4}


def everything_visible(game):
    return [game.view(player) for player in game.view("Ana").squads]


def test_invalid_actions_are_rejected_and_change_nothing():
    game = start()
    game.submit("Ana", Claim(2))
    before = everything_visible(game)
    for player, action in [
        ("Ana", Claim(3)),  # already Claimed
        ("Zed", Claim(1)),  # not in the Game
        ("Ben", Claim(0)),
        ("Ben", Claim(5)),
        ("Ben", "2"),
    ]:
        with pytest.raises(InvalidAction):
            game.submit(player, action)
        assert everything_visible(game) == before

    # The rest of the Game goes exactly as if they had never been sent.
    untouched = start()
    untouched.submit("Ana", Claim(2))
    for g in (game, untouched):
        while g.view("Ana").step != "finished":
            g.time_up()
    assert everything_visible(game) == everything_visible(untouched)


def test_claims_are_rejected_outside_the_claim_step():
    game = start()
    game.time_up()
    with pytest.raises(InvalidAction):
        game.submit("Ana", Claim(1))
    while game.view("Ana").step != "finished":
        game.time_up()
    with pytest.raises(InvalidAction):
        game.submit("Ana", Claim(1))
    with pytest.raises(InvalidAction):
        game.time_up()


def test_only_players_in_the_game_have_a_view():
    with pytest.raises(InvalidAction):
        start().view("Zed")


@pytest.mark.parametrize(
    "players, pool",
    [
        (NAMES[:1], SAMPLE_POOL),
        ([*NAMES, "Ida"], SAMPLE_POOL),
        (["Ana", "Ana"], SAMPLE_POOL),
        (NAMES[:8], SAMPLE_POOL[:-1]),  # one ST short
        (NAMES[:2], [*SAMPLE_POOL, SAMPLE_POOL[0]]),
    ],
    ids=["too few", "too many", "same name", "small Pool", "same Footballer"],
)
def test_a_game_that_could_not_be_played_does_not_start(players, pool):
    with pytest.raises(ValueError):
        Game.start(players, pool, seed=1)


def test_early_boards_leave_enough_footballers_for_scarcer_positions():
    # The only three STs can also play GK, the first Position drafted.
    pool = [f for f in SAMPLE_POOL if "ST" not in f.positions]
    pool += [Footballer(900 + i, f"Both {i}", 85, ("GK", "ST")) for i in range(3)]
    for seed in range(30):
        game = start(count=2, seed=seed, pool=pool)
        while game.view("Ana").step != "finished":
            game.time_up()
        assert_full_legal_squads(game, NAMES[:2])


@pytest.mark.parametrize("count", range(2, 9))
def test_boards_have_one_spare_and_never_repeat_a_footballer(count):
    game = start(count)
    seen = []
    for _ in SPEC_ORDER:
        assert [place.number for place in game.view("Ana").board] == list(range(1, count + 2))
        game.time_up()
        seen += [f.id for f in revealed(game).values()]
        game.time_up()
    assert len(seen) == len(set(seen)) == 11 * (count + 1)


def test_views_hide_the_board_and_other_claims_until_the_reveal():
    game = start(count=4)
    for _ in SPEC_ORDER:
        for claims_made in range(4):
            for player in NAMES[:4]:
                view = game.view(player)
                assert all(place.footballer is None for place in view.board)
                has_claimed = NAMES.index(player) < claims_made
                assert view.my_claim == (2 if has_claimed else None)
            game.submit(NAMES[claims_made], Claim(2))
        assert all(place.footballer for place in game.view("Ana").board)
        game.time_up()


def test_a_view_is_the_same_whatever_the_others_claimed():
    views = []
    for number in (1, 2, 3, 4):
        game = start()
        claim_all(game, {"Ben": number, "Cai": 5 - number})
        views.append(game.view("Ana"))
    assert all(view == views[0] for view in views)


def test_no_view_depends_on_who_is_on_the_board_before_the_reveal():
    # Two Pools that differ only in what must stay hidden. If a view gave away
    # any of it, in any field, the two Games would look different.
    others = [Footballer(f.id + 1000, f"Other {f.name}", f.overall + 5, f.positions) for f in SAMPLE_POOL]
    games = [start(), start(pool=others)]
    for round_number in range(1, 12):
        for next_to_claim in NAMES[:3]:
            for player in NAMES[:3]:
                views = [game.view(player) for game in games]
                # Squads from earlier Rounds are public, so only check their size.
                for view in views:
                    assert {len(squad) for squad in view.squads.values()} == {round_number - 1}
                hidden = [replace(view, squads={}) for view in views]
                assert hidden[0] == hidden[1]
            for game in games:
                game.submit(next_to_claim, Claim(2))
        for game in games:
            game.time_up()


def play_fixed_claims(seed):
    """A five-Player Game with the same Claims every time, some of them contested."""
    game = start(count=5, seed=seed)
    while game.view("Ana").step != "finished":
        claim_all(game, {"Ana": 1, "Ben": 1, "Cai": 3})
        game.time_up()
        game.time_up()
    return game.view("Ana")


def test_same_seed_and_actions_give_the_same_game():
    assert play_fixed_claims(seed=7) == play_fixed_claims(seed=7)
    assert play_fixed_claims(seed=7) != play_fixed_claims(seed=8)


@pytest.mark.parametrize("count", range(2, 9))
def test_bots_play_whole_games_from_their_views_alone(count):
    for seed in range(20):
        game, rng = start(count, seed), random.Random(seed)
        while game.view("Ana").step != "finished":
            for player in NAMES[:count]:
                action = choose_action(game.view(player), rng)
                assert action is not None
                game.submit(player, action)
            assert game.view("Ana").step == "reveal"
            assert choose_action(game.view("Ana"), rng) is None
            game.time_up()
        assert_full_legal_squads(game, NAMES[:count])
