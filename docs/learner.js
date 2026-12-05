/* Learner tab (display only). Shows ONE scanner's paper learning bot: record, picks, and how its strategies are improving.
   Reads the Learning Bot's public data.json (paper only, no secrets, nothing encrypted there) and filters to one feed.
   Changes no scanner pick, gate, ranking, schedule or build step. Same file is used by the Kalshi Scanner and the Polymarket Scanner. */
(function () {
  "use strict";
  var SITE = "https://nfm0984-png.github.io/learning-bot/";
  var NAMES = { kalshi_scanner: "Kalshi Scanner", polymarket_scanner: "Polymarket Scanner" };
  var THEMES = {
    kalshi: { page: "#E8EEF4", card: "#FFFFFF", soft: "#F0F5F9", text: "#0B1A2B", muted: "#3D5568", dim: "#4B6276", line: "#C5D5E3", accent: "#0369A1", accentSoft: "#D6E7F3", pos: "#16A34A", neg: "#DC2626", amber: "#B45309", tile: "#0C2742", tileText: "#FFFFFF", tileMuted: "#93C5FD" },
    poly: { page: "#F4F1FF", card: "#FFFFFF", soft: "#F5F3FF", text: "#0F172A", muted: "#475569", dim: "#64748B", line: "#E2DDF5", accent: "#7C3AED", accentSoft: "#EDE9FE", pos: "#15803D", neg: "#DC2626", amber: "#B45309", tile: "#0B1B33", tileText: "#FFFFFF", tileMuted: "#93C5FD" }
  };
  var CSS = [
    ".lrn{color:var(--l-text);font-family:inherit;line-height:1.4;margin:0 0 24px}",
    ".lrn *{box-sizing:border-box}",
    ".lrn a{color:var(--l-accent);font-weight:700;text-decoration:none}",
    ".lrn-banner{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:12px 14px;border-radius:16px;background:var(--l-card);border:1.5px solid var(--l-amber);margin:0 0 12px}",
    ".lrn-paper{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:850;letter-spacing:.05em;text-transform:uppercase;color:#fff;background:var(--l-amber);border-radius:999px;padding:4px 10px}",
    ".lrn-banner p{margin:0;flex:1 1 240px;font-size:13px;color:var(--l-muted)}",
    ".lrn h2.lrn-h{margin:22px 2px 8px;font-size:12px;font-weight:850;letter-spacing:.08em;text-transform:uppercase;color:var(--l-accent)}",
    ".lrn h3{margin:0;font-size:15px}",
    ".lrn-card{background:var(--l-card);border:1px solid var(--l-line);border-radius:18px;padding:14px;margin:0 0 10px}",
    ".lrn-tiles{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:0 0 8px}",
    ".lrn-tile:last-child{grid-column:span 2}",
    "@media(min-width:620px){.lrn-tiles{grid-template-columns:repeat(5,1fr)}.lrn-tile:last-child{grid-column:auto}}",
    ".lrn-tile{background:var(--l-tile);color:var(--l-tilet);border-radius:16px;padding:12px 12px 10px;min-width:0}",
    ".lrn-tile .l{font-size:11px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:var(--l-tilem)}",
    ".lrn-tile .v{font-size:24px;font-weight:850;line-height:1.15;margin-top:2px;font-variant-numeric:tabular-nums}",
    ".lrn-tile .s{font-size:12px;color:var(--l-tilem);margin-top:2px}",
    ".lrn-tile .v.g{color:#4ADE80}.lrn-tile .v.r{color:#F87171}",
    ".lrn-note{font-size:12.5px;color:var(--l-muted);margin:6px 2px}",
    ".lrn-row{display:flex;gap:10px;align-items:flex-start;padding:11px 0;border-top:1px solid var(--l-line)}",
    ".lrn-row:first-child{border-top:0;padding-top:2px}",
    ".lrn-row .m{flex:1;min-width:0}",
    ".lrn-row .t{font-size:14.5px;font-weight:750;overflow-wrap:anywhere}",
    ".lrn-row .g{font-size:12.5px;color:var(--l-muted);overflow-wrap:anywhere}",
    ".lrn-row .w{font-size:11.5px;color:var(--l-dim);margin-top:2px}",
    ".lrn-res{flex:none;text-align:right;min-width:64px}",
    ".lrn-chip{display:inline-block;font-size:11.5px;font-weight:850;padding:3px 9px;border-radius:999px;background:var(--l-soft);color:var(--l-muted);white-space:nowrap}",
    ".lrn-chip.W{background:#DCFCE7;color:#166534}.lrn-chip.L{background:#FEE2E2;color:#991B1B}.lrn-chip.open{background:var(--l-accentSoft);color:var(--l-accent)}.lrn-chip.nf{background:#FEF3C7;color:#92400E}",
    ".lrn-res .p{font-size:12.5px;font-weight:800;margin-top:3px;font-variant-numeric:tabular-nums}",
    ".lrn .pos{color:var(--l-pos)}.lrn .neg{color:var(--l-neg)}",
    ".lrn-champ{border:2px solid var(--l-accent)}",
    ".lrn-crown{display:inline-block;font-size:11px;font-weight:850;letter-spacing:.06em;text-transform:uppercase;color:#fff;background:var(--l-accent);border-radius:999px;padding:2px 9px;margin-bottom:6px}",
    ".lrn-stats{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}",
    ".lrn-stats .lrn-chip b{color:var(--l-text);margin-left:2px}",
    ".lrn-strat{padding:11px 0;border-top:1px solid var(--l-line)}",
    ".lrn-strat:first-child{border-top:0;padding-top:2px}",
    ".lrn .why{font-size:12.5px;color:var(--l-muted);margin-top:1px}",
    ".lrn-tl{list-style:none;margin:0;padding:0}",
    ".lrn-tl li{padding:9px 0 9px 14px;border-left:3px solid var(--l-line);margin-left:4px;position:relative;font-size:13.5px}",
    ".lrn-tl li.retired{border-left-color:var(--l-neg)}.lrn-tl li.admitted,.lrn-tl li.created{border-left-color:var(--l-accent)}.lrn-tl li.promoted{border-left-color:var(--l-pos)}",
    ".lrn-tl .when{display:block;font-size:11.5px;color:var(--l-dim)}",
    ".lrn details{margin-top:8px}.lrn summary{cursor:pointer;font-size:13px;font-weight:750;color:var(--l-accent)}",
    ".lrn details ul{margin:6px 0 0;padding-left:18px;font-size:12.5px;color:var(--l-muted)}",
    ".lrn-more{display:block;width:100%;margin-top:6px;min-height:40px;border:1.5px solid var(--l-line);background:var(--l-soft);color:var(--l-accent);border-radius:12px;font:800 13px inherit;font-family:inherit;cursor:pointer}",
    ".lrn-foot{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-top:16px;padding:12px 14px;border-radius:16px;background:var(--l-card);border:1px solid var(--l-line);font-size:12.5px;color:var(--l-muted)}",
    ".lrn-btn{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:0 16px;border-radius:999px;border:0;background:var(--l-accent);color:#fff!important;font:800 13px inherit;font-family:inherit;cursor:pointer}",
    ".lrn-btn.ghost{background:var(--l-soft);color:var(--l-accent)!important;border:1.5px solid var(--l-line)}",
    ".lrn-err{padding:12px 14px;border-radius:14px;background:#FEF2F2;border:1px solid #FCA5A5;color:#991B1B;font-size:13px;margin:0 0 10px}",
    ".lrn-empty{padding:14px;text-align:center;color:var(--l-muted);font-size:13.5px}",
    ".lrn-tag{display:inline-block;font-size:10px;font-weight:850;letter-spacing:.04em;text-transform:uppercase;color:var(--l-accent);background:var(--l-accentSoft);border-radius:999px;padding:2px 8px;margin-left:6px;vertical-align:middle}",
    ".lrn-hrow{display:flex;gap:10px;padding:9px 0;border-top:1px solid var(--l-line)}",
    ".lrn-hrow .rk{flex:none;width:22px;font-weight:850;color:var(--l-dim);padding-top:1px;font-variant-numeric:tabular-nums}",
    ".lrn-hrow .m{flex:1;min-width:0}",
    ".lrn-dim{color:var(--l-dim)}"
  ].join("\n");

  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var money = function (n) { return n == null ? "—" : n === 0 ? "$0.00" : (n < 0 ? "-$" : "+$") + Math.abs(n).toFixed(2); };
  var cls = function (n) { return n == null || n === 0 ? "" : n > 0 ? "pos" : "neg"; };
  var cents = function (p) { return p == null ? "—" : Math.round(p * 100) + "¢"; };
  var plural = function (n, a, b) { return n + " " + (n === 1 ? a : b); };
  var shortPt = function (s) { return String(s || "").replace(", 2026", "").replace(/^(\w+ \d+), /, "$1 · "); };
  function startPt(ts) {
    if (!ts) return "";
    try { return new Date(ts * 1000).toLocaleString("en-US", { timeZone: "America/Los_Angeles", weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) + " PT"; } catch (e) { return ""; }
  }
  function pctScore(x) { return x == null ? "—" : (x > 0 ? "+" : "") + (x * 100).toFixed(1) + "%"; }
  function rec(x) { return (x.w || 0) + "–" + (x.l || 0); }
  function cleanWhy(s) {
    return String(s || "").replace(/^Fresh start v1 defaults \([^)]*\):\s*/, "").replace(/\s*Learns only from[^.]*\.?\s*$/, "").trim();
  }

  var PARAMS = { kalshi_require_slate: "slate-only", kalshi_verdicts: "scanner verdicts", kalshi_min_agree: "signals agreeing", min_price: "minimum price", max_price: "maximum price", min_hours_before: "hours before the game", max_hours_before: "hours before the game", min_stake_ratio: "bet size vs usual", poly_min_backers: "backers", poly_min_total_stake: "backers' total stake", poly_max_chase: "price chase limit", poly_require_golden: "Golden picks only", poly_slate_only: "slate-only", verdicts_STRONG: "Strong only", "verdicts_STRONG+GOOD+LEAN": "Strong, Good and Lean" };
  function plain(txt, byId) {
    var t = String(txt || "");
    t = t.replace(/\b[KP]-\d\d \(([^)]*)\)/g, "$1").replace(/\b[KP]-\d\d\b/g, function (id) { return byId && byId[id] ? byId[id].name : id; });
    t = t.replace(/price #¢ outside #–#¢/, "price outside the allowed range");
    t = t.replace(/[a-z]+(?:_[A-Za-z+]+)+/g, function (k) { return PARAMS[k] || k.replace(/_/g, " "); });
    return t;
  }
  function stat(l, v, s, k) { return '<div class="lrn-tile"><div class="l">' + l + '</div><div class="v ' + (k || "") + '">' + v + '</div><div class="s">' + (s || "") + "</div></div>"; }

  function pickRow(t, kind) {
    var chip, pnl = "";
    if (kind === "open") chip = '<span class="lrn-chip open">Open</span>';
    else if (kind === "nofill") chip = '<span class="lrn-chip nf">No fill</span>';
    else { chip = '<span class="lrn-chip ' + esc(t.result) + '">' + (t.result === "W" ? "Won" : "Lost") + "</span>"; pnl = '<div class="p ' + cls(t.pnl) + '">' + money(t.pnl) + "</div>"; }
    var price = kind === "nofill" ? "wanted ≤ " + cents(t.limit) : "paid " + cents(t.fillPrice) + (t.cost != null ? " · $" + Number(t.cost).toFixed(2) : "");
    var start = t.startTs && kind === "open" ? "<br>" + (t.startTs * 1000 < Date.now() ? "Game started " : "Game starts ") + esc(startPt(t.startTs)) : "";
    return '<div class="lrn-row"><div class="m"><div class="t">' + esc(t.label || "") + '</div><div class="g">' + esc(t.game || "") + (t.league ? " · " + esc(t.league) : "") + '</div><div class="w">' + esc(shortPt(t.tsPt)) + " · " + esc(price) + start + '</div></div><div class="lrn-res">' + chip + pnl + "</div></div>";
  }

  function strategyCard(s, champion) {
    var stats = '<div class="lrn-stats"><span class="lrn-chip">Trades <b>' + (s.n || 0) + '</b></span><span class="lrn-chip">Record <b>' + rec(s) + '</b></span><span class="lrn-chip">P&amp;L <b class="' + cls(s.pnl) + '">' + money(s.pnl) + '</b></span><span class="lrn-chip">Score <b>' + (s.n ? pctScore(s.shrunk) : "—") + '</b></span>' + (s.open ? '<span class="lrn-chip">Open <b>' + s.open + "</b></span>" : "") + "</div>";
    return (champion ? '<div class="lrn-card lrn-champ"><span class="lrn-crown">Current champion</span>' : '<div class="lrn-strat">') +
      '<h3>' + esc(s.name) + '</h3><div class="why">' + esc(plain(champion ? cleanWhy(s.why) : s.why)) + "</div>" + stats + "</div>";
  }

  function improvingSummary(P) {
    var ch = P.champion, cs = (P.challengers || []).slice().sort(function (a, b) { return (b.shrunk || -9) - (a.shrunk || -9); });
    var lead = cs[0];
    var s = "Right now the champion is <b>" + esc(ch.name) + "</b> (" + (ch.n ? rec(ch) + ", " + money(ch.pnl) : "no settled paper trades yet") + "). ";
    if (P.promoted && P.promoted.length) s += "A challenger has taken over since the fresh start. ";
    else s += "No challenger has taken over yet. ";
    if (lead) {
      if ((lead.shrunk || -9) > (ch.shrunk || -9)) s += "<b>" + esc(lead.name) + "</b> leads the challengers on score (" + plural(lead.n || 0, "trade", "trades") + "); it needs 15+ trades and a clean shadow record before it can take over.";
      else s += "The champion still scores best of the " + (cs.length + 1) + " strategies being tested.";
    }
    return s;
  }

  function historyLine(h, byId) {
    var nm = function (id) { var x = byId[id]; return x ? "<b>" + esc(x.name) + "</b>" : "<b>" + esc(id) + "</b>"; };
    if (h.kind === "admitted") return "Started testing " + nm(h.id) + ((byId[h.id] && byId[h.id].why) ? " (" + esc(plain(byId[h.id].why, byId)) + ")" : "") + ".";
    if (h.kind === "retired") return "Retired " + nm(h.id) + ((byId[h.id] && byId[h.id].reason) ? ": " + esc(plain(byId[h.id].reason, byId)) : "") + ".";
    if (h.kind === "promoted") return nm(h.id) + " became the new champion." + (h.text ? " " + esc(String(h.text).replace(/^[^:]*:\s*/, "")) : "");
    if (h.kind === "created") return esc(h.text || "Strategy pool started.");
    return esc(h.text || h.kind || "");
  }


  function histRec(x) {
    if (!x || !x.n) return "—";
    return rec(x) + ' <span class="' + cls(x.pnl) + '">' + money(x.pnl) + "</span>" + (x.roi == null ? "" : ' <span class="lrn-dim">(' + (x.roi > 0 ? "+" : "") + x.roi + "%)</span>");
  }
  function historyCard(D, feed) {
    var H = ((D.history || {}).feeds || {})[feed];
    if (!H) return "";
    var name = NAMES[feed] || feed;
    var rows = (H.top || []).slice(0, 8).map(function (x) {
      return '<div class="lrn-hrow"><div class="rk">' + x.rank + '</div><div class="m"><div class="t">' + esc(x.name) + '</div><div class="why">' + esc(x.why || "") + '</div><div class="w">Older 70%: ' + histRec(x.tune) + "<br>Newer 30% (unseen): " + histRec(x.unseen) + "</div></div></div>";
    }).join("");
    var bot = (H.bottom || []).map(function (x) {
      return '<div class="lrn-hrow"><div class="rk">' + x.rank + '</div><div class="m"><div class="t">' + esc(x.name) + '</div><div class="w">Older 70%: ' + histRec(x.tune) + " · Unseen: " + histRec(x.unseen) + "</div></div></div>";
    }).join("");
    var lg = (H.leagues || []).slice(0, 8).map(function (l) {
      return '<div class="lrn-hrow"><div class="m"><div class="t">' + esc(l.league) + '</div><div class="w">' + histRec(l) + "</div></div></div>";
    }).join("");
    var cp = (H.topCappers || []).slice(0, 6).map(function (x) { return esc(x.name) + " " + x.w + "–" + x.l; }).join(" · ");
    var wc = (H.worstCappers || []).slice(0, 4).map(function (x) { return esc(x.name) + " " + x.w + "–" + x.l; }).join(" · ");
    return '<h2 class="lrn-h">What history taught it <span class="lrn-tag">history (backfill)</span></h2>' +
      '<div class="lrn-card"><p class="lrn-note" style="margin-top:0">' + esc(name) + " picks from " + esc(H.from) + " to " + esc(H.to) + ": <b>" + (H.w || 0) + "–" + (H.l || 0) + "</b> graded (" + (H.histGraded || 0) + " from before Dec 4, " + (H.liveGraded || 0) + " live). Rules are ranked on the older 70% (to " + esc(shortPt(H.cutPt)) + ") and checked on the newer 30% they never saw. Training only: this does not count toward the paper record, the trial or the readiness card.</p>" +
      rows +
      (bot ? '<h3 style="margin:12px 0 6px">Weakest rules</h3>' + bot : "") +
      (lg ? '<h3 style="margin:12px 0 6px">Leagues (older 70%, every pick)</h3>' + lg : "") +
      (cp ? '<p class="lrn-note"><b>Best cappers on history:</b> ' + cp + "</p>" : "") +
      (wc ? '<p class="lrn-note"><b>Worst:</b> ' + wc + "</p>" : "") +
      '<p class="lrn-note">Training replay: $4 paper per pick at the first-seen price + 1¢, Kalshi fees, one position per game. Only information known before each game is used. (Live paper trades use $4–$10; this board does not.)</p></div>';
  }

  function render(D, feed, state) {
    var name = NAMES[feed] || feed;
    var B = (D.byFeed || {})[feed] || {};
    var all = (D.trades || []).filter(function (t) { return t.feed === feed; });
    var open = all.filter(function (t) { return t.filled && !t.result; });
    var settled = all.filter(function (t) { return t.filled && t.result; });
    var nofill = all.filter(function (t) { return !t.filled; });
    var by = function (a, b) { return (b.ts || 0) - (a.ts || 0); };
    open.sort(function (a, b) { return (a.startTs || 9e15) - (b.startTs || 9e15); });
    settled.sort(by); nofill.sort(by);
    var stake = D.stake || 4;
    var fs = (D.freshStart || {}).pt || "Dec 4, 2026, 8:15 AM PT";
    var T = D.trial || {};
    var P = ((D.strategies || {}).feeds || {})[feed];
    var S = ((D.screening || {}).feeds || {})[feed];
    var html = "";

    html += '<div class="lrn-banner"><span class="lrn-paper">📝 Paper only · no real money</span><p>This is the ' + esc(name) + "'s own learning bot. It paper-trades each pick this scanner passes at $" + Number(stake).toFixed(0) + " and keeps testing rule changes to get better. It places no bets and changes none of this scanner's picks.</p></div>";

    html += '<h2 class="lrn-h">Learner\'s paper record</h2>';
    html += '<div class="lrn-tiles">' +
      stat("Record", (B.w || 0) + "–" + (B.l || 0), (B.settled || 0) + " settled") +
      stat("Paper P&amp;L", money(B.pnl || 0), "after fees", cls(B.pnl)) +
      stat("Win rate", B.winRate == null ? "—" : B.winRate + "%", B.settled ? "of " + B.settled + " settled" : "no settled picks yet") +
      stat("Open picks", B.open || 0, "waiting to settle") +
      stat("Paper stake", "$" + Number(stake).toFixed(0), "per pick") + "</div>";
    html += '<div class="lrn-note">Counting since the fresh start, ' + esc(fs.replace(", 2026", "")) + ". " + (T.endPt ? "Paper trial runs to " + esc(T.endPt.replace(", 2026", "")) + ". " : "") + "Live trading stays locked until Noel approves.</div>";

    if (S) {
      var rs = (S.reasons || []).slice(0, 3).map(function (r) { return esc(plain(r.reason)) + " (" + r.n + ")"; }).join(" · ");
      html += '<div class="lrn-note"><b>Screened ' + (S.screened || 0) + "</b> picks from this scanner, <b>" + (S.passed || 0) + " passed</b> to paper" + (rs ? ". Most common skip reasons: " + rs : "") + ".</div>";
    }

    html += historyCard(D, feed);

    html += '<h2 class="lrn-h">Open paper picks (' + open.length + ")</h2>";
    html += '<div class="lrn-card">' + (open.length ? open.slice(0, state.openN).map(function (t) { return pickRow(t, "open"); }).join("") + (open.length > state.openN ? '<button type="button" class="lrn-more" data-lrn="more-open">Show all ' + open.length + " open picks</button>" : "") : '<div class="lrn-empty">No open paper picks right now.</div>') + "</div>";

    html += '<h2 class="lrn-h">Settled paper picks (' + settled.length + ")</h2>";
    html += '<div class="lrn-card">' + (settled.length ? settled.slice(0, state.setN).map(function (t) { return pickRow(t, "settled"); }).join("") + (settled.length > state.setN ? '<button type="button" class="lrn-more" data-lrn="more-set">Show more (' + (settled.length - state.setN) + " older)</button>" : "") : '<div class="lrn-empty">Nothing has settled yet. Results show here after each game ends.</div>') + "</div>";
    if (nofill.length) html += '<div class="lrn-card"><div class="lrn-note" style="margin-top:0">Passed the rules but the live price ran past the fill limit, so no paper trade was made:</div>' + nofill.slice(0, 5).map(function (t) { return pickRow(t, "nofill"); }).join("") + "</div>";

    html += '<h2 class="lrn-h">How it\'s improving</h2>';
    if (P && P.champion) {
      html += '<div class="lrn-card"><div style="font-size:14px">' + improvingSummary(P) + "</div>" +
        '<details><summary>How a challenger takes over</summary><ul><li>It replays this scanner\'s own picks since the fresh start on paper, next to the champion, so nothing risks money.</li><li>It needs 15+ trades overall' + ((D.config || {}).loose_bar_ends_pt ? ' (30 after ' + esc(D.config.loose_bar_ends_pt.replace(/, 2026.*/, '')) + ')' : '') + ' and a score above the champion\'s that holds on picks it never saw.</li><li>It also needs 5+ settled shadow trades since joining with no loss, 3+ hours in the pool, and at most one champion change an hour.</li><li>"Score" is average return per $1 staked, pulled toward the average until a strategy has about 15 trades, so one lucky win can\'t top the board.</li></ul></details></div>';
      html += strategyCard(P.champion, true);
      var cs = (P.challengers || []).slice().sort(function (a, b) { return (b.shrunk == null ? -9 : b.shrunk) - (a.shrunk == null ? -9 : a.shrunk); });
      html += '<div class="lrn-card"><h3 style="margin-bottom:8px">Challengers being tested (' + cs.length + ")</h3>" + (cs.length ? cs.map(function (s) { return strategyCard(s, false); }).join("") : '<div class="lrn-empty">No challengers in the pool right now.</div>') + "</div>";

      var byId = {}; [P.champion].concat(P.challengers || []).forEach(function (s) { byId[s.id] = s; });
      (P.retired || []).forEach(function (r) { byId[r.id] = { name: r.name, why: r.why, reason: r.reason }; });
      var hist = (P.history || []).slice(0, state.histN);
      html += '<div class="lrn-card"><h3 style="margin-bottom:6px">Recent changes</h3>' + (hist.length ? '<ul class="lrn-tl">' + hist.map(function (h) { return '<li class="' + esc(h.kind) + '">' + historyLine(h, byId) + '<span class="when">' + esc(shortPt(h.t_pt)) + "</span></li>"; }).join("") + "</ul>" : '<div class="lrn-empty">No changes yet.</div>') +
        ((P.history || []).length > state.histN ? '<button type="button" class="lrn-more" data-lrn="more-hist">Show older changes</button>' : "") + "</div>";
      if ((P.retired || []).length) {
        html += '<div class="lrn-card"><h3 style="margin-bottom:6px">Retired strategies (' + P.retired.length + ")</h3>" + P.retired.map(function (r) {
          var f = (r.final || {}).overall || {};
          return '<div class="lrn-strat"><div class="t" style="font-weight:750">' + esc(r.name) + '</div><div class="why">' + esc(plain(r.reason || "", byId)) + (f.trade_count != null ? " · " + f.wins + "–" + f.losses + " on " + plural(f.trade_count, "trade", "trades") : "") + " · " + esc(shortPt(r.retired_pt)) + "</div></div>";
        }).join("") + "</div>";
      }
    } else {
      html += '<div class="lrn-card"><div class="lrn-empty">This learner has no strategy data yet.</div></div>';
    }

    var st = D.status || {}, lr = st.learner || {}, co = st.collector || {};
    html += '<div class="lrn-foot"><div>Learner data built <b>' + esc(shortPt(D.generatedPt)) + "</b>" + (co.lastRun ? " · picks collected " + esc(shortPt(co.lastRun)) : "") + (lr.lastRun ? " · strategies updated " + esc(shortPt(lr.lastRun)) : "") + '</div><div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="lrn-btn ghost" data-lrn="refresh">↻ Refresh learner</button><a class="lrn-btn" href="' + SITE + '" target="_blank" rel="noopener">Full Learning Bot ↗</a></div></div>';
    return html;
  }

  function injectCss() {
    if (document.getElementById("lrn-css")) return;
    var st = document.createElement("style"); st.id = "lrn-css"; st.textContent = CSS; document.head.appendChild(st);
  }
  function applyTheme(el, th) {
    var map = { page: "page", card: "card", soft: "soft", text: "text", muted: "muted", dim: "dim", line: "line", accent: "accent", accentSoft: "accentSoft", pos: "pos", neg: "neg", amber: "amber", tile: "tile", tilet: "tileText", tilem: "tileMuted" };
    Object.keys(map).forEach(function (k) { el.style.setProperty("--l-" + k, th[map[k]]); });
  }

  // mount(el, {feed:'kalshi_scanner'|'polymarket_scanner', theme:'kalshi'|'poly'}) -> {destroy()}
  function mount(el, opts) {
    injectCss();
    var feed = opts.feed, th = THEMES[opts.theme] || THEMES.kalshi;
    var state = { openN: 20, setN: 20, histN: 6 }, D = null, err = "", dead = false, timer = null, busy = false;
    el.innerHTML = '<div class="lrn"><div class="lrn-card"><div class="lrn-empty">Loading the learner…</div></div></div>';
    var root = el.firstChild; applyTheme(root, th);
    function draw() {
      if (dead || !root) return;
      var dt = root.querySelector("details"), wasOpen = !!(dt && dt.open);
      root.innerHTML = (err ? '<div class="lrn-err">Could not refresh the learner data (' + esc(err) + "). Showing the last copy" + (D ? "" : " — none loaded yet") + '. <a href="' + SITE + '" target="_blank" rel="noopener">Open the Learning Bot ↗</a></div>' : "") + (D ? render(D, feed, state) : "");
      if (wasOpen) { var d2 = root.querySelector("details"); if (d2) d2.open = true; }
    }
    function load() {
      if (dead || busy) return; busy = true;
      return fetch(SITE + "data.json?t=" + Date.now(), { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (j) { D = j; err = ""; }).catch(function (e) { err = (e && e.message) || "network"; })
        .then(function () { busy = false; draw(); });
    }
    root.addEventListener("click", function (ev) {
      var b = ev.target && ev.target.closest ? ev.target.closest("[data-lrn]") : null; if (!b) return;
      var a = b.getAttribute("data-lrn");
      if (a === "refresh") { b.textContent = "Refreshing…"; load(); }
      else if (a === "more-open") { state.openN = 999; draw(); }
      else if (a === "more-set") { state.setN += 30; draw(); }
      else if (a === "more-hist") { state.histN = 99; draw(); }
    });
    load();
    timer = setInterval(function () { if (!el.isConnected) { dead = true; clearInterval(timer); return; } if (document.visibilityState !== "hidden") load(); }, 60000);
    return { destroy: function () { dead = true; clearInterval(timer); } };
  }

  window.LearnerTab = { mount: mount, _render: render };
})();
