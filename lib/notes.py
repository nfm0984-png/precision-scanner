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

from . import orca, polywhaler as pw, kalshi, rosters

WALLET_LOOKUPS_PER_RUN = 8   # Polywhaler single-wallet lookups for backers not on the board (cached 24 h)
SCREENER = {"category": "SPORTS", "min_category_pct": 60, "active_days": 14, "min_resolved": 100, "min_win_rate": 55,
            "min_roi": 5, "min_pnl": 50000, "smart_only": "true", "exclude_farmers": "true", "exclude_bots": "true",
            "sort": "pnl", "limit": 100}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# Usual-stake vs this bet (display only). Median of that wallet's other $10k+ Kalshi
# sports fills already in the Polywhaler tape cache. No extra API calls.
# 🔥 at 3x+ and 🎈 at 0.5x or less, same thresholds as the Polymarket scanner.
USUAL_MIN_N = 3
USUAL_HIGH_X = 3.0
USUAL_FUN_X = 0.5


def _median(xs):
    if not xs:
        return None
    ys = sorted(xs)
    n = len(ys)
    mid = n // 2
    return float(ys[mid]) if n % 2 else (float(ys[mid - 1]) + float(ys[mid])) / 2.0


def trader_ids(r):
    """Stable ids for a tape row: kalshiId first, then each displayed name."""
    ids = []
    kid = str(r.get("kalshiId") or "").strip().lower()
    if kid:
        ids.append(kid)
    # Merged rows may list more than one name; keep each, skip empties.
    for part in str(r.get("trader") or "").split(","):
        n = part.strip().lower()
        if n and n not in ids:
            ids.append(n)
    return ids


def _bet_key(r, tid):
    return (tid, r.get("ticker"), str(r.get("side") or "").upper(), str(r.get("outcome") or "").lower())


def merge_usual_bets(fills):
    """Sum fills on the same market+side+outcome per trader. Returns {tid: [(bet_key, usd), ...]}."""
    acc = {}
    owners = {}
    for r in fills or []:
        ids = trader_ids(r)
        if not ids:
            continue
        try:
            usd = float(r.get("usd") or 0)
        except (TypeError, ValueError):
            usd = 0.0
        if usd <= 0:
            continue
        primary = ids[0]
        k = _bet_key(r, primary)
        acc[k] = acc.get(k, 0.0) + usd
        owners.setdefault(k, set()).update(ids)
    by = {}
    for k, usd in acc.items():
        item = (k, usd)
        for tid in owners.get(k) or [k[0]]:
            by.setdefault(tid, []).append(item)
    return by


def usual_for(row, by=None, fills=None):
    """Compare this row's (merged) stake to the wallet's median other bet.

    Needs USUAL_MIN_N other bets. Otherwise tag='new' (new wallet / not enough history).
    Display only — never used to rank or hide a pick.
    """
    if by is None:
        by = merge_usual_bets(fills or [])
    ids = trader_ids(row)
    # A merged row that mixes two wallets has no single usual stake.
    if len([p for p in str(row.get("trader") or "").split(",") if p.strip()]) > 1:
        return {"med": None, "medN": 0, "mult": None, "tag": "new"}
    others, seen = [], set()
    for tid in ids:
        for k, usd in by.get(tid) or []:
            same = (k[1] == row.get("ticker")
                    and str(k[2] or "").upper() == str(row.get("side") or "").upper()
                    and str(k[3] or "").lower() == str(row.get("outcome") or "").lower())
            if same or k in seen:
                seen.add(k)
                continue
            seen.add(k)
            others.append(usd)
    n = len(others)
    try:
        stake = float(row.get("usd") or 0)
    except (TypeError, ValueError):
        stake = 0.0
    if n < USUAL_MIN_N or stake <= 0:
        return {"med": None, "medN": n, "mult": None, "tag": "new"}
    med = _median(others)
    if not med or med <= 0:
        return {"med": None, "medN": n, "mult": None, "tag": "new"}
    if stake >= USUAL_HIGH_X * med - 1e-9:
        tag = "high"
    elif stake <= USUAL_FUN_X * med + 1e-9:
        tag = "fun"
    else:
        tag = "normal"
    return {"med": int(round(med)), "medN": n, "mult": round(stake / med, 1), "tag": tag}


def attach_usual(rows, fills):
    """Add med/medN/mult/tag to each displayed tape row. Mutates rows, returns them."""
    by = merge_usual_bets(fills)
    for r in rows or []:
        info = usual_for(r, by=by)
        r["med"] = info["med"]
        r["medN"] = info["medN"]
        r["mult"] = info["mult"]
        r["tag"] = info["tag"]
    return rows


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



