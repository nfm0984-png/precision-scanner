#!/usr/bin/env python3
"""Precision Scanner: only the lanes the graded scoreboard says win, every pick copy-ready on Kalshi.

PAPER / DISPLAY ONLY. Never places an order and never uses a Kalshi or Polymarket account.

Inputs (read-only): the Polymarket Scanner's encrypted data.json (decrypted in
memory with the KALSHI_SCANNER_PASSCODE secret), public Kalshi market data, OrcaLayer (ORCA_API_KEY
secret) and free ESPN odds/injury data. The Polymarket scanner is not changed in any way.

Outputs: docs/data.json (encrypted with the same passcode gate), public_slate.json (plain, no
names), data/precision_record.json (plain, no names; the scoreboard grades it at flat $1).
"""
from __future__ import annotations

import functools
print = functools.partial(print, flush=True)  # noqa: A001
import base64, hashlib, json, os, re, secrets, sys, time, urllib.request
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.environ.setdefault("POLYWHALER_CACHE_DIR", os.path.join(ROOT, ".cache"))
os.environ.setdefault("POLYWHALER_RUN_MAX", "16")
os.environ.setdefault("POLYWHALER_DAILY_BUDGET", "300")
from lib import rules, orca, procheck, kalshi, extras, form, elite  # noqa: E402
from lib import notes as display_notes  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
DOCS, DATA = os.path.join(ROOT, "docs"), os.path.join(ROOT, "data")
RECORD_PATH = os.path.join(DATA, "precision_record.json")
SOURCES = {
    "poly": "nfm0984-png/whale-scanner-kexg2auz",
}
UA = {"User-Agent": "precision-scanner/1.0"}
ORCA_WALLETS = set()  # wallets checked on OrcaLayer this scan (for the scan-size stats)
f = rules.fnum


# ------------------------------------------------------------------ io / crypto
def http_json(url, timeout=60):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(2 * (i + 1))
    raise RuntimeError("fetch failed")


def raw_url(repo, path):
    return "https://raw.githubusercontent.com/%s/main/%s?t=%d" % (repo, path, int(time.time()))


def _key(gate, pw):
    salt = bytes.fromhex(gate["salt"])
    if not secrets.compare_digest(hashlib.sha256(salt + b"\0" + pw).hexdigest(), gate.get("hash") or ""):
        raise SystemExit("passcode does not match gate (value not shown)")
    return hashlib.pbkdf2_hmac("sha256", pw, salt, int(gate.get("iters") or 100000), dklen=32)


def decrypt(obj, gate, pw):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    plain = AESGCM(_key(gate, pw)).decrypt(base64.b64decode(obj["iv"]), base64.b64decode(obj["ct"]) + base64.b64decode(obj["tag"]), None)
    return json.loads(plain.decode("utf-8"))


def encrypt(obj, gate, pw):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    iv = secrets.token_bytes(12)
    packed = AESGCM(_key(gate, pw)).encrypt(iv, json.dumps(obj, separators=(",", ":")).encode("utf-8"), None)
    return {"enc": 1, "v": 1, "iv": base64.b64encode(iv).decode(), "ct": base64.b64encode(packed[:-16]).decode(),
            "tag": base64.b64encode(packed[-16:]).decode()}


def write_json(path, obj, compact=False):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":") if compact else None, indent=None if compact else 1, ensure_ascii=False)
    os.replace(tmp, path)


def load_payload(side, pw):
    repo = SOURCES[side]
    gate = http_json(raw_url(repo, "gate.json"))
    raw = http_json(raw_url(repo, "data.json"), timeout=90)
    return decrypt(raw, gate, pw) if isinstance(raw, dict) and raw.get("enc") == 1 else raw


def pt(ts, fmt="%a %b %-d · %-I:%M %p PT"):
    return datetime.fromtimestamp(int(ts), PT).strftime(fmt) if ts else ""


def money(x):
    x = f(x)
    if x is None:
        return None
    s = "-" if x < 0 else "+"
    a = abs(x)
    return s + ("$%.1fM" % (a / 1e6) if a >= 1e6 else "$%.1fk" % (a / 1e3) if a >= 1e3 else "$%d" % round(a))


# ------------------------------------------------------------------ candidates
def kalshi_candidates(k):
    cmap = {(c.get("nickname") or "").lower(): c for c in k.get("cappers") or []}
    srec = ((k.get("scannerRecord") or {}).get("cappers") or {})
    crec = ((k.get("comboRecords") or {}).get("cappers") or {})
    out = []
    for g in k.get("games") or []:
        for p in g.get("picks") or []:
            backers = p.get("backers") or []
            if not backers:
                continue
            view = p.get("view") or {}
            combo = bool(p.get("isCombo") or p.get("legs"))
            names = [b.get("name") for b in backers if b.get("name")]
            avgs = [(f(b.get("avg")), f(b.get("cost"), 0)) for b in backers if f(b.get("avg"))]
            entry = (sum(a * c for a, c in avgs) / sum(c for _, c in avgs)) if avgs and sum(c for _, c in avgs) else None
            lead = max(backers, key=lambda b: f(b.get("cost"), 0) or 0)
            nm = (lead.get("name") or "")
            cap = cmap.get(nm.lower()) or {}
            sr = srec.get(nm) or {}
            cr = crec.get(nm.lower()) or crec.get(nm) or {}
            rec = lead.get("rec") or {}
            if combo and (cr.get("n") or 0) >= 10:
                capN, capRoi = int(cr.get("n") or 0), round(100.0 * (cr.get("w") or 0) / max(1, cr.get("n") or 1) - 50, 1)
            elif (sr.get("n") or 0) >= 5:
                capN, capRoi = int(sr.get("n") or 0), f(sr.get("roi"))
            else:
                capN, capRoi = int(rec.get("n") or 0), None
            legs = []
            for lg in p.get("legs") or []:
                legs.append({"ticker": (lg.get("ticker") or "").upper(), "yesNo": lg.get("yesNo") or lg.get("side") or "",
                             "label": lg.get("backing") or lg.get("contractTitle") or "", "game": lg.get("matchup") or lg.get("game") or "",
                             "league": lg.get("league") or "", "startTs": lg.get("startTs") or 0, "eventTicker": lg.get("eventTicker") or ""})
            starts = [l["startTs"] for l in legs if l["startTs"]]
            size = lead.get("size") or {}
            out.append({
                "source": "kalshi", "combo": combo, "legs": legs,
                "ticker": (p.get("ticker") or view.get("ticker") or "").upper(), "eventTicker": p.get("eventTicker") or "",
                "yesNo": view.get("yesNo") or "Yes", "label": view.get("outcome") or p.get("big") or "",
                "game": g.get("game") or "", "league": g.get("league") or "", "bt": p.get("bt") or "",
                "startTs": (min(starts) if starts else 0) if combo else (p.get("startTs") or g.get("startTs") or 0),
                "lastStartTs": max(starts) if starts else (p.get("startTs") or g.get("startTs") or 0),
                "price": f(view.get("price")), "entry": entry, "usd": f(p.get("total")) or sum(f(b.get("cost"), 0) for b in backers),
                "agree": len(names), "cappers": names, "capN": capN, "capRoi": capRoi,
                "sizeTag": size.get("tag"), "sizeLabel": size.get("label"),
                "people": [{
                    "name": b.get("name"), "line": b.get("line"), "tier": b.get("tier"),
                    "rec": [((b.get("rec") or {}).get("w")), ((b.get("rec") or {}).get("l"))],
                    "allTime": money(b.get("pnl")), "month": money((cmap.get((b.get("name") or "").lower()) or {}).get("monthlyPnl")),
                    "sportRec": b.get("sportRec"), "comboRec": crec.get((b.get("name") or "").lower()) or None,
                    "stake": round(f(b.get("cost"), 0) or 0), "avg": f(b.get("avg")), "size": (b.get("size") or {}).get("label"),
                    "profile": (cmap.get((b.get("name") or "").lower()) or {}).get("profileUrl"),
                    "kname": (b.get("name") or "").lower(),
                    "kGraded": _kgraded(cmap.get((b.get("name") or "").lower())),
                } for b in backers][:8],
                "mm": False, "jackpot": bool(cap.get("oneOff")),
            })
    return out


