"use strict";
const $app = document.getElementById("app");
const state = { summary: null, news: null, market: "Tutti", q: "", sig: "Tutti", sort: ["score", -1], charts: [] };
const WL_KEY = "watchlist.v1";

// ------------------------------------------------------------ utilità
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v, d = 1) => (v == null ? "–" : `<span class="${v >= 0 ? "pos" : "neg"}">${v >= 0 ? "+" : ""}${(v * 100).toFixed(d)}%</span>`);
const num = (v) => {
  if (v == null) return "–";
  const d = Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 10 ? 2 : Math.abs(v) >= 1 ? 3 : 4;
  return v.toLocaleString("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d });
};
const sigClass = (s) => (s?.startsWith("COMPRA") ? "b-buy" : s?.startsWith("VENDI") ? "b-sell" : "b-hold");
const badge = (s) => `<span class="badge ${sigClass(s)}">${esc(s)}</span>`;
const ago = (ts) => {
  if (!ts) return "";
  const m = Math.round((Date.now() / 1000 - ts) / 60);
  if (m < 60) return `${m} min fa`;
  if (m < 1440) return `${Math.round(m / 60)} h fa`;
  return `${Math.round(m / 1440)} g fa`;
};
const sentColor = (s) => (s > 0.15 ? "var(--buy)" : s < -0.15 ? "var(--sell)" : "var(--hold)");
const watchlist = () => { try { return new Set(JSON.parse(localStorage.getItem(WL_KEY) || "[]")); } catch { return new Set(); } };
function toggleWatch(sym) {
  const w = watchlist();
  w.has(sym) ? w.delete(sym) : w.add(sym);
  try { localStorage.setItem(WL_KEY, JSON.stringify([...w])); } catch { /* storage non disponibile */ }
}
const starBtn = (s) => `<button class="star ${watchlist().has(s) ? "on" : ""}" data-star="${esc(s)}" title="Aggiungi/togli dalla watchlist">★</button>`;

function spark(vals, w = 90, h = 26) {
  if (!vals?.length) return "";
  const min = Math.min(...vals), max = Math.max(...vals), r = max - min || 1;
  const pts = vals.map((v, i) => `${((i / (vals.length - 1)) * w).toFixed(1)},${(h - ((v - min) / r) * h).toFixed(1)}`).join(" ");
  const col = vals[vals.length - 1] >= vals[0] ? "var(--buy)" : "var(--sell)";
  return `<svg class="spark" width="${w}" height="${h}"><polyline fill="none" stroke="${col}" stroke-width="1.5" points="${pts}"/></svg>`;
}
function scorebar(v) {
  const w = Math.min(Math.abs(v), 1) * 35;
  const col = v >= 0 ? "var(--buy)" : "var(--sell)";
  const left = v >= 0 ? 35 : 35 - w;
  return `<span class="scorebar" title="Punteggio ${v.toFixed(2)}"><i style="left:${left}px;width:${w}px;background:${col}"></i></span> <span class="small">${v >= 0 ? "+" : ""}${v.toFixed(2)}</span>`;
}

async function getJSON(url) {
  if (window.__BUNDLE__) {
    if (url in window.__BUNDLE__) return window.__BUNDLE__[url];
    throw new Error(`${url}: non trovato`);
  }
  const r = await fetch(url, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

// ------------------------------------------------------------ routing
async function route() {
  state.charts.forEach((c) => c.destroy());
  state.charts = [];
  const h = location.hash.slice(1) || "/";
  const [, page, arg] = h.split("/");
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("active", a.dataset.nav === (page || "home")));
  window.scrollTo(0, 0);
  try {
    if (!page) return renderHome();
    if (page === "mercati") return renderTable(false);
    if (page === "watchlist") return renderTable(true);
    if (page === "notizie") return renderNews();
    if (page === "metodo") return renderMethod();
    if (page === "t") return renderDetail(decodeURIComponent(arg));
  } catch (e) {
    $app.innerHTML = `<div class="empty">Errore nel caricamento dei dati: ${esc(e.message)}</div>`;
  }
}
window.addEventListener("hashchange", route);
document.addEventListener("click", (e) => {
  const star = e.target.closest("[data-star]");
  if (star) {
    e.stopPropagation();
    toggleWatch(star.dataset.star);
    star.classList.toggle("on");
    if (location.hash.startsWith("#/watchlist")) renderTable(true);
    return;
  }
  const row = e.target.closest("[data-go]");
  if (row && !e.target.closest("a")) location.hash = `#/t/${encodeURIComponent(row.dataset.go)}`;
});

// ------------------------------------------------------------ panoramica
function itemRow(t, extra = "") {
  return `<li data-go="${esc(t.s)}" style="cursor:pointer">
    <div class="grow"><div class="name">${esc(t.n)} <span class="muted small">${esc(t.s)}</span></div>
    <div class="sub">${extra || esc(t.top_news || t.market)}</div></div>
    ${spark(t.spark.slice(-60), 70, 22)}
    <div style="text-align:right;min-width:92px">${badge(t.signal)}<div class="small">${pct(t.chg1d)} oggi</div></div></li>`;
}

function renderHome() {
  const { meta, tickers } = state.summary;
  const buys = tickers.filter((t) => t.signal.startsWith("COMPRA")).sort((a, b) => b.score - a.score);
  const sells = tickers.filter((t) => t.signal.startsWith("VENDI")).sort((a, b) => a.score - b.score);
  const changed = tickers.filter((t) => t.prev_signal && t.prev_signal !== t.signal && t.signal !== "ATTENDI");
  const today = new Date().toISOString().slice(0, 10);
  const in14 = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10);
  const earn = tickers.filter((t) => t.earnings && t.earnings >= today && t.earnings <= in14).sort((a, b) => a.earnings.localeCompare(b.earnings));
  const wl = watchlist();
  const mine = tickers.filter((t) => wl.has(t.s));
  const impact = (state.news || []).filter((n) => n.impact).slice(0, 8);
  const bs = meta.backtest_summary;
  const count = (p) => tickers.filter((t) => t.signal.startsWith(p)).length;

  $app.innerHTML = `
    <h1>Panoramica</h1>
    <p class="muted">Suggerimenti calcolati su ${meta.count} strumenti di ${meta.markets.length} mercati, combinando analisi tecnica dei prezzi e sentiment delle notizie.</p>
    <div class="stats">
      <div class="stat"><div class="v pos">${count("COMPRA")}</div><div class="l">segnali di acquisto</div></div>
      <div class="stat"><div class="v neg">${count("VENDI")}</div><div class="l">segnali di vendita</div></div>
      <div class="stat"><div class="v">${count("ATTENDI")}</div><div class="l">in attesa</div></div>
      <div class="stat"><div class="v">${earn.length}</div><div class="l">trimestrali nei prossimi 14 giorni</div></div>
    </div>
    ${bs ? `<div class="note" style="margin-bottom:16px">
      <b>Quanto sono affidabili?</b> Nel backtest degli ultimi 5 anni la parte tecnica del segnale ha battuto il semplice "compra e tieni"
      nel ${(bs.beat_share * 100).toFixed(0)}% degli strumenti, ma ha ridotto la perdita massima nel ${(bs.lower_dd_share * 100).toFixed(0)}% dei casi.
      Rendimento annuo mediano: strategia ${(bs.median_strategy_cagr * 100).toFixed(1)}% contro ${(bs.median_buyhold_cagr * 100).toFixed(1)}% del compra e tieni.
      Usa i segnali come spunto da approfondire, non come certezza. <a href="#/metodo">Dettagli</a></div>` : ""}
    <div class="grid">
      ${mine.length ? `<div class="card"><h2>⭐ La tua watchlist</h2><ul class="list">${mine.sort((a, b) => b.score - a.score).map((t) => itemRow(t)).join("")}</ul></div>` : ""}
      <div class="card"><h2>🟢 Da valutare per l'acquisto</h2>
        <ul class="list">${buys.slice(0, 10).map((t) => itemRow(t)).join("") || '<li class="muted">Nessun segnale di acquisto oggi</li>'}</ul></div>
      <div class="card"><h2>🔴 Segnali di vendita / da evitare</h2>
        <ul class="list">${sells.slice(0, 10).map((t) => itemRow(t)).join("") || '<li class="muted">Nessun segnale di vendita oggi</li>'}</ul></div>
      <div class="card"><h2>🔄 Segnali cambiati questa settimana</h2>
        <ul class="list">${changed.slice(0, 10).map((t) => itemRow(t, `prima: ${esc(t.prev_signal)} → ora: ${esc(t.signal)}`)).join("") || '<li class="muted">Nessun cambio</li>'}</ul></div>
      <div class="card"><h2>📅 Trimestrali in arrivo</h2>
        <ul class="list">${earn.map((t) => itemRow(t, `Conti attesi il ${new Date(t.earnings).toLocaleDateString("it-IT")}: possibile forte volatilità`)).join("") || '<li class="muted">Nessuna nei prossimi 14 giorni</li>'}</ul></div>
      <div class="card"><h2>⚡ Notizie ad alto impatto</h2>
        ${impact.map(newsItem).join("") || '<p class="muted">Nessuna</p>'}
        <p><a href="#/notizie">Tutte le notizie →</a></p></div>
    </div>`;
}

// ------------------------------------------------------------ tabella mercati / watchlist
function renderTable(onlyWatch) {
  const { meta, tickers } = state.summary;
  const wl = watchlist();
  let rows = tickers.filter((t) => (!onlyWatch || wl.has(t.s))
    && (state.market === "Tutti" || t.market === state.market)
    && (state.sig === "Tutti" || t.signal.startsWith(state.sig))
    && (!state.q || (t.s + " " + t.n).toLowerCase().includes(state.q.toLowerCase())));
  const [k, dir] = state.sort;
  rows.sort((a, b) => {
    const x = a[k], y = b[k];
    if (x == null) return 1;
    if (y == null) return -1;
    return (typeof x === "string" ? x.localeCompare(y) : x - y) * dir;
  });
  const th = (key, label, cls = "") => `<th class="${cls}" data-sort="${key}">${label}${k === key ? (dir > 0 ? " ▲" : " ▼") : ""}</th>`;
  const chips = (list, cur, attr) => list.map((m) => `<button class="chip ${m === cur ? "on" : ""}" data-${attr}="${esc(m)}">${esc(m)}</button>`).join("");

  $app.innerHTML = `
    <h1>${onlyWatch ? "La tua watchlist" : "Tutti i mercati"}</h1>
    <p class="muted">${onlyWatch ? "Tocca ★ in qualsiasi tabella per aggiungere un titolo. La watchlist è salvata in questo browser." : "Tocca una riga per vedere grafico, motivi del segnale, notizie e backtest."}</p>
    <div class="toolbar">${chips(["Tutti", ...meta.markets], state.market, "market")}</div>
    <div class="toolbar">${chips(["Tutti", "COMPRA", "VENDI", "ATTENDI"], state.sig, "sig")}
      <input type="search" id="q" placeholder="Cerca titolo…" value="${esc(state.q)}"></div>
    ${rows.length ? `<div class="table-wrap"><table>
      <thead><tr><th></th>${th("n", "Titolo", "l")}${th("price", "Prezzo", "hide-sm")}${th("chg1d", "1g")}${th("chg1m", "1m", "hide-sm")}${th("chg1y", "1a", "hide-sm")}
        <th class="hide-sm">3 mesi</th>${th("signal", "Segnale", "l")}${th("score", "Punteggio", "hide-sm")}${th("news_score", "Notizie", "hide-sm")}${th("rsi", "RSI", "hide-sm")}</tr></thead>
      <tbody>${rows.map((t) => `<tr data-go="${esc(t.s)}">
        <td>${starBtn(t.s)}</td>
        <td class="l"><b>${esc(t.n)}</b><div class="muted small">${esc(t.s)} · ${esc(t.market)}</div></td>
        <td class="hide-sm">${num(t.price)} <span class="muted small">${esc(t.cur)}</span></td>
        <td>${pct(t.chg1d)}</td><td class="hide-sm">${pct(t.chg1m)}</td><td class="hide-sm">${pct(t.chg1y)}</td>
        <td class="hide-sm">${spark(t.spark.slice(-63))}</td>
        <td class="l">${badge(t.signal)}</td><td class="hide-sm">${scorebar(t.score)}</td>
        <td class="hide-sm"><span style="color:${sentColor(t.news_score)}">${t.news_count ? (t.news_score >= 0 ? "+" : "") + t.news_score.toFixed(2) : "–"}</span> <span class="muted small">(${t.news_count})</span></td>
        <td class="hide-sm">${t.rsi?.toFixed(0) ?? "–"}</td></tr>`).join("")}</tbody></table></div>`
      : `<div class="empty">${onlyWatch && !wl.size ? "La watchlist è vuota. Vai su <a href='#/mercati'>Mercati</a> e tocca ★ sui titoli che vuoi seguire." : "Nessun risultato"}</div>`}`;

  $app.querySelectorAll("[data-market]").forEach((b) => (b.onclick = () => { state.market = b.dataset.market; renderTable(onlyWatch); }));
  $app.querySelectorAll("[data-sig]").forEach((b) => (b.onclick = () => { state.sig = b.dataset.sig; renderTable(onlyWatch); }));
  $app.querySelectorAll("[data-sort]").forEach((h) => (h.onclick = () => {
    const key = h.dataset.sort;
    state.sort = [key, state.sort[0] === key ? -state.sort[1] : key === "n" || key === "signal" ? 1 : -1];
    renderTable(onlyWatch);
  }));
  const q = document.getElementById("q");
  q.oninput = () => { state.q = q.value; renderTable(onlyWatch); const n = document.getElementById("q"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); };
}

// ------------------------------------------------------------ notizie
function newsItem(n) {
  return `<div class="news-item"><span class="dot" style="background:${sentColor(n.sentiment)}" title="Sentiment ${n.sentiment}"></span>
    <div><a class="t" href="${esc(n.link || "#")}" target="_blank" rel="noopener">${esc(n.title)}</a>
    <div class="muted small">${esc(n.source || "")} · ${ago(n.ts)}${n.impact ? ' · <b style="color:var(--warn)">alto impatto</b>' : ""}</div></div></div>`;
}

function renderNews() {
  const all = state.news || [];
  const feeds = ["Tutte", "Alto impatto", ...new Set(all.map((n) => n.feed).filter(Boolean))];
  const cur = state.newsFilter || "Tutte";
  const list = all.filter((n) => cur === "Tutte" || (cur === "Alto impatto" ? n.impact : n.feed === cur));
  $app.innerHTML = `<h1>Notizie dai mercati</h1>
    <p class="muted">Raccolte da feed pubblici gratuiti. Il pallino indica il sentiment stimato: <span class="pos">positivo</span>, <span class="neg">negativo</span> o neutro.</p>
    <div class="toolbar">${feeds.map((f) => `<button class="chip ${f === cur ? "on" : ""}" data-f="${esc(f)}">${esc(f)}</button>`).join("")}</div>
    <div class="card">${list.map(newsItem).join("") || '<p class="muted">Nessuna notizia</p>'}</div>`;
  $app.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { state.newsFilter = b.dataset.f; renderNews(); }));
}

