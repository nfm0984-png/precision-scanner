"""Polywhaler client (display-only notes). Shared by the Precision and Polymarket scanners.

* Key: POLYWHALER_API_KEY env var (an Actions secret). Never printed, logged or written.
* Daily guard (Noel: 5,000 calls a day across BOTH scanners, target ~100-150):
  - Before the first live call each run, GET /v2/usage (free, does not count) reads the
    account's real usedToday for both scanners. No live call is made once
    usedToday >= min(POLYWHALER_HARD_CAP, dailyLimit - 25). HARD_CAP default 4,500.
  - A local per-scanner counter (.cache/polywhaler_usage.json, reset 00:00 UTC like the
    vendor quota) stops this scanner at POLYWHALER_DAILY_BUDGET (default 250).
  - At most POLYWHALER_RUN_MAX live calls in one run (default 8).
  - Every response is cached with a TTL, so most runs make 0-1 live calls.
* Display only: nothing here is allowed to change which picks rank or show.
"""
from __future__ import annotations

import json, os, re, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://polywhaler.com/api"
HARD_CAP = int(os.environ.get("POLYWHALER_HARD_CAP", "4500"))
DAILY_BUDGET = int(os.environ.get("POLYWHALER_DAILY_BUDGET", "250"))
RUN_MAX = int(os.environ.get("POLYWHALER_RUN_MAX", "8"))
CACHE_DIR = os.environ.get("POLYWHALER_CACHE_DIR") or os.path.join(os.getcwd(), ".cache")
CACHE_PATH = os.path.join(CACHE_DIR, "polywhaler.json")
USAGE_PATH = os.path.join(CACHE_DIR, "polywhaler_usage.json")
TTL = {"tape": 25 * 60, "board": 12 * 3600, "clusters": 12 * 3600, "wallet": 24 * 3600}
STATS = {"calls": 0, "cached": 0, "blocked": 0, "errors": [], "accountUsedToday": None, "dailyLimit": None,
         "scannerToday": 0, "guard": None}
_CACHE = None
_GUARD = None  # None = not checked yet; True = ok; False = blocked


def _key():
    return (os.environ.get("POLYWHALER_API_KEY") or "").strip()


def available():
    return bool(_key())


def _day():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _usage_local():
    try:
        u = json.load(open(USAGE_PATH))
    except Exception:
        u = {}
    if u.get("day") != _day():
        u = {"day": _day(), "calls": 0, "byPath": {}, "history": u.get("history", {})}
        if u.get("history") is None:
            u["history"] = {}
    return u


def _usage_bump(label):
    u = _usage_local()
    u["calls"] = int(u.get("calls") or 0) + 1
    u.setdefault("byPath", {})[label] = int(u["byPath"].get(label) or 0) + 1
    u.setdefault("history", {})[u["day"]] = u["calls"]
    u["history"] = dict(sorted(u["history"].items())[-14:])
    os.makedirs(CACHE_DIR, exist_ok=True)
    json.dump(u, open(USAGE_PATH, "w"), separators=(",", ":"))
    STATS["scannerToday"] = u["calls"]


