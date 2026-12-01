"""Automated pro-check notes (Prizepicks bot checklist, Nov 30 2026), from free ESPN data.

Notes only. The only blocker is HOLD: the game has started (or a key player is ruled out,
which we can't confirm automatically, so injuries are listed as notes). Anything we can't get
is written as "unknown" and never guessed. The Odds API key the checklist names returned 401
on Nov 30, so fair prices come from the DraftKings moneyline ESPN publishes (de-vigged).
"""
from __future__ import annotations

import json, re, time, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
UA = {"User-Agent": "precision-scanner/1.0 (paper picks only)"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
LEAGUES = [
    ("KXNFL", "football/nfl"), ("KXNCAAF", "football/college-football"), ("KXNBA", "basketball/nba"),
    ("KXNCAAMB", "basketball/mens-college-basketball"), ("KXNCAAB", "basketball/mens-college-basketball"),
    ("KXNHL", "hockey/nhl"), ("KXEPL", "soccer/eng.1"), ("KXLALIGA", "soccer/esp.1"), ("KXSERIEA", "soccer/ita.1"),
    ("KXBUNDESLIGA", "soccer/ger.1"), ("KXLIGUE1", "soccer/fra.1"), ("KXUCL", "soccer/uefa.champions"),
    ("KXUEL", "soccer/uefa.europa"), ("KXUECL", "soccer/uefa.europa.conf"), ("KXMLS", "soccer/usa.1"),
    ("KXEREDIVISIE", "soccer/ned.1"), ("KXLIGAPORTUGAL", "soccer/por.1"), ("KXSUPERLIG", "soccer/tur.1"),
    ("KXEFL", "soccer/eng.2"), ("KXLIGAMX", "soccer/mex.1"), ("KXSCOTPREM", "soccer/sco.1"),
]
INJURY_LEAGUES = {"football/nfl", "basketball/nba", "hockey/nhl"}
_CACHE = {}


def espn_path(ticker):
    t = (ticker or "").upper()
    for pre, path in LEAGUES:
        if t.startswith(pre):
            return path
    return None


def _get(url):
    if url in _CACHE:
        return _CACHE[url]
    d = None
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                d = json.load(r)
            break
        except Exception:  # noqa: BLE001
            time.sleep(1.5)
    _CACHE[url] = d
    return d


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower().replace("&", "and")).strip()


def american_to_p(o):
    try:
        v = float(str(o).replace("+", ""))
    except (TypeError, ValueError):
        return None
    if v == 0:
        return None
    return 100.0 / (v + 100.0) if v > 0 else -v / (-v + 100.0)


def devig(ps):
    vals = [p for p in ps if p]
    if len(vals) < 2:
        return None
    tot = sum(vals)
    return [p / tot if p else None for p in ps]


def team_match(name, comp):
    """Kalshi team label vs an ESPN competitor. City-only labels ("New York R") must not match on city alone."""
    n = _norm(name)
    if not n:
        return False
    t = comp.get("team") or {}
    full = [_norm(t.get("displayName")), _norm(t.get("shortDisplayName")), _norm(t.get("name"))]
    if n in [x for x in full if x] or n == _norm(t.get("abbreviation")):
        return True
    disp = _norm(t.get("displayName"))
    if len(n) >= 4 and disp and (disp.startswith(n) or n in disp.split()):
        # "Carolina" -> "Carolina Panthers" is fine unless the label carries an extra initial ("New York R")
        rest = disp[len(n):].strip() if disp.startswith(n) else ""
        return True
    toks = n.split()
    if len(toks) >= 2 and len(toks[-1]) == 1 and disp.startswith(" ".join(toks[:-1])):
        nick = _norm(t.get("name"))
        return bool(nick) and nick.startswith(toks[-1])
    nick = _norm(t.get("name"))
    return bool(nick) and len(nick) >= 4 and (nick in n.split() or n.endswith(nick))


