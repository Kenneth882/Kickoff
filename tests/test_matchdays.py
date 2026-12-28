"""The Tournament as Players see it. Tests play through the engine's four operations."""

from collections import Counter
from dataclasses import replace

import pytest

from game.engine import Claim, Game, InvalidAction
from game.sample_pool import SAMPLE_POOL

NAMES = ["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"]
MATCHDAYS = {2: 3, 3: 6, 4: 6, 5: 5, 6: 5, 7: 7, 8: 7}


def to_tournament(count=4, seed=1, pool=SAMPLE_POOL, **settings):
    """A Game at its first matchday, where nobody acted in the draft."""
    game = Game.start(NAMES[:count], pool, seed, **settings)
    while game.view("Ana").step != "matchday":
        assert game.view("Ana").tournament is None
        game.time_up()
    return game


def finish(game):
    while game.view("Ana").step != "finished":
        game.time_up()
    return game.view("Ana").tournament


@pytest.mark.parametrize("count", range(2, 9))
def test_matchdays_are_shown_one_at_a_time_then_the_game_ends(count):
    game = to_tournament(count)
    for number in range(1, MATCHDAYS[count] + 1):
        view = game.view("Ana")
        assert view.step == "matchday"
        # Only what has been played, so nobody can learn a result early.
        assert len(view.tournament.matchdays) == number
        assert view.tournament.total_matchdays == MATCHDAYS[count]
        assert view.tournament.winner is None
        latest = view.tournament.matchdays[-1]
        busy = [player for result in latest.results for player in result.players]
        assert sorted([*busy, *([latest.sits_out] if count % 2 else [])]) == NAMES[:count]
        game.time_up()
    assert game.view("Ana").step == "finished"
    assert len(game.view("Ana").tournament.matchdays) == MATCHDAYS[count]


def test_the_table_covers_the_matchdays_shown_so_far():
    game = to_tournament(count=5)
    while game.view("Ana").step == "matchday":
        tournament = game.view("Ana").tournament
        played = Counter(
            player for day in tournament.matchdays for r in day.results for player in r.players
        )
        assert {row.player: row.played for row in tournament.table} == {
            player: played[player] for player in NAMES[:5]
        }
        game.time_up()


@pytest.mark.parametrize("count", range(2, 9))
def test_there_is_always_one_winner_who_tops_the_table(count):
    for seed in range(20):
        tournament = finish(to_tournament(count, seed))
        assert tournament.winner == tournament.table[0].player
        assert sorted(row.player for row in tournament.table) == NAMES[:count]


def test_level_squads_are_separated_by_a_shootout_that_is_never_replayed():
    winners = Counter()
    for seed in range(300):
        tournament = finish(game := to_tournament(count=2, seed=seed))
        if tournament.shootouts:
            [shootout] = tournament.shootouts
            assert [row.player for row in tournament.table] == list(shootout)
            assert all(game.view(player).tournament == tournament for player in NAMES[:2])
            winners[tournament.winner] += 1
    assert min(winners["Ana"], winners["Ben"]) >= 3  # either can win one


def test_everyone_sees_the_same_tournament():
    game = to_tournament(count=5)
    for player in NAMES[:5]:
        assert game.view(player).tournament == game.view("Ana").tournament


def test_the_same_seed_gives_the_same_tournament():
    assert finish(to_tournament(seed=7)) == finish(to_tournament(seed=7))
    assert finish(to_tournament(seed=7)) != finish(to_tournament(seed=8))


def test_players_have_nothing_to_do_during_the_tournament():
    game = to_tournament()
    before = game.view("Ana")
    with pytest.raises(InvalidAction):
        game.submit("Ana", Claim(1))
    assert game.view("Ana") == before


def test_the_much_stronger_squad_usually_wins_unless_ratings_count_for_nothing():
    # Whoever gets the lone star in each Round ends up with a far better Squad.
    pool = [replace(f, overall=95 if f.id % 3 == 0 else 80) for f in SAMPLE_POOL]
    rates = {}
    for strength in (0, 0.1):
        best_won = []
        for seed in range(300):
            game = to_tournament(count=2, seed=seed, pool=pool, rating_strength=strength)
            totals = {p: sum(f.overall for f in s) for p, s in game.view("Ana").squads.items()}
            if abs(totals["Ana"] - totals["Ben"]) >= 45:
                best_won.append(finish(game).winner == max(totals, key=totals.get))
        assert len(best_won) > 30
        rates[strength] = sum(best_won) / len(best_won)
    assert rates[0] < 0.7 < rates[0.1] < 1