def _req(path, params=None, timeout=30):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    h = {"Authorization": "Bearer " + _key(), "Accept": "application/json", "User-Agent": "noel-scanners/1.0"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        return json.load(r)


def guard_ok():
    """True when a live call is allowed. Reads the account's real usage once per run (free)."""
    global _GUARD
    if not available():
        return False
    if STATS["calls"] >= RUN_MAX:
        STATS["guard"] = "run cap %d" % RUN_MAX
        return False
    loc = _usage_local()
    STATS["scannerToday"] = int(loc.get("calls") or 0)
    if STATS["scannerToday"] >= DAILY_BUDGET:
        STATS["guard"] = "scanner daily budget %d reached" % DAILY_BUDGET
        return False
    if _GUARD is None:
        try:
            q = ((_req("/v2/usage", timeout=15) or {}).get("data") or {}).get("quota") or {}
            used, lim = int(q.get("usedToday") or 0), int(q.get("dailyLimit") or 0)
            STATS["accountUsedToday"], STATS["dailyLimit"] = used, lim
            cap = min(HARD_CAP, (lim - 25) if lim else HARD_CAP)
            # leave room for this whole run so two scanners cannot overshoot together
            _GUARD = used + RUN_MAX <= cap
            STATS["guard"] = "ok" if _GUARD else "account at %d of cap %d today" % (used, cap)
        except Exception as e:  # noqa: BLE001  usage check failed: stay inside the small run cap only
            _GUARD = STATS["scannerToday"] < min(DAILY_BUDGET, 150)
            STATS["guard"] = "usage check failed (%s); local counter only" % type(e).__name__
    return bool(_GUARD)


def _load():
    global _CACHE
    if _CACHE is None:
        try:
            _CACHE = json.load(open(CACHE_PATH))
        except Exception:
            _CACHE = {}
    return _CACHE


def save():
    if _CACHE is None:
        return
    os.makedirs(CACHE_DIR, exist_ok=True)
    now = time.time()
    keep = {k: v for k, v in _CACHE.items() if now - v.get("t", 0) < 3 * 86400}
    json.dump(keep, open(CACHE_PATH, "w"), separators=(",", ":"))


def get(path, params=None, ttl="tape"):
    url = path + ("?" + urllib.parse.urlencode(sorted((params or {}).items())) if params else "")
    cache = _load()
    ent = cache.get(url)
    if ent and time.time() - ent.get("t", 0) < TTL.get(ttl, 1500):
        STATS["cached"] += 1
        return ent.get("d")
    if not guard_ok():
        STATS["blocked"] += 1
        return ent.get("d") if ent else None
    label = re.sub(r"0x[0-9a-fA-F]{40}", "{wallet}", path)
    STATS["calls"] += 1
    _usage_bump(label)
    try:
        d = _req(path, params)
        cache[url] = {"t": time.time(), "d": d}
        save()
        return d
    except urllib.error.HTTPError as e:
        STATS["errors"].append("%s %s" % (e.code, label))
        if e.code == 404:  # cache "not tracked" so we do not ask again today
            cache[url] = {"t": time.time(), "d": {"notTracked": True}}
            save()
    except Exception as e:  # noqa: BLE001
        STATS["errors"].append("%s %s" % (type(e).__name__, label))
    return ent.get("d") if ent else None


# ------------------------------------------------------------------ esports filter (sports feed only)
_ESPORTS = re.compile(r"\b(dota|cs2|cs:go|counter[- ]strike|valorant|league of legends|\blol\b|overwatch|rocket league|"
                      r"call of duty|rainbow six|r6|starcraft|esports?|e-sports|mobile legends|honor of kings|pubg|apex legends|fortnite)\b", re.I)
_ESPORTS_TK = re.compile(r"^KX(DOTA|CS2|CSGO|LOL|VALORANT|OW|R6|COD|RL|ESPORT|MLBB|HOK|PUBG)", re.I)


def is_esports(t):
    m = t.get("market") or {}
    if (m.get("category") or "").lower() == "esports":
        return True
    if _ESPORTS_TK.match(m.get("ticker") or m.get("marketSlug") or "") or _ESPORTS_TK.match(m.get("eventSlug") or ""):
        return True
    return bool(_ESPORTS.search(m.get("title") or ""))


# ------------------------------------------------------------------ 1) Kalshi big money tape
def normalize_fill(t):
    """One Polywhaler Kalshi fill -> tape row. Display / history only."""
    m = t.get("market") or {}
    tr = t.get("trader") or {}
    try:
        ts = datetime.fromisoformat((t.get("tradedAt") or "").replace("Z", "+00:00")).timestamp()
    except Exception:
        ts = None
    try:
        usd = round(float(t.get("amountUsd") or 0))
    except (TypeError, ValueError):
        usd = 0
    return {"title": m.get("title"), "ticker": m.get("ticker") or m.get("marketSlug"), "event": m.get("eventSlug"),
            "side": t.get("side"), "outcome": t.get("outcome"), "usd": usd, "price": t.get("priceProbability"),
            "ts": ts, "trader": tr.get("name"), "kalshiId": tr.get("kalshiId"),
            "kalshiRank": tr.get("kalshiRank"), "category": m.get("category")}


def kalshi_fills(min_usd=10000, limit=200):
    """Cached Polywhaler Kalshi $10k+ sports fills, esports removed. Same /v2/trades call as kalshi_tape (no extra request)."""
    d = get("/v2/trades", {"venue": "kalshi", "sports": "only", "minAmount": min_usd, "limit": limit}, ttl="tape") or {}
    rows, dropped = [], 0
    for t in d.get("data") or []:
        if is_esports(t):
            dropped += 1
            continue
        rows.append(normalize_fill(t))
    return rows, dropped


def kalshi_tape(min_usd=10000, limit=200, hours=24):
    """Polywhaler Kalshi sports whale fills ($10k+), newest first, esports removed. One call per 25 min at most.

    allFills is the same cached window with no 24h cut, for usual-stake medians only — not written to the page.
    """
    fills, dropped = kalshi_fills(min_usd, limit)
    cutoff = time.time() - hours * 3600
    rows = [r for r in fills if not r.get("ts") or r["ts"] >= cutoff]
    rows.sort(key=lambda r: -(r["ts"] or 0))
    return {"rows": rows, "allFills": fills, "esportsDropped": dropped, "total": round(sum(r["usd"] for r in rows))}


# ------------------------------------------------------------------ 4) Smart Money score (v4, sports=only)
def smart_board(pages=3):
    """Sports-only Smart Money board (v4), top pages x 200. Cached 12 h -> about 6 calls a day per scanner."""
    out, cur = {}, None
    for _ in range(pages):
        p = {"sports": "only", "limit": 200}
        if cur:
            p["cursor"] = cur
        d = get("/v2/smart-money/leaderboard", p, ttl="board") or {}
        for e in d.get("data") or []:
            sm = e.get("smartMoney") or {}
            out[(e.get("wallet") or "").lower()] = {"score": sm.get("score"), "tier": sm.get("tier"), "rank": e.get("rank"),
                                                    "v": sm.get("methodologyVersion"), "style": sm.get("style"),
                                                    "clusterPenalty": sm.get("clusterPenalty")}
        cur = (d.get("pagination") or {}).get("nextCursor")
        if not cur:
            break
    return out


def wallet_score(w):
    """One wallet's Smart Money standing (cached 24 h). Used only for pick backers not on the top board."""
    d = get("/v2/wallets/%s" % w.lower(), ttl="wallet") or {}
    if d.get("notTracked"):
        return {"status": "untracked"}
    x = d.get("data") or {}
    sm = x.get("smartMoney") or {}
    if not x:
        return None
    return {"score": sm.get("score"), "tier": sm.get("tier"), "rank": sm.get("rank"), "v": sm.get("methodologyVersion"),
            "provisional": sm.get("provisional"), "status": x.get("status"), "clusterPenalty": sm.get("clusterPenalty")}


# ------------------------------------------------------------------ 5) capper rings (coordinated wallets)
def clusters(pages=3, min_conf=0.6):
    """Active Polywhaler wallet clusters (wallets that look like one trader). Cached 12 h."""
    by_wallet, cur = {}, None
    for _ in range(pages):
        p = {"active": "true", "minConfidence": min_conf, "limit": 200}
        if cur:
            p["cursor"] = cur
        d = get("/v2/clusters", p, ttl="clusters") or {}
        for c in d.get("data") or []:
            info = {"id": c.get("clusterId"), "size": c.get("size"), "conf": c.get("confidence"),
                    "method": c.get("detectionMethod"), "align": c.get("outcomeAlignment"), "flagged": c.get("flaggedForReview")}
            for w in c.get("wallets") or []:
                by_wallet.setdefault(w.lower(), []).append(info)
        cur = (d.get("pagination") or {}).get("nextCursor")
        if not cur:
            break
    return by_wallet


def rings(wallets, by_wallet):
    """Backers of one pick that share a cluster. Returns [{id, conf, method, wallets:[...]}]."""
    seen = {}
    for w in wallets:
        for c in by_wallet.get((w or "").lower(), []):
            seen.setdefault(c["id"], dict(c, wallets=[]))["wallets"].append(w.lower())
    return [c for c in seen.values() if len(set(c["wallets"])) >= 2]


def stats():
    STATS["scannerToday"] = int(_usage_local().get("calls") or 0)
    return {k: STATS[k] for k in ("calls", "cached", "blocked", "accountUsedToday", "dailyLimit", "scannerToday", "guard")} | {"errors": STATS["errors"][:5]}
