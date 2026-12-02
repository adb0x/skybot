const STALE_MIN = 30;
const COLS = [
  ["rank","Rank"],["name","Item"],["buy_price","Buy price"],["sell_price","Sell price"],
  ["profit","Profit"],["profit_pct","Profit %"],["volume","Volume / wk"],["risk","Risk"],["investment","Investment"],["score","Score"]];
const $ = id => document.getElementById(id);
let data, items = [], sort = {key:"rank", dir:1}, shown = [];

const fmt = n => {
  const a = Math.abs(n);
  if (a >= 1e9) return (n/1e9).toFixed(2)+"B";
  if (a >= 1e6) return (n/1e6).toFixed(2)+"M";
  if (a >= 1e4) return (n/1e3).toFixed(1)+"k";
  return n.toLocaleString(undefined,{maximumFractionDigits:2});
};
const ago = iso => {
  const m = Math.round((Date.now()-new Date(iso))/60000);
  return m < 1 ? "just now" : m < 60 ? m+" min ago" : Math.round(m/60)+" h ago";
};
const getJSON = async f => {
  const r = await fetch(`data/${f}?t=${Date.now()}`);
  if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
  return r.json();
};

async function init() {
  $("head").innerHTML = COLS.map(([k,l]) => `<th data-k="${k}">${l}</th>`).join("");
  $("head").onclick = e => { const k = e.target.dataset.k; if (k) setSort(k, k==="name"||k==="rank"?1:-1); };
  ["q","minPct","minVol","maxInv","safeOnly"].forEach(id => $(id).oninput = render);
  document.querySelectorAll("[data-preset]").forEach(b => b.onclick = () => {
    document.querySelectorAll("[data-preset]").forEach(x => x.classList.toggle("on", x===b));
    const p = b.dataset.preset;
    setSort(p==="score"?"rank":p==="profit"?"profit":"volume", p==="score"?1:-1);
  });
  let status = null, err = null;
  try { status = await getJSON("status.json"); } catch {}
  try { data = await getJSON("latest.json"); items = data.items; } catch (e) { err = e; }
  banner(status, err);
  if (data) {
    const s = data.summary;
    $("sBest").textContent = s.best ? `${s.best.name} (${s.best.profit_pct}%)` : "none";
    $("sTotal").textContent = `${s.total_products} (${s.ranked_products} flippable)`;
    $("sAvg").textContent = s.avg_profit_pct + "%";
    $("sTime").textContent = ago(data.generated_at);
    $("sTime").title = new Date(data.generated_at).toLocaleString();
    $("foot").textContent = `Sell tax assumed: ${(data.tax*100).toFixed(2)}%. Prices assume you place a buy order 0.1 above the top bid and a sell offer 0.1 below the lowest ask. Investment = one order sized at 10% of hourly trade flow. Estimates, not guarantees. Price history collected: ${data.history_hours ?? 0}h of the ${data.min_history_hours ?? 6}h needed for 24h risk checks.`;
  }
  render();
}

function banner(status, err) {
  const msgs = [];
  if (err) msgs.push("No market data is available yet. Run the “Update Bazaar data” workflow once.");
  if (status && !status.ok) msgs.push(`The last update failed (${status.error}). Showing older data${status.last_success ? " from "+ago(status.last_success) : ""}.`);
  if (data && (Date.now()-new Date(data.generated_at))/60000 > STALE_MIN) msgs.push(`Data is stale: last refreshed ${ago(data.generated_at)}.`);
  $("banner").textContent = msgs.join(" ");
  $("banner").classList.toggle("show", msgs.length > 0);
}

function setSort(key, dir) {
  sort = sort.key===key ? {key, dir:-sort.dir} : {key, dir};
  render();
}

