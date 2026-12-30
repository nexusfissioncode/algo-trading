"""report.html for backtest.py: reading the result, then the test drawn as three charts.

  0. reading the result: the numbers that judge a backtest (win rate, average win and loss,
     expectancy, worst drop, Sharpe with its error bar, time in the market) beside just holding,
     and every trade as one bar - with a profit target, the same rule without it alongside

  1. the price you see, its moving average, and a band under it: lit while the rule owns the fund
  2. the money: the rule and just holding, from $10,000
  3. the drop from each one's last high point

Buttons zoom every chart to one stretch; hovering reads out that day. One file, no internet
needed: the data and the drawing code are written into the page. Standard library only. """
from __future__ import annotations

import json

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>__SYM__ backtest: above the __N__-day average</title>
<style>
:root { --bg:#0e1116; --panel:#151a21; --line:#262d38; --ink:#e8edf3; --dim:#8a96a6; --rule:#f5a524; --hold:#cfd8e3; --up:#22c38e; --down:#f0616d; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font: 15px/1.4 -apple-system, "Segoe UI", Inter, Helvetica, Arial, sans-serif; }
header { display:flex; align-items:flex-end; justify-content:space-between; padding:22px 28px 10px; }
h1 { font-size:22px; font-weight:600; margin:0 0 4px; }
.sub { color:var(--dim); font-size:13px; }
.cards { display:flex; gap:12px; padding:6px 28px 14px; }
.card { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:10px 16px; min-width:170px; }
.card .k { color:var(--dim); font-size:12px; text-transform:uppercase; letter-spacing:.06em; }
.card .v { font: 600 24px/1.25 ui-monospace, "SF Mono", Menlo, monospace; margin-top:2px; }
.card .v.rule { color:var(--rule); } .card .v.hold { color:var(--hold); }
.card .s { color:var(--dim); font: 13px ui-monospace, Menlo, monospace; }
.zoom { display:flex; gap:6px; }
.zoom button { background:var(--panel); color:var(--ink); border:1px solid var(--line); border-radius:6px; padding:6px 12px; font: 13px ui-monospace, Menlo, monospace; cursor:pointer; }
.zoom button:hover { border-color:var(--dim); }
.zoom button.on { border-color:var(--rule); color:var(--rule); }
#reading { display:flex; gap:16px; padding:4px 28px 16px; align-items:stretch; }
#stats-table { background:var(--panel); border:1px solid var(--line); border-radius:8px; border-collapse:separate; border-spacing:0; font: 14px ui-monospace, "SF Mono", Menlo, monospace; min-width:560px; }
#stats-table th, #stats-table td { padding:7px 14px; text-align:right; border-bottom:1px solid var(--line); }
#stats-table th { color:var(--dim); font: 12px -apple-system, Inter, sans-serif; text-transform:uppercase; letter-spacing:.06em; }
#stats-table td:first-child, #stats-table th:first-child { text-align:left; color:var(--ink); font-family:-apple-system, Inter, sans-serif; }
#stats-table tr:last-child td { border-bottom:none; }
#stats-table .c-target { color:var(--rule); } #stats-table .c-plain { color:var(--up); } #stats-table .c-hold { color:var(--hold); }
#bars-box { flex:1; background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:10px 14px; position:relative; }
#bars-box .top { display:flex; justify-content:space-between; align-items:center; }
.ttl2 { color:var(--dim); font: 12px -apple-system, Inter, sans-serif; text-transform:uppercase; letter-spacing:.06em; }
.bar-up { fill:var(--up); } .bar-down { fill:var(--down); } .bar-zero { stroke:var(--dim); stroke-width:1; }
#bar-tip { position:absolute; pointer-events:none; background:#0b0e12ee; border:1px solid var(--line); border-radius:6px; padding:8px 12px; font: 13px/1.5 ui-monospace, Menlo, monospace; white-space:pre; display:none; }
#charts { position:relative; margin:0 28px; background:var(--panel); border:1px solid var(--line); border-radius:8px; }
svg { display:block; }
.grid line { stroke:var(--line); stroke-width:1; }
.axis text { fill:var(--dim); font: 12px ui-monospace, Menlo, monospace; }
.ttl { fill:var(--dim); font: 12px -apple-system, Inter, sans-serif; text-transform:uppercase; letter-spacing:.06em; }
.price { fill:none; stroke:var(--hold); stroke-width:1.4; }
.avg { fill:none; stroke:var(--rule); stroke-width:2; }
.band { fill:var(--up); opacity:.55; }
.cash { fill:var(--line); opacity:.9; }
.m-rule { fill:none; stroke:var(--rule); stroke-width:2.2; }
.m-hold { fill:none; stroke:var(--hold); stroke-width:1.6; }
.dd-rule { fill:var(--rule); opacity:.35; stroke:var(--rule); stroke-width:1; }
.dd-hold { fill:none; stroke:var(--hold); stroke-width:1.2; }
.buy { fill:var(--up); } .sell { fill:var(--down); }
.cross { stroke:var(--dim); stroke-width:1; stroke-dasharray:3 3; }
#tip { position:absolute; pointer-events:none; background:#0b0e12ee; border:1px solid var(--line); border-radius:6px; padding:8px 12px; font: 13px/1.5 ui-monospace, Menlo, monospace; white-space:pre; display:none; }
.legend { display:flex; gap:18px; padding:8px 28px 16px; color:var(--dim); font-size:12px; }
.legend i { display:inline-block; width:18px; height:3px; vertical-align:middle; margin-right:6px; }
</style></head>
<body>
<header>
  <div><h1>__SYM__: own it while it closes above its __N__-day average</h1>
  <div class="sub">decide at the close, trade at the next open &middot; __START__ to __END__ &middot; dividends in, no trading costs, cash earns nothing__TARGET__</div></div>
  <div class="zoom" id="zoom"></div>
</header>
<div id="reading">
  __STATS__
  <div id="bars-box"><div class="top"><span class="ttl2" id="bars-title">every trade, one bar: what it made</span><span class="zoom" id="bar-pick"></span></div>
  <svg id="trade-bars" role="img" aria-label="every trade as a bar"></svg><div id="bar-tip"></div></div>
</div>
<div class="cards">
  <div class="card" id="card-rule"><div class="k">__RULE_LABEL__</div><div class="v rule">__RULE_END__</div><div class="s">__RULE_YEAR__ a year</div></div>
  <div class="card" id="card-hold"><div class="k">just holding</div><div class="v hold">__HOLD_END__</div><div class="s">__HOLD_YEAR__ a year</div></div>
  <div class="card" id="card-drop"><div class="k">worst drop</div><div class="v"><span class="rule-c" style="color:var(--rule)">__RULE_DROP__</span> <span style="color:var(--dim);font-size:16px">vs</span> __HOLD_DROP__</div><div class="s">the rule vs holding</div></div>
  <div class="card" id="card-sells"><div class="k">sold</div><div class="v">__SELLS__ times</div><div class="s">bought back higher __HIGHER__</div></div>
</div>
<div id="charts"><svg id="svg" role="img" aria-label="price, money and drop charts"></svg><div id="tip"></div></div>
<div class="legend"><span><i style="background:var(--hold)"></i>__SYM__ close</span><span><i style="background:var(--rule)"></i>__N__-day average, and the rule's money</span><span><i style="background:var(--up)"></i>in the fund</span><span><i style="background:var(--down);height:8px;width:8px;border-radius:4px"></i>sell</span><span><i style="background:var(--up);height:8px;width:8px;border-radius:4px"></i>buy</span></div>
<script>
const D = __DATA__;
const W = 1430, H = 612, L = 62, R = 18, P = [[14, 276], [296, 196], [500, 88]], NS = 'http://www.w3.org/2000/svg';
const svg = document.getElementById('svg'), tip = document.getElementById('tip');
svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('width', W); svg.setAttribute('height', H);
const T = D.rows.map(r => Date.parse(r.date + 'T12:00:00Z'));
let lo = 0, hi = T.length - 1;
const ZOOMS = [['All', null, null], ['2020', '2019-12-01', '2020-12-31'], ['2022', '2021-11-01', '2022-12-31'], ['2023', '2022-10-01', '2023-12-31'], ['2026', '2026-01-01', '2026-12-31']];
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); (p || svg).appendChild(e); return e; };
const fmt = v => '$' + Math.round(v).toLocaleString('en-US');
function x(i) { return L + (T[i] - T[lo]) / (T[hi] - T[lo]) * (W - L - R); }
function scale(vals, top, h, pad) { let a = Math.min(...vals), b = Math.max(...vals); const m = (b - a) * (pad || 0.06) || 1; a -= m; b += m; return { y: v => top + h - (v - a) / (b - a) * h, a, b }; }
function path(idx, f) { let d = ''; for (const i of idx) { const v = f(i); if (v == null) continue; d += (d ? 'L' : 'M') + x(i).toFixed(1) + ',' + v.toFixed(1); } return d; }
function nice(span, n) { const raw = span / n, m = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / m; return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * m; }
function ticks(s, top, h, n, money) { const g = el('g', { class: 'grid' }), ax = el('g', { class: 'axis' }); const step = nice(s.b - s.a, n);
  for (let v = Math.ceil(s.a / step) * step; v <= s.b + 1e-9; v += step) { const y = s.y(v); el('line', { x1: L, x2: W - R, y1: y, y2: y }, g);
    const t = el('text', { x: L - 8, y: y + 4, 'text-anchor': 'end' }, ax); t.textContent = money === '%' ? Math.round(v * 100) + '%' : money ? '$' + Math.round(v / 1000) + 'k' : Math.round(v); } }