def parse_ts(s):
    if not s:
        return None
    if isinstance(s, (int, float)):
        return int(s)
    raw = str(s).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        from datetime import datetime
        return int(datetime.fromisoformat(raw).timestamp())
    except ValueError:
        return None


# Longest prefix first. League names come from the Kalshi series ticker, never invented.
_LEAGUE_PREFIX = (
    ("KXNCAAWB", "NCAAW"), ("KXNCAAMB", "NCAAB"), ("KXNCAAF", "NCAAF"), ("KXNCAAB", "NCAAB"),
    ("KXDFBPOKAL", "DFB Pokal"), ("KXLALIGA", "La Liga"), ("KXBUNDESLIGA", "Bundesliga"),
    ("KXLIGUE1", "Ligue 1"), ("KXSERIEA", "Serie A"), ("KXCOPADELREY", "Copa del Rey"),
    ("KXUECL", "UECL"), ("KXUEL", "UEL"), ("KXUCL", "UCL"), ("KXEPL", "EPL"),
    ("KXMLS", "MLS"), ("KXWNBA", "WNBA"), ("KXNFL", "NFL"), ("KXNBA", "NBA"),
    ("KXNHL", "NHL"), ("KXMLB", "MLB"), ("KXUFC", "UFC"), ("KXATP", "ATP"),
    ("KXWTA", "WTA"), ("KXITFW", "ITF"), ("KXITF", "ITF"), ("KXHEISMAN", "Heisman"),
)
_EMO = {
    "NBA": "🏀", "NCAAB": "🏀", "NCAAW": "🏀", "WNBA": "🏀",
    "NFL": "🏈", "NCAAF": "🏈", "Heisman": "🏈",
    "NHL": "🏒", "MLB": "⚾",
    "EPL": "⚽", "UCL": "⚽", "UEL": "⚽", "UECL": "⚽", "MLS": "⚽",
    "La Liga": "⚽", "Serie A": "⚽", "Bundesliga": "⚽", "Ligue 1": "⚽",
    "DFB Pokal": "⚽", "Copa del Rey": "⚽",
    "ATP": "🎾", "WTA": "🎾", "ITF": "🎾", "UFC": "🥊",
}
_SETTLED = {"finalized", "settled", "determined", "closed"}


def league_of(series_ticker):
    t = (series_ticker or "").upper()
    for pre, name in _LEAGUE_PREFIX:
        if t.startswith(pre):
            return name
    return None


def emoji_of(league):
    return _EMO.get(league or "", "🎯")


def matchup_from_event(ev):
    """Full team names from the Kalshi event title ('Cleveland vs Chicago: Threes' →
    'Cleveland vs Chicago'). Never uses abbreviated sub_titles like 'AVL vs EVE'.
    Returns None when the event is not a game (caller may fall back to 'Game unknown')."""
    import re
    if not ev:
        return None
    title = (ev.get("title") or "").strip()
    if re.search(r"\s(vs\.?|@)\s", title, re.I):
        head = re.split(r"\s*[:–—]\s*", title, maxsplit=1)[0].strip()
        if re.search(r"\s(vs\.?|@)\s", head, re.I):
            return head
    return None


def leg_label(m, side):
    """Readable bet text from a Kalshi market. Props keep Kalshi's own stat name
    ('Buddy Hield: 2+ threes' → 'Buddy Hield 2+ threes'). Never invents a stat."""
    import re
    title = (m.get("title") or "").strip().rstrip("?")
    mt = re.match(r"^(.+?):\s*(\d[\d.]*\+.*)$", title)
    if mt:
        return "%s %s" % (mt.group(1), mt.group(2)), None
    sub = m.get("yes_sub_title") if (side or "yes").lower() == "yes" else (m.get("no_sub_title") or m.get("yes_sub_title"))
    sub = (sub or "").strip().rstrip("?")
    src = sub or title
    rt = re.match(r"^Reg(?:ulation)?\s*Time:\s*(.+)$", src, re.I)
    if rt:
        lab = re.sub(r"\s+scored$", "", rt.group(1).strip(), flags=re.I)
        return "%s (reg time)" % lab, None
    ft = re.match(r"^Full Game:\s*(.+)$", sub or "", re.I)
    if ft:
        lab = re.sub(r"\s+scored$", "", ft.group(1).strip(), flags=re.I)
        return lab[0].upper() + lab[1:] if lab else lab, None
    # 'Will over 5.5 goals be scored?' + 'Over 5.5 goals scored' → 'Over 5.5 goals'
    if re.match(r"^will over\b", title, re.I) and sub:
        lab = re.sub(r"\s+scored$", "", sub, flags=re.I)
        return lab, None
    if re.match(r"^who will win\b", title, re.I) and sub:
        return sub, title
    if sub and title.lower().startswith(sub.lower()) and len(title) - len(sub) <= 6:
        return title, None
    if sub and sub.lower() != title.lower():
        return sub, title
    return title or sub, None