def _kgraded(cap):
    """Fuller of a Kalshi capper's graded / gradedAll: [n, profit] (profit None if unknown)."""
    best = None
    for k in ("gradedAll", "graded"):
        g = (cap or {}).get(k) or {}
        n = int(g.get("w") or 0) + int(g.get("l") or 0)
        if n and (best is None or n > best[0]):
            best = [n, g.get("profit")]
    return best


def _pick_rec(recs, w, league, fam):
    r = recs.get(w) or {}
    for key in (league, fam, (league or "").upper()):
        if key and isinstance(r.get(key), dict):
            return r[key]
    return None


def last_dots(c, k=10):
    """Up to the last k graded results (oldest->newest, W/L/P) from the Polymarket scanner's capper ledger; '' if none."""
    d = "".join(x for x in str(((c or {}).get("last20") or {}).get("dots") or "").upper() if x in "WLP")
    return d[-k:]


def poly_candidates(p):
    ch = p.get("capperHistory") or {}
    cmap = {(c.get("wallet") or "").lower(): c for c in ch.get("cappers") or []}
    fam_map = ch.get("sportFamilyMap") or {}
    recs = ch.get("capperSportRecords") or {}
    out = []
    for g in p.get("comingUp") or []:
        if not isinstance(g, dict):
            continue
        league = g.get("league") or ""
        fam = fam_map.get(league) or league
        for m in g.get("markets") or []:
            cid = m.get("cid") or (str(m.get("id") or "").split(":")[0])
            for s in m.get("sides") or []:
                tk = (s.get("ticker") or "").upper()
                act = (s.get("action") or "").upper()
                yn = "Yes" if "YES" in act else ("No" if "NO" in act else "")
                if not tk or not yn:
                    continue
                backers = s.get("backers") or []
                people, best = [], (None, 0)
                mm = jack = flip = False
                for b in backers:
                    w = (b.get("wallet") or "").lower()
                    c = cmap.get(w) or {}
                    win = c.get("win") or {}
                    sn, sroi = int(b.get("sn") or 0), f(b.get("sroi"))
                    if sn >= 5 and sroi is not None and (best[0] is None or sn > best[1]):
                        best = (sroi, sn)
                    mm = mm or bool(c.get("mm"))
                    jack = jack or (bool(c.get("oneOff")) and len(backers) == 1)
                    flip = flip or bool((b.get("orca") or {}).get("flipper"))
                    people.append({
                        "name": b.get("name") or (w[:6] + "…"), "wallet": w,
                        "rec": [c.get("w"), c.get("l")] if c else None, "roi": f(c.get("roi")) if c else None,
                        "sportRec": {"sport": b.get("sport"), "w": b.get("sw"), "l": b.get("sl"), "n": sn, "roi": sroi},
                        "sportAlt": dict(((c.get("sports") or {}).get(fam) or {}), sport=fam) if c else None,
                        "month": money((win.get("month") or {}).get("pnl")), "allTime": money((win.get("all") or {}).get("pnl") or c.get("profit")),
                        "badge": c.get("badge"), "f14": c.get("f14"), "dots": last_dots(c), "med": f(c.get("medBet")),
                        "stake": round(f(b.get("cost"), 0) or 0), "avg": f(b.get("avg")), "size": (b.get("size") or {}).get("label"),
                        "sizeTag": (b.get("size") or {}).get("tag"),
                    })
                tags = [x.get("sizeTag") for x in people]
                out.append({
                    "source": "poly", "combo": False, "legs": [],
                    "ticker": tk, "yesNo": yn, "label": s.get("label") or s.get("contract") or "", "cid": cid,
                    "polySide": (s.get("side") or "").lower(), "game": g.get("game") or "", "league": league, "bt": m.get("kind") or "",
                    "startTs": g.get("startTs") or 0, "price": f(s.get("kPrice")), "entry": f(s.get("avgEntry")),
                    "usd": f(s.get("usd")) or sum(f(b.get("cost"), 0) for b in backers), "agree": int(s.get("cappers") or len(backers) or 1),
                    "cappers": [x["name"] for x in people], "capRoi": best[0], "capN": best[1],
                    "sizeTag": "high" if "high" in tags else ("fun" if tags and all(t == "fun" for t in tags) else (tags[0] if tags else None)),
                    "sizeLabel": (people[0].get("size") if people else None), "people": people[:8],
                    "opp": {"ticker": s.get("oppTicker"), "contract": s.get("oppContract"), "action": s.get("oppAction"), "price": f(s.get("oppPrice"))},
                    "mm": mm, "jackpot": jack, "flipped": flip, "wallets": [x["wallet"] for x in people if x.get("wallet")],
                })
    for pp in ((p.get("provenPicks") or {}).get("picks") or []):
        kk = pp.get("kalshi") or {}
        tk = (kk.get("ticker") or "").upper()
        act = (kk.get("action") or "").upper()
        yn = "Yes" if "YES" in act else ("No" if "NO" in act else "")
        if not tk or not yn:
            continue
        w = (pp.get("wallet") or "").lower()
        c = cmap.get(w) or {}
        win = c.get("win") or {}
        sr = pp.get("sportRec") or {}
        size = pp.get("size") or {}
        out.append({
            "source": "poly-proven", "combo": False, "legs": [], "provenVerdict": pp.get("verdict"),
            "ticker": tk, "yesNo": yn, "label": kk.get("contract") or pp.get("pick") or "", "cid": (pp.get("pid") or "").split(":")[0],
            "polySide": ((pp.get("pid") or "").split(":") + [""])[1], "game": pp.get("game") or "", "league": pp.get("sport") if pp.get("sport") == "Soccer" else (pp.get("league") or ""),
            "bt": "moneyline", "startTs": pp.get("startTs") or 0, "price": f(kk.get("price")), "entry": f(pp.get("avg")),
            "usd": f(pp.get("cost")), "agree": 1, "cappers": [pp.get("name")], "capRoi": f(sr.get("roi")), "capN": int(sr.get("n") or 0),
            "sizeTag": size.get("tag"), "sizeLabel": size.get("label"),
            "people": [{"name": pp.get("name"), "wallet": w, "rec": pp.get("rec"), "roi": f(pp.get("roi")),
                        "sportRec": {"sport": pp.get("sport"), "w": sr.get("w"), "l": sr.get("l"), "n": sr.get("n"), "roi": sr.get("roi")},
                        "sportAlt": dict(((c.get("sports") or {}).get(fam_map.get(pp.get("league") or "") or pp.get("sport")) or {}), sport=pp.get("sport")) if c else None,
                        "month": money((win.get("month") or {}).get("pnl")), "allTime": money((win.get("all") or {}).get("pnl") or c.get("profit")),
                        "badge": pp.get("badge"), "f14": pp.get("f14"), "dots": last_dots(c), "med": f(c.get("medBet")), "stake": round(f(pp.get("cost"), 0) or 0), "avg": f(pp.get("avg")),
                        "size": size.get("label"), "sizeTag": size.get("tag")}],
            "opp": {"contract": pp.get("opp")}, "mm": bool(c.get("mm")), "jackpot": bool(c.get("oneOff")), "flipped": False,
            "stale": bool(pp.get("stale")), "wallets": [w] if w else [], "proven": bool(pp.get("proven")), "elite": bool(pp.get("elite")),
        })
    return out


