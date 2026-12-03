"""Public Kalshi market data (no account, no orders)."""
from __future__ import annotations

import json, time, urllib.parse, urllib.request

API = "https://api.elections.kalshi.com/trade-api/v2"
UA = {"User-Agent": "precision-scanner/1.0 (paper picks only)"}


def _json(url, tries=3, timeout=25):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(1.5 * (i + 1))
    return None


def markets(tickers):
    out = {}
    tickers = sorted({t for t in tickers if t})
    for i in range(0, len(tickers), 20):
        chunk = tickers[i:i + 20]
        d = _json("%s/markets?limit=100&tickers=%s" % (API, urllib.parse.quote(",".join(chunk)))) or {}
        for m in d.get("markets") or []:
            out[m.get("ticker")] = m
        for t in chunk:
            if t not in out:
                m = (_json("%s/markets/%s" % (API, urllib.parse.quote(t))) or {}).get("market")
                if m:
                    out[t] = m
    return out


def events(tickers):
    """Batch-fetch Kalshi events by ticker (public API)."""
    out = {}
    tickers = sorted({t for t in tickers if t})
    for i in range(0, len(tickers), 20):
        chunk = tickers[i:i + 20]
        d = _json("%s/events?limit=200&tickers=%s" % (API, urllib.parse.quote(",".join(chunk)))) or {}
        for e in d.get("events") or []:
            if e.get("event_ticker"):
                out[e["event_ticker"]] = e
        for t in chunk:
            if t not in out:
                e = (_json("%s/events/%s" % (API, urllib.parse.quote(t))) or {}).get("event")
                if e:
                    out[t] = e
    return out

def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ask(m, yes_no):
    yes = (yes_no or "").lower() == "yes"
    v = f(m.get("yes_ask_dollars" if yes else "no_ask_dollars"))
    if v is None:
        c = f(m.get("yes_ask" if yes else "no_ask"))
        v = c / 100.0 if c is not None else None
    return v if v and 0 < v < 1 else None


def bid(m, yes_no):
    yes = (yes_no or "").lower() == "yes"
    v = f(m.get("yes_bid_dollars" if yes else "no_bid_dollars"))
    return v if v and 0 < v < 1 else None


def is_open(m):
    return (m.get("status") or "").lower() in ("active", "open")


def settle_value(m, yes_no):
    st = (m.get("status") or "").lower()
    res = (m.get("result") or "").lower()
    yv = None
    if res in ("yes", "no") and st in ("finalized", "settled", "determined", "closed"):
        yv = 1.0 if res == "yes" else 0.0
    if yv is None:
        return None
    return yv if (yes_no or "").lower() == "yes" else 1.0 - yv


_SERIES = {}


def series_slug(title):
    import re
    return re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")


def event_url(ticker, event_ticker=None):
    """Canonical Kalshi page: /markets/{series}/{series-title-slug}/{event}. (Tested Nov 30: the short
    /markets/{event} form shows "Page Not Found"; this form opens the game.)"""
    ev = (event_ticker or (ticker or "").rsplit("-", 1)[0] or "").upper()
    if not ev:
        return None
    series = ev.split("-")[0]
    if series not in _SERIES:
        d = _json("%s/series/%s" % (API, urllib.parse.quote(series)), tries=2) or {}
        _SERIES[series] = ((d.get("series") or {}).get("title") or "")
    slug = series_slug(_SERIES[series])
    if not slug:
        return "https://kalshi.com/markets_by_ticker/" + urllib.parse.quote(ticker or ev)
    return "https://kalshi.com/markets/%s/%s/%s" % (series.lower(), slug, ev.lower())


def combo_url(ticker):
    return "https://kalshi.com/combos?marketTicker=%s&side=yes" % urllib.parse.quote(ticker or "", safe="")
