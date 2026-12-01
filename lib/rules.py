"""Precision Scanner pick rules (pure functions, unit-tested).

Only the lanes the graded scoreboard says win, with the live scanners' quality
gates kept. Paper/display only: this never places an order.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")

MIN_STAKE_USD = 1000         # the lead capper's own bet on the pick (Noel, Nov 30 4:02 PM)
MAX_SLIP = 0.06              # Kalshi price may be at most 6c worse than the entry
MAX_PRICE = 0.909            # 1.10x payout floor (no 100c locks)
MIN_PRICE = 0.03
HORIZON_DAYS = 30
EVENING_HOUR_PT = 19         # after 7 PM PT the window also covers tomorrow
PILEUP_MAX = 4               # 5+ whale pileups are excluded
MAX_LEGS = 2                 # singles or 2-leg combos only (4-legs went 0-9 Nov 11-12)
KALSHI_SINGLE_DEAD_BAND = (0.55, 0.82)   # Kalshi singles here lost 14-17%
NBA_ELITE_LO = 0.40                 # elite NBA singles only in this band (all-price NBA failed the Dec 1 backtest)
NBA_ELITE_HI = 0.55                 # exclusive: 40–54¢
DEMOTED = {"regine", "falcon999"}
SOCCER_WORDS = ("SOCCER", "EPL", "UCL", "UEL", "MLS", "SERIE", "LALIGA", "LIGA", "BUNDES", "LIGUE", "EREDI",
                "NWSL", "EFL", "SEA", "LAL", "BUN", "FL1", "ERE", "TUR", "POR", "ELC", "MEX", "SAUDI", "UECL")
SOCCER_TICKER = ("KXEPL", "KXUCL", "KXUEL", "KXUECL", "KXMLS", "KXSERIEA", "KXLALIGA", "KXBUNDESLIGA", "KXLIGUE1",
                 "KXEREDIVISIE", "KXEFL", "KXNWSL", "KXWSL", "KXLIGAMX", "KXSAUDI", "KXSUPERLIG", "KXLIGAPORTUGAL",
                 "KXBRASILEIRAO", "KXARGPRIMERA", "KXSCOTPREM", "KXAFCCL", "KXCONMEBOL", "KXFACUP", "KXCOPPA",
                 "KXCOPADELREY", "KXDFBPOKAL", "KXEPLGAME", "KXSOCCER", "KXFIFA", "KXJLEAGUE", "KXKLEAGUE", "KXALEAGUE")

# Graded record behind each lane (flat $1 at the first-shown Kalshi price; Nov 30 scoreboard review).
LANES = {
    "k-combo":   {"label": "Kalshi combo",            "roi": 31.9, "n": 38,  "src": "Kalshi Scanner combos"},
    "k-soccer":  {"label": "Kalshi soccer",           "roi": 29.9, "n": 46,  "src": "Kalshi Scanner soccer"},
    "p-proven":  {"label": "Proven whale ($1k+)",      "roi": 26.9, "n": 342, "src": "Polymarket proven $500-1k"},
    "p-dog":     {"label": "Whale underdog (<40c)",   "roi": 27.9, "n": 675, "src": "Polymarket underdogs <40c"},
    "p-soccer":  {"label": "Whale soccer",            "roi": 15.5, "n": 257, "src": "Polymarket soccer"},
    "p-one":     {"label": "Single proven whale",     "roi": 10.3, "n": 400, "src": "Polymarket 1-whale picks"},
    "e-lead":    {"label": "Elite capper",            "roi": None, "n": 0,   "src": "Elite anchor with no legacy lane (Precision backtest Dec 1)"},
}


def fnum(x, default=None):
    try:
        if x is None or x == "":
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def shrink(roi, n, k):
    """Damp a record toward 0 by sample size so small samples can't top proven ones."""
    if roi is None or not n:
        return 0.0
    return float(roi) * (n / (n + float(k)))


def band_of(px):
    p = fnum(px)
    if p is None:
        return "?"
    if p < 0.40:
        return "<40¢"
    if p < 0.55:
        return "40–54¢"
    if p < 0.70:
        return "55–69¢"
    if p < 0.80:
        return "70–79¢"
    if p < 0.90:
        return "80–89¢"
    return "90¢+"


def is_soccer(league="", ticker=""):
    t = (ticker or "").upper()
    if any(t.startswith(p) for p in SOCCER_TICKER):
        return True
    lg = (league or "").upper()
    return lg == "SOCCER" or any(lg == w or lg.startswith(w + " ") for w in SOCCER_WORDS)


def is_tennis(league="", ticker=""):
    t, lg = (ticker or "").upper(), (league or "").upper()
    return t.startswith(("KXATP", "KXWTA", "KXITF", "KXTENNIS", "KXCHALLENGER")) or lg in ("ATP", "WTA", "ITF", "TENNIS")


