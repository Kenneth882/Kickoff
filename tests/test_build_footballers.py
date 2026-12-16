import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))

from build_footballers import add_legends, at_peak, best_match, biggest_transfer, positions, ratings


def transfer(date, fee):
    return {"transfer_date": date, "transfer_fee": fee, "from_club_name": "A", "to_club_name": "B"}


class BuildFootballersTest(unittest.TestCase):
    def test_positions_keep_natural_first_without_repeats(self):
        self.assertEqual(positions("RM", "RW CAM CM"), ["RW", "CM"])

    def test_match_ignores_accents_and_word_order(self):
        kim, other = {"name": "Min-jae Kim"}, {"name": "Joao Silva"}
        self.assertIs(best_match(["Kim Min Jae"], [other, kim]), kim)
        self.assertIs(best_match(["João Silva"], [other, kim]), other)

    def test_no_match_when_unclear(self):
        self.assertIsNone(best_match(["Kylian Mbappé"], [{"name": "Joao Silva"}]))
        self.assertIsNone(best_match(["Joao Silva"], [{"name": "Joao Silva"}, {"name": "João Silva"}]))

    def test_biggest_transfer_skips_future_and_unknown_fees(self):
        moves = [transfer("2020-07-01", "5000000.000"), transfer("2028-07-01", "9000000.000"),
                 transfer("2021-07-01", "")]
        self.assertEqual(biggest_transfer(moves, "2026-09-12")["fee_eur"], 5000000)
        self.assertIsNone(biggest_transfer([transfer("2020-07-01", "0.000")], "2026-09-12"))

    def test_goalkeepers_use_goalkeeping_columns(self):
        row = {"position": "GK", "pace": "1"}
        row.update({f"goalkeeping_{k}": "80" for k in ["diving", "handling", "kicking", "positioning", "reflexes"]})
        self.assertNotIn("pace", ratings(row, keeper=True))
        self.assertEqual(ratings(row, keeper=True)["diving"], 80)

    def test_best_rating_wins(self):
        faces = dict.fromkeys(["pace", "shooting", "passing", "dribbling", "defending"], "70")
        ea = {**faces, "physicality": "70", "position": "ST", "overall_rating": "84"}
        fc26 = {**faces, "physic": "75", "overall": "85"}
        peak = {"overall": 94, "ratings": {}, "edition": "FIFA 18"}
        self.assertEqual(at_peak(ea, None, None)["edition"], "FC 27")
        self.assertEqual(at_peak(ea, fc26, None)["ratings"]["physicality"], 75)
        self.assertEqual(at_peak(ea, fc26, peak)["overall"], 94)

    def test_legends_join_the_pool_and_are_marked(self):
        current = {"id": 1, "name": "A", "birthdate": "2000-01-01", "overall": 80, "legend": False}
        legend = {"id": 2, "name": "B", "birthdate": "1950-01-01", "overall": 90}
        self.assertEqual([(f["id"], f["legend"]) for f in add_legends([current], [legend])], [(2, True), (1, False)])

    def test_same_person_twice_stops_the_build(self):
        current = {"id": 1, "name": "A", "birthdate": "2000-01-01", "overall": 80, "legend": False}
        with self.assertRaises(SystemExit):
            add_legends([current], [{**current, "id": 2}])


if __name__ == "__main__":
    unittest.main()
