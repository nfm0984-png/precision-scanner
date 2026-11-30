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


def event_url(ticker, event_ticker=None):
    ev = event_ticker or (ticker or "").rsplit("-", 1)[0]
    return "https://kalshi.com/markets/" + ev.lower() if ev else None


def combo_url(ticker):
    return "https://kalshi.com/combos?marketTicker=%s&side=yes" % urllib.parse.quote(ticker or "", safe="")
