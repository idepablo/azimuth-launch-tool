"""Release notes shown under "What's new" in the app. Newest first."""

RELEASES = [
    ("1.4", "December 2026", [
        "New page: Year in Review. Any year since 1957 on one page: totals, new rockets, "
        "milestones and failures, with the all-time records at the end.",
        "The Launch Map can be zoomed and moved, with buttons to jump to the US, Florida, Russia, "
        "China, or Japan and Korea. Tap or click a circle to see who launched from there.",
        "The map, simulator and year controls no longer miss quick taps.",
    ]),
    ("1.3", "December 2026", [
        "New page: Launch Map. Every orbital launch since 1957 on a world map, year by year or as "
        "a running total, for the whole market or one provider.",
        "Ask AZIMUTH can answer questions about launch sites.",
    ]),
    ("1.2", "December 2026", [
        "Different rockets that share a brand name now have their own record. Falcon Heavy is no "
        "longer counted together with Falcon 1, nor LVM3 with GSLV. The same goes for Naro-1 and "
        "Nuri, the Zhuque rockets, Smart Dragon 1 and 3, and Saturn V.",
        "A year in progress is compared with the previous year up to the same date, not with the "
        "whole year.",
        "Ask AZIMUTH stops queries that take too long, and has a daily limit shared by all "
        "visitors.",
        "The simulator uses less memory.",
        "Added this list of changes.",
    ]),
    ("1.1", "November 2026", [
        "The daily refresh moved to a more reliable setup, with the same data and the same tests.",
        "New rockets are classified automatically when the data makes it clear.",
        "Vehicle pages list suborbital flights separately. They are not counted in the orbital "
        "record.",
        "New data appears in the app within minutes of each refresh.",
    ]),
    ("1.0", "October 2026", [
        "First public version: Market Overview, Maturation Race, Vehicles, Scenario Simulator, Ask "
        "AZIMUTH and Methodology.",
    ]),
]

VERSION = RELEASES[0][0]