def start_ts_of(m, ev=None):
    """Game start from Kalshi occurrence_datetime (not close_time, which can fire early)."""
    ts = parse_ts((m or {}).get("occurrence_datetime"))
    if ts:
        return ts
    return parse_ts((ev or {}).get("occurrence_datetime"))


def game_state(start_ts, status, now=None):
    """upcoming / live / finished / settled. A game that started on a previous PT day
    is finished even if Kalshi is slow to settle. Today's already-started games are Live
    until the market settles."""
    import time
    from datetime import datetime
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
    now = int(now if now is not None else time.time())
    st = (status or "").lower()
    if st in _SETTLED:
        return "settled"
    if start_ts and start_ts <= now:
        if datetime.fromtimestamp(int(start_ts), PT).date() < datetime.fromtimestamp(now, PT).date():
            return "finished"
        return "live"
    return "upcoming"


def when_label(start_ts, state):
    """'Thu Dec 3, 8:15 PM PT' or 'LIVE'. None if we have no confirmed start."""
    if state == "live":
        return "LIVE"
    if not start_ts:
        return None
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.fromtimestamp(int(start_ts), ZoneInfo("America/Los_Angeles")).strftime("%a %b %-d, %-I:%M %p PT")


def result_label(result, side):
    res = (result or "").lower()
    if res not in ("yes", "no"):
        return "Finished"
    return "Hit" if res == (side or "yes").lower() else "Miss"


def _enrich_market(m, ev, side):
    series = (ev or {}).get("series_ticker") or ((m or {}).get("event_ticker") or "").split("-")[0]
    league = league_of(series)
    mu = matchup_from_event(ev)
    # award / non-game events still have a real Kalshi title (e.g. Heisman Trophy Winner)
    if not mu and ev:
        title = (ev.get("title") or "").strip()
        sub = (ev.get("sub_title") or "").strip()
        if title and " vs " not in title.lower():
            mu = ("%s (%s)" % (title, sub)) if sub else title
    st = start_ts_of(m, ev)
    status = (m or {}).get("status")
    state = game_state(st, status)
    bet, _ctx = leg_label(m or {}, side) if m else (None, None)
    if bet:
        bet = rosters.tag_bet(bet, league, matchup=mu or (ev or {}).get("title"), start_ts=st)
    return {
        "league": league, "emoji": emoji_of(league),
        "matchup": mu or "Game unknown",
        "startTs": st, "when": when_label(st, state),
        "state": state, "status": status,
        "result": (m or {}).get("result"),
        "resultLabel": result_label((m or {}).get("result"), side) if state in ("settled", "finished") else None,
        "bet": bet or None,
        "eventTicker": (ev or {}).get("event_ticker") or (m or {}).get("event_ticker"),
    }


