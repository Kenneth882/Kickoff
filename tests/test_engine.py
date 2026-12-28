"""Tests play through the engine's four operations: start, submit, time_up, view."""

import random
from dataclasses import replace

import pytest

from game.bots import choose_action
from game.engine import Claim, Game, Hint, InvalidAction, Peek
from game.footballer import Footballer, Transfer
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]
PERK_USES = (Peek, Hint)
SPEC_ORDER = ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "RW", "ST"]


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
        assert game.view("Ana").step == "steal"
        game.time_up()
    while game.view("Ana").step == "matchday":
        game.time_up()
    assert game.view("Ana").step == "finished"
    assert positions == SPEC_ORDER
    assert_full_legal_squads(game, players)


def start(count=3, seed=1, pool=SAMPLE_POOL):
    return Game.start(NAMES[:count], pool, seed)


def claim_all(game, claims):
    for player, number in claims.items():
        game.submit(player, Claim(number))


def to_reveal(game):
    """Let any Contests run out, so the Round moves on to the Reveal."""
    if game.view("Ana").step == "contest":
        game.time_up()
    assert game.view("Ana").step == "reveal"


def finish_round(game):
    """Let the rest of the Round run out, to the next Round's Claims or the end."""
    game.time_up()
    while game.view("Ana").step not in ("claim", "finished"):
        game.time_up()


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


def test_contested_footballer_goes_to_one_claimant_and_losers_get_leftovers():
    leftovers = set()
    for seed in range(30):
        game = start(seed=seed)
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        to_reveal(game)
        board, got = revealed(game), picks(game)
        assert got["Cai"] == board[3]
        [winner] = [p for p in ("Ana", "Ben") if got[p] == board[2]]
        loser = "Ben" if winner == "Ana" else "Ana"
        leftovers.add(next(n for n, f in board.items() if f == got[loser]))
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
        (NAMES[:2], [*SAMPLE_POOL, Footballer(900, "Nobody", 85, ("ST",))]),
    ],
    ids=["too few", "too many", "same name", "small Pool", "same Footballer", "no facts"],
)
def test_a_game_that_could_not_be_played_does_not_start(players, pool):
    with pytest.raises(ValueError):
        Game.start(players, pool, seed=1)


def test_early_boards_leave_enough_footballers_for_scarcer_positions():
    # The only three STs can also play GK, the first Position drafted.
    pool = [f for f in SAMPLE_POOL if "ST" not in f.positions]
    pool += [
        Footballer(900 + i, f"Both {i}", 85, ("GK", "ST"), nationality="Spain") for i in range(3)
    ]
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
        finish_round(game)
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
        assert not any(place.footballer for place in game.view("Ana").board)  # the Contest
        to_reveal(game)
        assert all(place.footballer for place in game.view("Ana").board)
        finish_round(game)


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
    # The facts Clues are built from stay the same, so the Clues must too.
    others = [
        replace(f, id=f.id + 1000, name=f"Other {f.name}", overall=f.overall + 5)
        for f in SAMPLE_POOL
    ]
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
            finish_round(game)


def play_fixed_claims(seed):
    """A five-Player Game with the same Claims every time, some of them contested."""
    game = start(count=5, seed=seed)
    while game.view("Ana").step != "finished":
        claim_all(game, {"Ana": 1, "Ben": 1, "Cai": 3})
        finish_round(game)
    return game.view("Ana")


def test_same_seed_and_actions_give_the_same_game():
    assert play_fixed_claims(seed=7) == play_fixed_claims(seed=7)
    assert play_fixed_claims(seed=7) != play_fixed_claims(seed=8)


@pytest.mark.parametrize("count", range(2, 9))
def test_bots_play_whole_games_from_their_views_alone(count):
    for seed in range(20):
        game, rng = start(count, seed), random.Random(seed)
        while game.view("Ana").step != "finished":
            views = [game.view(player) for player in NAMES[:count]]
            needed = [
                v.player for v in views
                if v.step == "claim" or v.contest or v.penalty
                or (v.step == "steal" and v.has_steal)
            ]
            for view in views:
                if view.player not in needed:
                    assert choose_action(view, rng) is None
            for player in needed:
                while isinstance(action := choose_action(game.view(player), rng), PERK_USES):
                    game.submit(player, action)
                assert action
                game.submit(player, action)
            # These need nobody. Every other step ends once the needed have acted.
            assert bool(needed) == (views[0].step not in ("reveal", "matchday"))
            if not needed:
                game.time_up()
        assert_full_legal_squads(game, NAMES[:count])
        assert game.view("Ana").tournament.winner in NAMES[:count]


def play_boards(count=3, seed=1, pool=SAMPLE_POOL):
    """Let a Game run, giving for each Round the view before the Reveal and the Board after it."""
    game = start(count, seed, pool)
    while game.view("Ana").step != "finished":
        before = game.view("Ana")
        game.time_up()
        yield before, revealed(game)
        finish_round(game)


@pytest.mark.parametrize("count", range(2, 9))
def test_every_board_has_one_mystery_footballer_and_a_clue_for_everyone_else(count):
    mystery_numbers = set()
    for seed in range(20):
        for view, _ in play_boards(count, seed):
            [mystery] = [place.number for place in view.board if place.clue is None]
            mystery_numbers.add(mystery)
            assert all(place.clue.text for place in view.board if place.number != mystery)
    assert mystery_numbers == set(range(1, count + 2))