def is_nba(league="", ticker=""):
    return (ticker or "").upper().startswith("KXNBA") or (league or "").upper() == "NBA"


def is_prop(bt="", ticker="", label=""):
    s = " ".join([bt or "", ticker or "", label or ""]).upper()
    return any(w in s for w in ("PROP", "PLAYER", "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNFLPASS", "KXNFLRUSH",
                                "KXNFLREC", "KXNFLTD", "ANYTIME", "KXMLBHIT", "KXNHLGOAL", "KXNHLPTS", "KXNBA3PT"))


def window_ok(start_ts, now_ts):
    """Today before 7 PM PT; today + tomorrow after 7 PM PT. Never more than 30 days out."""
    if not start_ts:
        return False
    st = int(start_ts)
    if st <= int(now_ts):
        return False  # started: entry price no longer applies
    if st > int(now_ts) + HORIZON_DAYS * 86400:
        return False
    now = datetime.fromtimestamp(int(now_ts), PT)
    day = datetime.fromtimestamp(st, PT).date()
    if now.hour < EVENING_HOUR_PT:
        return day == now.date()
    return day in (now.date(), (now + timedelta(days=1)).date())


def slip_ok(price, entry):
    """Kalshi price no more than 6c worse than the whale/capper entry."""
    p, e = fnum(price), fnum(entry)
    if p is None:
        return False
    if e is None or e <= 0:
        return True
    return p - e <= MAX_SLIP + 1e-9


def price_ok(price):
    p = fnum(price)
    return p is not None and MIN_PRICE <= p <= MAX_PRICE


def max_pay(entry, price):
    """Highest price worth paying: entry + 6c, capped at the 1.10x payout floor."""
    e = fnum(entry)
    base = e if e and e > 0 else fnum(price)
    if base is None:
        return None
    return round(min(base + MAX_SLIP, MAX_PRICE), 2)


def has_demoted(names):
    return any((n or "").strip().lower() in DEMOTED for n in names or [])


def elite_nba_ok(c):
    """True when an elite anchor is on an NBA single in the 40–54¢ band (live Kalshi ask).

    All-price elite NBA (and the <40¢ pocket) lost money in the Dec 1 walk-forward
    backtest; this tighter band did not make the combined book worse. Non-elite NBA
    stays cut. Existing gates (stale, 1.10x, MM, jackpot, $1k) still apply later.
    """
    if not c.get("anchor"):
        return False
    p = fnum(c.get("price"))
    return p is not None and NBA_ELITE_LO <= p < NBA_ELITE_HI


def assign_lanes(c):
    """Legacy winning lanes, or the elite-capper lane when an elite anchor has none.

    Lane bypass (Dec 1 backtest) improved every 7/10/14/21-day window vs the current
    elite model. Tennis, props, pileups, and non-band NBA are still cut in exclusions.
    """
    lanes = lanes_for(c)
    if not lanes and c.get("anchor"):
        return ["e-lead"]
    return lanes


def exclusions(c):
    """Reasons a candidate is excluded (known losing pockets). Empty list = keep."""
    why = []
    lg, tk = c.get("league") or "", c.get("ticker") or ""
    combo = bool(c.get("combo"))
    legs = c.get("legs") or []
    if combo:
        if len(legs) > MAX_LEGS:
            why.append("combo over 2 legs")
        for leg in legs:
            if is_tennis(leg.get("league"), leg.get("ticker")):
                why.append("tennis leg")
            if is_prop(leg.get("bt"), leg.get("ticker"), leg.get("label")):
                why.append("prop leg")
    else:
        if is_tennis(lg, tk):
            why.append("tennis")
        if is_prop(c.get("bt"), tk, c.get("label")):
            why.append("player prop")
        if is_nba(lg, tk) and not elite_nba_ok(c):
            why.append("NBA single (elite 40–54¢ only)")
        if c.get("source") == "kalshi":
            p = fnum(c.get("price"))
            lo, hi = KALSHI_SINGLE_DEAD_BAND
            if p is not None and lo <= p <= hi:
                why.append("Kalshi single 55-82c")
    if int(c.get("agree") or 1) > PILEUP_MAX:
        why.append("5+ whale pileup")
    if has_demoted(c.get("cappers")):
        why.append("regine/falcon999")
    return why


def gates(c, now_ts):
    """Quality gates kept from the live scanners. Empty list = passes."""
    why = []
    if (fnum(c.get("usd"), 0) or 0) < MIN_STAKE_USD or lead_stake(c) < MIN_STAKE_USD:
        why.append("lead capper bet under $1,000")
    if c.get("mm"):
        why.append("market maker")
    if c.get("jackpot"):
        why.append("one-off jackpot record")
    if c.get("flipped"):
        why.append("whale flipped/exited")
    if not price_ok(c.get("price")):
        why.append("price outside 3-90c (1.10x floor)")
    if not slip_ok(c.get("price"), c.get("entry")):
        why.append("price >6c worse than entry")
    if not window_ok(c.get("startTs"), now_ts):
        why.append("outside today/tomorrow window")
    return why


