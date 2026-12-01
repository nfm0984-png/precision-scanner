# Precision Scanner

**Paper / display only. Never places a bet.** Live page: https://nfm0984-png.github.io/precision-scanner/ (same passcode as the Kalshi Scanner).

Only the pick lanes the graded scoreboard says win, every pick copy-ready on Kalshi (market, side, pay-up-to price, $2–5 stake, direct link):
Kalshi 2-leg combos, soccer (both scanners), Polymarket underdogs under 40¢, Polymarket proven-whale $500+ picks, single proven whales.
Cut: NBA singles, tennis, props, Kalshi singles 55–82¢, 5+ whale pileups, 3+ leg combos, regine/falcon999, coin-flip splits.
Gates: lead capper bet $1,000+ (smaller backers hidden), MM/bot filter, jackpot filter, flipped whales, ≤6¢ worse than entry, 3–90¢, today/tomorrow window, live Kalshi market.

Inputs (read-only): the Kalshi and Polymarket scanners' encrypted data, public Kalshi market data, OrcaLayer (secret `ORCA_API_KEY`),
free ESPN odds/injuries for the pro-check. The live scanners are not changed.

Outputs: `docs/data.json` (encrypted), `public_slate.json` and `data/precision_record.json` (plain, no capper names; the
Scanner Scoreboard grades the record at flat $1). Runs on GitHub Actions every 30 minutes (`.github/workflows/scan.yml`).