function years() { const ax = el('g', { class: 'axis' }); const span = (T[hi] - T[lo]) / 864e5; let last = '', lastX = -1e9;
  for (let i = lo; i <= hi; i++) { const d = D.rows[i].date, key = span > 900 ? d.slice(0, 4) : d.slice(0, 7);
    if (key !== last) { last = key; if (x(i) - lastX < 70) continue; lastX = x(i); const t = el('text', { x: x(i) + 2, y: H - 6 }, ax); t.textContent = span > 900 ? key : new Date(d + 'T12:00:00Z').toLocaleString('en-US', { month: 'short', year: '2-digit', timeZone: 'UTC' }); } } }
function draw() {
  svg.innerHTML = '';
  const idx = []; for (let i = lo; i <= hi; i++) idx.push(i);
  const [p1, p2, p3] = P;
  // 1. price, average, band
  const ps = scale(idx.map(i => D.rows[i].close).concat(idx.map(i => D.rows[i].average)), p1[0] + 18, p1[1] - 40);
  ticks(ps, p1[0], p1[1], 4);
  el('text', { x: L, y: p1[0] + 12, class: 'ttl' }).textContent = D.sym + ' close and its ' + D.n + '-day average';
  const bandY = p1[0] + p1[1] - 14;
  for (let i = lo; i <= hi; i++) { const w = Math.max(1, (i < hi ? x(i + 1) : x(i) + 1) - x(i) + 0.5);
    el('rect', { x: x(i), y: bandY, width: w, height: 10, class: D.rows[i].held ? 'band' : 'cash' }); }
  el('path', { d: path(idx, i => ps.y(D.rows[i].close)), class: 'price', id: 'line-price' });
  el('path', { d: path(idx, i => D.rows[i].average == null ? null : ps.y(D.rows[i].average)), class: 'avg', id: 'line-avg' });
  for (const t of D.trades) { const i = D.index[t.date]; if (i == null || i < lo || i > hi) continue;
    el('circle', { cx: x(i), cy: ps.y(D.rows[i].close), r: (hi - lo) > 800 ? 2.6 : 4.5, class: t.side, 'data-date': t.date }); }
  // 2. money
  const ms = scale(idx.map(i => D.rows[i].rule).concat(idx.map(i => D.rows[i].hold)), p2[0] + 18, p2[1] - 24);
  ticks(ms, p2[0], p2[1], 3, true);
  el('text', { x: L, y: p2[0] + 12, class: 'ttl' }).textContent = 'money: the rule and just holding, from $10,000';
  el('path', { d: path(idx, i => ms.y(D.rows[i].hold)), class: 'm-hold', id: 'line-hold' });
  el('path', { d: path(idx, i => ms.y(D.rows[i].rule)), class: 'm-rule', id: 'line-rule' });
  // 3. drop from the last high
  const ds = scale(idx.map(i => D.dd.rule[i]).concat(idx.map(i => D.dd.hold[i])).concat([0]), p3[0] + 18, p3[1] - 26, 0.02);
  ticks(ds, p3[0], p3[1], 2, '%');
  el('text', { x: L, y: p3[0] + 12, class: 'ttl' }).textContent = 'drop from the last high point';
  const base = ds.y(0);
  el('path', { d: path(idx, i => ds.y(D.dd.rule[i])) + 'L' + x(hi) + ',' + base + 'L' + x(lo) + ',' + base + 'Z', class: 'dd-rule', id: 'area-drop-rule' });
  el('path', { d: path(idx, i => ds.y(D.dd.hold[i])), class: 'dd-hold', id: 'line-drop-hold' });
  years();
  cross = el('line', { y1: 10, y2: H - 22, class: 'cross', style: 'display:none' });
  hit = el('rect', { x: L, y: 0, width: W - L - R, height: H, fill: 'transparent', id: 'hit' });
  hit.addEventListener('mousemove', move); hit.addEventListener('mouseleave', () => { tip.style.display = 'none'; cross.style.display = 'none'; });
}
let cross, hit;
function move(ev) {
  const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
  const t = T[lo] + (px - L) / (W - L - R) * (T[hi] - T[lo]); let i = lo; while (i < hi && T[i + 1] <= t) i++;
  const row = D.rows[i]; cross.setAttribute('x1', x(i)); cross.setAttribute('x2', x(i)); cross.style.display = '';
  tip.textContent = row.date + '\nclose    ' + row.close.toFixed(2) + '\naverage  ' + (row.average == null ? '-' : row.average.toFixed(2)) +
    '\n' + (row.held ? 'in the fund' : 'in cash') + '\nthe rule     ' + fmt(row.rule) + '\njust holding ' + fmt(row.hold);
  tip.style.display = 'block'; const cx = (x(i) * r.width / W); tip.style.left = (cx > r.width * 0.62 ? cx - tip.offsetWidth - 14 : cx + 14) + 'px'; tip.style.top = '60px';
}
const zoomBox = document.getElementById('zoom');
for (const [name, a, b] of ZOOMS) { const btn = document.createElement('button'); btn.textContent = name; btn.id = 'zoom-' + name.toLowerCase();
  btn.onclick = () => { lo = a ? D.rows.findIndex(r => r.date >= a) : 0; hi = b ? D.rows.length - 1 - [...D.rows].reverse().findIndex(r => r.date <= b) : D.rows.length - 1;
    for (const c of zoomBox.children) c.classList.toggle('on', c === btn); draw(); };
  zoomBox.appendChild(btn); }
