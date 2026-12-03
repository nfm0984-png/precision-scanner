"""Daily-cached ESPN public rosters for player-prop team tags. Never guess: if the
player isn't found (or isn't unique), the team is omitted.

NBA / NFL / NHL load every team once a day. NCAA loads only the two teams in the
game (the college slate is too large to prefetch). Source: site.api.espn.com.
"""
from __future__ import annotations

import json, os, re, time, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
UA = {"User-Agent": "precision-scanner/1.0 (paper picks only)"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
PATHS = {
    "NBA": "basketball/nba", "WNBA": "basketball/wnba",
    "NFL": "football/nfl", "NHL": "hockey/nhl",
    "NCAAB": "basketball/mens-college-basketball",
    "NCAAW": "basketball/womens-college-basketball",
    "NCAAF": "football/college-football",
}
# ESPN's NBA abbreviations that differ from the standard tricode. Same team, not a guess.
_NBA_TRICODE = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "WSH": "WAS", "UTAH": "UTA"}
_COLLEGE = {"NCAAB", "NCAAW", "NCAAF"}
_GROUPS = {"basketball/mens-college-basketball": "50", "basketball/womens-college-basketball": "50",
           "football/college-football": "80"}
_MEM = {}  # league -> {"by_name": {norm: [{"abbr","team","id"}]}}


