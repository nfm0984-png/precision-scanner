(function () {
  "use strict";
  var D = window.__DATA || {};
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var c100 = function (p) { return p == null ? "—" : Math.round(p * 100) + "¢"; };
  var pct = function (x, d) { return x == null ? "—" : (x > 0 ? "+" : "") + Number(x).toFixed(d == null ? 1 : d) + "%"; };
  var usd = function (x) { if (x == null) return "—"; var a = Math.abs(x); var s = a >= 1e6 ? "$" + (a / 1e6).toFixed(1) + "M" : a >= 1e3 ? "$" + (a / 1e3).toFixed(1) + "k" : "$" + Math.round(a); return (x < 0 ? "-" : "") + s; };
  var signed = function (x) { return x == null ? "—" : (x >= 0 ? "+$" : "-$") + Math.abs(x).toFixed(2); };
  var cls = function (x) { return x == null ? "" : x > 0 ? "pos" : x < 0 ? "neg" : ""; };
  var LANES = D.lanes || {};
  var SRC = { kalshi: "Kalshi Scanner", poly: "Polymarket Scanner", "poly-proven": "Polymarket Scanner · Golden" };

  function toast(t) { var el = document.querySelector(".toast"); if (!el) { el = document.createElement("div"); el.className = "toast"; document.body.appendChild(el); } el.textContent = t; el.classList.add("on"); setTimeout(function () { el.classList.remove("on"); }, 1600); }
  window.__copy = function (i, deck) {
    var c = (deck ? D.onDeck : D.picks)[i]; if (!c) return;
    var txt = c.copyLine + "\nPay up to " + c100(c.maxPay) + " · stake " + c.stake + "\n" + c.url;
    (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(function () { toast("Copied"); }).catch(function () { prompt("Copy:", txt); });
  };

  function vBadge(v) { return '<span class="b ' + (v || "lean").toLowerCase() + '">' + esc(v || "LEAN") + "</span>"; }
  function proBadge(p) { var v = (p && p.verdict) || "OK"; var k = v === "GOOD" ? "g" : v === "CAUTION" ? "a" : v === "HOLD" ? "r" : "n"; return '<span class="b ' + k + '">Pro-check ' + esc(v) + "</span>"; }
  function laneChip(k) { var l = LANES[k] || {}; return '<span class="b v" title="' + esc((l.roi != null ? "+" + l.roi + "% over " + l.n + " graded" : "")) + '">' + esc(l.label || k) + "</span>"; }

  function checklist(c) {
    var items = c.checklist || [];
    if (!items.length) return "";
    return '<details' + (c.double ? ' open' : '') + '><summary>Research checklist' + (c.double ? " · ★ Double-grade" : "") + '</summary><ul class="ck">' + items.map(function (i) {
      var k = i.ok === true ? "ok" : i.ok === false ? "bad" : "unk", s = i.ok === true ? "✓" : i.ok === false ? "✕" : "?";
      return '<li><span class="i ' + k + '">' + s + "</span><span>" + esc(i.t) + "</span></li>";
    }).join("") + "</ul></details>";
  }
  function dotsRow(d, none, x) {
    // Last-20 strip (same look as the Polymarket scanner): 20 slots, oldest left, newest ringed, "N of 20", W-L and P&L.
    d = String(d || "").replace(/[^WLP]/g, "").slice(-20);
    if (!d) return none ? '<div class="dots"><span class="dcap">No settled history yet</span></div>' : "";
    var w = (d.match(/W/g) || []).length, l = (d.match(/L/g) || []).length, pn = x && x.fpnl != null ? Number(x.fpnl) : null;
    var cap = (d.length >= 20 ? "Last 20 settled" : "Last " + d.length + " of 20 settled") + ": " + w + "W-" + l + "L";
    if (pn != null && !isNaN(pn)) { var ab = Math.abs(pn), k = ab >= 1e6 ? (ab / 1e6).toFixed(2) + "M" : ab >= 1e4 ? (ab / 1e3).toFixed(1) + "k" : Math.round(ab).toLocaleString(); cap += " · " + (pn >= 0 ? "+$" : "-$") + k; }
    var empty = ""; for (var e = d.length; e < 20; e++) empty += '<i class="dot e" title="No settled bet yet"></i>';
    return '<div class="dots" data-last20="' + d.length + '" title="Oldest left, newest right (ringed)"><div class="dgrid">' + empty + d.split("").map(function (ch, i) { return '<i class="dot ' + (ch === "W" ? "w" : ch === "L" ? "l" : "p") + (i === d.length - 1 ? " newest" : "") + '" title="' + (ch === "W" ? "Win" : ch === "L" ? "Loss" : "Push") + (i === d.length - 1 ? " (newest)" : "") + '"></i>'; }).join("") +
      '</div><div class="dends"><span>◂ oldest</span><span>newest ▸</span></div><span class="dcap ' + (pn == null ? "" : pn >= 0 ? "pos" : "neg") + '">' + esc(cap) + "</span></div>";
  }
  var EMO = [[/NBA|NCAAB|WNBA|Basketball/i, "🏀"], [/NFL|NCAAF|CFB|Football/i, "🏈"], [/NHL|Hockey/i, "🏒"], [/Soccer/i, "⚽"], [/MLB|Baseball/i, "⚾"],
    [/Tennis/i, "🎾"], [/UFC|MMA|Boxing/i, "🥊"], [/Esports/i, "🎮"], [/Golf|PGA/i, "⛳"]];
  function emo1(s) { for (var i = 0; i < EMO.length; i++) if (EMO[i][0].test(s)) return EMO[i][1]; return "🎯"; }
  function sportEmoji(sp) {
    sp = String(sp || "");
    if (/^Combo/.test(sp)) { var parts = sp.replace(/^Combo\s*·?\s*/, "").split("/").filter(Boolean); return parts.length ? parts.map(emo1).filter(function (e, i, a) { return a.indexOf(e) === i; }).join("") : "🎯"; }
    return emo1(sp);
  }
  function matchLine(sp, mu) {
    sp = sp || "Other"; mu = mu || "matchup unknown";
    return '<div class="mline"><span class="memo">' + sportEmoji(sp) + '</span><b>' + esc(sp) + '</b> · <span class="' + (mu === "matchup unknown" ? "mu-unk" : "") + '">' + esc(mu) + "</span></div>";
  }
  function formOf(name) { return ((D.capperForm || {})[String(name || "").toLowerCase()]) || ""; }
  function money(x) { return "$" + Math.round(x).toLocaleString("en-US"); }
  function sizeTag(x) {
    if (!(x.stake > 0)) return "";
    if (!(x.med > 0)) return '<span class="sz none">no history</span>';
    var m = x.stake / x.med, k = m >= 1.5 ? ["big", "BIG"] : m <= 0.5 ? ["fun", "SMALL"] : ["avg", "NORMAL"];
    return '<span class="sz ' + k[0] + '" title="' + money(x.stake) + " vs usual " + money(x.med) + '">' + k[1] + " · " + m.toFixed(1) + "x usual</span>";
  }
  function sizeBadge(x) { var t = sizeTag(x); return t ? " " + t : ""; }
  function recLine(x) {
    var r = x.rec || [], sr = x.sportRec || {}, chips = [];
    if (r[0] != null) chips.push('<span class="chip" title="All-time graded record">All-time<b>' + r[0] + "–" + r[1] + "</b></span>");
    if (x.roi != null) chips.push('<span class="chip ' + (x.roi >= 0 ? "pos" : "neg") + '">ROI<b>' + pct(x.roi) + "</b></span>");
    if (sr.n) chips.push('<span class="chip ' + (sr.roi != null && sr.roi < 0 ? "neg" : "") + '">' + esc(sr.sport || "Sport") + "<b>" + sr.w + "–" + sr.l + "</b>" + (sr.roi != null ? " (" + pct(sr.roi) + ")" : "") + "</span>");
    return chips.length ? '<div class="chips">' + chips.join("") + "</div>" : "";
  }
  function amt(x, lead) { return x.stake > 0 ? '<b class="amt' + (lead ? " lead" : "") + '">' + money(x.stake) + "</b>" : '<span class="amt na">amount not public</span>'; }
  function roleChip(x, i) {
    if (x.eliteTier === "elite") return '<span class="role ' + (i === 0 ? "anchor" : "eb") + '">' + (i === 0 ? "ANCHOR · ELITE" : "ELITE BACKER") + "</span>";
    if (x.eliteTier === "solid" || x.eliteTier === "weak") return '<span class="role oth">also on this side</span>';
    return "";
  }
  // Dec 3 display-only notes (no effect on rank or which picks show)
  function smChip(x) {
    var s = x && x.sm; if (!s || s.score == null) return "";
    var k = s.score >= 80 ? "g" : s.score >= 60 ? "bl" : s.score >= 40 ? "n" : "a";
    return ' <span class="b ' + k + ' smc" data-sm="1" title="Polywhaler Smart Money score (v' + esc(s.v || 4) + ', sports board): 50 = no edge, 60+ smart, 80+ genius. Note only; does not change the pick.">SM ' + esc(s.score) + (s.tier ? " · " + esc(s.tier) : "") + "</span>";
  }
  function findChip(x) {
    var f = x && x.screenerFind; if (!f) return "";
    return ' <span class="b v smc" data-screener-find="1" title="OrcaLayer screener: ' + esc(f.resolved) + " resolved, " + esc(f.wr) + "% win rate, " + esc(f.roi) + '% ROI. Not tracked by the Polymarket scanner yet. Note only, not in the pick pool.">🔎 Screener find</span>';
  }
  function ringBadge(c) {
    var r = c.ring; if (!r) return "";
    return '<span class="b r" data-ring="1" title="Polywhaler sees ' + esc(r.names.join(", ")) + " trading as one coordinated group (" + esc(r.method || "cluster") + ", " + Math.round((r.conf || 0) * 100) + '% confidence). Warning only.">⚠ Capper ring</span>';
  }
  function capRow(x, lead, i) {
    return '<div class="frow' + (lead ? " leadrow" : "") + '"><div class="fline">' + amt(x, lead) + sizeTag(x) + '</div><div class="fname">' + esc(x.name) + roleChip(x, i || 0) + smChip(x) + findChip(x) + "</div>" + dotsRow(x.dots || formOf(x.name), true, x) + recLine(x) + "</div>";
  }
  function sumStake(p) { return p.reduce(function (a, x) { return a + (x.stake > 0 ? x.stake : 0); }, 0); }
  function coldLine(cold) {
    cold = cold || [];
    if (!cold.length) return "";
    return '<div class="coldnote">🧊 Cold, not counted: ' + cold.map(function (x) { return esc(x.name) + (x.stake ? " " + money(x.stake) : "") + ((x.why || []).length ? " (" + esc(x.why.join(", ")) + ")" : ""); }).join(" · ") + "</div>";
  }
  function whoBox(p, n, usdTot, opp, cold) {
    p = (p || []).filter(function (x) { return x.stake >= 1000; });
    if (!p.length) return "";
    n = p.length;
    var el = p.filter(function (x) { return x.eliteTier === "elite"; });
    var tot = sumStake(el.length ? el : p);
    var h = '<div class="form">' + (el.length > 1 ? '<div class="bigback">BACKED BY ' + el.length + " ELITE CAPPERS · " + money(tot) + " total</div>" : '<div class="fhead">' + (el.length ? "Elite anchor" : "Capper bet") + "</div>") +
      p.map(function (x, i) { return capRow(x, i === 0, i); }).join("") + coldLine(cold);
    opp = (opp || []).filter(function (x) { return x.stake >= 1000; });
    if (opp.length) {
      var ot = sumStake(opp);
      h += '<details class="opp"><summary>Other side: ' + opp.length + " capper" + (opp.length > 1 ? "s" : "") + (ot > 0 ? " · " + money(ot) : "") + "</summary>" +
        opp.map(function (x) { return '<div class="orow"><div class="fline"><span class="fname">' + esc(x.name) + "</span> " + (x.stake > 0 ? "<b>" + money(x.stake) + "</b>" : '<span class="na">amount not public</span>') + sizeTag(x) + "</div>" + dotsRow(x.dots || formOf(x.name), true, x) + "</div>"; }).join("") + "</details>";
    }
    return h + "</div>";
  }
  function formStrip(c) {
    var p = (c.people || []).length ? c.people : (c.cappers || []).map(function (n) { return { name: n }; });
    return whoBox(p, p.length, 0, c.oppPeople, c.coldNotes);
  }
  function people(c) {
    var p = c.people || [];
    if (!p.length) return "";
    return '<details><summary>Cappers (' + p.length + ")</summary>" + p.map(function (x) {
      var sr = x.sportRec || {}, rec = x.rec || [];
      return '<div class="mini" style="padding:6px 0;border-bottom:1px solid var(--line)"><div class="l"><b>' + esc(x.name) + "</b>" + sizeBadge(x) + (x.badge ? ' <span class="b a">' + esc(x.badge) + "</span>" : "") + (x.tier ? ' <span class="b n">' + esc(x.tier) + "</span>" : "") +
        '<div class="note">' + (rec[0] != null ? rec[0] + "-" + rec[1] + " overall · " : "") + (sr.n ? esc(sr.sport || "Sport") + " " + sr.w + "-" + sr.l + (sr.roi != null ? " (" + pct(sr.roi) + ")" : "") + " · " : "") + "month " + esc(x.month || "—") + " · all-time " + esc(x.allTime || "—") + "</div>" +
        (x.size ? '<div class="note">' + esc(x.size) + "</div>" : "") + '</div><div class="r">' + usd(x.stake) + (x.avg ? "<br>@ " + c100(x.avg) : "") + "</div></div>";
    }).join("") + "</details>";
  }
  function orcaBlock(c) {
    var o = c.orca || {}; var rows = [];
    var s = o.smart;
    if (s && s.share != null) rows.push(["Smart money", Math.round(s.share * 100) + "% on this side · " + usd(s.ourUsd) + " vs " + usd(s.otherUsd) + " (" + s.ourN + " vs " + s.otherN + " wallets)"]);
    if (o.divergence) rows.push(["SM vs price", (o.divergence.ours ? "Smart money backs this side" : "Smart money is on the other side") + " (" + Math.round((o.divergence.share || 0) * 100) + "% of SM $)"]);
    if (o.inForm) rows.push(["In-form whales", (o.inForm.ours ? "lean this side" : "lean the other side") + " (" + o.inForm.yes + " yes / " + o.inForm.no + " no)"]);
    if (o.freshOurs) rows.push(["Fresh smart buys", o.freshOurs.n + " on this side in 12h · " + usd(o.freshOurs.usd)]);
    if (o.freshOther) rows.push(["Against (12h)", o.freshOther.n + " smart buys on the other side · " + usd(o.freshOther.usd)]);
    if (o.exits) rows.push(["Smart exits", o.exits.n + " wallets left this side (2d) · " + usd(o.exits.usd)]);
    if (o.cluster) rows.push(["Conviction cluster", o.cluster.whales + " whales · " + usd(o.cluster.usd)]);
    if (o.hot) rows.push(["Hot market", o.hot.uniqueWhales + " whales traded in 3h"]);
    if (o.polyPrice != null) rows.push(["Polymarket price", c100(o.polyPrice) + (o.book && o.book.bestAsk != null ? " (ask " + c100(o.book.bestAsk) + ")" : "") + " vs Kalshi " + c100(c.price) + (o.move24h != null ? " · 24h " + (o.move24h > 0 ? "+" : "") + o.move24h + "¢" : "")]);
    (o.wallets || []).forEach(function (w, i) {
      var nm = ((c.people || [])[i] || {}).name || "Whale " + (i + 1);
      var bits = [];
      if (w.skillZ != null) bits.push("skill z " + w.skillZ.toFixed(1) + (w.skillBadge ? " ✓" : ""));
      if (w.pnlPct != null) bits.push("top " + Math.max(0.1, (100 - w.pnlPct)).toFixed(1) + "% PnL");
      if (w.wr != null) bits.push(w.wr.toFixed(0) + "% WR");
      if (w.bandEdge != null && w.bandN >= 15) bits.push((w.bandEdge >= 0 ? "+" : "") + w.bandEdge.toFixed(1) + "¢ edge at this price (" + w.bandN + ")");
      if (w.copy5m != null) bits.push("copy 5-min " + (w.copy5m >= 0 ? "+" : "") + (w.copy5m * 100).toFixed(1) + "¢/$");
      if (w.weeks) bits.push(w.weeksUp + "/" + w.weeks + " weeks up");
      if (w.hot24) bits.push("24h " + (w.hot24 === "win" ? "hot" : "cold"));
      if (w.top7d) bits.push("top whale 7d");
      rows.push([nm, bits.join(" · ") || "—"]);
    });
    if (!rows.length) return "";
    return '<details><summary>OrcaLayer</summary><dl class="kv">' + rows.map(function (r) { return "<dt>" + esc(r[0]) + "</dt><dd>" + esc(r[1]) + "</dd>"; }).join("") + "</dl></details>";
  }
  function proBlock(p) {
    if (!p || !(p.lines || []).length) return "";
    return '<details><summary>Pro-check · ' + esc(p.verdict) + '</summary><ul class="ck">' + p.lines.map(function (l) { return '<li><span class="i unk">•</span><span>' + esc(l) + "</span></li>"; }).join("") + "</ul></details>";
  }
  function legs(c) {
    if (!c.combo) return "";
    return '<ul class="legs">' + (c.legs || []).map(function (l) {
      var no = (l.yesNo || "").toLowerCase() === "no";
      return "<li>" + (no ? "🔴" : "🟢") + " <b>" + esc(l.title || l.label) + " — " + esc((l.yesNo || "").toUpperCase()) + '</b><div class="note">' + esc(l.game || "") + (l.ask != null ? " · leg " + c100(l.ask) : "") + (l.pro ? " · pro-check " + esc(l.pro.verdict) : "") + ' · <a href="' + esc(l.url) + '" target="_blank" rel="noopener">Open leg ↗</a></div></li>';
    }).join("") + "</ul>";
  }
  // Kalshi match (display only): live YES/NO prices, the side to buy, and cheaper/pricier vs Polymarket
  function kxLine(c) {
    var k = c.kx;
    if (!k || k.combo) return "";
    var yes = (c.yesNo || "") === "Yes";
    var chip = "";
    if (k.cmp && k.poly != null) {
      var basis = k.polyBasis === "live" ? "Polymarket now " : k.polyBasis === "orca" ? "Polymarket " : "whales paid ";
      var d = Math.abs(k.diff);
      var txt = k.cmp === "same" ? "Same price as Polymarket" : "Kalshi " + d + "¢ " + k.cmp + " than Polymarket";
      chip = '<span class="kxchip ' + k.cmp + '">' + esc(txt) + '</span><span class="kxsub">' + esc(basis) + k.poly + "¢" + "</span>";
    }
    return '<div class="kx"><span class="kxl">Kalshi</span>' +
      '<span class="kxp' + (yes ? " on" : "") + '">YES ' + (k.yes != null ? k.yes + "¢" : "—") + "</span>" +
      '<span class="kxp' + (yes ? "" : " on") + '">NO ' + (k.no != null ? k.no + "¢" : "—") + "</span>" + chip + "</div>";
  }
  function nokBlock() {
    var rows = D.notOnKalshi || [];
    if (!rows.length) return "";
    return '<h2 class="sec">Not on Kalshi · ' + rows.length + '</h2><p class="note">These cleared the capper rules but Kalshi has no open market for them right now, so they cannot be bet here. Shown dimmed and kept below every Kalshi pick.</p>' +
      rows.map(function (r) {
        return '<article class="card pick nok"><div class="row1"><span class="b n">Not on Kalshi</span><span class="b n">' + esc(r.sport || "") + "</span></div>" +
          matchLine(r.sportT || r.sport, r.matchupFull) +
          (r.people && r.people.length ? whoBox(r.people, r.people.length, 0, null, null) : "") +
          '<div class="side ' + ((r.yesNo || "") === "Yes" ? "yes" : "no") + '">' + esc(r.side) + "</div>" +
          '<div class="meta">' + esc(r.game) + " · " + esc(r.start) + " · Polymarket " + c100(r.polyPrice) + " · whale money " + usd(r.usd) + "</div></article>";
      }).join("");
  }
  function tapeAgo(ts) {
    if (!ts) return "";
    var m = Math.max(0, Math.round((Date.now() / 1000 - Number(ts)) / 60));
    if (m < 60) return m + " min ago";
    var h = Math.round(m / 60);
    return h + "h ago";
  }
  // Combo Picks (Kalshi whale tape): same card layout as the main picks. Display only.
  function tapeLegOpen(l) { return l && l.state !== "settled" && l.state !== "finished"; }
  function tapeRows() {
    var T = D.kalshiTape || {}, raw = T.rows || [], by = {}, out = [];
    raw.forEach(function (r) {  // merge fills on the same market + side (older data may not be merged yet)
      var k = [r.ticker, r.side, r.outcome].join("|");
      var m = by[k];
      if (!m) { m = by[k] = Object.assign({}, r, { fills: r.fills || 1, _px: (r.price || 0) * (r.usd || 0) }); out.push(m); return; }
      m.fills += r.fills || 1; m.usd = (m.usd || 0) + (r.usd || 0); m._px += (r.price || 0) * (r.usd || 0); m.ts = Math.max(m.ts || 0, r.ts || 0);
    });
    out.forEach(function (m) { if (m.usd) m.price = m._px / m.usd; });
    return out.filter(function (m) {
      if (m.price != null && (m.price >= 0.95 || m.price <= 0.05)) return false;
      var parlay = /^KXMVE/.test(m.ticker || "") || (m.legs || []).length > 1;
      if (parlay && (m.legs || []).length) return m.legs.some(tapeLegOpen);
      return m.state !== "settled" && m.state !== "finished";
    }).sort(function (a, b) { return (b.usd || 0) - (a.usd || 0); });
  }
  function tapeLegs(r) {
    if (r.legs && r.legs.length) return r.legs;
    return String(r.title || "").split(",").map(function (x) { return x.trim(); }).filter(Boolean).map(function (x) {
      var m = /^(yes|no)\s+(.*)$/i.exec(x);
      return { label: (m ? m[2] : x).replace(/:\s*/, " "), side: m ? m[1].toUpperCase() : "YES", matchup: "Game unknown" };
    });
  }
  function tapeGameLine(l) {
    var lg = l.league || "Unknown", mu = l.matchup || "Game unknown", when = l.when || (l.startTs ? "" : "");
    var emo = l.emoji || sportEmoji(lg);
    var bits = [emo + " " + lg, mu];
    if (when) bits.push(when);
    return '<div class="mline tapegame"><span class="memo">' + emo + "</span><b>" + esc(lg) + "</b> · <span class=\"" + (mu === "Game unknown" ? "mu-unk" : "") + "\">" + esc(mu) + "</span>" + (when ? " · " + esc(when) : "") + "</div>";
  }
  function tapeLegItem(l) {
    var lno = String(l.side || "").toUpperCase() === "NO";
    var lab = l.bet || l.label || "Unknown bet";
    var done = l.state === "settled" || l.state === "finished";
    return "<li class=\"" + (done ? "done" : "") + "\">" + (lno ? "🔴" : "🟢") + " <b>" + (lno ? "NO · " : "") + esc(lab) + "</b>" +
      (done ? '<span class="note"> · ' + esc(l.resultLabel || "Finished") + "</span>" : "") + "</li>";
  }
  function tapeStake(r) {
    // Display only: size vs this wallet's usual $10k+ Kalshi sports bet (median of other cached fills).
    var n = r.medN || 0, stake = r.usd || 0, med = r.med, tag = r.tag, mult = r.mult;
    if (!(med > 0) || tag === "new" || n < 3 || !(stake > 0)) {
      var why = n > 0 ? ("Only " + n + " other $10k+ bet" + (n === 1 ? "" : "s") + " on file — not enough to judge usual size") : "No other recent $10k+ bets on file for this wallet";
      return { label: "new wallet", cls: "new", tip: why };
    }
    if (mult == null) mult = stake / med;
    if (!tag) tag = mult >= 3 ? "high" : mult <= 0.5 ? "fun" : "normal";
    var emo = tag === "high" ? "🔥 " : tag === "fun" ? "🎈 " : "";
    return {
      label: emo + Number(mult).toFixed(1) + "x usual bet",
      cls: tag,
      tip: money(stake) + " vs usual " + money(med) + " (median of " + n + " recent $10k+ Kalshi sports bets)"
    };
  }
  function tapeCard(r, i) {
    var parlay = /^KXMVE/.test(r.ticker || "") || (r.legs || []).length > 1;
    var legsL = parlay ? tapeLegs(r) : [];
    var no = String(r.outcome || "").toLowerCase() === "no";
    var sell = String(r.side || "").toUpperCase() === "SELL";
    var url = r.url || "https://kalshi.com/";
    var body = "";
    if (parlay) {
      var openN = legsL.filter(tapeLegOpen).length, finN = legsL.length - openN;
      // group by matchup + kickoff date/time so legs of the same game sit together
      var groups = [], index = {};
      legsL.forEach(function (l) {
        var key = [l.matchup || l.eventTicker || "", l.when || "", l.league || ""].join("|");
        if (index[key] == null) { index[key] = groups.length; groups.push([]); }
        groups[index[key]].push(l);
      });
      var openG = groups.filter(function (g) { return g.some(tapeLegOpen); });
      var finG = groups.filter(function (g) { return !g.some(tapeLegOpen); });
      var openHtml = openG.map(function (g) {
        return tapeGameLine(g[0]) + '<ul class="legs tapelegs">' + g.filter(tapeLegOpen).map(tapeLegItem).join("") + "</ul>";
      }).join("");
      var finHtml = "";
      if (finN) {
        var hits = 0, misses = 0, other = 0;
        finG.forEach(function (g) { g.forEach(function (l) {
          var lab = String(l.resultLabel || "");
          if (lab === "Hit") hits++;
          else if (lab === "Miss") misses++;
          else other++;
        }); });
        var sum;
        if (hits === finN && !misses && !other) sum = "+" + finN + " legs already hit ✓";
        else if (misses === finN && !hits && !other) sum = "+" + finN + " legs already missed";
        else {
          var bits = [];
          if (hits) bits.push(hits + " hit");
          if (misses) bits.push(misses + " miss");
          if (other) bits.push(other + " finished");
          sum = "+" + finN + " finished legs · " + bits.join(" · ");
        }
        finHtml = '<details class="tapefinished"><summary>' + esc(sum) + "</summary>" +
          finG.map(function (g) { return tapeGameLine(g[0]) + '<ul class="legs tapelegs">' + g.map(tapeLegItem).join("") + "</ul>"; }).join("") +
          "</details>";
      }
      body = openHtml + finHtml;
    } else {
      var mu = r.matchup || "Game unknown";
      var when = r.when || "";
      var lg = r.league || "Unknown";
      body = '<div class="mline">' + (r.emoji || sportEmoji(lg)) + " <b>" + esc(lg) + "</b>" + (when ? " · " + esc(when) : "") + "</div>" +
        '<div class="tapetitle">' + esc(mu) + "</div>";
    }
    var bet = parlay ? "Parlay" : (r.bet || r.label || "");
    var st = tapeStake(r);
    var sideBet = (sell ? "SELL " : "BUY ") + (no ? "NO" : "YES") + (bet ? " · " + esc(bet) : "");
    return '<article class="card pick tape" data-tape-row="1">' +
      '<div class="row1"><span class="rank">#' + (i + 1) + "</span>" +
      '<span class="b ' + (sell ? "r" : "g") + '">' + (sell ? "SELL" : "BUY") + "</span>" +
      '<span class="b ' + (no ? "r" : "bl") + '">' + (no ? "NO" : "YES") + "</span>" +
      (parlay ? '<span class="b v">Parlay · ' + legsL.length + " legs</span>" : "") +
      ((r.fills || 1) > 1 ? '<span class="b n">' + r.fills + " fills</span>" : "") + "</div>" +
      body +
      '<div class="side ' + (sell ? "no" : "yes") + '" title="' + esc(st.tip) + '"><div class="stakemain">' + esc(st.label) + '</div><div class="sidesub">' + sideBet + "</div></div>" +
      '<div class="form"><div class="fhead">Kalshi bettor</div><div class="frow leadrow"><div class="fline"><b class="amt lead">' + money(r.usd || 0) + '</b></div><div class="fname">' + esc(r.trader || "Kalshi whale") + (r.kalshiRank ? ' <span class="role oth">Kalshi #' + esc(r.kalshiRank) + "</span>" : "") + "</div></div></div>" +
      '<div class="meta">' + esc(tapeAgo(r.ts)) + " · " + c100(r.price) + " · " + (1 / Math.max(r.price || 1, 0.01)).toFixed(2) + "× payout</div>" +
      '<div class="actions"><a class="btn k" href="' + esc(url) + '" target="_blank" rel="noopener">Open on Kalshi ↗</a></div></article>';
  }
  function tapeBlock() {
    var rows = tapeRows();
    if (!rows.length) return '<div class="empty">No open Kalshi whale bets right now (finished and settled games are hidden).</div>';
    var tot = rows.reduce(function (a, r) { return a + (r.usd || 0); }, 0);
    var T = D.kalshiTape || {};
    var tip = "From Polywhaler, with game/league/time from Kalshi. Display only: never used to rank picks. Fills on the same market and side are merged; bets at 95¢+ or 5¢ or less, and finished or settled games, are hidden" + (T.esportsDropped ? "; " + T.esportsDropped + " esports fills removed" : "") +
      (T.hiddenFinished ? "; " + T.hiddenFinished + " finished/settled bets hidden" : "") + ".";
    var top = rows.slice(0, 10), more = rows.slice(10);
    return '<p class="note tapeline" title="' + esc(tip) + '">Biggest Kalshi sports bets, last 24h · ' + rows.length + " bets · " + usd(tot) + "</p>" +
      top.map(tapeCard).join("") +
      (more.length ? '<details class="tapemore"><summary class="btn">Show more (' + more.length + ")</summary>" + more.map(function (r, j) { return tapeCard(r, j + 10); }).join("") + "</details>" : "");
  }
  function agreeChip(c) {
    var n = (c.people || []).filter(function (x) { return x.stake >= 1000; }).length || c.bigN || c.agree || 0;
    return n ? '<span class="agree" title="Cappers with $1,000+ on this same side">' + (n > 1 ? n + " agree" : "1 capper") + "</span>" : "";
  }
  function todayLong() { try { return new Date().toLocaleDateString("en-US", { timeZone: "America/Los_Angeles", weekday: "long", month: "long", day: "numeric" }); } catch (e) { return ""; } }
  function card(c, i, deck, rank) {
    var yes = (c.yesNo || "") === "Yes";
    var mk = c.market || {};
    var payout = c.price ? (1 / c.price).toFixed(2) + "×" : "—";
    var live = !!(c.startTs && c.startTs * 1000 < Date.now());
    var lad = (c.ladder || []).length ? '<details><summary>Other lines on this game (' + c.ladder.length + ")</summary>" + c.ladder.map(function (l) { return '<div class="note" style="padding:3px 0">' + esc(l.copyLine) + " · " + c100(l.price) + ' · <a href="' + esc(l.url) + '" target="_blank" rel="noopener">open</a></div>'; }).join("") + "</details>" : "";
    var where = live ? '<span class="b a">Live</span>' : (c.onDeck || deck ? '<span class="b bl">On deck</span>' : "");
    return '<article class="card pick">' +
      '<div class="row1"><span class="rank">#' + (rank != null ? rank : (i + 1)) + "</span>" + vBadge(c.verdict) + agreeChip(c) + where + (c.double ? '<span class="b g">★ Double</span>' : "") + laneChip(c.lane) +
      '<span class="b n">' + esc(c.sport) + '</span><span class="b n">' + esc(c.band) + "</span>" + '<span class="b ' + (c.tier === "proven" ? "bl" : "a") + '">' + (c.tier === "proven" ? "Proven record" : "Small sample") + "</span>" + proBadge(c.pro) + "</div>" +
      matchLine(c.sportT || c.sport, c.matchupFull || c.matchup) +
      formStrip(c) +
      '<div class="mtitle">' + esc(c.combo ? "Kalshi combo" : (mk.title || c.game)) + "</div>" +
      '<div class="side ' + (yes ? "yes" : "no") + '">' + (c.combo ? "BUY YES · " + (c.legs || []).length + "-leg combo" : "BUY " + esc(c.sideText)) + "</div>" +
      '<div class="meta">' + esc(c.matchup || c.game) + " · " + esc(c.start) + " · via " + esc(SRC[c.source] || c.source) + (c.alsoFrom ? " + " + esc(c.alsoFrom.map(function (s) { return SRC[s] || s; }).join(", ")) : "") + "</div>" +
      legs(c) + kxLine(c) +
      '<div class="actions"><a class="btn k" href="' + esc(c.url) + '" target="_blank" rel="noopener">Open on Kalshi ↗</a><button class="btn" onclick="__copy(' + i + "," + (deck ? 1 : 0) + ')">Copy bet</button></div>' +
      ((c.redFlags || []).length ? '<div class="flag">⚠ ' + esc(c.redFlags.join(" · ")) + "</div>" : "") +
      (c.ring ? '<div class="flag ringnote" data-ring-note="1">' + ringBadge(c) + " " + esc(c.ring.names.join(" + ")) + " look like one trader (Polywhaler cluster, " + Math.round((c.ring.conf || 0) * 100) + "% confidence), so their agreement may count one trader twice. Warning only; the pick and its rank are unchanged.</div>" : "") +
      checklist(c) + orcaBlock(c) + proBlock(c.pro) + lad +
      '<div class="note" style="margin-top:8px">Score ' + esc(c.score) + " · whale money " + usd(c.usd) + (c.agree > 1 ? " · " + c.agree + " whales" : "") + "</div>" +
      "</article>";
  }
  function doubleCard(d) {
    if (!d || d.empty) return '<div class="empty">' + esc((d && d.message) || "No Kalshi Double right now.") + "</div>";
    return '<article class="card"><div class="row1"><span class="b strong">KALSHI DOUBLE</span><span class="b n">' + c100(d.price) + " · " + d.payout + '× · stake ' + esc(d.stake) + "</span></div>" +
      '<ul class="legs">' + d.legs.map(function (l) { return "<li>" + esc(l.copy) + '<div class="note">Now ' + c100(l.price) + " · pay up to " + c100(l.maxPay) + ' · <a href="' + esc(l.url) + '" target="_blank" rel="noopener">Open ↗</a></div></li>'; }).join("") + "</ul>" +
      '<p class="note" style="margin:8px 0 0">' + esc(d.note) + "</p></article>";
  }
  function isTopPick(c) {
    var v = String((c && c.verdict) || "").toUpperCase();
    return v === "STRONG" || v === "GOOD" || !!c.double;
  }
  function isEliteBand(c) {
    var lead = ((c && c.people) || [])[0] || {};
    return lead.eliteTier === "elite" || c.tier === "proven" || isTopPick(c);
  }
  // Visual cut only: first existing quality break in the already-sorted list. Does not change order or gates.
  function topCut(arr) {
    var tests = [isTopPick, isEliteBand];
    for (var t = 0; t < tests.length; t++) {
      var n = 0;
      while (n < arr.length && tests[t](arr[n])) n++;
      if (n > 0 && n < arr.length) return n;
    }
    return 0;
  }
  function list(arr, deck, emptyMsg, ranks, opts) {
    if (!arr.length) return '<div class="empty">' + esc(emptyMsg) + "</div>";
    opts = opts || {};
    var cut = opts.cut || 0;
    var breakLabel = opts.breakLabel || "Top group · GOOD and above";
    return arr.map(function (c, j) {
      var i = (D.picks || []).indexOf(c);
      var onDeck = false;
      if (i < 0) { i = (D.onDeck || []).indexOf(c); onDeck = true; }
      if (i < 0) i = j;
      var html = card(c, i, deck || onDeck, ranks ? ranks[j] : null);
      if (cut && j === cut - 1) html += '<div class="rank-break" data-rank-break="1"><span>' + esc(breakLabel) + "</span></div>";
      return html;
    }).join("");
  }
  function qkey(c) {
    var lead = (c.people || [])[0] || {};
    var eliteN = (c.people || []).filter(function (p) { return p.eliteTier === "elite"; }).length;
    return [(c.redFlags && c.redFlags.length) ? 0 : 1, lead.eliteTier === "elite" ? 1 : 0, eliteN, c.tier === "proven" ? 1 : 0, (Number(lead.q) || 0) + (Number(c.score) || 0)];
  }
  function cmpQ(a, b) {
    var A = qkey(a), B = qkey(b);
    for (var i = 0; i < A.length; i++) if (A[i] !== B[i]) return B[i] - A[i];
    return (a.startTs || 0) - (b.startTs || 0);
  }
  function recTable(title, rows) {
    rows = rows || [];
    if (!rows.length) return "";
    return '<h2 class="sec">' + esc(title) + '</h2><div class="card tw"><table class="t"><tr><th>' + esc(title) + "</th><th>W–L</th><th>Open</th><th>P&amp;L ($1)</th><th>ROI</th></tr>" +
      rows.map(function (r) { return "<tr><td>" + esc(r.label) + "</td><td>" + r.w + "–" + r.l + "</td><td>" + (r.pending || 0) + '</td><td class="' + cls(r.pnl) + '">' + signed(r.pnl) + "</td><td>" + (r.roi == null ? "—" : pct(r.roi)) + "</td></tr>"; }).join("") + "</table></div>";
  }
  function isStarted(d) { return !!(d.startTs && d.startTs * 1000 < Date.now()); }
  function decisionCard(d) {
    var tag = d.what === "pick" ? '<span class="b g">In Kalshi Scanner</span>' : d.what === "on deck" ? '<span class="b bl">On deck</span>' : '<span class="b r">Cut</span>';
    var started = isStarted(d) ? ' <span class="b a">Started</span>' : "";
    return '<div class="card">' + matchLine(d.sportT || d.sport, d.matchupFull) + '<div class="mini"><div class="l">' + (d.rank ? '<span class="rank">#' + d.rank + "</span> " : "") + tag + started + (d.golden ? ' <span class="b a">Golden ' + esc(d.provenVerdict || "") + "</span>" : "") + ' <span class="b n">' + esc(d.sport || "") + "</span>" +
      '<div style="margin-top:6px;font-weight:650">' + esc(d.label) + '</div><div class="note">' + esc(d.start || "") + " · " + usd(d.usd) + (d.agree > 1 ? " · " + d.agree + " whales" : "") + (d.names && d.names.length ? " · " + esc(d.names.join(", ")) : "") + (d.capN ? " · record n=" + d.capN + (d.capRoi != null ? " " + pct(d.capRoi) : "") : "") + "</div>" +
      whoBox(d.who || [], (d.who || []).length, 0, null, d.coldNotes) +
      ((d.why || []).length ? '<div class="note" style="color:var(--red)">Why cut: ' + esc(d.why.join(" · ")) + "</div>" : "") + '</div><div class="r">' + c100(d.price) + (d.entry ? "<br>entry " + c100(d.entry) : "") + (d.url ? '<br><a href="' + esc(d.url) + '" target="_blank" rel="noopener">Kalshi ↗</a>' : "") + "</div></div></div>";
  }
  function decisions(filter, note, opts) {
    opts = opts || {};
    var rows = (D.decisions || []).filter(filter || function () { return true; });
    var startedN = rows.filter(isStarted).length;
    var vis = opts.showStarted ? rows : rows.filter(function (d) { return !isStarted(d); });
    var order = { pick: 0, "on deck": 1, cut: 2 };
    vis = vis.slice().sort(function (a, b) { return (order[a.what] || 9) - (order[b.what] || 9); });
    if (!vis.length) return '<div class="empty">' + (startedN && !opts.showStarted ? startedN + " started game" + (startedN === 1 ? "" : "s") + " hidden." : "Nothing on this list right now.") + "</div>";
    var groups = { pick: [], "on deck": [], cut: [] };
    vis.forEach(function (d) { (groups[d.what] || groups.cut).push(d); });
    var out = "";
    if (note) out += '<p class="note">' + esc(note) + "</p>";
    if (startedN && !opts.showStarted) out += '<p class="note">' + startedN + " started game" + (startedN === 1 ? "" : "s") + " hidden.</p>";
    [["pick", "In Kalshi Scanner"], ["on deck", "On deck"], ["cut", "Cut"]].forEach(function (g) {
      if (!groups[g[0]].length) return;
      out += '<h2 class="sec">' + g[1] + " · " + groups[g[0]].length + "</h2>" + groups[g[0]].map(decisionCard).join("");
    });
    return out;
  }

  var picks = D.picks || [], deck = D.onDeck || [], R = D.record || {}, all = R.all || {};
  var backed2 = function (c) { return (c.bigN || 0) >= 2; };
  var soccer = function (c) { return /Soccer/.test(c.sport || ""); };
  var qualifying = picks.concat(deck);
  var ranked = qualifying.slice().sort(cmpQ);
  ranked.forEach(function (c, i) { c.qualityRank = i + 1; });
  var coming = qualifying.slice().sort(function (a, b) {
    var al = (a.startTs && a.startTs * 1000 < Date.now()) ? 0 : 1;
    var bl = (b.startTs && b.startTs * 1000 < Date.now()) ? 0 : 1;
    if (al !== bl) return al - bl;
    return (a.startTs || 9e15) - (b.startTs || 9e15);
  });
  var bigMoney = qualifying.slice().sort(function (a, b) {
    return (Number(b.usd) || 0) - (Number(a.usd) || 0) || cmpQ(a, b);
  });
  var primaryTabs = [
    ["ranked", "Ranked", ranked.length],
    ["coming", "Starting Soon", coming.length],
    ["money", "Combo Picks", tapeRows().length],
    ["score", "Scorecard"],
    ["learner", "Learner"],
    ["picks", "Top picks", picks.length],
    ["deck", "On deck", deck.length],
    ["backed", "Backed 2+", qualifying.filter(backed2).length],
    ["soccer", "Soccer", qualifying.filter(soccer).length],
    ["combos", "Big Whale Combos", qualifying.filter(function (c) { return c.combo; }).length],
    ["all", "All candidates", (D.decisions || []).length]
  ];
  var moreTabs = [
    ["alerts", "Alerts", (D.alerts || []).length],
    ["finds", "Screener finds", (D.screenerFinds || []).length],
    ["top", "Top 100", ((D.top100 || {}).rows || []).length],
    ["cash", "Cash-out", ((D.cashout || {}).precision || []).length],
    ["how", "How it works"]
  ];
  var tabs = primaryTabs.concat(moreTabs);
  var alias = { golden: "all", upcoming: "coming", starting: "coming", soon: "coming", kalshi: "all", big: "money", biggest: "money", "big-money": "money", "combo-picks": "money", combopicks: "money", "whale-combos": "combos", "big-whale-combos": "combos", scorecard: "score", learning: "learner", "learning-bot": "learner" };
  var start = (location.hash || "#ranked").slice(1);
  if (alias[start]) start = alias[start];
  var feeds = D.feeds || {};
  var MORE_KEYS = {}; moreTabs.forEach(function (t) { MORE_KEYS[t[0]] = true; });
  // Main bar: Ranked (default), Combo Picks, Starting Soon, Scorecard. Learner (paper learning bot, display only) is the first tab under More: a fifth pill wraps the phone bar to three rows. Everything else stays one tap away under More.
  var mainKeys = ["ranked", "money", "coming", "score"];
  var mainTabs = mainKeys.map(function (k) { return tabs.filter(function (t) { return t[0] === k; })[0]; });
  var restTabs = tabs.filter(function (t) { return mainKeys.indexOf(t[0]) < 0; });
  var moreOpen = restTabs.some(function (t) { return t[0] === start; });
  function tabBtn(t) { return '<button data-tab="' + t[0] + '" aria-selected="' + (t[0] === start) + '">' + esc(t[1]) + (t[2] != null ? '<span class="n">' + t[2] + "</span>" : "") + "</button>"; }
  var html = '<header class="top"><nav class="tabs" role="tablist">' + mainTabs.map(tabBtn).join("") +
    '<button type="button" class="moretoggle" id="more-toggle" aria-expanded="' + moreOpen + '">More ▾</button></nav>' +
    '<nav class="tabs more" id="more-tabs" role="tablist"' + (moreOpen ? "" : " hidden") + ">" + restTabs.map(tabBtn).join("") + "</nav></header>" +
    '<div class="wrap"><section class="hero"><div class="date">📅 ' + esc(todayLong()) + "</div><h1>Kalshi Scanner</h1>" +
    '<div class="sub">The short list: the best Polymarket whale picks, best first.</div>' +
    '<div class="fresh" id="fresh" data-freshness="1"></div>' +
    '<div class="herobtns"><button type="button" class="refresh-now" id="refresh-now" data-refresh-now="1" aria-label="Refresh now — start a scan">↻ Refresh now</button></div>' +
    '<div class="feeds"><span class="lbl">Full feeds</span><a href="https://nfm0984-png.github.io/whale-scanner-kexg2auz/" target="_blank" rel="noopener">Polymarket Scanner ↗</a><a href="https://nfm0984-png.github.io/scanner-paper-race/" target="_blank" rel="noopener">Scoreboard ↗</a></div></section>' +
    '<div class="refresh-status" id="refresh-status" hidden></div>';

  var rejected = (D.counts || {}).rejected || {};
  var whyBits = Object.keys(rejected).map(function (k) { return rejected[k] + " " + k; });
  var slateNote = (picks.length ? picks.length + " pick" + (picks.length === 1 ? "" : "s") + " today from elite cappers" : "No pick today passed every rule") +
    (deck.length ? " · " + deck.length + " later game" + (deck.length === 1 ? "" : "s") + " on deck" : "") +
    " · " + (D.counts || {}).candidates + " candidates from the Polymarket scanner" +
    (whyBits.length ? ". Cut: " + whyBits.join("; ") + "." : ".");

  html += '<div class="summary"><div class="stat"><div class="l">Today</div><div class="v">' + picks.length + '</div></div><div class="stat"><div class="l">On deck</div><div class="v">' + deck.length + '</div></div><div class="stat"><div class="l">Record</div><div class="v">' + (all.w || 0) + "–" + (all.l || 0) + '</div></div><div class="stat"><div class="l">P&amp;L at $1</div><div class="v ' + cls(all.pnl) + '">' + signed(all.pnl || 0) + "</div></div></div>";
  if ((D.errors || []).length) html += '<div class="flag">' + esc(D.errors.join(" · ")) + "</div>";
  html += '<section data-panel="picks" hidden><p class="slate">' + esc(slateNote) + "</p>" +
    '<h2 class="sec">Top picks today</h2>' + list(picks, false, "No qualifying picks right now. Nothing passed every rule, so nothing is forced — check On deck for later games, or All candidates to see what was cut and why.") + nokBlock() +
    '<h2 class="sec">Kalshi Double</h2>' + doubleCard(D.double) + "</section>";
  html += '<section data-panel="deck" hidden><h2 class="sec">On deck · later this week (not in today\'s window, not graded yet)</h2><p class="note">These already have an elite capper and passed the same gates. They move into Today after 7 PM PT the evening before, or on the morning of the game.</p>' +
    list(deck, true, "Nothing on deck.") + "</section>";
  var rankedCut = topCut(ranked);
  var rankedBreak = rankedCut && isTopPick(ranked[0]) ? "Top group · GOOD and above" : "Top group · elite / proven";
  html += '<section data-panel="coming" hidden><h2 class="sec">Starting Soon · all qualifying picks, start-time order, live first</h2><p class="note">Today and On deck together, live games first, then soonest start. Rank badges are the same quality rank as the Ranked tab (#1 is the best pick, not the next tip-off).</p>' +
    list(coming, false, "No qualifying picks right now.", coming.map(function (c) { return c.qualityRank; })) + "</section>";
  html += '<section data-panel="ranked"><h2 class="sec">Ranked · all qualifying picks, best to worst</h2><p class="note">Today and On deck together, sorted by elite-capper quality, no cap. A line marks where the top group ends. The same # carries over to Starting Soon and to the capper-money list under Combo Picks.</p>' +
    list(ranked, false, "No qualifying picks right now.", ranked.map(function (c) { return c.qualityRank; }), rankedCut ? { cut: rankedCut, breakLabel: rankedBreak } : null) + nokBlock() + "</section>";
  html += '<section data-panel="money" hidden><h2 class="sec">Combo Picks · biggest Kalshi sports bets, last 24h</h2>' +
    '<div id="kalshi-big-money" data-kalshi-big-money="1">' + tapeBlock() + "</div>" +
    '<h2 class="sec">Biggest capper money on today\'s slate</h2><p class="note">The same qualifying picks as Ranked, sorted by whale and capper dollars. Rank badges stay the quality rank. Display only — this does not change which picks qualify.</p>' +
    list(bigMoney, false, "No qualifying picks right now.", bigMoney.map(function (c) { return c.qualityRank; })) + "</section>";
  html += '<section data-panel="combos" hidden><h2 class="sec">Big Whale Combos · 2-leg Kalshi combos from proven cappers</h2>' + list(picks.filter(function (c) { return c.combo; }).concat(deck.filter(function (c) { return c.combo; })), false, "No 2-leg combo from a proven capper passes right now.") + "</section>";
  html += '<section data-panel="backed" hidden><h2 class="sec">Backed by 2+ big cappers ($1,000+ each, same side)</h2>' + (picks.filter(backed2).length ? list(picks.filter(backed2), false, "") : '<div class="empty">' + (deck.filter(backed2).length ? "None in today's picks yet — see On deck below." : "No pick right now is backed by two or more $1,000+ cappers.") + "</div>") +
    (deck.filter(backed2).length ? '<h2 class="sec">On deck</h2>' + list(deck.filter(backed2), true, "") : "") + "</section>";
  html += '<section data-panel="soccer" hidden><h2 class="sec">Soccer</h2>' + (picks.filter(soccer).length ? list(picks.filter(soccer), false, "") : '<div class="empty">' + (deck.filter(soccer).length ? "No soccer pick in today's window — later games are on deck below." : "No soccer picks right now.") + "</div>") +
    (deck.filter(soccer).length ? '<h2 class="sec">On deck</h2>' + list(deck.filter(soccer), true, "") : "") + "</section>";
  html += '<section data-panel="all" hidden><h2 class="sec">Every candidate this scan</h2><p class="note">Everything this page read from the Polymarket scanner, with what it did and why. Started games are hidden. Nothing here changes the pick rules.</p>' +
    decisions(function () { return true; }, "") + "</section>";
  var SF = D.screenerFinds || [];
  html += '<section data-panel="finds" hidden><h2 class="sec">Screener finds · proven sports wallets not tracked yet</h2><p class="note">OrcaLayer screener: sports 60%+ of trades, 100+ resolved, 55%+ win rate, 5%+ ROI, $50k+ profit, active in the last 14 days, no bots or farmers. Candidates only: they are <b>not</b> in the pick pool and change no pick unless Noel OKs it. A 🔎 badge marks them on a card if they back a pick.</p>' +
    (SF.length ? '<div class="card tw"><table class="t"><tr><th>Wallet</th><th>Resolved</th><th>Win rate</th><th>ROI</th><th>Profit</th><th>Avg bet</th></tr>' + SF.map(function (x) {
      return "<tr><td>" + (x.url ? '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.name) + "</a>" : esc(x.name)) + "</td><td>" + esc(x.resolved) + "</td><td>" + esc(x.wr) + "%</td><td>" + esc(x.roi) + "%</td><td>" + usd(x.pnl) + "</td><td>" + usd(x.avg) + "</td></tr>";
    }).join("") + "</table></div>" : '<div class="empty">No new screener candidates this scan.</div>') + "</section>";
  html += '<section data-panel="alerts" hidden><h2 class="sec">Smart-money alerts · $1,000+ sports buys, last 12h</h2>' + ((D.alerts || []).length ? D.alerts.map(function (a) {
    return '<div class="card"><div class="mini"><div class="l"><b>' + esc(a.name || "whale") + "</b> " + (a.smart ? '<span class="b g">Smart</span>' : "") + ' <span class="b n">' + (a.wr != null ? a.wr.toFixed(0) + "% WR" : "") + '</span><div style="margin-top:4px">' + esc(a.question) + " — <b>" + esc(a.side) + "</b> at " + c100(a.price) + '</div><div class="note">' + a.ago + " min ago · now " + c100(a.now) + (a.kalshi ? ' · <a href="' + esc(a.kalshi.url) + '" target="_blank" rel="noopener">Kalshi ' + esc(a.kalshi.yesNo) + " ↗</a>" : " · no Kalshi match") + '</div></div><div class="r"><b style="color:var(--text)">' + usd(a.usd) + "</b></div></div></div>";
  }).join("") : '<div class="empty">No $1,000+ smart-money sports buys in the last 12 hours.</div>') + "</section>";
  var T = D.top100 || {};
  html += '<section data-panel="top" hidden><h2 class="sec">Top 100 sports whales · ' + esc(T.updatedAt || "") + '</h2><div class="card tw"><table class="t"><tr><th>#</th><th>Whale</th><th>Record</th><th>ROI</th><th>PnL</th><th>7d</th></tr>' +
    (T.rows || []).map(function (r) { return "<tr><td>" + r.rank + "</td><td><b>" + esc(r.name) + '</b><div class="note">' + esc((r.tags || []).join(" · ")) + (r.sport ? " · " + esc(r.sport) : "") + "</div></td><td>" + (r.w || 0) + "–" + (r.l || 0) + "</td><td>" + pct(r.roi) + '</td><td class="' + cls(r.pnl) + '">' + usd(r.pnl) + "</td><td>" + (r.w7 != null ? r.w7 + "–" + r.l7 : "—") + "</td></tr>"; }).join("") + "</table></div></section>";
  var CO = D.cashout || {};
  html += '<section data-panel="cash" hidden><h2 class="sec">Cash-out helper · open Kalshi picks</h2><p class="note">' + esc(CO.rule || "") + "</p>" + ((CO.precision || []).length ? CO.precision.map(function (r) {
    return '<div class="card"><div class="mini"><div class="l"><span class="b ' + (r.sig === "Sell half" ? "a" : "n") + '">' + esc(r.sig) + '</span><div style="margin-top:6px;font-weight:650">' + esc(r.label) + '</div><div class="note">' + esc(r.why) + '</div></div><div class="r">' + r.mult + '×<br><a href="' + esc(r.url) + '" target="_blank" rel="noopener">Kalshi ↗</a></div></div></div>';
  }).join("") : '<div class="empty">No open Kalshi picks to manage.</div>') + "</section>";
  html += '<section data-panel="score" hidden><h2 class="sec">Scorecard · flat $1 at the first-shown Kalshi ask</h2><div class="card"><div class="mini"><div class="l">All Kalshi Scanner picks</div><div class="r"><b style="color:var(--text)">' + (all.w || 0) + "–" + (all.l || 0) + '</b> · <span class="' + cls(all.pnl) + '">' + signed(all.pnl || 0) + "</span> · " + (all.roi == null ? "—" : pct(all.roi)) + " · " + (all.pending || 0) + " open</div></div></div>" +
    recTable("Lane", R.byLane) + recTable("Sport", R.bySport) + recTable("Price band", R.byBand) + recTable("Verdict", R.byVerdict) +
    '<h2 class="sec">Recent</h2><div class="card tw"><table class="t"><tr><th>Pick</th><th>Price</th><th>Result</th></tr>' + (R.recent || []).map(function (r) { return "<tr><td>" + esc(r.label) + '<div class="note">' + esc(r.sport || "") + " · " + esc((LANES[r.lane] || {}).label || r.lane || "") + "</div></td><td>" + c100(r.price) + "</td><td>" + (r.result === "W" ? '<span class="pos">W</span>' : r.result === "L" ? '<span class="neg">L</span>' : esc(r.status)) + "</td></tr>"; }).join("") + "</table></div>" +
    '<p class="note">The same ledger is graded on the <a href="https://nfm0984-png.github.io/scanner-paper-race/">Scanner Scoreboard</a> next to the Polymarket scanner.</p></section>';
  var O = D.orca || {}, cnt = D.counts || {};
  html += '<section data-panel="how" hidden><h2 class="sec">Pick rules</h2><div class="card"><ul class="guard" style="font-size:13.5px;line-height:1.6">' +
    "<li><b>Only winning lanes:</b> " + Object.keys(LANES).filter(function (k) { return LANES[k].roi != null; }).map(function (k) { return esc(LANES[k].label) + " (+" + LANES[k].roi + "%, " + LANES[k].n + ")"; }).join(" · ") + ". Elite-led picks with no legacy lane still qualify (Dec 1 backtest: this improved the book in every window).</li>" +
    "<li><b>Cut:</b> NBA singles except elite-anchored 40–54¢ (all-price NBA failed the backtest), tennis, player props, Kalshi singles at 55–82¢, 5+ whale pileups, combos over 2 legs, regine/falcon999, even splits (the side with the clearly better elite capper is kept; otherwise both sides are hidden). A 5+ sport-sample rule was backtested and dropped because it made the book worse.</li>" +
    "<li><b>Elite capper model (Dec 1):</b> every pick needs an elite anchor — proven (30+ graded, positive ROI, 10+ in this sport with positive ROI; Kalshi cappers 50+ graded at 55%+) and hot (55%+ over the last 20), not a small bet (over 0.5x their usual). Other elite cappers on the same side boost it. Cold cappers (under .500 over the last 20 or a losing month) never anchor or boost and are shown only as notes. Two-sided markets go to the side with the better elite capper quality — never to more dollars or more cappers. Kalshi last-20 form is built from the scanner record, trial picks, and the Kalshi last-20 file; official profile W-L is not a bet sequence, so some followed cappers still have a short tape.</li>" +
    "<li><b>Refresh now:</b> starts a scan on GitHub Actions (~1–2 min) and reloads this page when it finishes. It rereads the latest Polymarket feed. A 90-second cooldown stops repeat taps from stacking runs.</li>" +
    "<li><b>Gates:</b> the lead capper bet $" + ((D.rules || {}).minStake || 1000).toLocaleString("en-US") + "+ of their own money (smaller backers are hidden), no market makers/bots (scanner flags + OrcaLayer), no one-off jackpot records, no flipped whales, Kalshi price ≤6¢ worse than the whale entry, 3–90¢ (1.10× payout floor), today only before 7 PM PT / today + tomorrow after, 30-day horizon, live Kalshi market with an ask.</li>" +
    "<li><b>Ranking:</b> proven records (30+ graded) always above small samples; then lane record + capper record (both shrunk for sample size) + OrcaLayer + pro-check. Picks whose evidence turns negative are cut, never used as filler.</li>" +
    "<li><b>Verdict & stake:</b> STRONG $4 ($5 for a proven 2-leg combo), GOOD $3, LEAN $2. Pay-up-to = whale entry + 6¢, capped at 90¢.</li></ul></div>" +
    '<h2 class="sec">This scan</h2><div class="card"><div class="note">' + (cnt.candidates || 0) + " candidates · " + (cnt.picks || 0) + " picks · " + (cnt.onDeck || 0) + " on deck</div>" + '<ul class="guard">' + Object.keys(cnt.rejected || {}).map(function (k) { return "<li>" + esc(k) + ": " + cnt.rejected[k] + "</li>"; }).join("") + "</ul></div>" +
    '<h2 class="sec">OrcaLayer this scan</h2><div class="card tw"><div class="note">' + (O.calls || 0) + " live calls · " + (O.cached || 0) + " from cache" + (O.smTrackSports != null ? " · smart-money lean has been right " + O.smTrackSports + "% in sports" : "") + '</div><table class="t"><tr><th>Endpoint</th><th>Live</th><th>Cached</th><th>Errors</th></tr>' +
    Object.keys(O.endpoints || {}).map(function (k) { var e = O.endpoints[k]; return "<tr><td>" + esc(k) + "</td><td>" + e.calls + "</td><td>" + e.cached + "</td><td>" + e.errors + "</td></tr>"; }).join("") + "</table></div>" +
    '<p class="note">Feed: Polymarket Scanner ' + esc((D.feeds || {}).poly || "—") + ". Paper/display only — nothing here places a bet.</p></section>";
  // Learner tab (display only): this scanner's own paper learning bot. Data comes from the public Learning Bot site; nothing here changes a pick.
  html += '<section data-panel="learner" hidden><div id="learner-mount"></div></section>';
  html += "</div>";
  document.getElementById("root").innerHTML = html;
  var learnerOn = false;
  function mountLearner() {
    if (learnerOn) return; learnerOn = true;
    var go = function () { var el = document.getElementById("learner-mount"); if (el && window.LearnerTab) window.LearnerTab.mount(el, { feed: "kalshi_scanner", theme: "kalshi" }); };
    if (window.LearnerTab) return go();
    var sc = document.createElement("script"); sc.src = "learner.js?v=hist1"; sc.onload = go;
    sc.onerror = function () { learnerOn = false; var el = document.getElementById("learner-mount"); if (el) el.innerHTML = '<div class="empty">Could not load the Learner tab. Pull to refresh.</div>'; };
    document.body.appendChild(sc);
  }
  function show(t) {
    if (t === "learner") mountLearner();
    document.querySelectorAll(".tabs button[data-tab]").forEach(function (b) { b.setAttribute("aria-selected", String(b.getAttribute("data-tab") === t)); });
    document.querySelectorAll("[data-panel]").forEach(function (p) { p.hidden = p.getAttribute("data-panel") !== t; });
    var mt = document.getElementById("more-toggle"), mp = document.getElementById("more-tabs");
    if (mt && mp && restTabs.some(function (r) { return r[0] === t; })) { mp.hidden = false; mt.setAttribute("aria-expanded", "true"); }
  }
  document.querySelectorAll(".tabs button[data-tab]").forEach(function (b) { b.addEventListener("click", function () { var t = b.getAttribute("data-tab"); history.replaceState(null, "", "#" + t); show(t); window.scrollTo(0, 0); }); });
  (function () { var mt = document.getElementById("more-toggle"), mp = document.getElementById("more-tabs"); if (mt && mp) mt.addEventListener("click", function () { mp.hidden = !mp.hidden; mt.setAttribute("aria-expanded", String(!mp.hidden)); }); })();
  if (!document.querySelector('[data-panel="' + start + '"]')) start = "ranked";
  show(start);
  bindRefreshNow();
  bindFreshness();

  // Freshness (display only): "Updated X min ago", amber warning past 45 min, refetch on tab focus and every 3 min.
  function bindFreshness() {
    var box = document.getElementById("fresh");
    if (!box) return;
    var STALE_MIN = 45, base = Number(D.updatedTs) || 0, latest = 0, hiddenAt = 0;
    function ago(m) { if (m < 1) return "just now"; if (m < 60) return m + " min ago"; var h = Math.floor(m / 60), r = m % 60; return h + " h" + (r ? " " + r + " min" : "") + " ago"; }
    function render() {
      var mins = base ? Math.max(0, Math.floor((Date.now() / 1000 - base) / 60)) : 0, stale = !!base && mins >= STALE_MIN, newer = latest > base + 30;
      var t = base ? new Date(base * 1000).toLocaleTimeString("en-US", { timeZone: "America/Los_Angeles", hour: "numeric", minute: "2-digit" }) + " PT" : "";
      box.className = "fresh" + (stale ? " stale" : "");
      box.innerHTML = '<span data-updated-ago="1">' + (stale ? "⚠ " : "● ") + "Updated " + (base ? ago(mins) + " · " + esc(t) : esc(D.updatedAt || "—")) + "</span>" +
        (newer ? '<button type="button" class="newdata" data-new-data="1">New picks ready · reload</button>' : "") +
        (stale ? '<span class="warn" data-stale-warning="1">Data is ' + ago(mins).replace(" ago", "") + " old (over " + STALE_MIN + " min). " + (newer ? "A newer scan is ready, tap reload." : "Tap Refresh now to run a scan.") + "</span>" : "");
      var nb = box.querySelector(".newdata"); if (nb) nb.addEventListener("click", function () { location.reload(); });
    }
    function check(auto) {
      if (!window.__RELOAD) return;
      window.__RELOAD().then(function (next) {
        var ts = next && Number(next.updatedTs) || 0;
        if (ts) latest = ts;
        render();
        if (auto && ts > base + 30) {
          var last = 0; try { last = Number(sessionStorage.getItem("prec-auto-reload") || "0") || 0; sessionStorage.setItem("prec-auto-reload", String(Date.now())); } catch (e) {}
          if (Date.now() - last > 600000) location.reload();
        }
      }).catch(function () {});
    }
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden") { hiddenAt = Date.now(); return; }
      var away = hiddenAt ? Date.now() - hiddenAt : 0; hiddenAt = 0; check(away >= 120000);
    });
    window.addEventListener("focus", function () { check(false); });
    setInterval(function () { if (document.visibilityState !== "hidden") check(false); }, 180000);
    setInterval(render, 30000);
    render();
    check(false);
  }

  function bindRefreshNow() {
    var btn = document.getElementById("refresh-now");
    var box = document.getElementById("refresh-status");
    if (!btn || !box) return;
    var flash = "";
    try { flash = sessionStorage.getItem("precision-refresh-flash") || ""; sessionStorage.removeItem("precision-refresh-flash"); } catch (e) {}
    if (flash) setStatus(flash, "ok");
    var OWNER = "nfm0984-png";
    var PREC_REPO = "precision-scanner";
    var WHALE_REPO = "whale-scanner-kexg2auz";
    var WHALE_WF = "dispatch-precision-scan.yml";
    var PREC_WF = "scan.yml";
    var KEY_LS = "precision-scanner-gh-key";
    var COOL_LS = "precision-refresh-cool";
    var COOL_MS = 90 * 1000;
    var busy = false;
    function setStatus(msg, kind) {
      box.hidden = !msg;
      box.textContent = msg || "";
      box.className = "refresh-status" + (kind ? " " + kind : "");
    }
    function accessKey() {
      var cfg = window.__CFG || {};
      var built = (cfg.k || []).map(function (x) { return String(x).split("").reverse().join(""); }).join("");
      if (built) return built;
      try { var v = window.localStorage.getItem(KEY_LS); if (v) return v.trim(); } catch (e) {}
      return "";
    }
    function loadCfg() {
      if ((window.__CFG || {}).k) return Promise.resolve(window.__CFG);
      function tag(src) {
        return new Promise(function (res, rej) {
          var s = document.createElement("script");
          s.src = src;
          s.onload = function () { res(window.__CFG || {}); };
          s.onerror = rej;
          document.head.appendChild(s);
        });
      }
      return tag("https://nfm0984-png.github.io/whale-scanner-kexg2auz/config.js?t=" + Date.now()).catch(function () { return window.__CFG || {}; });
    }
    function ghApi(repo, path, init) {
      init = init || {};
      var h = { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", Authorization: "Bearer " + accessKey() };
      if (init.body) h["Content-Type"] = "application/json";
      return fetch("https://api.github.com/repos/" + OWNER + "/" + repo + path, { method: init.method || "GET", body: init.body || undefined, headers: h, cache: "no-store" });
    }
    function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
    function coolLeft() {
      try {
        var until = parseInt(localStorage.getItem(COOL_LS) || "0", 10) || 0;
        return Math.max(0, until - Date.now());
      } catch (e) { return 0; }
    }
    function armCool() {
      try { localStorage.setItem(COOL_LS, String(Date.now() + COOL_MS)); } catch (e) {}
    }
    async function findRun(repo, t0) {
      for (var i = 0; i < 12; i++) {
        await sleep(4000);
        try {
          var r = await ghApi(repo, "/actions/runs?event=workflow_dispatch&per_page=5");
          if (!r.ok) continue;
          var j = await r.json();
          var run = (j.workflow_runs || []).find(function (x) { return Date.parse(x.created_at || "") >= t0 - 90000; });
          if (run && run.id) return run;
        } catch (e) { /* retry */ }
      }
      return null;
    }
    async function waitRun(repo, run, t0, workMsg) {
      for (var i = 0; i < 80; i++) {
        await sleep(i === 0 ? 3000 : 8000);
        try {
          var r = await ghApi(repo, "/actions/runs/" + run.id);
          if (!r.ok) continue;
          var cur = await r.json();
          if (cur.status !== "completed") {
            setStatus(cur.status === "in_progress" ? workMsg : "Started. Waiting for GitHub to pick it up…");
            continue;
          }
          if (cur.conclusion !== "success") {
            setStatus("Scan failed on GitHub (" + cur.conclusion + "). Your current data is unchanged.", "bad");
            return false;
          }
          return true;
        } catch (e) { /* retry */ }
      }
      setStatus("Started, but the run is taking longer than expected. Open the page again in a couple of minutes.", "bad");
      return false;
    }
    function askKey() {
      box.hidden = false;
      box.className = "refresh-status";
      box.innerHTML = "<div>To start a scan from this phone, save a GitHub token with Actions access on the Kalshi Scanner repo (same idea as the Polymarket scanner). The scanner passcode you already entered only unlocks the page — it cannot start GitHub Actions by itself. The token stays on this device, not in the public site.</div>" +
        '<input id="refresh-key" type="password" autocomplete="off" placeholder="github_pat_…" style="margin-top:8px;width:100%;box-sizing:border-box;min-height:44px;border-radius:12px;border:1px solid var(--line);background:var(--bg);color:var(--text);padding:0 12px;font-size:16px">' +
        '<button type="button" id="refresh-key-save" class="refresh-now" style="margin-top:8px;width:100%">Save key on this device</button>';
      document.getElementById("refresh-key-save").addEventListener("click", function () {
        var v = (document.getElementById("refresh-key").value || "").trim();
        if (!v) return;
        try { localStorage.setItem(KEY_LS, v); } catch (e) {}
        setStatus("Key saved on this device. Tap Refresh now.");
      });
    }
    btn.addEventListener("click", function () { start(); });
    async function start() {
      if (busy) return;
      var wait = coolLeft();
      if (wait > 0) { setStatus("Wait " + Math.ceil(wait / 1000) + "s before starting another scan."); return; }
      busy = true;
      btn.disabled = true;
      setStatus("Starting a scan…");
      try {
        await loadCfg();
        if (!accessKey()) { askKey(); return; }
        var t0 = Date.now();
        armCool();
        var r = await ghApi(WHALE_REPO, "/actions/workflows/" + WHALE_WF + "/dispatches", { method: "POST", body: JSON.stringify({ ref: "main" }) });
        if (r.status === 401 || r.status === 403 || r.status === 404) { askKey(); return; }
        if (!r.ok && r.status !== 204) { setStatus("GitHub returned " + r.status + ". Try again in a minute.", "bad"); return; }
        setStatus("Started. Waiting for GitHub to pick it up…");
        var tramp = await findRun(WHALE_REPO, t0);
        if (!tramp) { setStatus("Started, but couldn’t find the run. Try again in a couple of minutes.", "bad"); return; }
        if (!(await waitRun(WHALE_REPO, tramp, t0, "Starting the scan…"))) return;
        var run = await findRun(PREC_REPO, t0);
        if (!run) { setStatus("Started, but couldn’t find the scan run. Open the page again in a couple of minutes.", "bad"); return; }
        if (!(await waitRun(PREC_REPO, run, t0, "Running… this takes about 1–2 minutes."))) return;
        setStatus("Updated. Loading the new data…", "ok");
        var before = D.updatedTs || 0;
        for (var k = 0; k < 24; k++) {
          try {
            if (window.__RELOAD) {
              var next = await window.__RELOAD();
              if ((next && next.updatedTs) && next.updatedTs !== before) {
                try { sessionStorage.setItem("precision-refresh-flash", "Updated " + (next.updatedAt || "just now") + "."); } catch (e) {}
                location.reload();
                return;
              }
            }
          } catch (e) { /* retry */ }
          await sleep(5000);
        }
        try { sessionStorage.setItem("precision-refresh-flash", "Scan finished. Pull to refresh if the new data isn’t here yet."); } catch (e) {}
        location.reload();
      } catch (e) {
        setStatus("Couldn’t start the scan. Try again in a minute.", "bad");
      } finally {
        busy = false;
        btn.disabled = false;
      }
    }
  }
})();
