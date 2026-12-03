"""Display-only notes for Precision pick cards (Dec 3 upgrades). Nothing here changes score, rank,
verdict, gates or which picks show. Every field is read by the page as a badge or note only.

* Smart Money score: Polywhaler v4, sports=only board (+ a few cached single-wallet lookups).
* Capper ring: 2+ backers of one pick sit in the same Polywhaler coordinated-wallet cluster.
* Screener find: OrcaLayer screener sports wallet with a proven record that the Polymarket
  scanner does not track yet (note only, never added to the pick pool).
* Price check: Kalshi ask vs the Polymarket price on the same side (no extra API calls).
* Kalshi big money: Polywhaler Kalshi sports whale fills ($10k+, last 24 h, esports removed).
"""
from __future__ import annotations

from . import orca, polywhaler as pw

WALLET_LOOKUPS_PER_RUN = 8   # Polywhaler single-wallet lookups for backers not on the board (cached 24 h)
SCREENER = {"category": "SPORTS", "min_category_pct": 60, "active_days": 14, "min_resolved": 100, "min_win_rate": 55,
            "min_roi": 5, "min_pnl": 50000, "smart_only": "true", "exclude_farmers": "true", "exclude_bots": "true",
            "sort": "pnl", "limit": 100}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def screener_finds(tracked):
    """OrcaLayer screener (cached 24 h, 1 call a day): proven sports wallets not tracked yet."""
    d = orca.get("/api/v2/business/screener", SCREENER, ttl="copy") or {}
    out = []
    for w in d.get("wallets") or []:
        a = (w.get("wallet") or "").lower()
        mix = w.get("category_mix_pct") or {}
        if not a or a in tracked or (f(mix.get("esports")) or 0) > 15:
            continue
        out.append({"wallet": a, "name": w.get("display_name") or a[:8], "resolved": w.get("resolved_markets"),
                    "wr": w.get("win_rate_pct"), "roi": w.get("roi_pct"), "pnl": w.get("pnl_usd"), "pf": w.get("profit_factor"),
                    "avg": w.get("avg_trade_usd"), "sports": mix.get("sports"), "url": w.get("url")})
    return out


def price_check(c):
    """Kalshi ask vs Polymarket price on the same side, in cents."""
    k = f(c.get("price"))
    p = f((c.get("orca") or {}).get("polyPrice"))
    if c.get("combo") or k is None or p is None or not (0 < p < 1):
        return None
    d = round((p - k) * 100)
    if abs(d) < 1:
        return {"kalshi": k, "poly": p, "diff": 0, "label": "Same price on Kalshi and Polymarket"}
    return {"kalshi": k, "poly": p, "diff": d,
            "label": ("Kalshi %d¢ cheaper" % d) if d > 0 else ("Polymarket %d¢ cheaper" % -d)}


def annotate(cards, tracked):
    """Add display notes to every pick / on-deck card. Returns page-level extras."""
    board = pw.smart_board(pages=3) if pw.available() else {}
    by_w = pw.clusters(pages=3) if pw.available() else {}
    finds = screener_finds(tracked) if orca.available() else []
    fmap = {x["wallet"]: x for x in finds}
    lookups = 0
    hits = {"sm": 0, "rings": 0, "screener": 0, "price": 0}
    for c in cards:
        ppl = c.get("people") or []
        names = {}
        for x in ppl:
            w = (x.get("wallet") or "").lower()
            if not w:
                continue
            names[w] = x.get("name")
            sm = board.get(w)
            if sm is None and pw.available() and lookups < WALLET_LOOKUPS_PER_RUN:
                lookups += 1
                sm = pw.wallet_score(w)
            if sm and sm.get("score") is not None:
                x["sm"] = {"score": round(sm["score"]), "tier": sm.get("tier"), "rank": sm.get("rank"), "v": sm.get("v") or 4}
                hits["sm"] += 1
            if w in fmap:
                x["screenerFind"] = {k: fmap[w][k] for k in ("resolved", "wr", "roi", "pnl")}
                hits["screener"] += 1
        ws = [w for w in dict.fromkeys([(w or "").lower() for w in (c.get("wallets") or [])] + list(names)) if w]
        rg = pw.rings(ws, by_w)
        if rg:
            best = max(rg, key=lambda r: (len(set(r["wallets"])), r.get("conf") or 0))
            c["ring"] = {"names": [names.get(w) or (w[:6] + "…") for w in dict.fromkeys(best["wallets"])],
                         "conf": best.get("conf"), "method": best.get("method"), "clusters": len(rg)}
            hits["rings"] += 1
        pc = price_check(c)
        if pc:
            c["xv"] = pc
            hits["price"] += 1
    tape = pw.kalshi_tape() if pw.available() else {"rows": [], "total": 0, "esportsDropped": 0}
    pw.save()
    return {"kalshiTape": tape, "screenerFinds": finds[:40], "notesStats": dict(hits, walletLookups=lookups),
            "polywhaler": pw.stats()}
