"""Closest Guess settles Contests. Tests play through the engine's four operations."""

import random
from dataclasses import replace

import pytest

from game.bots import choose_action
from game.engine import Claim, Game, Guess, InvalidAction
from game.footballer import Transfer
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]


def start(count=3, seed=1, pool=SAMPLE_POOL):
    return Game.start(NAMES[:count], pool, seed)


def finish_round(game):
    """Let the rest of the Round run out, to the next Round's Claims or the end."""
    game.time_up()
    while game.view("Ana").step not in ("claim", "finished"):
        game.time_up()


def claim_all(game, claims):
    for player, number in claims.items():
        game.submit(player, Claim(number))


def test_a_contested_claim_starts_a_contest_for_its_claimants_only():
    game = start()
    claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
    for player in ("Ana", "Ben"):
        view = game.view(player)
        assert view.step == "contest"
        assert view.contest.number == 2
        assert view.contest.players == ("Ana", "Ben")
        assert view.contest.my_guess is None
        assert all(place.footballer is None for place in view.board)
    assert game.view("Cai").step == "contest"
    assert game.view("Cai").contest is None


def true_answer(footballer, fact):
    """The answer to a question about this fact, from the data. Money is in millions of euros."""
    return {
        "overall": footballer.overall,
        "height": footballer.height_cm,
        "birth_year": int(footballer.birthdate[:4]) if footballer.birthdate else None,
        "caps": footballer.caps,
        "international_goals": footballer.international_goals,
        "peak_value": footballer.peak_value_eur and footballer.peak_value_eur / 1_000_000,
        "transfer_fee": footballer.biggest_transfer
        and footballer.biggest_transfer.fee_eur / 1_000_000,
    }[fact]


def contest_answer(seed, claims, number, count=3):
    """Play the Round once with nobody guessing, to learn the true answer in that Contest."""
    game = start(count, seed)
    claim_all(game, claims)
    fact = game.view(next(p for p, n in claims.items() if n == number)).contest.question.fact
    game.time_up()
    return true_answer(game.view("Ana").board[number - 1].footballer, fact)


def pick_of(game, player):
    return game.view("Ana").picks[player]


def contested(game, number):
    return game.view("Ana").board[number - 1].footballer


def test_the_closest_guess_wins_once_everyone_has_guessed():
    claims = {"Ana": 2, "Ben": 2, "Cai": 3}
    for seed in range(20):
        answer = contest_answer(seed, claims, 2)
        for close, far in [("Ana", "Ben"), ("Ben", "Ana")]:
            game = start(seed=seed)
            claim_all(game, claims)
            question = game.view("Ana").contest.question
            farthest = max(question.low, question.high, key=lambda end: abs(end - answer))
            game.submit(far, Guess(farthest))
            assert game.view("Ana").step == "contest"
            game.submit(close, Guess(round(answer)))
            assert game.view("Ana").step == "reveal"
            assert pick_of(game, close) == contested(game, 2)
            assert pick_of(game, far) != contested(game, 2)


def test_the_earlier_of_two_equally_close_guesses_wins():
    claims = {"Ana": 2, "Ben": 2, "Cai": 3}
    for seed in range(20):
        for first, second in [("Ana", "Ben"), ("Ben", "Ana")]:
            game = start(seed=seed)
            claim_all(game, claims)
            question = game.view("Ana").contest.question
            game.submit(first, Guess(question.low))
            game.submit(second, Guess(question.low))
            assert pick_of(game, first) == contested(game, 2)


def test_a_player_who_does_not_answer_ranks_last():
    for seed in range(20):
        game = start(seed=seed)
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        game.submit("Ben", Guess(game.view("Ben").contest.question.high))
        game.time_up()
        assert game.view("Ana").step == "reveal"
        assert pick_of(game, "Ben") == contested(game, 2)


def test_if_nobody_answers_one_of_them_still_wins():
    winners = set()
    for seed in range(30):
        game = start(seed=seed)
        claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        game.time_up()
        [winner] = [p for p in ("Ana", "Ben") if pick_of(game, p) == contested(game, 2)]
        winners.add(winner)
    assert winners == {"Ana", "Ben"}


# Every fact known, so that any question could be asked.
FULL_POOL = [
    replace(
        f, height_cm=170 + f.id % 30, caps=f.id % 90, international_goals=f.id % 25,
        peak_value_eur=f.id * 1_500_000,
        biggest_transfer=Transfer(f.id * 700_000, "Town", "Rovers", 2021),
    )
    for f in SAMPLE_POOL
]


def test_questions_avoid_the_clue_and_the_answer_is_inside_the_range():
    facts_asked = set()
    for seed in range(100):
        game = start(seed=seed, pool=FULL_POOL)
        while game.view("Ana").step != "finished":
            claim_all(game, {"Ana": 1, "Ben": 1, "Cai": 1})
            view = game.view("Ana")
            question, clue = view.contest.question, view.board[0].clue
            game.time_up()
            answer = true_answer(game.view("Ana").board[0].footballer, question.fact)
            assert clue is None or clue.fact != question.fact
            assert question.low <= answer <= question.high
            facts_asked.add(question.fact)
            finish_round(game)
    assert facts_asked == {
        "overall", "height", "birth_year", "caps", "international_goals", "peak_value",
        "transfer_fee",
    }


