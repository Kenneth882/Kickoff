"""Perks: Peek and Hint. Tests play through the engine's four operations."""

import random
from dataclasses import replace

import pytest

from game.bots import choose_action
from game.engine import Claim, Game, Guess, Hint, InvalidAction, Peek
from game.footballer import Transfer
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]

# Every fact known, so that any Clue or question could come up.
FULL_POOL = [
    replace(
        f, height_cm=170 + f.id % 30, caps=f.id % 90, international_goals=f.id % 25,
        peak_value_eur=f.id * 1_500_000,
        biggest_transfer=Transfer(f.id * 700_000, "Town", "Rovers", 2021),
    )
    for f in SAMPLE_POOL
]


def start(count=3, seed=1, pool=FULL_POOL):
    return Game.start(NAMES[:count], pool, seed)


def finish_round(game):
    """Let the rest of the Round run out, to the next Round's Claims or the end."""
    game.time_up()
    while game.view("Ana").step not in ("claim", "finished"):
        game.time_up()


def claim_all(game, claims):
    for player, number in claims.items():
        game.submit(player, Claim(number))


def everything_visible(game):
    return [game.view(player) for player in game.view("Ana").squads]


def assert_rejected(game, player, action):
    before = everything_visible(game)
    with pytest.raises(InvalidAction):
        game.submit(player, action)
    assert everything_visible(game) == before


def place(game, player, number):
    return game.view(player).board[number - 1]


def mystery_number(game):
    [number] = [p.number for p in game.view("Ana").board if p.clue is None]
    return number


def test_everyone_starts_with_one_peek_and_one_hint():
    game = start()
    for player in NAMES[:3]:
        assert sorted(game.view(player).my_perks) == ["hint", "peek"]


def test_peek_shows_a_different_true_clue_and_is_used_up():
    for seed in range(50):
        game = start(seed=seed)
        number = 1 + seed % 4  # some of these are the Mystery Footballer
        game.submit("Ana", Peek(number))
        shown = place(game, "Ana", number)
        [peeked] = shown.peeked
        assert shown.clue is None or peeked.fact != shown.clue.fact
        assert game.view("Ana").my_perks == ("hint",)
        assert game.view("Ana").my_claim is None  # she still has to Claim
        assert_rejected(game, "Ana", Peek(number))
        game.time_up()
        footballer = place(game, "Ana", number).footballer
        if peeked.fact in ("caps", "height", "nationality", "club"):
            facts = {"caps": footballer.caps, "height": footballer.height_cm,
                     "nationality": footballer.nationality, "club": footballer.club}
            assert peeked.value == facts[peeked.fact]


def test_peek_works_on_the_mystery_footballer():
    game = start()
    number = mystery_number(game)
    game.submit("Ana", Peek(number))
    assert place(game, "Ana", number).clue is None
    assert len(place(game, "Ana", number).peeked) == 1


def test_only_its_user_can_tell_that_a_peek_was_used():
    peeked, untouched = start(), start()
    peeked.submit("Ana", Peek(2))
    for player in ("Ben", "Cai"):
        assert peeked.view(player) == untouched.view(player)


def test_a_peek_lasts_until_the_round_ends():
    game = start()
    game.submit("Ana", Peek(2))
    game.time_up()
    assert place(game, "Ana", 2).peeked
    finish_round(game)
    assert not any(p.peeked for p in game.view("Ana").board)
    assert game.view("Ana").my_perks == ("hint",)


def test_a_peek_that_is_not_allowed_is_not_used_up():
    game = start()
    game.submit("Ana", Claim(1))
    assert_rejected(game, "Ana", Peek(2))  # already Claimed
    assert_rejected(game, "Ben", Peek(0))
    assert_rejected(game, "Ben", Peek(5))
    assert_rejected(game, "Zed", Peek(1))
    game.time_up()
    assert_rejected(game, "Ben", Peek(1))  # the Reveal


def test_a_peek_with_nothing_more_to_show_is_not_used_up():
    only_caps = [
        replace(f, club=None, nationality=None, birth_city=None, birthdate=None, height_cm=None,
                peak_value_eur=None)
        for f in SAMPLE_POOL
    ]
    game = start(pool=only_caps)
    mystery = mystery_number(game)
    for shown in game.view("Ana").board:
        assert shown.can_peek == (shown.number == mystery)
        if not shown.can_peek:
            assert_rejected(game, "Ana", Peek(shown.number))
    game.submit("Ana", Peek(mystery))
    assert not any(p.can_peek for p in game.view("Ana").board)


