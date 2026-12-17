"""Tests run the whole build on tiny made-up files, in the format of the real ones."""

import csv
import json

import pytest

from data.build_footballers import build, main
from data.pool import load_pool
from game.engine import Game

FACES = ["pace", "shooting", "passing", "dribbling", "defending"]
KEEPING = [f"goalkeeping_{k}" for k in ["diving", "handling", "kicking", "positioning", "reflexes"]]


def fc27(id, first, last, **changes):
    return {
        "player_id": id, "common_name": "", "first_name": first, "last_name": last,
        "overall_rating": 85, "position": "ST", "alternate_positions": "", "club": "Rovers",
        "league": "First", "nationality": "Holland", "gender": "Men's Football",
        "preferred_foot": "Left", "birthdate": "2000-09-12", "snapshot_date": "2026-09-12",
        **dict.fromkeys(FACES + ["physicality"], 70), **dict.fromkeys(KEEPING, 10), **changes,
    }


def fc26(id, name, **changes):
    return {
        "player_id": id, "long_name": name, "overall": 80, "international_reputation": 4,
        **dict.fromkeys(FACES + ["physic"], 60), **dict.fromkeys(KEEPING, 10), **changes,
    }


def transfermarkt(id, name, born="2000-09-12"):
    return {
        "player_id": id, "name": name, "date_of_birth": f"{born} 00:00:00",
        "city_of_birth": "Delft ", "country_of_birth": "Netherlands", "height_in_cm": 180,
        "international_caps": "", "international_goals": "", "highest_market_value_in_eur": 5000000,
    }


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def sources(tmp_path):
    """Where the build reads from: three men worth drafting, and two rows to leave out."""
    write_csv(tmp_path / "players.csv", [
        fc27(1, "Ada", "Stone", gender="Women's Football"),
        fc27(2, "Bo", "Reed", overall_rating=79),
        fc27(3, "Carlos", "Pinto Lima", common_name="Carlinhos", alternate_positions="RM CAM"),
        fc27(4, "Dirk", "Vos", birthdate="2000-09-13", overall_rating=80),
        fc27(5, "Egon", "Kees", position="GK", pace=99, goalkeeping_diving=88),
    ])
    write_csv(tmp_path / "FC26_20250921.csv", [fc26(3, "Carlos Pinto Lima"), fc26(5, "Egon Kees")])
    write_csv(tmp_path / "transfermrkrplayers.csv", [
        transfermarkt(30, "Carlos Pinto Lima"),
        transfermarkt(40, "Dirk Vos", born="2000-09-13"),
        transfermarkt(50, "Egon Kees"),
    ])
    write_csv(tmp_path / "transfers.csv", [{
        "player_id": 30, "transfer_date": "2022-07-01", "from_club_name": "Town",
        "to_club_name": "Rovers", "transfer_fee": "7000000.000",
    }])
    (tmp_path / "peaks.json").write_text("[]")
    (tmp_path / "legends.json").write_text("[]")
    return {
        "raw": tmp_path, "peaks_file": tmp_path / "peaks.json", "legends_file": tmp_path / "legends.json"
    }


def test_build_turns_raw_files_into_the_pool(sources):
    pool = {f["name"]: f for f in build(**sources)}

    assert set(pool) == {"Carlinhos", "Dirk Vos", "Egon Kees"}  # men rated 80 and up
    assert pool["Carlinhos"]["positions"] == ["ST", "RW", "CM"]
    assert pool["Egon Kees"]["ratings"]["diving"] == 88
    assert pool["Carlinhos"]["fame"] == 4
    assert pool["Dirk Vos"]["fame"] == 1  # not in FC 26, so the lowest


def test_ages_are_worked_out_from_the_snapshot_date(sources):
    pool = {f["name"]: f for f in build(**sources)}
    assert pool["Carlinhos"]["age"] == 26  # birthday on the snapshot date
    assert pool["Dirk Vos"]["age"] == 25  # birthday the day after


def made_up_legends(per_position):
    """Enough Footballers to fill a Pool, in the format of legends.json."""
    return [
        {
            "id": 1000 * n + i, "name": f"{position} Number{i}", "overall": 90,
            "positions": [position], "ratings": {"pace": 80}, "club": "Rovers", "league": "First",
            "nationality": "Spain", "birthdate": "1950-01-01", "birth_city": "Vigo",
            "birth_country": "Spain", "height_cm": 180, "foot": "left", "fame": 5, "caps": None,
            "international_goals": None, "peak_value_eur": None, "biggest_transfer": None,
            "peak_edition": None,
        }
        for n, (position, count) in enumerate(per_position.items(), start=1)
        for i in range(count)
    ]


# Nine for each Round of an 8-Player Game. GK, ST, RW and CM count the men in the raw files too.
JUST_ENOUGH = {"GK": 8, "LB": 9, "CB": 18, "RB": 9, "CM": 26, "LW": 9, "RW": 8, "ST": 7}


def test_the_build_reports_how_many_footballers_each_position_has(sources, tmp_path, capsys):
    sources["legends_file"].write_text(json.dumps(made_up_legends(JUST_ENOUGH)))
    main(**sources, output=tmp_path / "pool.json")
    report = capsys.readouterr().out.splitlines()
    assert "  GK: 9 (needs 9)" in report
    assert "  CM: 27 (needs 27)" in report


def test_the_build_fails_if_a_position_has_too_few_for_8_players(sources, tmp_path):
    sources["legends_file"].write_text(json.dumps(made_up_legends({**JUST_ENOUGH, "CB": 17})))
    with pytest.raises(SystemExit, match="Too few Footballers for 8 Players: CB"):
        main(**sources, output=tmp_path / "pool.json")
    assert not (tmp_path / "pool.json").exists()


def test_a_game_is_drafted_from_the_built_pool(sources, tmp_path):
    # Carlinhos can only be on one Board, so the Positions he shares need one to spare.
    enough = {**JUST_ENOUGH, "CM": 27, "RW": 9, "ST": 8}
    sources["legends_file"].write_text(json.dumps(made_up_legends(enough)))
    main(**sources, output=tmp_path / "pool.json")
    pool = load_pool(tmp_path / "pool.json")

    game = Game.start(["Ana", "Ben", "Cai", "Dee", "Eli", "Fay", "Gus", "Hal"], pool, seed=1)
    game.time_up()
    revealed = [place.footballer for place in game.view("Ana").board]
    assert "Egon Kees" in [f.name for f in revealed]  # all nine goalkeepers are on this Board


def test_the_facts_for_clues_reach_the_game(sources, tmp_path):
    sources["legends_file"].write_text(json.dumps(made_up_legends(JUST_ENOUGH)))
    main(**sources, output=tmp_path / "pool.json")
    pool = {f.name: f for f in load_pool(tmp_path / "pool.json")}

    carlinhos = pool["Carlinhos"]
    assert carlinhos.positions == ("ST", "RW", "CM")
    assert (carlinhos.nationality, carlinhos.birth_city, carlinhos.age) == ("Netherlands", "Delft", 26)
    assert carlinhos.caps is None  # unknown, not zero
    assert carlinhos.biggest_transfer.fee_eur == 7000000
    assert carlinhos.biggest_transfer.from_club == "Town"
    assert pool["Dirk Vos"].biggest_transfer is None
    assert pool["GK Number0"].legend