zoomBox.children[0].classList.add('on');
draw();
const BW = Math.max(600, document.getElementById('bars-box').clientWidth - 28), BH = 300, bsvg = document.getElementById('trade-bars'), btip = document.getElementById('bar-tip');
bsvg.setAttribute('viewBox', '0 0 ' + BW + ' ' + BH); bsvg.setAttribute('width', BW); bsvg.setAttribute('height', BH);
const allRets = D.sets.flatMap(st => st.trades.map(t => t.ret)).concat([0]);
const bTop = Math.max(...allRets), bBot = Math.min(...allRets), by = v => 12 + (bTop - v) / (bTop - bBot) * (BH - 34);
function bars(k) {
  const st = D.sets[k]; bsvg.innerHTML = ''; const n = st.trades.length, w = (BW - 50) / n;
  for (let v = Math.ceil(bBot * 10) / 10; v <= bTop + 1e-9; v += 0.1) { el('line', { x1: 44, x2: BW, y1: by(v), y2: by(v), stroke: 'var(--line)' }, bsvg);
    const t = el('text', { x: 38, y: by(v) + 4, 'text-anchor': 'end', fill: 'var(--dim)', style: 'font:11px ui-monospace,Menlo,monospace' }, bsvg); t.textContent = Math.round(v * 100) + '%'; }
  st.trades.forEach((t, i) => { const y0 = by(0), y1 = by(t.ret), h = Math.max(1.5, Math.abs(y1 - y0));
    const r = el('rect', { x: 48 + i * w + w * 0.12, y: Math.min(y0, y1), width: w * 0.76, height: h, class: t.ret > 0 ? 'bar-up' : 'bar-down', id: 'bar-' + (i + 1), 'data-trade': i + 1 }, bsvg);
    r.addEventListener('mouseenter', () => { btip.textContent = 'trade ' + (i + 1) + '\nbought  ' + t.bought + '\nsold    ' + t.sold + '\nmade    ' + (t.ret >= 0 ? '+' : '') + (100 * t.ret).toFixed(1) + '%\nsold by ' + t.why;
      btip.style.display = 'block'; const bx = 48 + i * w + 14; btip.style.left = (bx > BW * 0.6 ? bx - btip.offsetWidth - 10 : bx + 20) + 'px'; btip.style.top = '40px'; });
    r.addEventListener('mouseleave', () => { btip.style.display = 'none'; }); });
  el('line', { x1: 44, x2: BW, y1: by(0), y2: by(0), class: 'bar-zero' }, bsvg);
  document.getElementById('bars-title').textContent = 'every trade, one bar: ' + st.label;
}
const pick = document.getElementById('bar-pick');
D.sets.forEach((st, k) => { const b = document.createElement('button'); b.textContent = st.label; b.id = 'show-' + st.key;
  b.onclick = () => { for (const c of pick.children) c.classList.toggle('on', c === b); bars(k); }; pick.appendChild(b); });
