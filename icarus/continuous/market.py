"""Matched fictional acquisition cohorts. No accounts, company data or campaign I/O.

Each assignment has its own experiment. All other specialists' work stays
fixed within a comparison, so a downstream action can be attributed to the
one varied method. Never credit a single acquisition to seventeen workers.
Each outcome is a complete cohort. The caller controls when it matures.
"""
from bisect import bisect_left
from functools import lru_cache
from hashlib import sha256, shake_256
import re
from struct import Struct

from ..evidence import need, nonempty


# Unique people reaching an intermediate event, marginal cents and team minutes
# per fictional batch. For upstream specialists the event follows the handoff.
_CAMPAIGNS = {
    "reddit": ("Readers opening the disclosed demo", 0, 25),
    "discord": ("Members joining the hosted activity", 0, 30),
    "listening": ("Visitors opening the answer to a surfaced need", 0, 20),
    "patterns": ("Viewers finishing a repeat of the selected format", 0, 20),
    "social": ("Viewers following the post to the landing page", 0, 25),
    "creator_scout": ("Viewers joining the shortlisted creator's demo", 1800, 25),
    "creators": ("Viewers opening the sponsored trial link", 2400, 30),
    "partnerships": ("Members opening the partner offer", 800, 25),
    "ad_research": ("Viewers watching the recreated format through its reveal", 1200, 20),
    "ad_analysis": ("Viewers reaching the tested ad's call to action", 1200, 25),
    "paid": ("New visitors clicking through the paid placement", 1200, 15),
    "seo": ("Searchers arriving on the intended page", 0, 25),
    "search_copy": ("Readers clicking the page's trial link", 0, 20),
    "ai_search": ("Readers following a correct answer citation", 0, 25),
    "store_copy": ("Store visitors beginning an install", 0, 20),
    "store_check": ("Visitors completing a compatible install", 0, 15),
    "localization": ("Visitors opening the offer in their language", 500, 25),
}
SIGNALS = {track: row[0] for track, row in _CAMPAIGNS.items()}
_PEOPLE = 400
_DRAWS = Struct(f"<{_PEOPLE}I")


@lru_cache(maxsize=512)
def _cohort(track, tick, seed, sample):
    # One shared uniform draw per person. Nested probability thresholds give
    # multinomial funnel counts. Sharing draws pairs policies even when their
    # choices or evaluation order differ. A new sample gets disjoint draws.
    key = f"{seed}/{track}/{tick}/{sample}".encode()
    return sorted(_DRAWS.unpack(shake_256(key).digest(_DRAWS.size)))


def observe(track: str, arm: str, tick: int, seed: int, *, sample="work", change=80) -> dict:
    """Simulate a completed cohort. A new market can reverse the value of a method.

    IDs are arbitrary seeds. The method's contents and reputation never enter the
    generator. Work and holdout share a market response but use different people.
    """
    need(isinstance(track, str) and track in SIGNALS, "Unknown simulation assignment.")
    need(isinstance(arm, str) and (arm == "plain" or re.fullmatch("[0-9a-f]{64}", arm)),
         "Choose plain or a versioned reference.")
    need(type(tick) is int and tick >= 0 and type(seed) is int and nonempty(sample)
         and (change is None or type(change) is int and change >= 0),
         "Check the simulation seed, sample and period.")

    # Independent appeal and audience fit let a method win impressions or
    # clicks yet lose retained customers. Plain and guided arms are symmetric.
    key = sha256(f"{seed}/{track}/{arm}".encode()).digest()
    appeal = int.from_bytes(key[:4], "big") / 2**32
    fit = int.from_bytes(key[4:8], "big") / 2**32
    if change is not None and tick >= change:
        fit = 1 - fit
    signal = .14 + .18 * appeal
    start = .04 + .015 * appeal + .045 * fit
    pay = start * (.12 + .19 * fit)
    renew = pay * (.43 + .22 * fit)

    audience = _cohort(track, tick, seed, sample)
    signal_count, starts, paid, retained = (
        bisect_left(audience, p * 2**32) for p in (signal, start, pay, renew)
    )
    _, cash_cents, minutes = _CAMPAIGNS[track]
    return dict(arm=arm, tick=tick, exposures=_PEOPLE, starts=starts, paid=paid,
                retained=retained, role_signal=signal_count, cash_cents=cash_cents,
                minutes=minutes)
