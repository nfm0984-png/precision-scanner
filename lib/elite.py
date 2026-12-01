"""Elite-capper model (Noel, Dec 1 1:29 AM): an elite capper anchors each pick, elite backers boost it,
cold cappers never anchor or boost (notes only), splits are resolved by capper quality. Pure functions."""
from lib.rules import fnum

COLD_MIN_N = 10        # need 10+ settled bets in the last-20 strip to call someone hot or cold
HOT_WR = 0.55          # hot = 55%+ over the last 20 (e.g. 11-9 or better)
PROVEN_N = 30          # overall graded sample
MIN_ROI = 3.0          # overall ROI floor (Polymarket's own low-edge line is 2%)
SPORT_N = 10           # sport-specific graded sample  # kept at 10: a 5+ sport rule with 30+/+3% overall failed the Dec 1 backtest
KALSHI_PROVEN_N = 50   # Kalshi has no per-sport ledger: 50+ graded and 55%+ overall instead
KALSHI_PROVEN_WR = 0.55
SMALL_LOSS_VOL_SHARE = 0.10   # Noel Dec 1 8:17 AM: a 55%+ last 20 with a loss under 10% of last-20 volume isn't cold
SMALL_LOSS_USUAL_X = 2.0       # fallback when volume is unknown: loss under 2x their usual bet
KALSHI_MIN_PROFIT_PER_BET = 10.0  # Kalshi lead floor: graded profit per graded bet (blocks arbitrage books)
SMALL_X = 0.5          # a bet at <=0.5x their usual can't anchor
SPLIT_MARGIN = 8.0     # quality points one side must lead by to win a split
BACKER_BOOST = 6.0     # per elite backer, max 2


def _form(p):
    d = str(p.get("dots20") or p.get("dots") or "")
    w, l = d.count("W"), d.count("L")
    return w, l


def _neg(s):
    return str(s or "").strip().startswith("-")


def sport_rec(p):
    sr = p.get("sportRec") or {}
    n = int(fnum(sr.get("n"), 0) or 0) or int((fnum(sr.get("w"), 0) or 0) + (fnum(sr.get("l"), 0) or 0))
    alt = p.get("sportAlt") or {}
    an = int(fnum(alt.get("n"), 0) or 0)
    if n < SPORT_N and an > n:  # Polymarket's per-sport file can miss a family (e.g. Esports); fall back to the capper ledger's own sport record
        return an, fnum(alt.get("roi")), alt.get("sport") or sr.get("sport")
    return n, fnum(sr.get("roi")), sr.get("sport")


def mult(p):
    st, md = fnum(p.get("stake"), 0) or 0, fnum(p.get("med"), 0) or 0
    return st / md if st > 0 and md > 0 else None


def small_loss_ok(p, w, l):
    """Winning last 20 (55%+) beats a small last-20 dollar loss."""
    n = w + l
    if n < COLD_MIN_N or w < HOT_WR * n:
        return False
    loss = -(fnum(p.get("pnl20"), 0) or 0)
    vol = fnum(p.get("vol20"), 0) or 0
    if vol > 0:
        return loss < SMALL_LOSS_VOL_SHARE * vol
    md = fnum(p.get("med"), 0) or 0
    return md > 0 and loss < SMALL_LOSS_USUAL_X * md


def kalshi_profit_ok(p):
    kg = p.get("kGraded")
    if not kg or not kg[0] or kg[1] is None:
        return False
    return float(kg[1]) / float(kg[0]) >= KALSHI_MIN_PROFIT_PER_BET