def test_a_contest_never_asks_what_any_of_its_players_peeked_at():
    peeked_facts = set()
    for seed in range(300):
        game = start(seed=seed)
        for player in ("Ana", "Ben"):
            game.submit(player, Peek(2))
        known = {c.fact for p in ("Ana", "Ben") for c in place(game, p, 2).peeked}
        peeked_facts |= known
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        assert game.view("Ana").contest.question.fact not in known
    assert {"height", "caps", "peak_value", "birth_year"} <= peeked_facts


CONTEST = {"Ana": 2, "Ben": 2, "Cai": 3}


def start_contest(seed=1, pool=FULL_POOL, rounds_before=0):
    """A Contest between Ana and Ben, after some Rounds where nobody acted."""
    game = start(seed=seed, pool=pool)
    for _ in range(rounds_before):
        finish_round(game)
    claim_all(game, CONTEST)
    return game


def true_answer(footballer, fact):
    """The answer from the data. Money is in millions of euros."""
    return {
        "overall": footballer.overall,
        "height": footballer.height_cm,
        "birth_year": int(footballer.birthdate[:4]),
        "caps": footballer.caps,
        "international_goals": footballer.international_goals,
        "peak_value": footballer.peak_value_eur / 1_000_000,
        "transfer_fee": footballer.biggest_transfer.fee_eur / 1_000_000,
    }[fact]


def test_hint_halves_the_range_around_the_true_answer_and_is_used_up():
    facts = set()
    for seed in range(300):
        game = start_contest(seed, rounds_before=seed % 11)  # every Position
        full = game.view("Ana").contest.question
        game.submit("Ana", Hint())
        view = game.view("Ana")
        narrowed = view.contest.question
        assert view.contest.full_question == full
        assert view.my_perks == ("peek",)
        assert view.step == "contest" and view.contest.my_guess is None  # she still has to guess
        assert full.low <= narrowed.low < narrowed.high <= full.high
        assert (narrowed.high - narrowed.low) - (full.high - full.low) / 2 in (0, 0.5)
        game.time_up()
        answer = true_answer(place(game, "Ana", 2).footballer, narrowed.fact)
        assert narrowed.low <= answer <= narrowed.high
        facts.add(narrowed.fact)
    assert len(facts) == 7


def test_the_answer_could_be_anywhere_in_a_hinted_range():
    # Otherwise guessing the middle would always win.
    places = []
    for seed in range(300):
        game = start_contest(seed, rounds_before=seed % 11)  # every Position
        game.submit("Ana", Hint())
        question = game.view("Ana").contest.question
        game.time_up()
        answer = true_answer(place(game, "Ana", 2).footballer, question.fact)
        places.append((answer - question.low) / (question.high - question.low))
    for third in range(3):
        share = sum(third / 3 <= p <= (third + 1) / 3 for p in places) / len(places)
        assert share > 0.15


def test_only_its_user_can_tell_that_a_hint_was_used():
    hinted, untouched = start_contest(), start_contest()
    hinted.submit("Ana", Hint())
    for player in ("Ben", "Cai"):
        assert hinted.view(player) == untouched.view(player)


def test_guesses_must_be_inside_your_own_range():
    for seed in range(20):
        game = start_contest(seed)
        full = game.view("Ana").contest.question
        game.submit("Ana", Hint())
        mine = game.view("Ana").contest.question
        outside = full.low if full.low < mine.low else full.high
        assert_rejected(game, "Ana", Guess(outside))
        game.submit("Ben", Guess(outside))  # his range is still the full one
        game.submit("Ana", Guess(mine.low))
        assert game.view("Ana").step == "reveal"


def test_a_hint_that_is_not_allowed_is_not_used_up():
    game = start()
    assert_rejected(game, "Ana", Hint())  # no Contest yet
    claim_all(game, CONTEST)
    assert_rejected(game, "Cai", Hint())  # not in a Contest
    assert_rejected(game, "Ana", Peek(1))
    game.submit("Ben", Guess(game.view("Ben").contest.question.low))
    assert not game.view("Ben").can_hint
    assert_rejected(game, "Ben", Hint())  # already guessed


def test_a_range_too_small_to_narrow_does_not_use_up_a_hint():
    same = [
        replace(f, overall=85 + f.id % 2, height_cm=None, birthdate=None, caps=None,
                international_goals=None, peak_value_eur=None, biggest_transfer=None)
        for f in SAMPLE_POOL
    ]
    game = start_contest(pool=same)
    assert not game.view("Ana").can_hint
    assert_rejected(game, "Ana", Hint())