def test_all_players_see_the_same_clues_and_they_stay_at_the_reveal():
    game = start(count=4)
    while game.view("Ana").step != "finished":
        clues = [place.clue for place in game.view("Ana").board]
        for _ in ("claim", "reveal", "steal"):
            for player in NAMES[:4]:
                assert [place.clue for place in game.view(player).board] == clues
            game.time_up()


FACTS = {
    "club": "Rovers", "nationality": "Spain", "birth_city": "Vigo", "birthdate": "1998-03-24",
    "height_cm": 181, "caps": 27, "international_goals": 6, "peak_value_eur": 14_000_000,
    "biggest_transfer": Transfer(57_700_000, "Town", "Rovers", 2021),
    "ratings": {"pace": 80, "shooting": 91, "passing": 70}, "legend": False,
}
UNKNOWN = {**dict.fromkeys(FACTS), "ratings": {}, "legend": False}


def clues_seen(facts):
    """Every Clue text shown at outfield Positions, and at GK, when everyone has these facts."""
    pool = [replace(f, **facts) for f in SAMPLE_POOL]
    outfield, goalkeeper = set(), set()
    for seed in range(30):
        for view, _ in play_boards(seed=seed, pool=pool):
            texts = {place.clue.text for place in view.board if place.clue}
            (goalkeeper if view.position == "GK" else outfield).update(texts)
    return outfield, goalkeeper


def test_clues_state_the_facts_in_the_data():
    outfield, _ = clues_seen(FACTS)
    assert outfield == {
        "Plays for Rovers",
        "Nationality: Spain",
        "Biggest transfer: €57.7m to Rovers",
        "Peak market value: €14m",
        "International caps: 27",
        "International goals: 6",
        "Birthplace: Vigo",
        "Year of birth: 1998",
        "Height: 181 cm",
        "Strongest skill: shooting",
    }


def test_a_missing_fact_never_gets_a_clue():
    for known, text in [("caps", "International caps: 27"), ("birth_city", "Birthplace: Vigo")]:
        outfield, goalkeeper = clues_seen({**UNKNOWN, known: FACTS[known]})
        assert outfield == goalkeeper == {text}


def test_zero_is_a_known_fact():
    outfield, _ = clues_seen({**UNKNOWN, "caps": 0})
    #checks if international caps is zero, it should still be a clue or if it is unknown, it should not be a clue
    assert outfield == {"International caps: 0"}


def test_goalkeepers_get_clues_about_goalkeeping_and_not_goals():
    _, goalkeeper = clues_seen({**FACTS, "ratings": {"diving": 80, "handling": 85, "reflexes": 91}})
    assert "Strongest skill: reflexes" in goalkeeper
    assert not any("goals" in text for text in goalkeeper)


def test_two_equally_strong_skills_give_no_clue():
    outfield, _ = clues_seen({**UNKNOWN, "caps": 27, "ratings": {"pace": 91, "shooting": 91}})
    assert outfield == {"International caps: 27"}


def test_a_legend_played_for_his_club():
    outfield, _ = clues_seen({**UNKNOWN, "club": "Rovers", "legend": True})
    assert outfield == {"Played for Rovers"}


def test_no_clue_contains_the_footballers_name():
    facts = {**UNKNOWN, "name": "José Vigo", "nationality": "Spain", "club": "San Jose",
             "birth_city": "Vigo"}
    outfield, goalkeeper = clues_seen(facts)
    assert outfield == goalkeeper == {"Nationality: Spain"}


# The ones a casual fan can read. The others need more knowledge.
EASIER = ("Plays for", "Nationality", "Biggest transfer", "Peak market value")


@pytest.mark.parametrize("count", range(2, 9))
def test_every_board_mixes_easier_and_harder_clues(count):
    pool = [replace(f, **FACTS) for f in SAMPLE_POOL]
    for seed in range(20):
        for view, _ in play_boards(count, seed, pool):
            easier = [place.clue.text.startswith(EASIER) for place in view.board if place.clue]
            assert abs(easier.count(True) - easier.count(False)) <= 1


def bot_claim(game, player, rng):
    """The number a Bot Claims, once it has used any Peeks it wants to."""
    while isinstance(action := choose_action(game.view(player), rng), Peek):
        game.submit(player, action)
    return action.number


def test_bots_usually_claim_the_most_promising_clue_but_not_always():
    claims = []
    # Everyone is a star or a nobody, and the Clue says which.
    pool = [replace(f, **{**UNKNOWN, "caps": 120 if f.id % 3 == 0 else 2}) for f in SAMPLE_POOL]
    for seed in range(1000):
        game = start(seed=seed, pool=pool)
        view = game.view("Ana")
        caps = {p.number: p.clue.value for p in view.board if p.clue}
        # Only Boards with one promising Clue, so the rate is the Bot's and not the Board's.
        if list(caps.values()).count(120) == 1 and 2 in caps.values():
            # The Bot's own seed: sharing the Game's would tie its judgement to the deal.
            claims.append(caps.get(bot_claim(game, "Ana", random.Random(-1 - seed))))
    assert 0.6 < claims.count(120) / len(claims) < 0.95


def test_bots_sometimes_gamble_on_the_mystery_footballer():
    gambles = 0
    for seed in range(300):
        game = start(seed=seed)
        number = bot_claim(game, "Ana", random.Random(seed))
        gambles += game.view("Ana").board[number - 1].clue is None
    assert 10 < gambles < 150