def poly_ticker_map(p):
    """(Kalshi ticker, Yes/No) -> (Polymarket condition id, Polymarket side) for Orca lookups on Kalshi picks."""
    out = {}
    for g in p.get("comingUp") or []:
        for m in (g.get("markets") or []) if isinstance(g, dict) else []:
            cid = m.get("cid") or (str(m.get("id") or "").split(":")[0])
            sides = m.get("sides") or []
            for s in sides:
                tk = (s.get("ticker") or "").upper()
                act = (s.get("action") or "").upper()
                yn = "Yes" if "YES" in act else ("No" if "NO" in act else "")
                if tk and yn:
                    out[(tk, yn)] = (cid, (s.get("side") or "").lower())
    return out


# ------------------------------------------------------------------ OrcaLayer enrichment
def _bucket_edge(fvp, price):
    for b in (fvp or {}).get("by_entry_price") or []:
        lab = b.get("bucket") or ""
        try:
            if lab.startswith("<"):
                lo, hi = 0.0, float(lab[1:])
            elif lab.startswith(">"):
                lo, hi = float(lab[1:]), 1.01
            else:
                lo, hi = [float(x) for x in lab.split("-")]
        except ValueError:
            continue
        if lo <= (price or 0) < hi:
            return f(b.get("edge_cents")), int(b.get("positions") or 0), lab
    return None, 0, None


def orca_enrich(c, feeds, track_pct):
    """OrcaLayer signals for one pick. Returns (info, points, red_flags)."""
    info, pts, red = {}, 0.0, []
    cid, side = c.get("cid"), (c.get("polySide") or "").lower()
    if cid:
        mk = orca.market(cid)
        if mk:
            our = "yes" if side in ("yes", "0", "") else "no"
            oth = "no" if our == "yes" else "yes"
            inv_o = f(mk.get("%s_team_smart_net_total_invested" % our), 0) or 0
            inv_t = f(mk.get("%s_team_smart_net_total_invested" % oth), 0) or 0
            n_o = int(mk.get("%s_team_smart_net_total_count" % our) or 0)
            n_t = int(mk.get("%s_team_smart_net_total_count" % oth) or 0)
            tot = inv_o + inv_t
            share = inv_o / tot if tot else None
            wh = mk.get("whales") or {}
            net = wh.get("net") or {}
            mkt = mk.get("market") or {}
            info["smart"] = {"ourUsd": round(inv_o), "otherUsd": round(inv_t), "ourN": n_o, "otherN": n_t,
                             "share": round(share, 3) if share is not None else None,
                             "wrOur": mk.get("%s_team_smart_net_avg_wr" % our), "wrOther": mk.get("%s_team_smart_net_avg_wr" % oth)}
            info["whales"] = {"total": wh.get("total"), "reliesOnMM": bool(net.get("relies_on_mm"))}
            info["polyPrice"] = f(mkt.get("price_%s" % our))
            p24 = f(mkt.get("price_yes_24h_ago"))
            if p24 is not None and f(mkt.get("price_yes")) is not None:
                mv = (f(mkt.get("price_yes")) - p24) * (1 if our == "yes" else -1)
                info["move24h"] = round(mv * 100, 1)
            info["volume24h"] = f(mkt.get("volume_24h"))
            inf = mk.get("in_form") or {}
            if inf.get("lean"):
                info["inForm"] = {"lean": inf.get("lean"), "yes": inf.get("yes"), "no": inf.get("no"), "ours": (inf.get("lean") or "").lower() == our}
            if net.get("relies_on_mm"):
                c["mm"] = True
                red.append("whale book leans on market makers")
            w_track = (track_pct or 62.3) / 62.3
            if share is not None and tot >= 1000 and n_o + n_t >= 3:
                if share >= 0.65:
                    pts += 4 * w_track
                elif share <= 0.35:
                    pts -= 6
                    if share <= 0.2 and n_t >= 3:
                        red.append("smart money heavily on the other side")
            ex = orca.market_exits(cid)
            ours_ex = [x for x in (ex.get("wallets") or []) if (x.get("side") or "").lower() == our]
            if ours_ex:
                info["exits"] = {"n": len(ours_ex), "usd": round(sum(f(x.get("exit_usd"), 0) or 0 for x in ours_ex))}
                pts -= 2 * min(len(ours_ex), 2)
            bk = orca.market_book(cid)
            if bk.get("available"):
                ask_ = f(bk.get("best_ask")) if our == "yes" else (round(1 - f(bk.get("best_bid")), 3) if f(bk.get("best_bid")) is not None else None)
                info["book"] = {"bestAsk": ask_, "spread": f(bk.get("spread")), "toMove5c": bk.get("to_move_plus_5c")}
        for a in (feeds.get("alerts") or {}).get("alerts") or []:
            m = a.get("market") or {}
            t = a.get("trade") or {}
            if m.get("condition_id") == cid and (t.get("action") or "").upper() == "BUY":
                ours = (t.get("side") or "").lower() == ("yes" if side in ("yes", "") else "no")
                k = "freshOurs" if ours else "freshOther"
                d = info.setdefault(k, {"n": 0, "usd": 0})
                d["n"] += 1
                d["usd"] += round(f(t.get("usd_amount"), 0) or 0)
        if (info.get("freshOurs") or {}).get("n"):
            pts += 2
        for it in (feeds.get("divergence") or {}).get("items") or []:
            if it.get("condition_id") == cid:
                smside = (it.get("sm_side") or "").lower()
                ours = smside == ("yes" if side in ("yes", "") else "no")
                info["divergence"] = {"smSide": smside, "share": it.get("sm_share"), "ours": ours, "gap": it.get("gap")}
                pts += 3 if ours else -3
        slug = None
        for cl in (feeds.get("clusters") or {}).get("clusters") or []:
            for m in cl.get("markets") or []:
                if isinstance(m, dict) and m.get("condition_id") == cid:
                    slug = cl.get("event_slug")
                    info["cluster"] = {"side": cl.get("side"), "whales": cl.get("whale_count"), "usd": round(f(cl.get("total_capital_usd"), 0) or 0)}
        if info.get("cluster"):
            pts += 2
        for m in (feeds.get("hotMarkets") or {}).get("markets") or []:
            if m.get("condition_id") == cid or (slug and m.get("slug") == slug):
                info["hot"] = {"whaleTrades": m.get("whale_trades"), "uniqueWhales": m.get("unique_whales")}
        for bp in (feeds.get("bigPositions") or {}).get("items") or []:
            if (bp.get("condition_id") or (bp.get("market") or {}).get("condition_id")) == cid:
                info.setdefault("bigPositions", 0)
                info["bigPositions"] += 1
    # per-wallet (Polymarket whales behind the pick)
    flips = {(x.get("wallet") or "").lower() for x in (feeds.get("flips") or {}).get("flips") or []}
    hot = {(x.get("wallet") or "").lower(): x for x in (feeds.get("hotTraders") or {}).get("traders") or []}
    top7 = {(x.get("wallet") or "").lower() for x in (feeds.get("topWhales7d") or {}).get("items") or []}
    wl = []
    for w in (c.get("wallets") or [])[:3]:
        if not w:
            continue
        ORCA_WALLETS.add(w.lower())
        b = orca.wallet(w)
        ov = b.get("overview") or {}
        rk = b.get("rankings") or {}
        st = b.get("standing") or {}
        cp = b.get("copy") or {}
        stats = ov.get("stats") or {}
        style = ov.get("style") or {}
        edge, npos, lab = _bucket_edge(ov.get("form_vs_price"), c.get("price"))
        f5 = ((cp.get("follower") or {}).get("5m") or {})
        f30 = ((cp.get("follower") or {}).get("30m") or {})
        wk = [x.get("pnl") for x in ((ov.get("weekly_record") or {}).get("weeks") or []) if x.get("active")]
        row = {
            "wallet": w, "skillZ": f(rk.get("skill_z")), "skillBadge": bool(rk.get("skill_badge")),
            "skillEdge": f(rk.get("skill_edge_cents")), "isSmart": rk.get("is_smart"), "isBot": rk.get("is_bot"),
            "rankPnl": rk.get("rank_pnl"), "pnlPct": f(st.get("pnl_better_than_pct")), "wr": f(stats.get("win_rate")),
            "pnl7d": f(stats.get("pnl_7d")), "pf": f(stats.get("profit_factor")), "mm": bool(style.get("market_maker")),
            "styles": style.get("styles"), "habits": (ov.get("habits") or {}).get("habits"),
            "bandEdge": edge, "bandN": npos, "band": lab, "formPct": f((ov.get("form_vs_price") or {}).get("percentile")),
            "copy5m": f(f5.get("edge_per_usd")), "copy30m": f(f30.get("edge_per_usd")), "wallEdge": f(cp.get("wallet_edge_per_usd")),
            "streak": (b.get("highlights") or {}).get("current_streak"), "weeksUp": sum(1 for x in wk if (x or 0) > 0), "weeks": len(wk),
            "hot24": (hot.get(w) or {}).get("side"), "top7d": w in top7, "flipped": w in flips,
        }
        wl.append(row)
        if row["skillZ"] is not None and row["skillZ"] >= 2:
            pts += 4 + (2 if row["skillBadge"] else 0)
        elif row["skillZ"] is not None and row["skillZ"] < 0:
            pts -= 2
        if row["bandEdge"] is not None and row["bandN"] >= 15:
            pts += 2 if row["bandEdge"] >= 3 else (-3 if row["bandEdge"] <= -3 else 0)
        if row["copy5m"] is not None:
            if row["copy5m"] >= 0.03:
                pts += 2
            elif row["copy5m"] < 0:
                pts -= 4
                red.append("%s's edge disappears for copiers (5-min delay)" % (c.get("cappers") or ["whale"])[0])
        if row["mm"] or row["isBot"]:
            c["mm"] = True
            red.append("market maker / bot wallet")
        if row["flipped"]:
            c["flipped"] = True
        if row["hot24"] == "win":
            pts += 1
        elif row["hot24"] == "loss":
            pts -= 1
        if row["top7d"]:
            pts += 1
    if wl:
        info["wallets"] = wl
    return info, round(pts, 2), red