def test_only_one_hint_in_each_contest():
    tried = 0
    for seed in range(40):
        game = start_contest(seed)
        finish_round(game)
        claim_all(game, CONTEST)
        for player in ("Ana", "Ben"):
            if game.view(player).my_perks.count("hint") == 2:
                game.submit(player, Hint())
                assert not game.view(player).can_hint
                assert_rejected(game, player, Hint())
                tried += 1
    assert tried


def test_only_contest_losers_earn_a_perk_and_it_is_random():
    earned = set()
    for seed in range(40):
        game = start(count=5, seed=seed)
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 2, "Dee": 3})  # and Eli never Claims
        game.time_up()
        assert game.view("Ana").step == "contest"
        game.time_up()
        contested = place(game, "Ana", 2).footballer
        for player, pick in game.view("Ana").picks.items():
            perks = game.view(player).my_perks
            if player in ("Ana", "Ben", "Cai") and pick != contested:
                assert len(perks) == 3
                earned.add(perks[-1])
            else:
                assert perks == ("peek", "hint")
    assert earned == {"peek", "hint"}


def test_nobody_holds_more_than_three_perks():
    game = start()
    while game.view("Ana").step != "finished":
        if game.view("Ana").step == "claim":
            claim_all(game, {"Ana": 1, "Ben": 1, "Cai": 1})
        game.time_up()
        for player in NAMES[:3]:
            assert 2 <= len(game.view(player).my_perks) <= 3
    assert len(game.view("Ana").my_perks) == 3


def test_bots_use_perks_and_only_ones_they_may():
    peeks = hints = 0
    for seed in range(40):
        game, rng = start(count=4, seed=seed), random.Random(seed)
        while game.view("Ana").step != "finished":
            for player in NAMES[:4]:
                while action := choose_action(game.view(player), rng):
                    game.submit(player, action)  # raises if it isn't allowed
                    peeks += isinstance(action, Peek)
                    hints += isinstance(action, Hint)
            if game.view("Ana").step in ("reveal", "matchday"):
                game.time_up()
    assert peeks > 40 and hints > 40


def test_bots_with_nothing_to_peek_at_or_no_perks_left_still_play():
    only_caps = [
        replace(f, club=None, nationality=None, birth_city=None, birthdate=None, height_cm=None,
                peak_value_eur=None)
        for f in SAMPLE_POOL
    ]
    for seed in range(20):
        game, rng = start(seed=seed, pool=only_caps), random.Random(seed)
        while game.view("Ana").step != "finished":
            for player in NAMES[:3]:
                while action := choose_action(game.view(player), rng):
                    game.submit(player, action)
            if game.view("Ana").step in ("reveal", "matchday"):
                game.time_up()


def bot_claim(game, player, rng):
    """The Bot's Claim, once it has used any Peeks it wants to."""
    while isinstance(action := choose_action(game.view(player), rng), Peek):
        game.submit(player, action)
    return action.number


def test_bots_learn_from_what_a_peek_shows():
    # Everyone is a star or a nobody, and only caps say which. The rest of the Clues don't.
    pool = [
        replace(f, club=None, birth_city=None, birthdate=None, height_cm=None,
                peak_value_eur=None, caps=120 if f.id % 2 else 2)
        for f in SAMPLE_POOL
    ]
    claimed = {120: [], 2: []}
    for seed in range(1500):
        game, rng = start(seed=seed, pool=pool), random.Random(-1 - seed)
        number = bot_claim(game, "Ana", rng)
        for shown in game.view("Ana").board:
            for clue in shown.peeked:
                if clue.fact == "caps":
                    claimed[clue.value].append(number == shown.number)
    star, nobody = (sum(claimed[caps]) / len(claimed[caps]) for caps in (120, 2))
    assert len(claimed[120]) > 30 and len(claimed[2]) > 30
    assert star > nobody + 0.3


def test_a_hint_never_makes_a_bots_guess_worse():
    better = 0
    for seed in range(300):
        game = start_contest(seed, rounds_before=seed % 11)
        without = choose_action(replace(game.view("Ana"), can_hint=False), random.Random(seed))
        game.submit("Ana", Hint())
        hinted = choose_action(replace(game.view("Ana"), can_hint=False), random.Random(seed))
        fact = game.view("Ana").contest.question.fact
        game.time_up()
        answer = true_answer(place(game, "Ana", 2).footballer, fact)
        assert abs(hinted.value - answer) <= abs(without.value - answer)
        better += abs(hinted.value - answer) < abs(without.value - answer)
    assert better > 50