function render() {
  const q = $("q").value.trim().toLowerCase(), pct = +$("minPct").value || 0,
        vol = +$("minVol").value || 0, inv = +$("maxInv").value || Infinity;
  shown = items.filter(i => i.name.toLowerCase().includes(q) && i.profit_pct >= pct && i.volume >= vol && i.investment <= inv && (!$("safeOnly").checked || i.risk !== "high"));
  const hidden = items.filter(i => i.risk === "high").length;
  $("hint").textContent = $("safeOnly").checked ? `${hidden} high-risk flips hidden (suspiciously wide spread, big 24h swings, or a falling price). Untick the box to see them.` : "";
  const {key, dir} = sort;
  shown.sort((a,b) => (typeof a[key]==="string" ? a[key].localeCompare(b[key]) : a[key]-b[key]) * dir);
  document.querySelectorAll("#head th").forEach(th => th.classList.toggle("sorted", th.dataset.k===key));
  $("rows").innerHTML = shown.slice(0,300).map((i,n) => `<tr data-n="${n}">
    <td class="num">${i.rank}</td><td>${i.name}</td><td class="num">${fmt(i.buy_price)}</td><td class="num">${fmt(i.sell_price)}</td>
    <td class="num gain">${fmt(i.profit)}</td><td class="num gain">${i.profit_pct.toFixed(1)}%</td>
    <td class="num">${fmt(i.volume)}</td><td class="risk-${i.risk}">${i.risk}</td><td class="num">${fmt(i.investment)}</td><td class="num score">${i.score}</td></tr>`).join("")
    || `<tr><td colspan="10" style="text-align:center;color:var(--mute)">No items match these filters.</td></tr>`;
}
$("rows").onclick = e => { const tr = e.target.closest("tr[data-n]"); if (tr) detail(shown[tr.dataset.n]); };

async function detail(i) {
  let spark = "";
  try {
    const pts = ((await getJSON("history.json"))[i.id] || []);
    if (pts.length > 1) {
      const all = pts.flatMap(p => [p[1],p[2]]), lo = Math.min(...all), hi = Math.max(...all), sp = hi-lo || 1;
      const line = c => pts.map((p,n) => `${(n/(pts.length-1)*300).toFixed(1)},${(86-(p[c]-lo)/sp*80).toFixed(1)}`).join(" ");
      spark = `<svg viewBox="0 0 300 90" preserveAspectRatio="none" aria-label="Price history"><polyline fill="none" stroke="#e8b84a" stroke-width="1.5" points="${line(2)}"/><polyline fill="none" stroke="#6fcf9f" stroke-width="1.5" points="${line(1)}"/></svg><p class="sub" style="margin:4px 0 0;font-size:.8rem">${pts.length} snapshots: lowest ask (gold), highest bid (green)</p>`;
    } else spark = `<p class="sub">Not enough price history yet for this item.</p>`;
  } catch { spark = `<p class="sub">Price history unavailable.</p>`; }
  const rows = [
    ["Buy order price", fmt(i.buy_price)+` (top bid ${fmt(i.bid)})`],
    ["Sell offer price", fmt(i.sell_price)+` (lowest ask ${fmt(i.ask)})`],
    ["Sell tax per item", fmt(i.tax_paid)],
    ["Profit per item", `${fmt(i.profit)} (${i.profit_pct}%)`],
    ["Weekly instant buys / sells", `${fmt(i.buy_moving_week)} / ${fmt(i.sell_moving_week)}`],
    ["Trade flow per hour", fmt(i.flow_per_hour)],
    ["Queue ahead of you (hours of flow)", i.queue_hours],
    ["Orders at top 3 levels (buy / sell)", `${i.buy_orders} / ${i.sell_orders}`],
    ["Risk", i.risk + (i.risk_reasons.length ? ": " + i.risk_reasons.join("; ") : "")],
    ["Market spread (bid to ask)", i.spread_pct + "%"],
    ["24h history", i.has_history ? i.hist_hours+" h of snapshots" : "not enough yet (needs 6 h)"],
    ["Profitable share of last 24h", i.has_history ? i.profitable_share+"%" : "–"],
    ["24h mid-price range / change", i.has_history ? `${i.volatility_24h}% / ${i.change_24h}%` : "–"],
    ["Worst case (sell at 24h low ask)", i.has_history ? i.worst_case_pct+"%" : "–"],
    ["Suggested order size", fmt(i.order_size)],
    ["Investment", fmt(i.investment)],
    ["Profit if the order fully cycles", fmt(i.est_profit_per_cycle)],
    ["Score (rank)", `${i.score} (#${i.rank})`]];
  $("dlg").innerHTML = `<h2>${i.name}</h2><dl>${rows.map(([a,b]) => `<dt>${a}</dt><dd class="num">${b}</dd>`).join("")}</dl>${spark}
    <p style="text-align:right;margin:14px 0 0"><button onclick="dlg.close()">Close</button></p>`;
  $("dlg").showModal();
}
$("dlg").onclick = e => { if (e.target === $("dlg")) $("dlg").close(); };
init();