def cache_dir():
    return os.environ.get("ROSTER_CACHE_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".cache", "rosters")


def _today():
    return datetime.now(PT).date().isoformat()


def _norm(s):
    s = re.sub(r"[^a-z0-9 ]", "", (s or "").lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _get(url, tries=2, timeout=20):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(1.2 * (i + 1))
    return None


def _athletes(roster):
    out = []
    for a in (roster or {}).get("athletes") or []:
        if isinstance(a, dict) and a.get("items"):
            out.extend(a["items"])
        elif isinstance(a, dict):
            out.append(a)
    return out


def _abbr(league, raw):
    a = (raw or "").upper()
    if league == "NBA":
        return _NBA_TRICODE.get(a, a)
    return a or None


def _player_names(a):
    names = [a.get("displayName"), a.get("fullName"), a.get("shortName")]
    first, last = (a.get("firstName") or "").strip(), (a.get("lastName") or "").strip()
    if first and last:
        names.append("%s %s" % (first, last))
    return {n for n in (_norm(x) for x in names) if n and " " in n}  # require first + last


def _index_roster(league, roster, team):
    abbr = _abbr(league, team.get("abbreviation") or team.get("abbr"))
    entry = {"abbr": abbr, "team": team.get("displayName") or team.get("name") or "", "id": str(team.get("id") or "")}
    rows = []
    for a in _athletes(roster):
        for n in _player_names(a):
            rows.append((n, entry))
    return rows


def _load_json(path):
    try:
        return json.load(open(path))
    except Exception:  # noqa: BLE001
        return None


def _save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, separators=(",", ":"))
    os.replace(tmp, path)


def _league_index(league):
    """Full-league name index (NBA/NFL/NHL/WNBA), cached for the PT day."""
    if league in _MEM:
        return _MEM[league]
    path = os.path.join(cache_dir(), "%s-%s.json" % (league, _today()))
    cached = _load_json(path)
    if cached and cached.get("by_name"):
        _MEM[league] = cached
        return cached
    espn_path = PATHS.get(league)
    if not espn_path:
        return {}
    d = _get("%s%s/teams?limit=400" % (ESPN, espn_path)) or {}
    teams = []
    try:
        teams = [t.get("team") or t for t in ((d.get("sports") or [{}])[0].get("leagues") or [{}])[0].get("teams") or []]
    except Exception:  # noqa: BLE001
        teams = []
    by_name = {}
    for tm in teams:
        tid = tm.get("id")
        if not tid:
            continue
        ros = _get("%s%s/teams/%s/roster" % (ESPN, espn_path, tid)) or {}
        for n, entry in _index_roster(league, ros, tm):
            by_name.setdefault(n, []).append(entry)
    # de-dupe entries per name
    for n, lst in list(by_name.items()):
        seen, uniq = set(), []
        for e in lst:
            k = e.get("abbr") or e.get("id")
            if k in seen:
                continue
            seen.add(k)
            uniq.append(e)
        by_name[n] = uniq
    out = {"day": _today(), "league": league, "by_name": by_name, "teams": len(teams)}
    _save_json(path, out)
    _MEM[league] = out
    return out


def _college_team_rosters(league, matchup, start_ts):
    """Rosters for the two college teams in this game only, cached per team per PT day."""
    from . import procheck
    espn_path = PATHS.get(league)
    if not espn_path or not matchup or matchup == "Game unknown":
        return {}
    sides = [w.strip() for w in re.split(r"\s+(?:vs\.?|v\.?|at|@)\s+", matchup, flags=re.I) if w.strip()]
    if len(sides) != 2:
        return {}
    evs = list(procheck.events_for(espn_path, start_ts))
    if espn_path in _GROUPS and start_ts:
        day = datetime.fromtimestamp(int(start_ts), PT)
        from datetime import timedelta
        for d in {day.date(), (day + timedelta(days=1)).date(), (day - timedelta(days=1)).date()}:
            sb = _get("%s%s/scoreboard?dates=%s&groups=%s&limit=400" % (
                ESPN, espn_path, d.strftime("%Y%m%d"), _GROUPS[espn_path]))
            evs.extend((sb or {}).get("events") or [])
    game = None
    for e in evs:
        comps = ((e.get("competitions") or [{}])[0].get("competitors") or [])
        if len(comps) < 2:
            continue
        if all(any(procheck.team_match(s, c) for c in comps) for s in sides):
            game = comps
            break
    if not game:
        return {}
    by_name = {}
    for c in game:
        tm = c.get("team") or {}
        tid = tm.get("id")
        if not tid:
            continue
        cpath = os.path.join(cache_dir(), "team-%s-%s-%s.json" % (league, tid, _today()))
        cached = _load_json(cpath)
        if cached and "athletes" in cached:
            ros, meta = {"athletes": cached["athletes"]}, cached.get("team") or tm
        else:
            ros = _get("%s%s/teams/%s/roster" % (ESPN, espn_path, tid)) or {}
            _save_json(cpath, {"team": {"id": tid, "abbreviation": tm.get("abbreviation"),
                                        "displayName": tm.get("displayName")}, "athletes": _athletes(ros)})
            meta = tm
        for n, entry in _index_roster(league, ros if "athletes" in (ros or {}) else {"athletes": _athletes(ros)}, meta):
            by_name.setdefault(n, []).append(entry)
    return {"by_name": by_name}


def _hits(by_name, name):
    n = _norm(name)
    if not n or n not in by_name:
        return []
    seen, out = set(), []
    for e in by_name[n]:
        k = e.get("abbr") or e.get("id")
        if not e.get("abbr") or k in seen:
            continue
        seen.add(k)
        out.append(e)
    return out


def team_of(name, league, matchup=None, start_ts=None):
    """Return a team abbreviation or None. Never guesses.

    If the name matches more than one roster, keep it only when exactly one of
    those teams is a side in this game's matchup.
    """
    if not name or not league:
        return None
    if league in _COLLEGE:
        idx = _college_team_rosters(league, matchup, start_ts)
    else:
        idx = _league_index(league)
    hits = _hits((idx or {}).get("by_name") or {}, name)
    if not hits:
        return None
    if len(hits) == 1:
        return hits[0]["abbr"]
    # disambiguate by the game's two sides when we have a matchup
    sides = []
    if matchup and matchup != "Game unknown":
        sides = [_norm(w) for w in re.split(r"\s+(?:vs\.?|v\.?|at|@)\s+", matchup, flags=re.I) if w.strip()]
    if len(sides) == 2:
        in_game = []
        for h in hits:
            blob = _norm(h.get("team") or "") + " " + _norm(h.get("abbr") or "")
            if any(s and (s in blob or _norm(h.get("abbr")) == s) for s in sides):
                in_game.append(h)
        if len(in_game) == 1:
            return in_game[0]["abbr"]
    return None


def split_prop(bet):
    """('Buddy Hield', '2+ threes') from 'Buddy Hield 2+ threes'. None if not a player prop."""
    m = re.match(r"^(.+?)\s+(\d[\d.]*\+\s*.+)$", (bet or "").strip())
    if not m:
        return None
    name, rest = m.group(1).strip(), m.group(2).strip()
    if not name or name.lower() in {"over", "under"}:
        return None
    return name, rest


def tag_bet(bet, league, matchup=None, start_ts=None):
    """Insert '(CHI)' after the player name when the roster confirms it."""
    parts = split_prop(bet)
    if not parts:
        return bet
    name, rest = parts
    # already tagged
    if re.search(r"\([A-Z]{2,4}\)\s+\d", bet or ""):
        return bet
    abbr = team_of(name, league, matchup=matchup, start_ts=start_ts)
    if not abbr:
        return bet
    return "%s (%s) %s" % (name, abbr, rest)
