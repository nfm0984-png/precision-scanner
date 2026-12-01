"""Capper form strips: ordered W/L/P results (oldest -> newest), real graded data only. Display-only."""
from statistics import median

N = 10
_MAP = {"win": "W", "won": "W", "loss": "L", "lost": "L", "push": "P", "void": "P"}


def _result(p):
    return _MAP.get(str(p.get("status") or p.get("result") or "").lower())


def _name(p):
    return p.get("capper") or p.get("nickname") or p.get("name") or ""


def _pid(p, fallback=""):
    return p.get("id") or fallback or "|".join(str(p.get(k) or "") for k in ("capper", "nickname", "ticker", "yesNo", "startTs"))


def _pnl_vol(p, result):
    """Flat P&L and volume from a Kalshi pick when cost/contracts are present."""
    try:
        cost = float(p.get("cost") or 0)
    except (TypeError, ValueError):
        cost = 0.0
    try:
        contracts = float(p.get("contracts") or 0)
    except (TypeError, ValueError):
        contracts = 0.0
    if p.get("pnl") is not None:
        try:
            pnl = float(p["pnl"])
        except (TypeError, ValueError):
            pnl = None
    elif cost or contracts:
        if result == "W":
            pnl = (contracts - cost) if contracts else None
        elif result == "L":
            pnl = -cost if cost else None
        else:
            pnl = 0.0
    else:
        pnl = None
    vol = cost if cost else None
    return pnl, vol


def _ingest_picks(rows, picks):
    """Add graded ticks. Existing pick ids are kept (scanner_record wins over later sources)."""
    if isinstance(picks, dict):
        items = picks.items()
        # baked last-20 map: {name: {dots, pnl, n, vol?}} — no individual ticks
        if picks and all(isinstance(v, dict) and ("dots" in v or "w" in v) and "status" not in v and "ticker" not in v for v in list(picks.values())[:3]):
            return {"baked": picks}
        for pid, p in items:
            if not isinstance(p, dict):
                continue
            r = _result(p)
            name = _name(p)
            key = _pid(p, pid)
            if r and name and key not in rows:
                rows[key] = (name, p.get("startTs") or p.get("gradedTs") or 0, r, p)
    elif isinstance(picks, list):
        for p in picks:
            if not isinstance(p, dict):
                continue
            r = _result(p)
            name = _name(p)
            key = _pid(p)
            if r and name and key not in rows:
                rows[key] = (name, p.get("startTs") or p.get("gradedTs") or 0, r, p)
    return {}


def kalshi_last20(scanner_record, trial_picks, n=20, extras=None):
    """Last-n Kalshi results per capper from every available graded source.

    Official Kalshi profile W-L is not a bet sequence, and bet_size_history has no
    results, so a capper with a long official book may still have a short tape.
    We merge scanner_record, trial_picks, src/last20.json, and any extra pick lists,
    deduped by pick id (or capper+ticker+side+start). When a baked last-20 strip is
    longer than the reconstructed tape, the baked strip is kept.
    """
    rows = {}
    baked = {}
    _ingest_picks(rows, (scanner_record or {}).get("picks") or {})
    _ingest_picks(rows, (trial_picks or {}).get("picks") or [])
    extra_list = extras if isinstance(extras, (list, tuple)) else ([extras] if extras else [])
    for ex in extra_list:
        if not ex:
            continue
        if isinstance(ex, dict) and "picks" in ex:
            got = _ingest_picks(rows, ex.get("picks"))
            baked.update(got.get("baked") or {})
        else:
            got = _ingest_picks(rows, ex)
            baked.update(got.get("baked") or {})
    by = {}
    pnl_by = {}
    vol_by = {}
    for name, ts, r, p in sorted(rows.values(), key=lambda x: x[1]):
        k = name.lower()
        by.setdefault(k, []).append(r)
        pnl, vol = _pnl_vol(p, r)
        pnl_by.setdefault(k, []).append(pnl)
        vol_by.setdefault(k, []).append(vol)
    out = {}
    for k, seq in by.items():
        ticks = seq[-n:]
        pnls = pnl_by[k][-n:]
        vols = vol_by[k][-n:]
        pnl = sum(x for x in pnls if x is not None) if any(x is not None for x in pnls) else None
        vol = sum(x for x in vols if x is not None) or None
        out[k] = {"dots": "".join(ticks), "pnl": None if pnl is None else round(pnl, 2),
                  "vol": None if vol is None else round(vol, 2), "n": len(ticks)}
    for name, rec in (baked or {}).items():
        k = str(name).lower()
        dots = "".join(ch for ch in str(rec.get("dots") or "").upper() if ch in "WLP")[-n:]
        if not dots:
            continue
        cur = out.get(k, {"dots": "", "pnl": None, "vol": None, "n": 0})
        if len(dots) >= len(cur.get("dots") or ""):
            out[k] = {"dots": dots, "pnl": rec.get("pnl") if rec.get("pnl") is not None else cur.get("pnl"),
                      "vol": rec.get("vol") if rec.get("vol") is not None else cur.get("vol"),
                      "n": rec.get("n") or len(dots)}
    return out


def kalshi_seq(scanner_record, trial_picks, n=N, extras=None):
    """Kalshi Scanner's graded picks per capper, as name -> W/L/P strip (oldest -> newest)."""
    return {k: v["dots"] for k, v in kalshi_last20(scanner_record, trial_picks, n=n, extras=extras).items()}


def poly_seq(payload, n=N):
    """Polymarket Scanner capper ledger: last20.dots is already oldest -> newest (pushes skipped)."""
    out = {}
    for c in ((payload or {}).get("capperHistory") or {}).get("cappers") or []:
        d = "".join(x for x in str((c.get("last20") or {}).get("dots") or "").upper() if x in "WLP")[-n:]
        for key in (c.get("name"), c.get("wallet")):
            if d and key:
                out[str(key).lower()] = d
    return out


def kalshi_medians(bet_hist):
    out = {}
    for name, bets in ((bet_hist or {}).get("cappers") or {}).items():
        costs = [float(b.get("cost") or 0) for b in bets or [] if (b.get("cost") or 0) > 0]
        if len(costs) >= 5:
            out[name.lower()] = round(median(costs), 2)
    return out


def merge(*maps):
    out = {}
    for m in maps:
        for k, v in (m or {}).items():
            if len(v) > len(out.get(k, "")):
                out[k] = v
    return out
