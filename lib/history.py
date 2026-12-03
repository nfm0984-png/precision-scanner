"""Display-only last-20 backfill (Noel, Dec 3): every capper shown on the page gets up to 20 real settled results.

The Polymarket scanner's ledger only looks back 90 days, so some cappers show fewer than 20 dots. For those, read the
wallet's full settled history from OrcaLayer (/whale/{w}/backtest: netted resolved positions, includes unredeemed
losers) and keep sports bets of $500+ (same floor as the scanner's ledger) with no date limit. Nothing is padded: a
capper with fewer than 20 real settled bets keeps the real count ("12 of 20"). Only the display fields (dots, fset,
fpnl) change. The elite/hot model reads dots20, which is never touched here, so picks and scores cannot move.
"""
from __future__ import annotations

from datetime import datetime

from lib import orca

MIN_COST = 500.0
MAX_WALLETS = 40  # per run (each is one cached OrcaLayer call, 6h cache)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _ts(p):
    for k in ("resolved_at", "last_trade_ts", "closed"):
        v = p.get(k)
        if v in (None, ""):
            continue
        n = _f(v)
        if n is not None:
            return n
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
    return 0.0


def settled(positions, n=20, min_cost=MIN_COST):
    """-> (dots 'WL..' oldest->newest last n, pnl of those, total real settled bets found) from backtest rows."""
    rows = []
    for p in positions or []:
        cat = str(p.get("category") or "").upper()
        if cat and cat not in ("SPORTS", "SPORT"):
            continue
        cost = _f(p.get("net_cost"))
        won = p.get("won")
        if cost is None or cost < min_cost or won not in (True, False):
            continue
        pnl = _f(p.get("pnl"))
        rows.append((_ts(p), "W" if won else "L", pnl))
    rows.sort(key=lambda r: r[0])
    last = rows[-n:]
    pnls = [r[2] for r in last if r[2] is not None]
    return "".join(r[1] for r in last), (round(sum(pnls), 2) if pnls else None), len(rows)


def fetch(wallet):
    d = orca.get("/api/v2/whale/%s/backtest" % wallet, {"limit": 500}, ttl="wallet", timeout=45) or {}
    return settled(d.get("positions") or [])


def _people(dash):
    for key in ("picks", "onDeck"):
        for c in dash.get(key) or []:
            for k in ("people", "oppPeople"):
                for x in c.get(k) or []:
                    yield x
    for r in dash.get("notOnKalshi") or []:
        for x in r.get("people") or []:
            yield x
    for d in dash.get("decisions") or []:
        for x in d.get("who") or []:
            yield x


def apply(dash, name_wallet):
    """Backfill short strips in place; returns stats. name_wallet: lowercase capper name -> wallet."""
    people = list(_people(dash))
    names = {}
    for x in people:
        nm = str(x.get("name") or "").lower()
        if nm and nm not in names:
            names[nm] = x
    stats = {"cappers": len(names), "full": 0, "backfilled": 0, "short": 0, "noWallet": 0, "calls": 0, "shortNames": []}
    got = {}
    todo = [nm for nm, x in names.items() if len(str(x.get("dots") or "")) < 20]
    for nm in todo[:MAX_WALLETS]:
        w = (names[nm].get("wallet") or name_wallet.get(nm) or "").lower()
        if not w:
            stats["noWallet"] += 1
            continue
        if not orca.available():
            break
        dots, pnl, total = fetch(w)
        stats["calls"] += 1
        got[nm] = (dots, pnl, total)
    for x in people:
        nm = str(x.get("name") or "").lower()
        r = got.get(nm)
        if r and len(r[0]) > len(str(x.get("dots") or "")):
            x["dots"], x["fset"], x["backfill"] = r[0], len(r[0]), "orca"
            if r[1] is not None:
                x["fpnl"] = r[1]
    seen = set()
    for x in people:
        nm = str(x.get("name") or "").lower()
        if not nm or nm in seen:
            continue
        seen.add(nm)
        n = len(str(x.get("dots") or ""))
        if n >= 20:
            stats["full"] += 1
        else:
            stats["short"] += 1
            stats["shortNames"].append("%s:%d" % (x.get("name"), n))
        if x.get("backfill"):
            stats["backfilled"] += 1
    stats["shortNames"] = stats["shortNames"][:30]
    return stats


def probe(capper_rows):
    """One-wallet self-check of the OrcaLayer field names: a tracked capper whose ledger strip is short. Not displayed."""
    if not orca.available():
        return None
    for c in capper_rows:
        have = len("".join(ch for ch in str((c.get("last20") or {}).get("dots") or "").upper() if ch in "WLP"))
        if have < 20 and c.get("wallet"):
            dots, pnl, total = fetch(c["wallet"])
            return {"name": c.get("name"), "ledger": have, "orca": len(dots), "orcaSettledSports500": total}
    return None
