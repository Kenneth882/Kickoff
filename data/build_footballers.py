"""Build data/footballers.json, the Pool, from three Kaggle datasets
and two hand-written files: legends.json (Footballers not in FC 27) and
peaks.json (better ratings from earlier games for those who are).

Run from the project folder: uv run python -m data.build_footballers
Expects the raw CSV files in datasets/ (see the README).
"""

import csv
import difflib
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from game.engine import MAX_PLAYERS, POSITION_ORDER
from game.footballer import LOWEST_FAME

DATA = Path(__file__).resolve().parent
RAW = DATA.parent / "datasets"
PEAKS = DATA / "peaks.json"
LEGENDS = DATA / "legends.json"
OUTPUT = DATA / "footballers.json"

FC27_PLAYERS = "players.csv"
FC26_PLAYERS = "FC26_20250921.csv"
TRANSFERMARKT_PLAYERS = "transfermrkrplayers.csv"
TRANSFERMARKT_TRANSFERS = "transfers.csv"

MIN_OVERALL = 80
MIN_NAME_SCORE = 0.6

# EA's position labels -> the positions of our 4-3-3.
POSITIONS = {
    "GK": "GK",
    "LB": "LB", "LWB": "LB",
    "CB": "CB",
    "RB": "RB", "RWB": "RB",
    "CDM": "CM", "CM": "CM", "CAM": "CM",
    "LM": "LW", "LW": "LW",
    "RM": "RW", "RW": "RW",
    "CF": "ST", "ST": "ST",
}

# The sources spell some countries differently; these are the names we show.
COUNTRIES = {
    "Holland": "Netherlands",
    "Türkiye": "Turkey",
    "Korea Republic": "South Korea",
    "Korea, South": "South Korea",
    "Côte d'Ivoire": "Ivory Coast",
    "Cote d'Ivoire": "Ivory Coast",
    "Congo DR": "DR Congo",
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",
    "Republic of Ireland": "Ireland",
    "The Gambia": "Gambia",
    # Birth countries that no longer exist.
    "Jugoslawien (SFR)": "Yugoslavia",
    "Yugoslavia (Republic)": "Yugoslavia",
    "UdSSR": "Soviet Union",
    "CSSR": "Czechoslovakia",
}

# EA has no licence for these clubs, so it invents names for them.
CLUBS = {
    "Milano FC": "AC Milan",
    "Lombardia FC": "Inter",
    "Latium": "Lazio",
    "Bergamo Calcio": "Atalanta",
}

OUTFIELD_RATINGS = ["pace", "shooting", "passing", "dribbling", "defending", "physicality"]
# In the FC 27 file a goalkeeper's six main stats mean other things, so use these.
KEEPER_RATINGS = ["diving", "handling", "kicking", "positioning", "reflexes"]

# Letters that Unicode does not split into a base letter and an accent.
PLAIN_LETTERS = str.maketrans(
    {"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i", "ß": "ss", "æ": "ae"}
)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def country(name):
    return COUNTRIES.get(name, name)


def number(text):
    """'35000000.000' -> 35000000, and blank -> None."""
    return int(float(text)) if text else None


def age(birthdate, as_of):
    """Full years between two dates like 2000-09-12."""
    had_birthday = as_of[5:] >= birthdate[5:]
    return int(as_of[:4]) - int(birthdate[:4]) - (not had_birthday)


def positions(primary, alternates):
    """Our positions for a Footballer, natural one first, without repeats."""
    return list(dict.fromkeys(POSITIONS[p] for p in [primary, *alternates.split()]))


def name_words(name):
    decomposed = unicodedata.normalize("NFKD", name.translate(PLAIN_LETTERS))
    letters = "".join(c for c in decomposed if not unicodedata.combining(c))
    return set("".join(c if c.isalnum() else " " for c in letters).lower().split())


