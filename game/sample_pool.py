"""A small made-up Pool, for tests and for playing without the real data."""

from game.footballer import Footballer

# Nine Footballers for each Round of 8 Players: CB has two Rounds and CM has three.
_SURNAMES = {
    "GK": "Alder Birch Cedar Dogwood Elm Fir Ginkgo Hazel Ivy",
    "LB": "Amber Beryl Coral Diamond Emerald Flint Garnet Howlite Iolite",
    "CB": "Anvil Boulder Castle Dam Escarp Fortress Girder Hammer Ingot "
          "Jetty Keystone Lintel Mortar Nail Obelisk Pillar Quarry Rampart",
    "RB": "Auburn Bronze Crimson Denim Ebony Fawn Golden Heather Indigo",
    "CM": "Anchor Buoy Cutter Dinghy Estuary Ferry Galleon Harbour Inlet "
          "Atlas Beacon Compass Dial Engine Flywheel Gear Hinge Index "
          "Aria Ballad Chord Duet Encore Fugue Gavotte Harmony Interlude",
    "LW": "Albatross Bunting Curlew Dunlin Egret Falcon Goshawk Heron Ibis",
    "RW": "Antelope Bobcat Cheetah Dingo Eland Fox Gazelle Hare Impala",
    "ST": "Arrow Blaze Comet Dynamo Ember Flare Gale Hurricane Inferno",
}
_INITIALS = "ABCDEFGHJKLMNOPRST"
_NATIONS = ("Freedonia", "Ruritania", "Sylvania", "Zubrowka")
_CLUBS = ("Rovers", "Wanderers", "Athletic", "Albion", "Thistle")
_CITIES = ("Northport", "Eastham", "Southwick", "Westbury", "Midvale", "Lakeside", "Hillcrest")


def _build() -> tuple[Footballer, ...]:
    pool: list[Footballer] = []
    for position, surnames in _SURNAMES.items():
        for i, surname in enumerate(surnames.split()):
            overall = 80 + i * 7 % 15
            pool.append(
                Footballer(
                    id=len(pool) + 1,
                    name=f"{_INITIALS[-1 - i % len(_INITIALS)]}. {surname}",
                    overall=overall,
                    positions=(position,),
                    # Better Footballers have better facts, so that Clues are worth reading.
                    club=_CLUBS[i % len(_CLUBS)],
                    nationality=_NATIONS[i % len(_NATIONS)],
                    birth_city=_CITIES[i % len(_CITIES)],
                    birthdate=f"{1990 + i}-06-15",
                    height_cm=172 + i,
                    caps=(overall - 80) * 8,
                    peak_value_eur=(overall - 75) * 5_000_000,
                )
            )
    return tuple(pool)


SAMPLE_POOL = _build()