pick.children[0].classList.add('on'); bars(0);
</script></body></html>
"""


def drops(values: list[float]) -> list[float]:
    """Each day's fall from the highest value so far, as a fraction (0 at a new high)."""
    out, peak = [], values[0]
    for v in values:
        peak = max(peak, v)
        out.append(v / peak - 1)
    return out


def stats_table(sets: list[tuple[str, str, dict]]) -> str:
    """The numbers that read the result: one column per version, and just holding."""
    import stats as S
    hold = sets[0][2]
    rows = [("row-trades", "trades", lambda x: str(x["trades"]), "1"),
            ("row-winrate", "win rate", lambda x: "{:.1f}%".format(100 * x["win_rate"]), "-"),
            ("row-avgwin", "average win", lambda x: S.pct(x["avg_win"]), "-"),
            ("row-avgloss", "average loss", lambda x: S.pct(x["avg_loss"]), "-"),
            ("row-expectancy", "expectancy, a trade", lambda x: S.pct(x["expectancy"]), "-"),
            ("row-drop", "worst drop", lambda x: S.pct(x["drop"]), S.pct(hold["hold_drop"])),
            ("row-sharpe", "Sharpe, +/- its error", lambda x: "{:.2f} &plusmn; {:.2f}".format(x["sharpe"], x["sharpe_err"]),
             "{:.2f} &plusmn; {:.2f}".format(hold["hold_sharpe"], hold["hold_sharpe_err"])),
            ("row-market", "in the market", lambda x: ("{:.1f}%" if x["in_market"] < 0.1 else "{:.0f}%").format(100 * x["in_market"]), "100%"),
            ("row-end", "$10,000 became", lambda x: "${:,.0f}".format(x["end"]), "${:,.0f}".format(hold["hold_end"]))]
    head = "<tr><th>reading the result</th>" + "".join('<th class="c-%s">%s</th>' % (k, lab) for k, lab, _ in sets) + '<th class="c-hold">just holding</th></tr>'
    body = "".join('<tr id="%s"><td>%s</td>%s<td class="c-hold">%s</td></tr>' % (
        rid, name, "".join('<td class="c-%s">%s</td>' % (k, f(x)) for k, _, x in sets), h) for rid, name, f, h in rows)
    return '<table id="stats-table">' + head + body + "</table>"