def name_score(a, b):
    """How alike two names are, 0 to 1, ignoring accents and word order."""
    a, b = name_words(a), name_words(b)
    if not a or not b:
        return 0
    shared = len(a & b) / min(len(a), len(b))
    spelling = difflib.SequenceMatcher(None, " ".join(sorted(a)), " ".join(sorted(b))).ratio()
    return max(shared, spelling)


def best_match(names, candidates):
    """The candidate row whose name fits best, or None if unclear."""
    scored = sorted(
        ((max(name_score(n, c["name"]) for n in names), c) for c in candidates),
        key=lambda pair: pair[0],
        reverse=True,
    )
    if not scored or scored[0][0] < MIN_NAME_SCORE:
        return None
    if len(scored) > 1 and scored[1][0] == scored[0][0]:
        return None
    return scored[0][1]


def biggest_transfer(transfers, as_of):
    """The most expensive completed move, or None if no fee is known."""
    paid = [
        t for t in transfers
        if t["transfer_date"] <= as_of and (number(t["transfer_fee"]) or 0) > 0
    ]
    if not paid:
        return None
    t = max(paid, key=lambda t: number(t["transfer_fee"]))
    return {
        "fee_eur": number(t["transfer_fee"]),
        "from": t["from_club_name"],
        "to": t["to_club_name"],
        "year": int(t["transfer_date"][:4]),
    }


def display_name(row):
    return row["common_name"] or f"{row['first_name']} {row['last_name']}".strip()


def ratings(row, keeper):
    if keeper:
        return {k: int(row[f"goalkeeping_{k}"]) for k in KEEPER_RATINGS}
    # FC 26 calls physicality "physic".
    return {k: int(row["physic" if k not in row else k]) for k in OUTFIELD_RATINGS}


def at_peak(ea, fc26, peak):
    """The Footballer's best known rating: FC 27, FC 26 or peaks.json."""
    keeper = ea["position"] == "GK"
    best = {"overall": int(ea["overall_rating"]), "ratings": ratings(ea, keeper), "edition": "FC 27"}
    if fc26 and int(fc26["overall"]) > best["overall"]:
        best = {"overall": int(fc26["overall"]), "ratings": ratings(fc26, keeper), "edition": "FC 26"}
    if peak and peak["overall"] > best["overall"]:
        best = peak
    return best


def to_footballer(ea, fc26, peak, tm, transfers):
    """Combine one Footballer's rows into the format the game uses."""
    best = at_peak(ea, fc26, peak)
    return {
        "id": int(ea["player_id"]),
        "name": display_name(ea),
        "overall": best["overall"],
        "positions": best.get("positions") or positions(ea["position"], ea["alternate_positions"]),
        "ratings": best["ratings"],
        "club": CLUBS.get(ea["club"], ea["club"]),
        "league": ea["league"],
        "nationality": country(ea["nationality"]),
        "birthdate": ea["birthdate"],
        "age": age(ea["birthdate"], ea["snapshot_date"]),
        "birth_city": tm["city_of_birth"].strip(),
        "birth_country": country(tm["country_of_birth"]),
        "height_cm": number(tm["height_in_cm"]),
        "foot": ea["preferred_foot"].lower(),
        "fame": int(fc26["international_reputation"]) if fc26 else LOWEST_FAME,
        "caps": number(tm["international_caps"]),
        "international_goals": number(tm["international_goals"]),
        "peak_value_eur": number(tm["highest_market_value_in_eur"]),
        "biggest_transfer": biggest_transfer(transfers, ea["snapshot_date"]),
        "peak_edition": best["edition"],
        "legend": False,
    }


def add_legends(current, legends):
    """One Pool of current Footballers and legends, best first.

    Legends get no age: many have died, and they are rated as they were at their peak.
    """
    footballers = current + [{**f, "age": None, "legend": True} for f in legends]
    if len({f["id"] for f in footballers}) != len(footballers):
        raise SystemExit("Two Footballers share an id")
    people = {(f["birthdate"], frozenset(name_words(f["name"]))) for f in footballers}
    if len(people) != len(footballers):
        raise SystemExit("A Footballer is in the Pool twice")
    return sorted(footballers, key=lambda f: (-f["overall"], f["id"]))


