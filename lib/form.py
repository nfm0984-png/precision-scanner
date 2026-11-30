"""Capper form strips: ordered W/L/P results (oldest -> newest), real graded data only. Display-only."""
from statistics import median

N = 20
_MAP = {"win": "W", "won": "W", "loss": "L", "lost": "L", "push": "P", "void": "P"}


def kalshi_seq(scanner_record, trial_picks, n=N):
    """Kalshi Scanner's graded picks per capper (scanner_record + trial_picks), deduped by pick id, ordered by start."""
    rows = {}
    for pid, p in ((scanner_record or {}).get("picks") or {}).items():
        r = _MAP.get(str(p.get("status") or "").lower())
        if r and p.get("capper"):
            rows[pid] = (p["capper"], p.get("startTs") or 0, r)
    for p in (trial_picks or {}).get("picks") or []:
        r = _MAP.get(str(p.get("status") or "").lower())
        pid = p.get("id")
        if r and p.get("nickname") and pid and pid not in rows:
            rows[pid] = (p["nickname"], p.get("startTs") or 0, r)
    by = {}
    for name, ts, r in sorted(rows.values(), key=lambda x: x[1]):
        by.setdefault(name.lower(), []).append(r)
    return {k: "".join(v[-n:]) for k, v in by.items()}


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