def html(symbol: str, days: int, res, s: dict, target: float | None = None, plain=None) -> str:
    """The page. With a profit target, `plain` is the same rule without it, shown alongside."""
    import stats as S
    if target is not None:
        sets = [("target", "with a {:g}% target".format(target), res)] + ([("plain", "the rule", plain)] if plain is not None else [])
    else:
        sets = [("plain", "the rule", res)]
    sets_stats = [(k, lab, S.stats(r)) for k, lab, r in sets]
    rows = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in res.rows]
    data = {"sym": symbol, "n": days, "rows": rows, "trades": res.trades,
            "index": {r["date"]: i for i, r in enumerate(res.rows)},
            "dd": {"rule": [round(v, 5) for v in drops([r["rule"] for r in res.rows])],
                   "hold": [round(v, 5) for v in drops([r["hold"] for r in res.rows])]},
            "sets": [{"key": k, "label": lab, "trades": [{**t, "ret": round(t["ret"], 5)} for t in S.trades(r)]}
                     for k, lab, r in sets]}
    money = lambda v: "${:,.0f}".format(v)
    pct = lambda v: "{:.1f}%".format(100 * v)
    fill = {"__SYM__": symbol, "__N__": str(days), "__START__": s["start"], "__END__": s["end"],
            "__RULE_END__": money(s["rule_end"]), "__HOLD_END__": money(s["hold_end"]),
            "__RULE_YEAR__": pct(s["rule_year"]), "__HOLD_YEAR__": pct(s["hold_year"]),
            "__RULE_DROP__": pct(s["rule_drop"]), "__HOLD_DROP__": pct(s["hold_drop"]),
            "__SELLS__": str(s["sells"]), "__HIGHER__": str(s["higher"]),
            "__STATS__": stats_table(sets_stats),
            "__RULE_LABEL__": sets[0][1],
            "__TARGET__": " &middot; sells at +{:g}%, then waits for the next buy".format(target) if target is not None else "",
            "__DATA__": json.dumps(data, separators=(",", ":"))}
    out = PAGE
    for k, v in fill.items():
        out = out.replace(k, v)
    return out