def build(raw=RAW, peaks_file=PEAKS, legends_file=LEGENDS):
    """The Pool, from a folder of raw files and the two hand-written ones."""
    peaks = {str(p["id"]): p for p in json.loads(peaks_file.read_text(encoding="utf-8"))}
    pool = [
        r for r in read_csv(raw / FC27_PLAYERS)
        if r["gender"] == "Men's Football"
        and (int(r["overall_rating"]) >= MIN_OVERALL or r["player_id"] in peaks)
    ]
    unknown = peaks.keys() - {r["player_id"] for r in pool}
    if unknown:
        raise SystemExit("peaks.json has ids that are not in FC 27: " + ", ".join(sorted(unknown)))
    fc26 = {r["player_id"]: r for r in read_csv(raw / FC26_PLAYERS)}

    born = defaultdict(list)
    for r in read_csv(raw / TRANSFERMARKT_PLAYERS):
        born[r["date_of_birth"][:10]].append(r)

    matches, unmatched = {}, []
    for r in pool:
        names = [display_name(r), f"{r['first_name']} {r['last_name']}"]
        if r["player_id"] in fc26:
            names.append(fc26[r["player_id"]]["long_name"])
        match = best_match(names, born[r["birthdate"]])
        if match:
            matches[r["player_id"]] = match
        else:
            unmatched.append(f"{display_name(r)} ({r['birthdate']})")
    if unmatched:
        raise SystemExit("No clear Transfermarkt match for: " + ", ".join(unmatched))
    wanted = {m["player_id"] for m in matches.values()}
    if len(wanted) != len(pool):
        raise SystemExit("Two Footballers matched the same Transfermarkt player")

    transfers = defaultdict(list)
    for t in read_csv(raw / TRANSFERMARKT_TRANSFERS):
        if t["player_id"] in wanted:
            transfers[t["player_id"]].append(t)

    footballers = []
    for r in pool:
        tm = matches[r["player_id"]]
        footballers.append(
            to_footballer(
                r, fc26.get(r["player_id"]), peaks.get(r["player_id"]), tm, transfers[tm["player_id"]]
            )
        )
    return add_legends(footballers, json.loads(legends_file.read_text(encoding="utf-8")))


def check_supply(footballers):
    """Print how many Footballers each Position has, and stop if any has too few.

    Someone with several Positions counts for each, though he can only be on one
    Board. So this is a minimum, and Game.start still refuses a Pool it can't deal.
    """
    supply = Counter(p for f in footballers for p in f["positions"])
    too_few = []
    print(f"Footballers for each Position, and how many {MAX_PLAYERS} Players need:")
    for position, rounds in Counter(POSITION_ORDER).items():
        needed = rounds * (MAX_PLAYERS + 1)  # a Board has one more than there are Players
        print(f"  {position}: {supply[position]} (needs {needed})")
        if supply[position] < needed:
            too_few.append(position)
    if too_few:
        raise SystemExit(f"Too few Footballers for {MAX_PLAYERS} Players: {', '.join(too_few)}")


def main(raw=RAW, peaks_file=PEAKS, legends_file=LEGENDS, output=OUTPUT):
    footballers = build(raw, peaks_file, legends_file)
    check_supply(footballers)
    output.write_text(json.dumps(footballers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    legend_count = sum(f["legend"] for f in footballers)
    print(f"Wrote {len(footballers)} Footballers ({legend_count} legends) to {output}")
    for field in footballers[0]:
        missing = sum(f[field] in (None, "") for f in footballers)
        if missing:
            print(f"  {field}: missing for {missing}")


if __name__ == "__main__":
    main()
