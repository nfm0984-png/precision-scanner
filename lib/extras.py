"""Features carried over from both live scanners, rebuilt on Precision data (display only)."""
from __future__ import annotations

import time
from . import rules, kalshi

f = rules.fnum


def checklist(c):
    """Best Double research checklist: capper up month & all-time, sport record, stake vs usual,
    price band, line moved, opposite side. Returns (items, is_double)."""
    items = []
    ppl = c.get("people") or []
    lead = ppl[0] if ppl else {}

    def add(ok, text):
        items.append({"ok": ok, "t": text})

    m, a = lead.get("month"), lead.get("allTime")
    if m or a:
        up = (m or "").startswith("+") and (a or "+").startswith("+")
        add(up, "%s: month %s · all-time %s" % (lead.get("name") or "capper", m or "unknown", a or "unknown"))
    else:
        add(None, "Capper month/all-time: unknown")
    sr = lead.get("sportRec") or {}
    if sr.get("n"):
        roi = f(sr.get("roi"))
        add((sr.get("n") or 0) >= 20 and (roi or 0) > 0,
            "%s record %s-%s%s" % (sr.get("sport") or "Sport", sr.get("w"), sr.get("l"), (" · %+.1f%% ROI" % roi) if roi is not None else ""))
    elif c.get("combo") and lead.get("comboRec"):
        cr = lead["comboRec"]
        add((cr.get("n") or 0) >= 10 and (f(cr.get("pnl"), 0) or 0) > 0, "Combo record %s-%s (%s)" % (cr.get("w"), cr.get("l"), cr.get("n")))
    else:
        add(None, "Sport record: unknown")
    if c.get("sizeLabel"):
        add(c.get("sizeTag") in ("high", "normal"), c["sizeLabel"].split("·")[0].strip() + (" · " + "·".join(c["sizeLabel"].split("·")[1:2]).strip() if "·" in c["sizeLabel"] else ""))
    else:
        add(None, "Stake vs usual: unknown")
    band = rules.band_of(c.get("price"))
    add(not (c.get("source") == "kalshi" and not c.get("combo") and 0.55 <= (c.get("price") or 0) <= 0.82), "Price band %s" % band)
    e, p = f(c.get("entry")), f(c.get("price"))
    if e and p:
        d = round((p - e) * 100)
        add(d <= 3, "Line moved %s%d¢ since the capper bought (%d¢ → %d¢)" % ("+" if d > 0 else "", d, round(e * 100), round(p * 100)))
    else:
        add(None, "Line move: unknown")
    opp = c.get("opp") or {}
    if opp.get("contract"):
        add(True, "Opposite side: %s%s" % (opp.get("contract"), (" at %d¢" % round(opp["price"] * 100)) if opp.get("price") else ""))
    sp = c.get("split")
    if sp:
        if sp.get("by") == "capper quality":
            add(True, "Split won on capper quality (%s vs %s)" % (sp.get("winQ"), sp.get("otherQ")))
        elif sp.get("heavyUsd") is not None:
            add(True, "Lopsided split: $%s vs $%s on the other side" % (format(sp["heavyUsd"], ","), format(sp.get("otherUsd") or 0, ",")))
    known = [i for i in items if i["ok"] is not None]
    is_double = len(known) >= 4 and all(i["ok"] for i in known)
    return items, is_double


def precision_double(picks):
    """Best 2-leg pairing from different games, paired by start time (Converter + Head Honcho rules)."""
    singles = [c for c in picks if not c.get("combo") and c.get("verdict") in ("STRONG", "GOOD") and 0.35 <= (c.get("price") or 0) <= 0.90]
    singles.sort(key=lambda c: (c.get("startTs") or 0))
    best = None
    for i, a in enumerate(singles):
        for b in singles[i + 1:]:
            ga = (a.get("market") or {}).get("event") or a.get("game")
            gb = (b.get("market") or {}).get("event") or b.get("game")
            if ga == gb or (a.get("game") and a.get("game") == b.get("game")):
                continue
            if abs((a.get("startTs") or 0) - (b.get("startTs") or 0)) > 6 * 3600:
                continue
            sc = (a.get("score") or 0) + (b.get("score") or 0) + (5 if a.get("double") and b.get("double") else 0)
            if best is None or sc > best[0]:
                best = (sc, a, b)
    if not best:
        return {"empty": True, "message": "No Precision Double right now (needs two STRONG/GOOD singles from different games within 6 hours)."}
    _, a, b = best
    price = round(a["price"] * b["price"], 3)
    return {"empty": False, "price": price, "payout": round(1 / price, 2) if price else None,
            "stake": "$5" if a.get("tier") == b.get("tier") == "proven" else "$3",
            "legs": [{"copy": x.get("copyLine"), "url": x.get("url"), "price": x.get("price"), "maxPay": x.get("maxPay"),
                      "label": x.get("copyTitle"), "start": x.get("start"), "lane": x.get("lane"), "verdict": x.get("verdict")} for x in (a, b)],
            "note": "Both legs must win (≈%d%% if each leg is priced fairly). Build it in Kalshi's combo builder from the two legs." % round(price * 100)}