// ------------------------------------------------------------ dettaglio titolo
const gridColor = "rgba(139,149,167,.12)";
function lineChart(id, labels, datasets, opts = {}) {
  const c = new Chart(document.getElementById(id), {
    type: "line",
    data: { labels, datasets: datasets.map((d) => ({ pointRadius: 0, borderWidth: 1.5, tension: 0.1, ...d })) },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false, interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: "#8b95a7", boxWidth: 12 } }, tooltip: { callbacks: opts.tooltip || {} } },
      scales: {
        x: { ticks: { color: "#8b95a7", maxTicksLimit: 6, maxRotation: 0 }, grid: { color: gridColor } },
        y: { ticks: { color: "#8b95a7" }, grid: { color: gridColor }, ...(opts.y || {}) },
      },
    },
  });
  state.charts.push(c);
}

async function renderDetail(sym) {
  const t = state.summary.tickers.find((x) => x.s === sym);
  if (!t) { $app.innerHTML = `<div class="empty">Titolo non trovato</div>`; return; }
  $app.innerHTML = `<p class="muted">Caricamento ${esc(t.n)}…</p>`;
  const d = await getJSON(`data/tickers/${t.file}.json`);
  const h = d.history, bt = d.backtest;
  const why = d.why.map((w) => `<li><span class="d ${w.dir === "+" ? "pos" : w.dir === "-" ? "neg" : "muted"}">${w.dir === "+" ? "▲" : w.dir === "-" ? "▼" : "•"}</span><span>${esc(w.text)}</span></li>`).join("");
  const p = (v) => (v == null ? "–" : `${(v * 100).toFixed(1)}%`);

  $app.innerHTML = `
    <p><a href="#/mercati">← Tutti i mercati</a></p>
    <div class="detail-head">
      <div><h1>${starBtn(d.s)} ${esc(d.n)}</h1><div class="muted">${esc(d.s)} · ${esc(d.market)} · dati al ${new Date(d.date).toLocaleDateString("it-IT")}</div></div>
      <div><div class="price">${num(d.price)} <span class="muted small">${esc(d.cur)}</span></div>
        <div>${pct(d.chg1d)} oggi · ${pct(d.chg1m)} 1 mese · ${pct(d.chg1y)} 1 anno</div></div>
      <div style="margin-left:auto;text-align:right">${badge(d.signal)}<div style="margin-top:6px">${scorebar(d.score)}</div>
        <div class="muted small">tecnico ${d.tech_score.toFixed(2)} · notizie ${d.news_score.toFixed(2)}</div></div>
    </div>
    ${d.earnings ? `<div class="note" style="margin-bottom:16px">📅 Prossima trimestrale attesa il <b>${new Date(d.earnings).toLocaleDateString("it-IT")}</b>: nei giorni dei conti il prezzo può muoversi molto, in qualsiasi direzione.</div>` : ""}
    <div class="grid">
      <div class="card" style="grid-column:1/-1"><h2>Prezzo ultimo anno</h2><div class="chart-box"><canvas id="c-price"></canvas></div></div>
      <div class="card"><h2>Perché questo segnale</h2><ul class="list why">${why}</ul></div>
      <div class="card"><h2>RSI (forza relativa)</h2><div class="chart-box sm"><canvas id="c-rsi"></canvas></div>
        <h2 style="margin-top:14px">Punteggio tecnico nel tempo</h2><div class="chart-box sm"><canvas id="c-score"></canvas></div></div>
      ${bt ? `<div class="card"><h2>Backtest ultimi ${bt.years} anni</h2>
        <div class="kv"><span class="h"></span><span class="h">Strategia</span><span class="h">Compra e tieni</span>
          <span>Rendimento totale</span><b>${pct(bt.strategy_return)}</b><span>${pct(bt.buyhold_return)}</span>
          <span>Rendimento annuo</span><b>${pct(bt.strategy_cagr)}</b><span>${pct(bt.buyhold_cagr)}</span>
          <span>Perdita massima</span><b class="neg">${p(bt.strategy_maxdd)}</b><span class="neg">${p(bt.buyhold_maxdd)}</span>
          <span>Operazioni chiuse</span><b>${bt.trades}</b><span></span>
          <span>Operazioni in guadagno</span><b>${p(bt.win_rate)}</b><span></span>
          <span>Tempo investito</span><b>${p(bt.exposure)}</b><span>100%</span></div>
        <div class="chart-box sm" style="margin-top:12px"><canvas id="c-bt"></canvas></div>
        <p class="muted small">Regola: compra quando il punteggio tecnico supera ${state.summary.meta.thresholds.buy}, vendi quando scende sotto 0. Costi 0,1% per operazione. Le notizie non sono incluse perché lo storico non è disponibile gratis.</p></div>` : ""}
      <div class="card"><h2>Notizie recenti</h2>${d.news.slice(0, 15).map(newsItem).join("") || '<p class="muted">Nessuna notizia recente</p>'}</div>
    </div>`;

  lineChart("c-price", h.d, [
    { label: "Prezzo", data: h.close, borderColor: "#e6e9ef", borderWidth: 2 },
    { label: "Media 50g", data: h.sma50, borderColor: "#5b9dff" },
    { label: "Media 200g", data: h.sma200, borderColor: "#f59e0b" },
    { label: "Bollinger", data: h.bb_up, borderColor: "rgba(139,149,167,.35)", borderDash: [3, 3] },
    { label: "", data: h.bb_dn, borderColor: "rgba(139,149,167,.35)", borderDash: [3, 3] },
  ]);
  state.charts[0].options.plugins.legend.labels.filter = (i) => i.text;
  state.charts[0].update();
  lineChart("c-rsi", h.d, [{ label: "RSI", data: h.rsi, borderColor: "#a78bfa" }], { y: { min: 0, max: 100 } });
  lineChart("c-score", h.d, [{ label: "Punteggio", data: h.score, borderColor: "#5b9dff", fill: { target: { value: 0 }, above: "rgba(34,197,94,.2)", below: "rgba(239,68,68,.2)" } }], { y: { min: -1, max: 1 } });
  if (bt) lineChart("c-bt", bt.equity.d, [
    { label: "Strategia", data: bt.equity.s, borderColor: "#5b9dff" },
    { label: "Compra e tieni", data: bt.equity.b, borderColor: "#8b95a7" },
  ]);
}

