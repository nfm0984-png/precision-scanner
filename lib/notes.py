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

from . import orca, polywhaler as pw, kalshi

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


def leg_label(m, side):
    """Readable label from a Kalshi market: props keep Kalshi's own stat name ('Buddy Hield: 2+ threes' ->
    'Buddy Hield 2+ threes'); game markets use the side's team/line. Returns (label, context)."""
    import re
    title = (m.get("title") or "").strip().rstrip("?")
    mt = re.match(r"^(.+?):\s*(\d[\d.]*\+.*)$", title)
    if mt:
        return "%s %s" % (mt.group(1), mt.group(2)), None
    sub = m.get("yes_sub_title") if (side or "yes").lower() == "yes" else (m.get("no_sub_title") or m.get("yes_sub_title"))
    sub = (sub or "").strip()
    if sub and title.lower().startswith(sub.lower()) and len(title) - len(sub) <= 6:  # "Minnesota" / "Minnesota wins"
        return title, None
    if sub and sub.lower() != title.lower():
        return sub, title
    return title or sub, None


def clean_tape(t):
    """Readable Kalshi big-money rows: merge fills on the same market+side, hide near-settled prices
    (>=95c or <=5c), biggest first, and add Kalshi's own yes/no names (free public API, no Polywhaler call)."""
    merged = {}
    for r in t.get("rows") or []:
        k = (r.get("ticker"), r.get("side"), r.get("outcome"))
        m = merged.get(k)
        if not m:
            merged[k] = dict(r, fills=1, _px=(f(r.get("price")) or 0) * (r.get("usd") or 0))
            continue
        m["fills"] += 1
        m["usd"] = (m.get("usd") or 0) + (r.get("usd") or 0)
        m["_px"] += (f(r.get("price")) or 0) * (r.get("usd") or 0)
        m["ts"] = max(m.get("ts") or 0, r.get("ts") or 0)
        if r.get("trader") and r.get("trader") not in (m.get("trader") or ""):
            m["trader"] = ((m.get("trader") + ", ") if m.get("trader") else "") + r["trader"]
    rows = []
    for m in merged.values():
        px = m.pop("_px")
        m["price"] = round(px / m["usd"], 3) if m.get("usd") else m.get("price")
        if m["price"] is not None and (m["price"] >= 0.95 or m["price"] <= 0.05):
            continue
        rows.append(m)
    rows.sort(key=lambda r: -(r.get("usd") or 0))
    try:
        mk = kalshi.markets([r["ticker"] for r in rows if r.get("ticker") and not str(r["ticker"]).startswith("KXMVE")][:60])
    except Exception:  # noqa: BLE001
        mk = {}
    # parlays (KXMVE...): read each leg's real Kalshi market so props keep their real stat name
    mve = {}
    for r in rows[:30]:
        tk = str(r.get("ticker") or "")
        if tk.startswith("KXMVE"):
            try:
                mve[tk] = (kalshi._json("%s/markets/%s" % (kalshi.API, tk)) or {}).get("market") or {}
            except Exception:  # noqa: BLE001
                mve[tk] = {}
    leg_tks = [l.get("market_ticker") for m in mve.values() for l in (m.get("mve_selected_legs") or []) if l.get("market_ticker")]
    try:
        lmk = kalshi.markets(leg_tks[:200]) if leg_tks else {}
    except Exception:  # noqa: BLE001
        lmk = {}
    ev_cache = {}
    for r in rows:
        tk = str(r.get("ticker") or "")
        m = mk.get(tk) or {}
        if m:
            r["yesSub"], r["noSub"], r["mTitle"] = m.get("yes_sub_title"), m.get("no_sub_title"), m.get("title")
            r["url"] = kalshi.event_url(tk, m.get("event_ticker"))
            r["label"], r["ctx"] = leg_label(m, "yes" if (r.get("outcome") or "").lower() != "no" else "no")
        elif tk.startswith("KXMVE"):
            pm = mve.get(tk) or {}
            legs = []
            for l in pm.get("mve_selected_legs") or []:
                lm = lmk.get(l.get("market_ticker")) or {}
                lab, ctx = leg_label(lm, l.get("side")) if lm else (None, None)
                legs.append({"label": lab or l.get("market_ticker"), "side": (l.get("side") or "").upper(), "ctx": ctx})
            if not legs:  # fall back to Kalshi's own leg text, cleaned
                for part in [x.strip() for x in str(r.get("title") or "").split(",") if x.strip()]:
                    sd, _, txt = part.partition(" ")
                    legs.append({"label": txt.replace(": ", " ") if sd.lower() in ("yes", "no") else part,
                                 "side": sd.upper() if sd.lower() in ("yes", "no") else "YES", "ctx": None})
            # same label twice in one parlay (e.g. "Over 5.5 goals" in 8 games): add the game from the Kalshi event
            seen_l = {}
            for l, sl in zip(legs, pm.get("mve_selected_legs") or []):
                seen_l.setdefault(l["label"], []).append((l, sl.get("event_ticker")))
            for lab, grp in seen_l.items():
                if len(grp) < 2:
                    continue
                for l, ev in grp:
                    if ev and ev not in ev_cache and len(ev_cache) < 40:
                        try:
                            ev_cache[ev] = (kalshi._json("%s/events/%s" % (kalshi.API, ev)) or {}).get("event") or {}
                        except Exception:  # noqa: BLE001
                            ev_cache[ev] = {}
                    e = ev_cache.get(ev) or {}
                    l["ctx"] = e.get("sub_title") or e.get("title") or l.get("ctx")
            r["legs"] = legs
            r["url"] = "https://kalshi.com/markets/kxmvecrosscategory"
    return {"rows": rows, "total": round(sum(r.get("usd") or 0 for r in rows)), "esportsDropped": t.get("esportsDropped", 0),
            "rawFills": len(t.get("rows") or []), "hiddenSettled": len(merged) - len(rows)}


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
    tape = clean_tape(pw.kalshi_tape() if pw.available() else {"rows": [], "total": 0, "esportsDropped": 0})
    pw.save()
    return {"kalshiTape": tape, "screenerFinds": finds[:40], "notesStats": dict(hits, walletLookups=lookups),
            "polywhaler": pw.stats()}