def lanes_for(c):
    """Winning lanes a candidate qualifies for (first one is its primary lane)."""
    out = []
    src = c.get("source")
    soccer = is_soccer(c.get("league"), c.get("ticker"))
    p = fnum(c.get("price"))
    if src == "kalshi":
        if c.get("combo"):
            out.append("k-combo")
        elif soccer:
            out.append("k-soccer")
    elif src in ("poly", "poly-proven"):
        if src == "poly-proven" and c.get("provenVerdict") == "GOOD":
            out.append("p-proven")
        if p is not None and p < 0.40:
            out.append("p-dog")
        if soccer:
            out.append("p-soccer")
        if int(c.get("agree") or 1) == 1 and (c.get("capN") or 0) >= 20 and (fnum(c.get("capRoi"), 0) or 0) >= 10:
            out.append("p-one")
    out.sort(key=lambda k: -shrink(LANES[k]["roi"], LANES[k]["n"], 50))
    return out


def proven_tier(c):
    """'proven' = 30+ graded bets behind the capper (sport record or lane record); else 'building'."""
    if c.get("combo"):
        return "proven" if (c.get("capN") or 0) >= 30 else "building"
    return "proven" if (c.get("capN") or 0) >= 30 else "building"


def score(c, orca=None, pro=None):
    """Precision score: lane record + capper record (both shrunk) + OrcaLayer + pro-check signals."""
    orca = orca or {}
    pro = pro or {}
    lanes = c.get("lanes") or lanes_for(c)
    s = 0.0
    if lanes:
        s += shrink(LANES[lanes[0]]["roi"], LANES[lanes[0]]["n"], 50)
        s += 2.0 * (len(lanes) - 1)  # stacked winning lanes
    s += 0.5 * shrink(fnum(c.get("capRoi")), c.get("capN") or 0, 30)
    if c.get("sizeTag") == "high":
        s += 3
    if c.get("sizeTag") == "fun":
        s -= 3
    s += fnum(orca.get("points"), 0) or 0
    s += fnum(pro.get("points"), 0) or 0
    return round(s, 2)


MIN_SCORE = 5.0   # no filler: picks the evidence turns against are cut


def verdict(c):
    sc = fnum(c.get("score"), 0) or 0
    pro = ((c.get("pro") or {}).get("verdict") or "OK")
    if c.get("tier") == "proven" and sc >= 25 and not c.get("redFlags") and pro != "CAUTION":
        return "STRONG"
    if sc >= 14 and not c.get("redFlags"):
        return "GOOD"
    return "LEAN"


def stake_note(v, c=None):
    """$2-4 a ticket; $5 only for a STRONG 2-leg combo from a proven capper (Noel's sizing rule)."""
    c = c or {}
    if v == "STRONG" and c.get("combo") and c.get("tier") == "proven":
        return "$5"
    return {"STRONG": "$4", "GOOD": "$3"}.get(v, "$2")


def coin_flip(a_usd, b_usd, a_n, b_n):
    """Both sides of one market backed: keep the heavy side only when it is lopsided
    (3+ vs 1 whales or 2x+ the money); otherwise it's a true coin flip and both are hidden."""
    a_usd, b_usd = fnum(a_usd, 0) or 0, fnum(b_usd, 0) or 0
    if (a_n >= 3 and b_n <= 1) or (a_usd >= 2 * b_usd and a_usd > 0):
        return "keep"
    return "flip"


def lead_stake(c):
    """The biggest single capper bet on this pick (real stakes only; 0 if none known)."""
    return max([fnum(x.get("stake"), 0) or 0 for x in c.get("people") or []] or [0])


def big_backers(c, people=None):
    """Cappers with $1,000+ on this side, biggest first."""
    ppl = c.get("people") if people is None else people
    return sorted([x for x in ppl or [] if (fnum(x.get("stake"), 0) or 0) >= MIN_STAKE_USD], key=lambda x: -(fnum(x.get("stake"), 0) or 0))


def rank_key(c):
    """Red-flagged last; picks with an elite anchor first; more elite backers higher; proven tier; then anchor quality + score."""
    # Noel (Dec 1): the elite anchor's quality leads; elite backers boost; cold cappers add nothing
    return (0 if c.get("redFlags") else 1, 1 if c.get("anchor") else 0, len(c.get("eliteBackers") or []),
            1 if c.get("tier") == "proven" else 0, (fnum(c.get("anchorQ"), 0) or 0) + (fnum(c.get("score"), 0) or 0))