def events_for(path, start_ts):
    day = datetime.fromtimestamp(int(start_ts or time.time()), PT)
    out = []
    for d in {day.date(), (day + timedelta(days=1)).date(), (day - timedelta(days=1)).date()}:
        sb = _get("%s%s/scoreboard?dates=%s" % (ESPN, path, d.strftime("%Y%m%d")))
        out.extend((sb or {}).get("events") or [])
    return out


def _ev_ts(e):
    try:
        return int(datetime.strptime((e.get("date") or "")[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp())
    except Exception:  # noqa: BLE001
        return None


_GROUPS = {"basketball/mens-college-basketball": "50", "football/college-football": "80"}


def find_matchup(ticker, start_ts, game):
    """'Away @ Home' (ESPN full names) only when BOTH sides of the source title match one ESPN game
    within 18h of the start time. Returns None otherwise (never guesses)."""
    path = espn_path(ticker)
    sides = [w for w in re.split(r"\s+(?:vs\.?|v\.?|at|@)\s+", game or "", flags=re.I) if w.strip()]
    if not path or len(sides) != 2:
        return None
    evs = list(events_for(path, start_ts))
    if path in _GROUPS:  # ESPN's default college scoreboard only lists ranked games; display lookup asks for the full slate
        day = datetime.fromtimestamp(int(start_ts or time.time()), PT)
        for d in {day.date(), (day + timedelta(days=1)).date(), (day - timedelta(days=1)).date()}:
            sb = _get("%s%s/scoreboard?dates=%s&groups=%s&limit=400" % (ESPN, path, d.strftime("%Y%m%d"), _GROUPS[path]))
            evs.extend((sb or {}).get("events") or [])
    for e in evs:
        et = _ev_ts(e)
        if start_ts and et and abs(et - int(start_ts)) > 18 * 3600:
            continue
        cs = ((e.get("competitions") or [{}])[0]).get("competitors") or []
        if len(cs) == 2 and all(any(team_match(w.strip(), c) for c in cs) for w in sides):
            home = next(((c.get("team") or {}).get("displayName") for c in cs if c.get("homeAway") == "home"), None)
            away = next(((c.get("team") or {}).get("displayName") for c in cs if c.get("homeAway") == "away"), None)
            if home and away:
                return "%s @ %s" % (away, home)
    return None


def injuries(path):
    if path not in INJURY_LEAGUES:
        return None
    return _get("%s%s/injuries" % (ESPN, path))


def _outs(inj, team_name):
    if not inj:
        return None
    for t in inj.get("injuries") or []:
        if _norm(t.get("displayName")) and (_norm(team_name) in _norm(t.get("displayName")) or _norm(t.get("displayName")) in _norm(team_name)):
            outs = [((i.get("athlete") or {}).get("displayName") or "?") for i in t.get("injuries") or []
                    if (i.get("status") or "").lower() in ("out", "injured reserve", "suspension")]
            return outs
    return []


def verdict(fair, price, moved_against, unknown, untested=False):
    if fair is None:
        return "OK" if not moved_against else "CAUTION"
    gap = (fair - price) * 100 if price is not None else 0
    if fair < 0.48 and gap < 3:
        return "CAUTION"
    if moved_against or untested:
        return "CAUTION"
    if gap >= 3 or (fair >= 0.53 and not unknown):
        return "GOOD"
    return "OK"


def check(pick, market, now_ts):
    """pick: ticker, yesNo, price, entry. market: Kalshi market dict (title, yes_sub_title)."""
    tk = pick.get("ticker") or ""
    path = espn_path(tk)
    team = (market or {}).get("yes_sub_title") or ""
    res = {"verdict": "OK", "lines": [], "fair": None, "points": 0, "hold": False}
    entry, price = pick.get("entry"), pick.get("price")
    if entry and price and price - entry > 0.05:
        res["lines"].append("Kalshi is %d¢ past the whales' entry" % round((price - entry) * 100))
    if not path:
        res["lines"].append("fair: unknown (no free odds feed for this league)")
        return res
    ev, comp_t, comps = None, None, []
    for e in events_for(path, pick.get("startTs")):
        cs = ((e.get("competitions") or [{}])[0]).get("competitors") or []
        hit = [c for c in cs if team_match(team, c)]
        if hit:
            ev, comp_t, comps = e, hit[0], cs
            break
        if pick.get("game") and all(any(team_match(w, c) for c in cs) for w in re.split(r"\s+(?:vs\.?|at|@)\s+", pick.get("game") or "") if w):
            ev, comps = e, cs
            break
    if not ev:
        res["lines"].append("fair: unknown (game not found on ESPN)")
        return res
    comp = (ev.get("competitions") or [{}])[0]
    home = next(((c.get("team") or {}).get("displayName") for c in comps if c.get("homeAway") == "home"), None)
    away = next(((c.get("team") or {}).get("displayName") for c in comps if c.get("homeAway") == "away"), None)
    if home and away:
        res["matchup"] = "%s @ %s" % (away, home)
    state = ((ev.get("status") or {}).get("type") or {}).get("state")
    if state and state != "pre":
        res.update(verdict="HOLD", hold=True)
        res["lines"].append("game already started — entry price no longer applies")
        return res
    odds = (comp.get("odds") or [{}])[0] if comp.get("odds") else {}
    total, details = odds.get("overUnder"), odds.get("details")
    script = []
    if details:
        script.append(details)
    if total:
        script.append("total %s" % total)
    yn = (pick.get("yesNo") or "").lower()
    is_game = "GAME" in tk.upper() and team and _norm(team) not in ("tie", "draw")
    fair, moved_against, move_txt = None, False, "flat"
    ml = odds.get("moneyline") or {}
    if is_game and ml and comp_t is not None:
        side = comp_t.get("homeAway")
        keys = ["home", "away"] + (["draw"] if ml.get("draw") else [])
        close = [american_to_p(((ml.get(k) or {}).get("close") or {}).get("odds")) for k in keys]
        opn = [american_to_p(((ml.get(k) or {}).get("open") or {}).get("odds")) for k in keys]
        fc, fo = devig(close), devig(opn)
        if fc and side in keys:
            p_team = fc[keys.index(side)]
            fair = p_team if yn == "yes" else (1 - p_team if p_team is not None else None)
            if fo and fo[keys.index(side)] is not None and p_team is not None:
                d = (p_team - fo[keys.index(side)]) * 100
                if yn != "yes":
                    d = -d
                if abs(d) >= 1:
                    move_txt = ("toward +%.0f%%" % d) if d > 0 else ("away %.0f%%" % d)
                    moved_against = d <= -2
    prov = ((odds.get("provider") or {}).get("name")) or "book"
    if fair is not None:
        res["fair"] = round(fair, 3)
        gap = (fair - (price or 0)) * 100
        res["lines"].append("fair %.0f%% (%s, no-vig) vs Kalshi %d¢ → %+.0f¢" % (fair * 100, prov, round((price or 0) * 100), gap))
    else:
        res["lines"].append("fair: unknown (%s)" % ("not a moneyline market" if not is_game else "no moneyline posted"))
    res["lines"].append("line move: %s" % move_txt)
    inj = injuries(path)
    if inj is not None:
        notes = []
        for c in comps:
            nm = (c.get("team") or {}).get("displayName") or ""
            outs = _outs(inj, nm)
            if outs:
                notes.append("%s out: %s%s" % ((c.get("team") or {}).get("abbreviation") or nm, ", ".join(outs[:3]), " +%d" % (len(outs) - 3) if len(outs) > 3 else ""))
        res["lines"].append("news: " + ("; ".join(notes) if notes else "no players listed out"))
    else:
        res["lines"].append("news: unknown (no free injury feed for this league)")
    if script:
        res["lines"].append("script: " + " · ".join(script))
    v = verdict(fair, price, moved_against, unknown=(fair is None))
    res["verdict"] = v
    res["points"] = {"GOOD": 3, "OK": 0, "CAUTION": -4}.get(v, 0)
    return res