def alerts(feeds, tmap_cid, now):
    """OrcaLayer smart-money sports buys of $1,000+ in the last 12 hours, with the Kalshi contract when matched."""
    out = []
    for a in (feeds.get("alerts") or {}).get("alerts") or []:
        t, m, w = a.get("trade") or {}, a.get("market") or {}, a.get("whale") or {}
        usd = f(t.get("usd_amount"), 0) or 0
        if usd < 1000 or (t.get("action") or "").upper() != "BUY":
            continue
        k = tmap_cid.get((m.get("condition_id"), (t.get("side") or "").lower()))
        out.append({"ts": a.get("timestamp"), "ago": int((now - (a.get("timestamp") or now)) / 60), "name": w.get("name"),
                    "wr": w.get("win_rate"), "pnl": w.get("total_pnl"), "smart": w.get("is_smart"), "usd": round(usd),
                    "side": t.get("side"), "price": t.get("price"), "question": m.get("question"), "now": m.get("price_now"),
                    "kalshi": {"ticker": k[0], "yesNo": k[1], "url": kalshi.event_url(k[0])} if k else None})
    out.sort(key=lambda x: -(x.get("ts") or 0))
    return out[:60]


def top_cappers(P):
    tc = (P.get("topCappers") or {})
    hw = {x.get("wallet"): x for x in (P.get("hotWeek") or {}).get("cappers") or []}
    rows = []
    for i, c in enumerate(tc.get("cappers") or []):
        h = hw.get(c.get("wallet")) or {}
        rows.append({"rank": i + 1, "name": c.get("name"), "tags": c.get("tags"), "w": c.get("w"), "l": c.get("l"),
                     "wr": c.get("wr"), "roi": c.get("roi"), "pnl": c.get("pnl"), "sport": c.get("sport"),
                     "w7": h.get("w7"), "l7": h.get("l7"), "pnl7": h.get("pnl7"), "orca": c.get("orca")})
    return {"updatedAt": tc.get("updatedAt"), "rows": rows}


def cashout(rec, mk, kalshi_payload, now):
    """Hold / Sell-half hints for open Precision picks (display only; same lock idea as the Kalshi helper)."""
    rows = []
    for key, r in (rec.get("picks") or {}).items():
        if r.get("status") != "open":
            continue
        m = mk.get(r["ticker"])
        if not m:
            continue
        b = kalshi.bid(m, r["side"])
        cost = r.get("price")
        if b is None or not cost:
            continue
        mult = b / cost
        started = (r.get("startTs") or 0) <= now
        if r.get("combo"):
            sig = "Sell half" if mult >= 1.5 and started else "Hold"
            why = "combo worth %.2f× cost%s" % (mult, " while in progress" if started else "")
        else:
            target = cost + 0.5 * (1 - cost)
            sig = "Sell half" if b >= target else "Hold"
            why = "bid %d¢ vs %d¢ entry (sell-half point %d¢)" % (round(b * 100), round(cost * 100), round(target * 100))
        rows.append({"label": r.get("label"), "sig": sig, "why": why, "bid": b, "cost": cost, "mult": round(mult, 2),
                     "started": started, "url": kalshi.event_url(r["ticker"]) if not r.get("combo") else kalshi.combo_url(r["ticker"])})
    ks = []
    for g in (kalshi_payload or {}).get("games") or []:
        for p in g.get("picks") or []:
            co = p.get("cashout") or {}
            if co.get("signal"):
                ks.append({"label": "%s — %s" % (p.get("sub") or g.get("game"), p.get("big")), "sig": co.get("signal"), "why": co.get("reason")})
    rows.sort(key=lambda x: (x["sig"] != "Sell half", -(x.get("mult") or 0)))
    return {"precision": rows, "kalshiScanner": ks[:30],
            "rule": "Sell half when a single's bid reaches halfway from your entry to $1, or a combo in progress is worth 1.5× cost. Otherwise hold to settlement. Display only."}