// ------------------------------------------------------------ metodo
function renderMethod() {
  const m = state.summary.meta;
  $app.innerHTML = `<h1>Come funziona</h1><div class="grid">
    <div class="card"><h2>1. Raccolta dati</h2><p>Ogni aggiornamento scarica 6 anni di prezzi giornalieri di ${m.count} strumenti (azioni USA, Italia, Europa, Asia, ETF e indici, crypto, materie prime, valute)
      e le notizie degli ultimi giorni da fonti gratuite:</p><p class="muted small">${m.sources.map(esc).join(" · ")}</p></div>
    <div class="card"><h2>2. Analisi tecnica</h2><p>Per ogni strumento calcola un punteggio da −1 a +1 combinando:</p>
      <ul><li><b>Trend</b> (35%): prezzo rispetto alle medie mobili a 50 e 200 giorni</li>
      <li><b>Momentum</b> (25%): rendimento degli ultimi 3 mesi rispetto alla volatilità</li>
      <li><b>MACD</b> (25%): accelerazione o rallentamento di breve periodo</li>
      <li><b>RSI</b> (15%): penalizza i titoli ipercomprati, premia gli ipervenduti</li></ul></div>
    <div class="card"><h2>3. Notizie</h2><p>Ogni titolo di notizia riceve un punteggio di sentiment con un dizionario finanziario in inglese e italiano.
      Le notizie recenti e quelle su eventi importanti (conti, acquisizioni, upgrade/downgrade, indagini, tassi) pesano di più.</p></div>
    <div class="card"><h2>4. Segnale finale</h2><p>Punteggio = ${m.weights.tech * 100}% tecnico + ${m.weights.news * 100}% notizie.</p>
      <ul><li>${badge("COMPRA FORTE")} sopra ${m.thresholds.strong}</li><li>${badge("COMPRA")} sopra ${m.thresholds.buy}</li>
      <li>${badge("ATTENDI")} tra ${m.thresholds.sell} e ${m.thresholds.buy}</li><li>${badge("VENDI")} sotto ${m.thresholds.sell}</li></ul></div>
    <div class="card" style="grid-column:1/-1"><h2>⚠️ Limiti da conoscere</h2>
      <ul><li>Nessun sistema prevede la borsa con certezza. Questi segnali sono uno spunto per approfondire, non un consiglio d'investimento.</li>
      <li>Il backtest mostra come la regola tecnica avrebbe funzionato in passato: non garantisce il futuro. Spesso le regole di trend riducono le perdite nei crolli ma rendono meno nei mercati in forte salita.</li>
      <li>Il sentiment automatico può sbagliare con ironia, titoli ambigui o notizie già scontate dal prezzo.</li>
      <li>I dati gratuiti possono avere ritardi (di solito 15–20 minuti o fine giornata) o buchi.</li>
      <li>L'app non compra né vende nulla: le decisioni e le operazioni restano tue, tramite il tuo broker.</li></ul></div>
  </div>`;
}

// ------------------------------------------------------------ avvio
(async function init() {
  try {
    state.summary = await getJSON("data/summary.json");
    state.news = await getJSON("data/news.json").catch(() => []);
  } catch (e) {
    $app.innerHTML = `<div class="empty">Dati non ancora disponibili: il primo aggiornamento potrebbe essere in corso, riprova tra qualche minuto.</div>`;
    return;
  }
  const m = state.summary.meta;
  document.getElementById("updated").textContent = `Aggiornato: ${new Date(m.updated).toLocaleString("it-IT", { dateStyle: "short", timeStyle: "short" })}`;
  document.getElementById("demo-banner").hidden = !m.demo;
  route();
})();