# ------------------------------------------------------------------ ledger
def load_record():
    try:
        return json.load(open(RECORD_PATH))
    except Exception:
        return {"note": "Precision Scanner published picks, graded at flat $1 at the first-shown Kalshi ask. No capper names.", "picks": {}}


def ledger_add(rec, c, now):
    day = datetime.fromtimestamp(int(c["startTs"]), PT).date().isoformat()
    key = "%s|%s|%s" % (day, c["ticker"], c["yesNo"].upper())
    if key in rec["picks"]:
        r = rec["picks"][key]
        r["lastSeenTs"] = now
        r["verdict"] = c.get("verdict")
        return
    rec["picks"][key] = {
        "ticker": c["ticker"], "side": c["yesNo"].upper(), "label": c.get("copyTitle"), "game": c.get("game"),
        "league": c.get("league"), "sport": c.get("sport"), "lane": c.get("lane"), "lanes": c.get("lanes"),
        "combo": bool(c.get("combo")), "legs": len(c.get("legs") or []), "price": c.get("price"), "band": rules.band_of(c.get("price")),
        "agree": c.get("agree"), "verdict": c.get("verdict"), "tier": c.get("tier"), "pro": (c.get("pro") or {}).get("verdict"),
        "startTs": c.get("lastStartTs") or c.get("startTs"), "firstTs": now, "lastSeenTs": now, "status": "open", "result": "",
    }


def ledger_grade(rec, now):
    openr = {k: r for k, r in rec["picks"].items() if r.get("status") == "open"}
    if not openr:
        return 0
    mk = kalshi.markets([r["ticker"] for r in openr.values()])
    n = 0
    for k, r in openr.items():
        m = mk.get(r["ticker"])
        if not m:
            continue
        v = kalshi.settle_value(m, r["side"])
        if v is None:
            if (m.get("status") or "").lower() in ("voided", "canceled", "cancelled"):
                r.update(status="void", result="P", gradedTs=now)
            continue
        if v >= 0.99:
            r.update(status="win", result="W", gradedTs=now)
        elif v <= 0.01:
            r.update(status="loss", result="L", gradedTs=now)
        else:
            r.update(status="void", result="P", gradedTs=now)
        n += 1
    return n


def record_of(rows):
    w = sum(1 for r in rows if r.get("result") == "W")
    l = sum(1 for r in rows if r.get("result") == "L")
    pnl = sum((1.0 / r["price"] - 1.0) if r.get("result") == "W" else -1.0 for r in rows
              if r.get("result") in ("W", "L") and r.get("price"))
    pend = sum(1 for r in rows if r.get("status") == "open")
    return {"w": w, "l": l, "pending": pend, "pnl": round(pnl, 2), "roi": round(pnl / (w + l) * 100, 1) if (w + l) else None}


def ledger_summary(rec):
    rows = list(rec["picks"].values())
    out = {"all": record_of(rows)}
    for key, fn in (("byLane", lambda r: rules.LANES.get(r.get("lane"), {}).get("label") or r.get("lane") or "?"),
                    ("bySport", lambda r: r.get("sport") or "Other"), ("byBand", lambda r: r.get("band") or "?"),
                    ("byVerdict", lambda r: r.get("verdict") or "?")):
        g = defaultdict(list)
        for r in rows:
            g[fn(r)].append(r)
        out[key] = sorted([dict(record_of(v), label=k, n=len(v)) for k, v in g.items()], key=lambda x: -x["n"])
    recent = sorted(rows, key=lambda r: -(r.get("startTs") or 0))[:40]
    out["recent"] = [{k: r.get(k) for k in ("label", "game", "sport", "lane", "price", "result", "status", "startTs", "verdict", "combo")} for r in recent]
    return out


# ------------------------------------------------------------------ main
_MU = {}


def matchup_of(c):
    """(matchup text, source). ESPN 'Away @ Home' when both teams match one ESPN game; else the source
    scanner's own two-sided title ('A vs B'); else 'matchup unknown'. Display only."""
    key = (c.get("ticker") or "", bool(c.get("combo")))
    if key in _MU:
        return _MU[key]
    if c.get("combo"):
        parts = [matchup_of(dict(l, combo=False))[0] for l in c.get("legs") or []]
        parts = [p for p in parts if p != "matchup unknown"]
        res = (" + ".join(parts), "legs") if parts else ("matchup unknown", None)
    else:
        game = re.sub(r"\s*\([A-Z][a-z]{2} \d{1,2}\)\s*$", "", c.get("game") or "").strip()
        game = re.sub(r":\s*(Spread|Total Points|Total Goals|Totals?|Winner|Moneyline)\s*$", "", game, flags=re.I).strip()
        mu = None
        try:
            mu = procheck.find_matchup(c.get("ticker"), c.get("startTs"), game)
        except Exception:  # noqa: BLE001
            mu = None
        if mu:
            res = (mu, "ESPN")
        elif re.search(r"\s(?:vs\.?|v|@|at)\s", game, flags=re.I) and not game.upper().startswith("MVE"):
            res = (re.sub(r"\s+vs\.\s+", " vs ", game), "source title")
        else:
            res = ("matchup unknown", None)
    _MU[key] = res
    return res