def classify(p):
    """'cold' | 'elite' | 'solid' | 'weak' plus the reasons."""
    w, l = _form(p)
    n20 = w + l
    why = []
    if n20 >= COLD_MIN_N and w < l:
        why.append("last %d: %d-%d" % (n20, w, l))
    if _neg(p.get("month")):
        why.append("month P&L %s" % p.get("month"))
    if p.get("pnl20") is not None and (fnum(p.get("pnl20"), 0) or 0) < 0 and not small_loss_ok(p, w, l):
        why.append("last-20 P&L -$%s" % format(int(abs(fnum(p.get("pnl20"), 0))), ","))
    if why:
        return "cold", why
    rec = p.get("rec") or [None, None]
    rw, rl = fnum(rec[0], 0) or 0, fnum(rec[1], 0) or 0
    n_all = rw + rl
    roi = fnum(p.get("roi"))
    sn, sroi, _ = sport_rec(p)
    if p.get("kname") is not None and sn < SPORT_N:  # Kalshi capper
        proven = (n_all >= KALSHI_PROVEN_N and n_all and rw / n_all >= KALSHI_PROVEN_WR and not _neg(p.get("allTime"))
                  and kalshi_profit_ok(p))
        if not proven and n_all >= KALSHI_PROVEN_N and not kalshi_profit_ok(p):
            why.append("profit under $%d per graded bet (arbitrage-style)" % KALSHI_MIN_PROFIT_PER_BET)
    else:
        proven = (n_all >= PROVEN_N and (roi is None or roi >= MIN_ROI) and sn >= SPORT_N and (sroi or 0) > 0
                  and not p.get("demoted"))
    hot = n20 >= COLD_MIN_N and w / n20 >= HOT_WR
    m = mult(p)
    big_enough = m is None or m > SMALL_X
    if proven and hot and big_enough:
        return "elite", []
    if not proven:
        why.append("not proven (needs %d+ graded, + ROI, %d+ in this sport with + ROI)" % (PROVEN_N, SPORT_N))
    if not hot:
        why.append("not hot (last 20 under 55%)" if n20 >= COLD_MIN_N else "no recent form yet")
    if not big_enough:
        why.append("small bet (%.1fx usual)" % m)
    return ("solid" if (proven or hot) else "weak"), why


def quality(p):
    """Capper quality for ranking: last-20 form + sport record (shrunk) + stake vs usual."""
    w, l = _form(p)
    n20 = w + l
    f = (w / n20 - 0.5) * 100 if n20 >= COLD_MIN_N else 0.0
    sn, sroi, _ = sport_rec(p)
    sport = (sroi or 0) * sn / (sn + 20.0) if sn else 0.0
    m = mult(p)
    size = max(-10.0, min(20.0, (m - 1) * 10)) if m else 0.0
    return round(0.5 * f + sport + size, 2)


def annotate(c):
    """Sets c['anchor'], c['eliteBackers'], c['others'], c['coldNotes'], c['anchorQ']; returns anchor or None."""
    ppl = c.get("people") or []
    tagged = []
    for p in ppl:
        t, why = classify(p)
        p["eliteTier"], p["eliteWhy"], p["q"] = t, why, quality(p)
        tagged.append(p)
    elite = sorted([p for p in tagged if p["eliteTier"] == "elite" and (fnum(p.get("stake"), 0) or 0) >= 1000], key=lambda p: -p["q"])
    c["anchor"] = elite[0] if elite else None
    c["eliteBackers"] = elite[1:3]
    c["others"] = [p for p in tagged if p["eliteTier"] in ("solid", "weak")]
    c["coldNotes"] = [p for p in tagged if p["eliteTier"] == "cold"]
    c["anchorQ"] = elite[0]["q"] if elite else None
    return c["anchor"]


def side_quality(cands):
    """Best anchor quality across a side's candidates; None when no elite anchor."""
    qs = []
    for c in cands:
        if annotate(c) is not None:
            qs.append(c["anchorQ"] + BACKER_BOOST * len(c["eliteBackers"]))
    return max(qs) if qs else None


def split(qa, qb):
    """Resolve a two-sided market by capper quality: 'a' | 'b' | 'flip' (hide both)."""
    if qa is None and qb is None:
        return "flip"
    if qb is None:
        return "a"
    if qa is None:
        return "b"
    if qa - qb >= SPLIT_MARGIN:
        return "a"
    if qb - qa >= SPLIT_MARGIN:
        return "b"
    return "flip"


def boost(c):
    """Score points from the elite model (cold cappers add nothing)."""
    if not c.get("anchor"):
        return 0.0
    return round(0.3 * (c.get("anchorQ") or 0) + BACKER_BOOST * len(c.get("eliteBackers") or []), 2)