def everything_visible(game):
    return [game.view(player) for player in game.view("Ana").squads]


def test_invalid_guesses_are_rejected_and_change_nothing():
    game = start()
    claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
    question = game.view("Ana").contest.question
    game.submit("Ana", Guess(question.low))
    before = everything_visible(game)
    for player, action in [
        ("Ana", Guess(question.low)),  # already guessed
        ("Cai", Guess(question.low)),  # not in a Contest
        ("Ben", Guess(question.low - 1)),
        ("Ben", Guess(question.high + 1)),
        ("Ben", Claim(2)),
        ("Zed", Guess(question.low)),
    ]:
        with pytest.raises(InvalidAction):
            game.submit(player, action)
        assert everything_visible(game) == before


def test_guesses_are_rejected_outside_a_contest():
    game = start()
    with pytest.raises(InvalidAction):
        game.submit("Ana", Guess(85))
    claim_all(game, {"Ana": 1, "Ben": 2, "Cai": 3})
    assert game.view("Ana").step == "reveal"
    with pytest.raises(InvalidAction):
        game.submit("Ana", Guess(85))


def test_guesses_stay_secret_until_the_contest_is_settled():
    for player in ("Ana", "Cai"):
        views = []
        for ben_guesses in (None, "low", "high"):
            game = start()
            claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
            question = game.view("Ben").contest.question
            if ben_guesses:
                game.submit("Ben", Guess(getattr(question, ben_guesses)))
            views.append(game.view(player))
        assert views[0] == views[1] == views[2]


def test_no_contest_view_depends_on_who_the_footballer_is():
    # Two Pools that differ only in the names and ids that must stay hidden.
    others = [replace(f, id=f.id + 1000, name=f"Other {f.name}") for f in FULL_POOL]
    for seed in range(20):
        games = [start(seed=seed, pool=FULL_POOL), start(seed=seed, pool=others)]
        for game in games:
            claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        for player in ("Ana", "Ben", "Cai"):
            views = [replace(game.view(player), squads={}) for game in games]
            assert views[0] == views[1]



def test_no_question_depends_on_the_contested_footballers_answer():
    # Each fact moves one place along the Pool, so every answer is someone else's
    # but each fact's lowest and highest stay the same. A range built around the
    # contested Footballer's own answer would differ between the two Games.
    fields = ("height_cm", "birthdate", "caps", "international_goals", "peak_value_eur",
              "biggest_transfer")
    moved = [
        replace(f, **{field: getattr(FULL_POOL[i - 1], field) for field in fields})
        for i, f in enumerate(FULL_POOL)
    ]
    for seed in range(30):
        games = [start(seed=seed, pool=FULL_POOL), start(seed=seed, pool=moved)]
        for game in games:
            claim_all(game, {"Ana": 2, "Ben": 2, "Cai": 3})
        assert games[0].view("Ana").contest == games[1].view("Ana").contest

def test_contests_in_one_round_run_at_the_same_time():
    game = start(count=5)
    claim_all(game, {"Ana": 1, "Ben": 1, "Cai": 2, "Dee": 2, "Eli": 3})
    assert game.view("Ana").contest.players == ("Ana", "Ben")
    assert game.view("Cai").contest.players == ("Cai", "Dee")
    assert game.view("Eli").contest is None
    # Equal guesses everywhere, so the earlier guesser in each Contest wins it.
    for player in ("Cai", "Dee", "Ana", "Ben"):
        assert game.view("Eli").step == "contest"
        game.submit(player, Guess(game.view(player).contest.question.low))
    assert game.view("Eli").step == "reveal"
    assert pick_of(game, "Ana") == contested(game, 1)
    assert pick_of(game, "Cai") == contested(game, 2)


def test_bots_guess_well_enough_to_win_some_contests_and_lose_others():
    bot_wins, contests = 0, 0
    for seed in range(200):
        claims = {"Ana": 2, "Ben": 2, "Cai": 3}
        answer = contest_answer(seed, claims, 2)
        game = start(seed=seed)
        claim_all(game, claims)
        question = game.view("Ana").contest.question
        # Ben knows roughly: off by a third of the range, the side where there's room.
        off = (question.high - question.low) // 3
        ben = round(answer) + off if answer + off <= question.high else round(answer) - off
        game.submit("Ben", Guess(ben))
        rng = random.Random(seed)
        while game.view("Ana").step == "contest":  # it may use a Hint first
            game.submit("Ana", choose_action(game.view("Ana"), rng))
        bot_wins += pick_of(game, "Ana") == contested(game, 2)
        contests += 1
    # Loose, because Bots expect answers spread like the real Pool's, not this made-up one's.
    assert 0.1 < bot_wins / contests < 0.9
