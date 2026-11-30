"""OrcaLayer (Polymarket whale data) client for the Precision Scanner.

* Key comes from the ORCA_API_KEY env var (an Actions secret). Never printed, logged or written.
* Every response is cached in .cache/orca.json (Actions cache, not committed) with a TTL per
  endpoint, so a 30-minute scan only refreshes what is stale. The plan allows 600 calls/min; a
  scan uses well under 300 and sleeps between calls.
"""
from __future__ import annotations

import json, os, time, urllib.error, urllib.parse, urllib.request

BASE = "https://orcalayer.com"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(HERE, ".cache", "orca.json")
STATS = {"calls": 0, "cached": 0, "errors": [], "endpoints": {}}
_CACHE = None
MAX_CALLS = int(os.environ.get("ORCA_MAX_CALLS", "320"))

TTL = {
    "feed": 25 * 60,      # whale alerts, clusters, smart-money divergence, hot lists
    "market": 25 * 60,    # per-market smart money / exits
    "book": 10 * 60,
    "wallet": 6 * 3600,   # per-wallet profile, rankings, standing, highlights
    "copy": 24 * 3600,    # copy-check is slow (~8s) and changes slowly
    "slow": 6 * 3600,     # track record
}


def _key():
    return (os.environ.get("ORCA_API_KEY") or "").strip()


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
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    now = time.time()
    keep = {k: v for k, v in _CACHE.items() if now - v.get("t", 0) < 2 * 86400}
    with open(CACHE_PATH, "w") as f:
        json.dump(keep, f, separators=(",", ":"))


def available():
    return bool(_key())


def get(path, params=None, ttl="feed", timeout=30):
    """GET an OrcaLayer endpoint. Returns parsed JSON or None. Uses the cache when fresh."""
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    cache = _load()
    ent = cache.get(url)
    label = path.split("?")[0]
    for part in path.split("/"):
        if part.startswith("0x"):
            label = label.replace(part, "{id}")
    if ent and time.time() - ent.get("t", 0) < TTL.get(ttl, 1500):
        STATS["cached"] += 1
        STATS["endpoints"].setdefault(label, {"calls": 0, "cached": 0, "errors": 0})["cached"] += 1
        return ent.get("d")
    k = _key()
    ep = STATS["endpoints"].setdefault(label, {"calls": 0, "cached": 0, "errors": 0})
    if not k or STATS["calls"] >= MAX_CALLS:
        return ent.get("d") if ent else None
    h = {"Authorization": "Bearer " + k, "x-api-key": k, "User-Agent": "precision-scanner/1.0", "Accept": "application/json"}
    for i in range(3):
        STATS["calls"] += 1
        ep["calls"] += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                if r.status == 202:  # still computing; use the old copy if any
                    return ent.get("d") if ent else None
                d = json.load(r)
            cache[url] = {"t": time.time(), "d": d}
            time.sleep(0.12)
            return d
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503, 504):
                time.sleep(3 * (i + 1))
                continue
            ep["errors"] += 1
            STATS["errors"].append("%s %s" % (e.code, label))
            return ent.get("d") if ent else None
        except Exception as e:  # noqa: BLE001
            ep["errors"] += 1
            STATS["errors"].append("%s %s" % (type(e).__name__, label))
            time.sleep(1)
    return ent.get("d") if ent else None


# ------------------------------------------------------------------ feeds (one call each per scan)
def feeds():
    out = {}
    out["alerts"] = get("/api/v2/whale-alerts", {"minutes": 720, "category": "Sports", "smart_only": "true", "min_usd": 500, "limit": 200}) or {}
    out["clusters"] = get("/api/v2/conviction-clusters", {"min_whales": 3, "limit": 200}) or {}
    out["whaleClusters"] = get("/api/analytics/whale-clusters", {"minutes": 720, "min_whales": 3, "limit": 100}) or {}
    out["divergence"] = get("/api/analytics/sm-divergence") or {}
    out["trackRecord"] = get("/api/analytics/sm-track-record", ttl="slow") or {}
    out["flips"] = get("/api/v2/whale-flips", {"days": 3, "limit": 200}) or {}
    out["hotTraders"] = get("/api/v2/hot-traders") or {}
    out["hotMarkets"] = get("/api/v2/markets/hot", {"minutes": 180, "limit": 100}) or {}
    out["topWhales7d"] = get("/api/v2/home/top-whales-7d") or {}
    out["bigPositions"] = get("/api/v2/whale-alerts/big-positions", {"category": "Sports", "min_usd": 5000, "limit": 200}) or {}
    out["smFlow"] = get("/api/analytics/smart-money-flow") or {}
    out["alertSummary"] = get("/api/v2/whale-alerts/summary", {"minutes": 720}) or {}
    return out


def market(cid):
    return get("/api/v2/market/%s" % cid, ttl="market") or {}


def market_exits(cid):
    return get("/api/v2/market/%s/exits" % cid, {"days": 2}, ttl="market") or {}


def market_book(cid):
    return get("/api/v2/market/%s/book" % cid, ttl="book") or {}


def wallet(w):
    """Profile bundle: overview/stats/style/habits/form_vs_price, rankings (skill), standing, highlights, copy-check."""
    return {
        "overview": get("/api/v2/wallet/%s" % w, {"view": "sports"}, ttl="wallet") or {},
        "rankings": (get("/api/v2/wallet/%s/rankings" % w, ttl="wallet") or {}).get("rankings") or {},
        "standing": get("/api/v2/wallet/%s/standing" % w, ttl="wallet") or {},
        "highlights": get("/api/v2/wallet/%s/highlights" % w, ttl="wallet") or {},
        "copy": get("/api/v2/whale/%s/copy-check" % w, {"days": 60}, ttl="copy", timeout=45) or {},
    }
