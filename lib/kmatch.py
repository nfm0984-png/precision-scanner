"""Kalshi match display for the Kalshi Scanner (display only, never changes which picks qualify or their score).

* annotate(): for every pick, the Kalshi YES/NO prices and whether Kalshi is cheaper or pricier than Polymarket
  for the same outcome (Polymarket price from the free public Gamma API; falls back to OrcaLayer, then to the
  whale entry, and says which one it used).
* not_on_kalshi(): candidates the Polymarket scanner mapped to a Kalshi ticker that has no live Kalshi market, but
  that cleared the capper/lane/gate rules. They are shown dimmed below the picks as 'Not on Kalshi' and are
  never added to the pick list.
"""
from __future__ import annotations

import copy
import json
import time
import urllib.parse
import urllib.request

GAMMA = "https://gamma-api.polymarket.com/markets"
UA = {"User-Agent": "precision-scanner/1.0 (display only)"}
SAME_BAND = 0.01  # within 1 cent counts as the same price


def _f(x):
    try:
        v = float(x)
        return v
    except (TypeError, ValueError):
        return None


def poly_prices(cids):
    """{condition id: {"outcomes": [...], "ask": [..], "last": [..]}} for binary markets (free, no key)."""
    out = {}
    cids = sorted({c for c in cids if c and str(c).startswith("0x")})
    for i in range(0, len(cids), 25):
        chunk = cids[i:i + 25]
        url = GAMMA + "?limit=100&" + "&".join("condition_ids=" + urllib.parse.quote(c) for c in chunk)
        data = None
        for t in range(2):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                    data = json.load(r)
                break
            except Exception:  # noqa: BLE001
                time.sleep(1 + t)
        for m in data or []:
            try:
                outs = json.loads(m.get("outcomes") or "[]")
                last = [_f(x) for x in json.loads(m.get("outcomePrices") or "[]")]
            except (TypeError, ValueError):
                continue
            if len(outs) != 2 or len(last) != 2:
                continue
            bb, ba = _f(m.get("bestBid")), _f(m.get("bestAsk"))
            ask = [ba, (1 - bb) if bb is not None else None]  # outcome 2 ask = 1 - best bid of outcome 1
            out[(m.get("conditionId") or "").lower()] = {"outcomes": outs, "ask": ask, "last": last}
    return out


def _outcome_index(c, pm):
    """Which of the two Polymarket outcomes is the pick's side; None when it can't be told for sure."""
    outs = [str(o).strip().lower() for o in pm["outcomes"]]
    lab = (c.get("label") or "").strip().lower()
    if lab and lab in outs and outs[0] != outs[1]:
        return outs.index(lab)
    side = (c.get("polySide") or "").lower()
    if side in ("yes", "no") and set(outs) == {"yes", "no"}:
        return outs.index(side)
    if side in ("yes", "no"):
        return 0 if side == "yes" else 1
    return None


def _cents(x):
    return None if x is None else int(round(x * 100))


def annotate(cands, mk, prices):
    """Add c['kx'] to every non-combo pick. mk = Kalshi market dicts by ticker."""
    n = 0
    for c in cands:
        if c.get("combo"):
            c["kx"] = {"onKalshi": True, "combo": True}
            continue
        m = mk.get(c.get("ticker")) or {}
        side = c.get("yesNo") or "Yes"

        def px(name):
            v = _f(m.get(name + "_dollars"))
            if v is None:
                cc = _f(m.get(name))
                v = cc / 100.0 if cc is not None else None
            return v if v and 0 < v < 1 else None
        kx = {"onKalshi": True, "yes": _cents(px("yes_ask")), "no": _cents(px("no_ask")), "side": side,
              "ask": _cents(c.get("price")), "title": m.get("title"), "ticker": c.get("ticker")}
        poly, basis = None, None
        pm = prices.get((c.get("cid") or "").lower())
        if pm:
            i = _outcome_index(c, pm)
            if i is not None:
                poly = pm["ask"][i] if pm["ask"][i] is not None else pm["last"][i]
                basis = "live"
        if poly is None:
            op = _f(((c.get("orca") or {}).get("polyPrice")))
            if op is not None:
                poly, basis = op, "orca"
        if poly is None and _f(c.get("entry")):
            poly, basis = _f(c.get("entry")), "entry"
        if poly is not None and c.get("price"):
            d = c["price"] - poly
            kx["poly"], kx["polyBasis"], kx["diff"] = _cents(poly), basis, _cents(d)
            kx["cmp"] = "same" if abs(d) < SAME_BAND - 1e-9 else ("cheaper" if d < 0 else "pricier")
        c["kx"] = kx
        n += 1
    return n


def not_on_kalshi(rows, now, rules, elite, sport_of, matchup_of, pt, cap=12):
    """rows = [(candidate, reason)] cut only because Kalshi has no live market/ask. Returns display rows for those that
    would otherwise clear the elite-anchor, exclusion, lane and gate rules (today/tomorrow window is not required)."""
    out = []
    for c0, why in rows:
        try:
            if int(c0.get("startTs") or 0) <= int(now):
                continue  # already started: nothing to bet
            c = copy.deepcopy(c0)
            if c.get("price") is None:
                c["price"] = c.get("entry")
            c["sport"] = sport_of(c)
            if elite.annotate(c) is None:
                continue
            if rules.exclusions(c):
                continue
            lanes = rules.assign_lanes(c)
            if not lanes:
                continue
            g = [x for x in rules.gates(c, now) if x != "outside today/tomorrow window"]
            if g:
                continue
            people = ([c["anchor"]] if c.get("anchor") else []) + list(c.get("eliteBackers") or [])
            out.append({
                "game": c.get("game"), "matchupFull": matchup_of(c)[0], "sport": c.get("sport"), "sportT": sport_of(c),
                "side": "%s · %s" % ((c.get("yesNo") or "").upper(), c.get("label") or ""), "label": c.get("label"),
                "startTs": c.get("startTs"), "start": pt(c.get("startTs")), "polyPrice": c.get("price"), "usd": round(_f(c.get("usd")) or 0),
                "agree": c.get("agree"), "why": why, "lane": lanes[0], "people": people[:6], "ticker": c.get("ticker"),
                "yesNo": c.get("yesNo"),
            })
        except Exception:  # noqa: BLE001  display only: never break a scan
            continue
    out.sort(key=lambda r: (r.get("startTs") or 0))
    return out[:cap]