def _apply_earliest_kickoff(legs):
    """When the same matchup on the same PT day has more than one occurrence_datetime
    (a totals market sometimes lists a later time than the moneyline), use the earlier one."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
    groups = {}
    for L in legs:
        if not L.get("startTs") or L.get("matchup") in (None, "Game unknown"):
            continue
        day = datetime.fromtimestamp(int(L["startTs"]), PT).date().isoformat()
        key = (L["matchup"], day)
        groups.setdefault(key, []).append(L)
    for grp in groups.values():
        earliest = min(x["startTs"] for x in grp)
        # only collapse small disagreements (≤ 2h), still from Kalshi times
        if max(x["startTs"] for x in grp) - earliest <= 2 * 3600:
            for x in grp:
                if x["startTs"] != earliest and x["state"] in ("upcoming", "live", "finished"):
                    x["startTs"] = earliest
                    x["when"] = when_label(earliest, x["state"])


def clean_tape(t):
    """Readable Kalshi big-money rows: merge fills on the same market+side, hide near-settled
    prices (≥95c or ≤5c) and finished/settled games, biggest first. Each row/leg gets league,
    full matchup, and PT date+kickoff from Kalshi's public API (no Polywhaler call)."""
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
    mve = {}
    for r in rows[:30]:
        tk = str(r.get("ticker") or "")
        if tk.startswith("KXMVE"):
            try:
                mve[tk] = (kalshi._json("%s/markets/%s" % (kalshi.API, tk)) or {}).get("market") or {}
            except Exception:  # noqa: BLE001
                mve[tk] = {}
            if mve[tk]:
                mk[tk] = mve[tk]
    leg_tks = [l.get("market_ticker") for m in mve.values() for l in (m.get("mve_selected_legs") or []) if l.get("market_ticker")]
    try:
        lmk = kalshi.markets(leg_tks[:200]) if leg_tks else {}
    except Exception:  # noqa: BLE001
        lmk = {}
    ev_tks = []
    for m in list(mk.values()) + list(lmk.values()):
        if m.get("event_ticker"):
            ev_tks.append(m["event_ticker"])
    for pm in mve.values():
        for l in pm.get("mve_selected_legs") or []:
            if l.get("event_ticker"):
                ev_tks.append(l["event_ticker"])
    try:
        evs = kalshi.events(ev_tks) if ev_tks else {}
    except Exception:  # noqa: BLE001
        evs = {}

    hidden_finished = 0
    out = []
    for r in rows:
        tk = str(r.get("ticker") or "")
        m = mk.get(tk) or {}
        if m:
            r["yesSub"], r["noSub"], r["mTitle"] = m.get("yes_sub_title"), m.get("no_sub_title"), m.get("title")
            r["url"] = kalshi.event_url(tk, m.get("event_ticker"))
        if tk.startswith("KXMVE"):
            pm = mve.get(tk) or m
            r["url"] = r.get("url") or "https://kalshi.com/markets/kxmvecrosscategory"
            legs = []
            raw = pm.get("mve_selected_legs") or []
            for l in raw:
                lm = lmk.get(l.get("market_ticker")) or {}
                ev = evs.get(l.get("event_ticker") or lm.get("event_ticker"))
                info = _enrich_market(lm, ev, l.get("side"))
                info["side"] = (l.get("side") or "yes").upper()
                info["label"] = info.get("bet") or l.get("market_ticker")
                info["ctx"] = None
                legs.append(info)
            if not legs:
                for part in [x.strip() for x in str(r.get("title") or "").split(",") if x.strip()]:
                    sd, _, txt = part.partition(" ")
                    side = sd.upper() if sd.lower() in ("yes", "no") else "YES"
                    legs.append({"label": txt.replace(": ", " ") if sd.lower() in ("yes", "no") else part,
                                 "side": side, "ctx": None, "matchup": "Game unknown",
                                 "league": None, "emoji": "🎯", "when": None, "state": "upcoming",
                                 "bet": txt.replace(": ", " ") if sd.lower() in ("yes", "no") else part})
            _apply_earliest_kickoff(legs)
            finished = [x for x in legs if x.get("state") in ("settled", "finished")]
            open_legs = [x for x in legs if x.get("state") not in ("settled", "finished")]
            pstate = game_state(start_ts_of(pm), pm.get("status"))
            r["legs"] = legs
            r["openN"] = len(open_legs)
            if pstate in ("settled", "finished") or (legs and not open_legs):
                hidden_finished += 1
                continue
            out.append(r)
            continue
        ev = evs.get(m.get("event_ticker"))
        side = "no" if (r.get("outcome") or "").lower() == "no" else "yes"
        info = _enrich_market(m, ev, side)
        r.update(info)
        r["label"] = info.get("bet") or r.get("label")
        r["ctx"] = None
        if info.get("state") in ("settled", "finished"):
            hidden_finished += 1
            continue
        out.append(r)
    return {"rows": out, "total": round(sum(r.get("usd") or 0 for r in out)), "esportsDropped": t.get("esportsDropped", 0),
            "rawFills": len(t.get("rows") or []), "hiddenSettled": len(merged) - len(rows),
            "hiddenFinished": hidden_finished}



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
    raw = pw.kalshi_tape() if pw.available() else {"rows": [], "allFills": [], "total": 0, "esportsDropped": 0}
    tape = clean_tape(raw)
    attach_usual(tape.get("rows") or [], raw.get("allFills") or raw.get("rows") or [])
    pw.save()
    return {"kalshiTape": tape, "screenerFinds": finds[:40], "notesStats": dict(hits, walletLookups=lookups),
            "polywhaler": pw.stats()}