def sport_of(c):
    tk, lg = c.get("ticker") or "", c.get("league") or ""
    if c.get("combo"):
        sp = {sport_of(dict(l, combo=False)) for l in c.get("legs") or []}
        return "Combo · " + "/".join(sorted(sp)) if sp else "Combo"
    if rules.is_soccer(lg, tk):
        return "Soccer"
    for pre, name in (("KXNFL", "NFL"), ("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNCAAF", "NCAAF"), ("KXNCAAMB", "NCAAB"),
                      ("KXNCAAB", "NCAAB"), ("KXMLB", "MLB"), ("KXUFC", "UFC"), ("KXATP", "Tennis"), ("KXWTA", "Tennis"),
                      ("KXCS2", "Esports"), ("KXLOL", "Esports"), ("KXVALORANT", "Esports"), ("KXDOTA", "Esports")):
        if tk.upper().startswith(pre):
            return name
    return lg or "Other"


def main():
    now = int(time.time())
    pw = (os.environ.get("KALSHI_SCANNER_PASSCODE") or "").encode() or None
    if not pw:
        raise SystemExit("KALSHI_SCANNER_PASSCODE missing")
    gate = json.load(open(os.path.join(DOCS, "gate.json")))
    errors = []
    K = {}  # Kalshi Scanner retired; Precision is Polymarket-only
    try:
        P = load_payload("poly", pw)
    except Exception as e:  # noqa: BLE001
        P, _ = {}, errors.append("Polymarket Scanner feed unreachable (%s)" % type(e).__name__)

    kd = {}
    capper_form = form.merge(form.poly_seq(P), {})
    kmed = form.kalshi_medians(kd.get("bet_size_history"))
    kform = {(c.get("nickname") or "").lower(): c["form20"] for c in (K.get("cappers") or []) if (c.get("form20") or {}).get("dots")}
    print("feeds loaded", int(time.time()) - now, "s")
    cands = poly_candidates(P)
    # display-only: who is on the opposite side of each contract (real backers from either scanner)
    by_cid, by_tk = defaultdict(list), defaultdict(list)
    for c in cands:
        if c.get("cid"):
            by_cid[c["cid"]].append(c)
        if c.get("ticker"):
            by_tk[c["ticker"]].append(c)
    opp_people = {}
    for c in cands:
        o = [x for d in (by_cid.get(c["cid"], []) if c.get("cid") else []) if d.get("polySide") and c.get("polySide") and d["polySide"] != c["polySide"] for x in d.get("people") or []]
        o += [x for d in by_tk.get(c.get("ticker"), []) if d.get("yesNo") != c.get("yesNo") for x in d.get("people") or []]
        lst = opp_people.setdefault((c.get("ticker"), c.get("yesNo")), [])
        for x in o:
            if x.get("name") not in {y.get("name") for y in lst}:
                lst.append(x)
    # elite model inputs: full last-20 strip, last-20 P&L and the Polymarket demotion flag (display strip stays last 10)
    l20 = {}
    for x in ((P.get("capperHistory") or {}).get("cappers") or []):
        r = (x.get("last20") or {})
        v = ("".join(ch for ch in str(r.get("dots") or "").upper() if ch in "WLP")[-20:], r.get("pnl"), bool(x.get("demoted")), r.get("vol"))
        for key in (x.get("name"), x.get("wallet")):
            if key:
                l20[str(key).lower()] = v
    k20 = form.kalshi_last20(kd.get("scanner_record"), kd.get("trial_picks"), n=20, extras=kd.get("last20"))
    for c in cands:
        for x in c.get("people") or []:
            v = l20.get((x.get("wallet") or "").lower()) or l20.get((x.get("name") or "").lower())
            if v:
                x["dots20"], x["pnl20"], x["demoted"], x["vol20"] = v
            elif x.get("kname") and k20.get(x["kname"]):
                rec = k20[x["kname"]]
                x["dots20"] = rec.get("dots") or ""
                if rec.get("pnl") is not None:
                    x["pnl20"] = rec["pnl"]
                if rec.get("vol"):
                    x["vol20"] = rec["vol"]
    for c in cands:  # display-only: last-20 form strip + usual bet size per capper
        for x in c.get("people") or []:
            nm = (x.get("name") or "").lower()
            x["dots"] = capper_form.get(nm) or capper_form.get((x.get("wallet") or "").lower()) or x.get("dots") or ""
            kf = kform.get(x.get("kname") or "")
            if kf:  # Kalshi Scanner real last-20 settled bets (display only; elite inputs above are untouched)
                x["dots"] = kf["dots"][-20:]
                x["fpnl"], x["fset"] = kf.get("pnl"), kf.get("settled") or len(kf["dots"])
            d20 = x.get("dots20") or ""  # display only: full last-20 strip + last-20 P&L from the Polymarket ledger (elite inputs read dots20 first, unchanged)
            if d20:
                x["dots"] = d20[-20:]
                x["fset"] = len(x["dots"])
                if x.get("pnl20") is not None:
                    x["fpnl"] = x["pnl20"]
            if not x.get("med") and x.get("kname"):
                x["med"] = kmed.get(x["kname"])
    tmap = poly_ticker_map(P)
    # merge duplicates (same Kalshi contract from several sources)
    merged = {}
    for c in cands:
        if not c["ticker"]:
            continue
        k = "%s|%s" % (c["ticker"], c["yesNo"])
        if k in merged:
            m = merged[k]
            m.setdefault("alsoFrom", []).append(c["source"])
            for n in c.get("cappers") or []:
                if n not in m["cappers"]:
                    m["cappers"].append(n)
                    m["people"] = (m.get("people") or []) + [p for p in c.get("people") or [] if p.get("name") == n]
            m["wallets"] = list(dict.fromkeys((m.get("wallets") or []) + (c.get("wallets") or [])))
            if c["source"] == "poly-proven":
                m["provenVerdict"] = c.get("provenVerdict")
                if m["source"] == "poly":
                    m["source"] = "poly-proven"
            m["usd"] = max(f(m.get("usd"), 0) or 0, f(c.get("usd"), 0) or 0)
            if (c.get("capN") or 0) > (m.get("capN") or 0):
                m["capN"], m["capRoi"] = c.get("capN"), c.get("capRoi")
            m["mm"] = m.get("mm") or c.get("mm")
            continue
        merged[k] = c
    cands = list(merged.values())
    # lopsided splits: both sides of one Polymarket market backed -> heavy side only, true coin flips hidden
    by_cid = defaultdict(list)
    for c in cands:
        if c.get("cid") and c["source"].startswith("poly"):
            by_cid[c["cid"]].append(c)
    drop_ids = set()
    for cid, grp in by_cid.items():
        sides = {}
        for c in grp:
            sides.setdefault(c.get("polySide"), []).append(c)
        if len(sides) < 2:
            continue
        # Noel (Dec 1): splits are won by capper quality (elite anchor + elite backers), never by dollars or headcount
        tot = {k: (sum(f(x.get("usd"), 0) or 0 for x in v), sum(int(x.get("agree") or 1) for x in v)) for k, v in sides.items()}
        qual = {k: elite.side_quality(v) for k, v in sides.items()}
        ks = sorted(qual, key=lambda k: -(qual[k] if qual[k] is not None else -1e9))
        a, b = ks[0], ks[1]
        verdict = elite.split(qual[a], qual[b])
        for k in ks[1:]:
            for x in sides[k]:
                drop_ids.add(id(x))
        if verdict == "flip":
            for x in sides[a]:
                drop_ids.add(id(x))
        else:
            for x in sides[a]:
                x["split"] = {"winUsd": round(tot[a][0]), "otherUsd": round(tot[b][0]), "winN": tot[a][1], "otherN": tot[b][1],
                              "winQ": qual[a], "otherQ": qual[b], "by": "capper quality"}
    by_tk = defaultdict(list)
    for c in cands:
        if id(c) not in drop_ids:
            by_tk[c["ticker"]].append(c)
    for tk, grp in by_tk.items():
        yn = {c["yesNo"] for c in grp}
        if len(yn) < 2:
            continue
        qk = {id(x): elite.side_quality([x]) for x in grp}
        grp.sort(key=lambda x: -(qk[id(x)] if qk[id(x)] is not None else -1e9))
        a, b = grp[0], grp[1]
        v = elite.split(qk[id(a)], qk[id(b)])
        for x in grp[1:]:
            drop_ids.add(id(x))
        if v == "flip":
            drop_ids.add(id(a))
    nflip = len(drop_ids)
    cands = [c for c in cands if id(c) not in drop_ids]
    # live Kalshi check: every pick (and combo leg) must be an open Kalshi market with an ask
    tks = set()
    for c in cands:
        tks.add(c["ticker"])
        for l in c.get("legs") or []:
            tks.add(l["ticker"])
    mk = kalshi.markets(tks)
    print("kalshi markets", len(mk), "of", len(tks), int(time.time()) - now, "s")
    rejected = defaultdict(int)
    if nflip:
        rejected["coin-flip split / light side"] += nflip
    kept, ondeck = [], []
    nok = []  # cut only because Kalshi has no live market/ask (display-only 'Not on Kalshi' list)
    decisions = []

    def ordered_people(c):
        if "anchor" not in c:
            elite.annotate(c)
        big = lambda x: (f(x.get("stake"), 0) or 0) >= rules.MIN_STAKE_USD
        out = ([c["anchor"]] if c.get("anchor") else []) + list(c.get("eliteBackers") or []) + [x for x in c.get("others") or [] if big(x)]
        return out

    def decide(c, what, why):
        if rules.lead_stake(c) < rules.MIN_STAKE_USD:  # Noel: show nothing whose lead capper bet is under $1,000
            return
        decisions.append({"src": c.get("source"), "label": c.get("copyTitle") or "%s — %s %s" % (c.get("game"), c.get("yesNo"), c.get("label")),
                          "ticker": c.get("ticker"), "game": c.get("game"), "sport": c.get("sport") or sport_of(c), "price": c.get("price"),
                          "entry": c.get("entry"), "usd": round(f(c.get("usd"), 0) or 0), "agree": c.get("agree"), "capN": c.get("capN"),
                          "capRoi": c.get("capRoi"), "startTs": c.get("startTs"), "start": pt(c.get("startTs")), "golden": c.get("source") == "poly-proven",
                          "provenVerdict": c.get("provenVerdict"), "what": what, "why": why, "url": c.get("url"), "combo": bool(c.get("combo")),
                          "names": (c.get("cappers") or [])[:3],
                          "who": [{k: x.get(k) for k in ("name", "stake", "med", "dots", "fpnl", "fset", "eliteTier", "q")} for x in ordered_people(c)[:8]],
                          "coldNotes": [{"name": x.get("name"), "why": x.get("eliteWhy")} for x in c.get("coldNotes") or []][:4],
                          "sportT": sport_of(c), "srcSport": c.get("sport"), "matchupFull": matchup_of(c)[0], "matchupSrc": matchup_of(c)[1]})
    for c in cands:
        m = mk.get(c["ticker"])
        if not m or not kalshi.is_open(m):
            rejected["no live Kalshi market"] += 1
            nok.append((c, "no live Kalshi market"))
            decide(c, "cut", ["no live Kalshi market"])
            continue
        live = kalshi.ask(m, c["yesNo"])
        if live is None:
            rejected["no Kalshi ask"] += 1
            nok.append((c, "no Kalshi ask"))
            decide(c, "cut", ["no Kalshi ask"])
            continue
        c["shownPrice"], c["price"] = c.get("price"), live
        c["market"] = {"title": m.get("title"), "yes": m.get("yes_sub_title"), "no": m.get("no_sub_title"), "event": m.get("event_ticker")}
        if c.get("combo"):
            bad = False
            for l in c["legs"]:
                lm = mk.get(l["ticker"])
                if not lm or not kalshi.is_open(lm):
                    bad = True
                    break
                l["title"] = lm.get("title")
                l["url"] = kalshi.event_url(l["ticker"], lm.get("event_ticker"))
                l["ask"] = kalshi.ask(lm, l["yesNo"])
                l["sideText"] = "%s · %s" % ((l["yesNo"] or "").upper(), (lm.get("yes_sub_title") if (l["yesNo"] or "").lower() == "yes" else lm.get("no_sub_title")) or l["label"])
            if bad:
                rejected["combo leg not live on Kalshi"] += 1
                decide(c, "cut", ["combo leg not live on Kalshi"])
                continue
            c["url"] = kalshi.combo_url(c["ticker"])
            c["copyTitle"] = "%d-leg combo: %s" % (len(c["legs"]), " + ".join(l["label"] for l in c["legs"]))
            c["sideText"] = "YES · combo"
        else:
            c["url"] = kalshi.event_url(c["ticker"], m.get("event_ticker"))
            team = m.get("yes_sub_title") if c["yesNo"] == "Yes" else (m.get("no_sub_title") or m.get("yes_sub_title"))
            c["sideText"] = "%s · %s" % (c["yesNo"].upper(), team or c["label"])
            c["copyTitle"] = "%s — %s" % (m.get("title") or c["game"], c["sideText"])
        c["sport"] = sport_of(c)
        if elite.annotate(c) is None:  # Noel (Dec 1): only a proven, hot capper can anchor a pick
            rejected["no elite anchor (hot + proven capper)"] += 1
            notes = ["%s: %s" % (p.get("name"), ", ".join(p.get("eliteWhy") or [p.get("eliteTier") or "?"])) for p in (c.get("people") or [])][:3]
            decide(c, "cut", ["no elite anchor — " + "; ".join(notes)])
            continue
        ex = rules.exclusions(c)  # after annotate so the elite NBA 40–54¢ band can see the anchor
        if ex:
            for r in ex:
                rejected[r] += 1
            decide(c, "cut", ex)
            continue
        c["lanes"] = rules.assign_lanes(c)
        if not c["lanes"]:
            rejected["not in a winning lane"] += 1
            decide(c, "cut", ["not in a winning lane"])
            continue
        g = rules.gates(c, now)
        only_window = g == ["outside today/tomorrow window"]
        if g and not only_window:
            for r in g:
                rejected[r] += 1
            decide(c, "cut", g)
            continue
        c["lane"] = c["lanes"][0]
        c["onDeck"] = only_window
        (ondeck if only_window else kept).append(c)

    # OrcaLayer
    print("kept", len(kept), "ondeck", len(ondeck), "rejected", dict(rejected))
    feeds = orca.feeds() if orca.available() else {}
    print("orca feeds", orca.STATS["calls"], int(time.time()) - now, "s")
    track = feeds.get("trackRecord") or {}
    sports_pct = next((x.get("pct") for x in track.get("by_category") or [] if x.get("category") == "SPORTS"), None)
    final = []
    for c in kept + ondeck:
        if not c.get("cid") and not c.get("combo"):
            hit = tmap.get((c["ticker"], c["yesNo"]))
            if hit:
                c["cid"], c["polySide"] = hit
        info, opts, red = ({}, 0, [])
        if orca.available():
            info, opts, red = orca_enrich(c, feeds, sports_pct)
        c["orca"] = info
        print("  orca", c["ticker"], orca.STATS["calls"], int(time.time()) - now, "s")
        c["redFlags"] = red
        g2 = [r for r in rules.gates(c, now) if r != "outside today/tomorrow window"]
        if g2:
            for r in g2:
                rejected[r + " (OrcaLayer)"] += 1
            decide(c, "cut", [r + " (OrcaLayer)" for r in g2])
            continue
        # pro-check
        if c.get("combo"):
            notes, hold, vv = [], False, "OK"
            for l in c["legs"]:
                pc = procheck.check({"ticker": l["ticker"], "yesNo": l["yesNo"], "price": l.get("ask"), "startTs": l.get("startTs"), "game": l.get("game")},
                                    mk.get(l["ticker"]), now)
                l["pro"] = pc
                hold = hold or pc["hold"]
                if pc["verdict"] == "CAUTION":
                    vv = "CAUTION"
            if len(c["legs"]) >= 4:
                notes.append("4+ legs — long parlays lost (4-legs 0-9 Nov 11-12)")
                vv = "CAUTION"
            pro = {"verdict": "HOLD" if hold else vv, "lines": notes + ["leg checks below"], "points": -4 if vv == "CAUTION" else 0, "hold": hold}
        else:
            pro = procheck.check(c, mk.get(c["ticker"]), now)
        c["pro"] = pro
        if pro.get("hold"):
            rejected["pro-check HOLD (game started)"] += 1
            decide(c, "cut", ["pro-check HOLD (game started)"])
            continue
        c["tier"] = rules.proven_tier(c)
        c["score"] = rules.score(c, {"points": opts}, pro)
        c["score"] = round(c["score"] + elite.boost(c), 2)
        c["verdict"] = rules.verdict(c)
        c["stake"] = rules.stake_note(c["verdict"], c)
        c["maxPay"] = rules.max_pay(c.get("entry"), c["price"])
        c["band"] = rules.band_of(c["price"])
        c["start"] = pt(c.get("startTs"))
        if c["score"] < rules.MIN_SCORE:
            rejected["too weak after OrcaLayer + pro-check"] += 1
            decide(c, "cut", ["score %.1f after OrcaLayer + pro-check (min %d)" % (c["score"], rules.MIN_SCORE)])
            continue
        c["checklist"], c["double"] = extras.checklist(c)
        c["double"] = bool(c["double"] and not c.get("redFlags") and (c.get("pro") or {}).get("verdict") != "CAUTION")
        if c["double"]:
            c["score"] = round(c["score"] + 3, 2)
        c["matchup"] = (c.get("pro") or {}).get("matchup") or c.get("game")
        dot = "🔴" if c["yesNo"] == "No" else "🟢"
        c["copyLine"] = "%s %s — %s (%s · %s)" % (dot, (c.get("market") or {}).get("title") or c["copyTitle"], c["yesNo"].upper(), c["matchup"], pt(c.get("startTs"), "%a %-I:%M %p PT"))
        if c.get("combo"):
            c["copyLine"] = "\n".join("%s %s — %s (%s)" % ("🔴" if (l["yesNo"] or "").lower() == "no" else "🟢", l.get("title") or l["label"], (l["yesNo"] or "").upper(), pt(l.get("startTs"), "%a %-I:%M %p PT")) for l in c["legs"])
        decide(c, "on deck" if c["onDeck"] else "pick", [])
        c["copy"] = "%s | BUY %s at ≤%d¢ | stake %s | %s" % (c["copyTitle"], c["sideText"], round((c["maxPay"] or c["price"]) * 100), c["stake"], c["url"])
        final.append(c)
    final.sort(key=rules.rank_key, reverse=True)
    for c in final:
        c["verdict"] = rules.verdict(c)
        c["stake"] = rules.stake_note(c["verdict"], c)
    # ladder collapse: several lines on one game/market type -> one card, safest line first
    seen_lad = {}
    collapsed = []
    for c in final:
        ev = (c.get("market") or {}).get("event")
        k = (ev, c.get("bt"), c["onDeck"]) if ev and not c.get("combo") and "GAME" not in (c.get("ticker") or "") else None
        if k and k in seen_lad:
            seen_lad[k].setdefault("ladder", []).append({"copyLine": c["copyLine"], "price": c["price"], "url": c["url"], "verdict": c["verdict"]})
            continue
        if k:
            seen_lad[k] = c
        collapsed.append(c)
    final = collapsed
    picks = [c for c in final if not c["onDeck"]]
    deck = [c for c in final if c["onDeck"]]
    # display only: Kalshi YES/NO price + cheaper/pricier vs Polymarket on every pick; 'Not on Kalshi' list (cannot add picks)
    from lib import kmatch  # noqa: E402
    try:
        kmatch.annotate(picks + deck, mk, kmatch.poly_prices([c.get("cid") for c in picks + deck]))
        nok_rows = kmatch.not_on_kalshi(nok, now, rules, elite, sport_of, matchup_of, pt)
    except Exception as e:  # noqa: BLE001
        nok_rows = []
        print("kmatch error", type(e).__name__)
    print("kalshi match", sum(1 for c in picks + deck if (c.get("kx") or {}).get("onKalshi")), "of", len(picks + deck), "· not on Kalshi", len(nok_rows))

    # ledger + grading (picks inside the window only)
    os.makedirs(DATA, exist_ok=True)
    rec = load_record()
    graded = ledger_grade(rec, now)
    for c in picks:
        ledger_add(rec, c, now)
    rec["updatedTs"] = now
    rec["updatedAt"] = pt(now)
    write_json(RECORD_PATH, rec)
    orca.save()

    # display-only notes (Dec 3): Smart Money score, capper rings, screener finds, price check, Kalshi big money.
    # Runs after ranking and the ledger, so it cannot change which picks show or their order.
    tracked_w = {(x.get("wallet") or "").lower() for x in ((P.get("capperHistory") or {}).get("cappers") or [])}
    tracked_w |= {(x.get("wallet") or "").lower() for x in ((P.get("topCappers") or {}).get("cappers") or [])}
    tracked_w.discard("")
    try:
        page_notes = display_notes.annotate(picks + deck, tracked_w)
    except Exception as e:  # noqa: BLE001  notes must never break a scan
        import traceback
        traceback.print_exc()
        page_notes = {"notesError": type(e).__name__}
    orca.save()
    print("notes", json.dumps({k: v for k, v in page_notes.items() if k in ("notesStats", "polywhaler", "notesError")}),
          "tape", len((page_notes.get("kalshiTape") or {}).get("rows") or []), "finds", len(page_notes.get("screenerFinds") or []))
    pmk = kalshi.markets([r["ticker"] for r in rec["picks"].values() if r.get("status") == "open"])
    tmap_cid = {(cid, side): (tk, yn) for (tk, yn), (cid, side) in tmap.items()}
    rank = 0
    for d in decisions:
        if d["src"] in ("poly", "poly-proven") and (d.get("capN") or 0) >= 30:
            d["ranked"] = True
    for d in sorted([d for d in decisions if d.get("ranked")], key=lambda d: -(rules.shrink(d.get("capRoi"), d.get("capN") or 0, 30))):
        rank += 1
        d["rank"] = rank
    strip = ("wallets",)
    poly_tracked = {(x.get("wallet") or "").lower() for x in ((P.get("capperHistory") or {}).get("cappers") or []) if x.get("wallet")}
    poly_backers = {(b.get("wallet") or b.get("name") or "").lower() for g in P.get("comingUp") or [] if isinstance(g, dict)
                    for m in g.get("markets") or [] for sd in m.get("sides") or [] for b in sd.get("backers") or []}
    poly_backers |= {(pp.get("wallet") or "").lower() for pp in ((P.get("provenPicks") or {}).get("picks") or [])}
    poly_backers.discard("")
    k_followed = {(x.get("nickname") or "").lower() for x in K.get("cappers") or [] if x.get("nickname")}
    k_backers = {(b.get("name") or "").lower() for g in K.get("games") or [] for pk in g.get("picks") or [] for b in pk.get("backers") or [] if b.get("name")}
    scan_stats = {"polyTracked": len(poly_tracked), "polyBackersToday": len(poly_backers), "kalshiFollowed": len(k_followed),
                  "kalshiBackersToday": len(k_backers), "orcaWallets": len(ORCA_WALLETS),
                  "uniqueCappers": len(poly_tracked | poly_backers | k_followed | k_backers),
                  "candidates": len(cands), "passGates": len(picks) + len(deck), "picks": len(picks), "onDeck": len(deck)}
    print("scan_stats", json.dumps(scan_stats), flush=True)
    mis = [(d["ticker"], d.get("srcSport"), d["sportT"]) for d in decisions if d.get("srcSport") and d["srcSport"] != d["sportT"]]
    known = sum(1 for d in decisions if d.get("matchupFull") != "matchup unknown")
    print("matchups known %d/%d · sport label mismatches %s" % (known, len(decisions), json.dumps(mis)), flush=True)
    def view(c):
        d = {k: v for k, v in c.items() if k not in strip}
        d["sportT"] = sport_of(c)
        d["matchupFull"], d["matchupSrc"] = matchup_of(c)
        big = ordered_people(c)
        d["people"] = big[:8]
        eb = ([c["anchor"]] if c.get("anchor") else []) + list(c.get("eliteBackers") or [])
        d["bigN"], d["bigTotal"] = len(eb), round(sum(f(x.get("stake"), 0) or 0 for x in eb))
        d["coldNotes"] = [{"name": x.get("name"), "why": x.get("eliteWhy"), "stake": x.get("stake")} for x in c.get("coldNotes") or []][:4]
        for k in ("anchor", "eliteBackers", "others"):
            d.pop(k, None)
        if not c.get("combo"):
            d["oppPeople"] = rules.big_backers(c, opp_people.get((c.get("ticker"), c.get("yesNo"))) or [])[:6]
        return d
    dash = {
        "updatedTs": now, "updatedAt": pt(now), "errors": errors,
        "feeds": {"poly": P.get("refreshedAt") or P.get("scannedAt") or pt(P.get("ts"))},
        "picks": [view(c) for c in picks], "onDeck": [view(c) for c in deck][:30],
        "counts": {"candidates": len(cands), "picks": len(picks), "onDeck": len(deck), "rejected": dict(sorted(rejected.items(), key=lambda x: -x[1]))},
        "lanes": rules.LANES, "record": ledger_summary(rec),
        "decisions": sorted(decisions, key=lambda d: (d["what"] != "pick", d["what"] != "on deck", d.get("startTs") or 0))[:250],
        "double": extras.precision_double(picks), "alerts": extras.alerts(feeds, tmap_cid, now),
        "capperForm": capper_form, "notOnKalshi": nok_rows,
        "kxStats": {"picks": len(picks) + len(deck), "onKalshi": sum(1 for c in picks + deck if (c.get("kx") or {}).get("onKalshi")),
                    "withPolyPrice": sum(1 for c in picks + deck if (c.get("kx") or {}).get("poly") is not None), "notOnKalshi": len(nok_rows)},
        "scanStats": scan_stats,
        "polyAlerts": ((P.get("alerts") or {}).get("alerts") or [])[:30], "top100": extras.top_cappers(P),
        "cashout": extras.cashout(rec, pmk, K, now),
        "guardrails": ["$2–4 a ticket ($5 only for a STRONG 2-leg combo from proven cappers)", "About $40 a day total, never more than ~10% of the balance on one ticket",
                       "Stop after 2 losses in a day; nothing after 7 PM PT if down for the day", "Set bets before the game starts; no live gut bets",
                       "Singles or 2-leg combos only"],
        "orca": {"available": orca.available(), "calls": orca.STATS["calls"], "cached": orca.STATS["cached"],
                 "errors": orca.STATS["errors"][:10], "endpoints": orca.STATS["endpoints"], "smTrackSports": sports_pct,
                 "smTrack": {"lean": track.get("lean"), "against": track.get("against_price")},
                 "alertSummary": {k: (feeds.get("alertSummary") or {}).get(k) for k in ("total_alerts", "total_volume")}},
        "kalshiTape": page_notes.get("kalshiTape"), "screenerFinds": page_notes.get("screenerFinds"),
        "notesStats": page_notes.get("notesStats"), "polywhaler": page_notes.get("polywhaler"),
        "rules": {"minStake": rules.MIN_STAKE_USD, "maxSlip": rules.MAX_SLIP, "maxPrice": rules.MAX_PRICE, "horizon": rules.HORIZON_DAYS},
    }
    try:  # display only: top every shown capper's last-20 strip up from their full settled history (never padded)
        from lib import history  # noqa: E402
        nw = {}
        for c in cands:
            for x in c.get("people") or []:
                if x.get("wallet") and x.get("name"):
                    nw[str(x["name"]).lower()] = x["wallet"]
        dash["last20Fill"] = history.apply(dash, nw)
        dash["last20Fill"]["probe"] = history.probe(sorted(((P.get("capperHistory") or {}).get("cappers") or []), key=lambda c: -(c.get("n") or 0)))
        print("last20 fill", json.dumps({k: v for k, v in dash["last20Fill"].items() if k != "shortNames"}), dash["last20Fill"]["shortNames"][:12])
    except Exception as e:  # noqa: BLE001
        print("last20 fill error", type(e).__name__)
    orca.save()
    write_json(os.path.join(DOCS, "data.json"), encrypt(dash, gate, pw), compact=True)
    slate = {"source": "precision", "ts": now, "updatedAt": pt(now), "picks": [
        {"ticker": c["ticker"], "yesNo": c["yesNo"], "side": c["sideText"], "game": c.get("game"), "startTs": c.get("startTs"),
         "lane": c["lane"], "verdict": c["verdict"], "price": c["price"], "maxPay": c["maxPay"], "url": c["url"], "combo": bool(c.get("combo"))}
        for c in picks]}
    write_json(os.path.join(ROOT, "public_slate.json"), slate)
    print("candidates=%d picks=%d ondeck=%d graded_now=%d orca_calls=%d cached=%d orca_errors=%d" % (
        len(cands), len(picks), len(deck), graded, orca.STATS["calls"], orca.STATS["cached"], len(orca.STATS["errors"])))
    print("rejected:", json.dumps(dict(rejected)))
    for c in picks:
        print("  PICK %s %s %s %s %d¢ (≤%s¢) %s %s score=%s pro=%s" % (c["lane"], c["sport"], c["ticker"], c["yesNo"], round(c["price"] * 100),
              round((c["maxPay"] or 0) * 100), c["verdict"], c["tier"], c["score"], c["pro"]["verdict"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
