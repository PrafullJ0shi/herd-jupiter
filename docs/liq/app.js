(function () {
  "use strict";
  const PERPS = "https://perps-api.jup.ag/v1";
  const MARKETS = {
    SOL: { mint: "So11111111111111111111111111111111111111112", cg: "solana" },
    BTC: { mint: "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh", cg: "bitcoin" },
    ETH: { mint: "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs", cg: "ethereum" },
  };
  const DEMO = new URLSearchParams(location.search).has("demo");
  const $ = (id) => document.getElementById(id);
  const fmt = (x, d = 2) => isFinite(x) ? x.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }) : "-";
  const pct = (x, d = 1) => isFinite(x) ? (x * 100).toFixed(d) + "%" : "-";
  const px = (x) => fmt(x, x < 10 ? 4 : 2);
  const store = (k, v) => { if (!DEMO) localStorage.setItem(k, JSON.stringify(v)); };
  const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } };

  let manual = DEMO ? [
    { id: "d1", source: "manual", mkt: "SOL", side: "long", entry: 75, qty: 4, collateral: 40, mmr: 0.025, alert: 10 },
    { id: "d2", source: "manual", mkt: "ETH", side: "short", entry: 1600, qty: 0.25, collateral: 40, mmr: 0.02, alert: 8 },
    { id: "d3", source: "manual", mkt: "BTC", side: "long", entry: 61500, qty: 0.005, collateral: 20, mmr: 0.02, alert: 5 },
  ] : load("liqwatch.manual", []);
  let wallet = DEMO ? "" : load("liqwatch.wallet", "");
  let imported = [];
  let prices = {}, stats = {}, pools = {}, vols = load("liqwatch.vols", {});
  const alerted = {};

  if (DEMO) $("demo").hidden = false;
  for (const k in MARKETS) { const o = document.createElement("option"); o.value = k; o.textContent = k; $("mkt").appendChild(o); }
  const all = () => imported.concat(manual);

  async function getJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error(url + " " + r.status); return r.json(); }

  async function loadPrices() {
    let source = "Jupiter Perps";
    try {
      await Promise.all(Object.keys(MARKETS).map(async (k) => {
        const s = await getJSON(PERPS + "/market-stats?mint=" + MARKETS[k].mint);
        stats[k] = s; prices[k] = Number(s.price);
      }));
    } catch (e) {
      try {
        source = "Jupiter Price API";
        const ids = Object.values(MARKETS).map((m) => m.mint).join(",");
        const j = await getJSON("https://lite-api.jup.ag/price/v3?ids=" + ids);
        for (const k in MARKETS) if (j[MARKETS[k].mint]) prices[k] = j[MARKETS[k].mint].usdPrice;
      } catch (e2) {
        try {
          source = "CoinGecko";
          const j = await getJSON("https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids=" + Object.values(MARKETS).map((m) => m.cg).join(","));
          for (const k in MARKETS) if (j[MARKETS[k].cg]) prices[k] = j[MARKETS[k].cg].usd;
        } catch (e3) { $("status").textContent = "Could not load prices. Retrying."; return; }
      }
    }
    $("status").textContent = "Prices from " + source + ", updated " + new Date().toLocaleTimeString() + ". Refreshes every 10 seconds.";
    render(); checkAlerts();
  }

  async function loadPools() {
    await Promise.all(Object.keys(MARKETS).map(async (k) => {
      try { pools[k] = await getJSON(PERPS + "/pool-info?mint=" + MARKETS[k].mint); } catch (e) { /* keep old */ }
    }));
    render();
  }

  async function loadVol(k) {
    const c = vols[k]; if (c && Date.now() - c.t < 15 * 60 * 1000) return;
    try {
      const j = await getJSON("https://api.coingecko.com/api/v3/coins/" + MARKETS[k].cg + "/market_chart?vs_currency=usd&days=1");
      const v = LiqWatch.dailyVol(j.prices);
      if (isFinite(v)) { vols[k] = { t: Date.now(), v }; store("liqwatch.vols", vols); }
    } catch (e) { /* keep cached value */ }
    render();
  }

  async function loadWallet(addr, quiet) {
    if (!LiqWatch.isSolanaAddress(addr)) { $("wmsg").textContent = "That does not look like a Solana address (base58, 32 to 44 characters)."; return; }
    try {
      const j = await getJSON(PERPS + "/positions?walletAddress=" + encodeURIComponent(addr));
      imported = (j.dataList || []).map(LiqWatch.fromJupiterPosition).filter(Boolean).filter((p) => MARKETS[p.mkt]);
      if (!quiet) $("wmsg").textContent = imported.length
        ? "Loaded " + imported.length + " open Jupiter Perps position(s) for " + addr.slice(0, 4) + "..." + addr.slice(-4) + ". Refreshes every 30 seconds."
        : "No open Jupiter Perps positions for " + addr.slice(0, 4) + "..." + addr.slice(-4) + ". The address is valid, so the wallet simply has none open.";
      imported.forEach((p) => loadVol(p.mkt));
      render(); checkAlerts();
    } catch (e) { $("wmsg").textContent = "Could not read positions from Jupiter: " + e.message; }
  }

  function status(d) { return d <= 0 ? "liquidated" : d <= 0.03 ? "danger" : d <= 0.1 ? "watch" : "ok"; }

  function render() {
    const tb = document.querySelector("#t tbody"); tb.innerHTML = "";
    const list = all();
    $("empty").style.display = list.length ? "none" : "block";
    list.forEach((p) => {
      const price = prices[p.mkt]; const liq = LiqWatch.liqOf(p);
      const tr = document.createElement("tr");
      const sigma = vols[p.mkt] && vols[p.mkt].v;
      const dist = price ? LiqWatch.distanceOf(p, price) : NaN;
      const prob = (d) => price && sigma ? LiqWatch.touchProbability(price, liq, sigma, d) : NaN;
      const cell = (t, c) => { const td = document.createElement("td"); td.textContent = t; if (c) td.className = c; tr.appendChild(td); return td; };
      const first = cell(`${p.side === "long" ? "Long" : "Short"} ${p.mkt} ${fmt(p.qty, 4)} @ ${px(p.entry)}`);
      if (p.source === "jupiter") { const g = document.createElement("span"); g.className = "tag"; g.textContent = "Jupiter"; first.appendChild(g); }
      cell(price ? px(price) : "-");
      cell(px(liq));
      const st = isFinite(dist) ? status(dist) : "";
      cell(isFinite(dist) ? (dist <= 0 ? "liquidated" : pct(dist)) : "-", st === "danger" || st === "liquidated" ? "danger" : st === "watch" ? "hi" : "");
      const pl = price ? LiqWatch.pnl(p, price) : NaN; cell(fmt(pl), pl < 0 ? "lo" : "hi");
      [1 / 24, 1, 7].forEach((d) => { const x = prob(d); cell(isFinite(x) ? (x < 0.001 ? "<0.1%" : pct(x)) : "-", isFinite(x) && x > 0.25 ? "danger" : ""); });
      const td = document.createElement("td");
      if (p.source !== "jupiter") { const b = document.createElement("button"); b.className = "ghost"; b.textContent = "Remove"; b.onclick = () => { manual = manual.filter((m) => m.id !== p.id); store("liqwatch.manual", manual); render(); }; td.appendChild(b); }
      tr.appendChild(td); tb.appendChild(tr);
    });

    const mb = document.querySelector("#mk tbody"); mb.innerHTML = "";
    for (const k in MARKETS) {
      const s = stats[k] || {}, pl = pools[k] || {};
      const tr = document.createElement("tr");
      [k, prices[k] ? px(prices[k]) : "-", s.priceChange24H ? fmt(Number(s.priceChange24H)) + "%" : "-", s.priceHigh24H ? px(Number(s.priceHigh24H)) : "-", s.priceLow24H ? px(Number(s.priceLow24H)) : "-",
        pl.openFeePercent ? pl.openFeePercent + "%" : "-", pl.longBorrowRatePercent ? pl.longBorrowRatePercent + "%" : "-", pl.shortBorrowRatePercent ? pl.shortBorrowRatePercent + "%" : "-"]
        .forEach((t) => { const td = document.createElement("td"); td.textContent = t; tr.appendChild(td); });
      mb.appendChild(tr);
    }

    const lb = document.querySelector("#lad tbody"); lb.innerHTML = "";
    const m = parseFloat($("lmmr").value) / 100;
    if (isFinite(m)) LiqWatch.leverageLadder($("lside").value, m, [2, 3, 5, 10, 20, 50]).forEach((r) => {
      const tr = document.createElement("tr");
      [r.leverage + "x", r.moveToLiq <= 0 ? "liquidated at entry (margin below maintenance)" : pct(r.moveToLiq)].forEach((t) => { const td = document.createElement("td"); td.textContent = t; tr.appendChild(td); });
      lb.appendChild(tr);
    });
  }

  function checkAlerts() {
    all().forEach((p) => {
      const price = prices[p.mkt]; if (!price) return;
      const d = LiqWatch.distanceOf(p, price); const limit = (p.alert || 0) / 100;
      if (limit > 0 && d <= limit) {
        if (!alerted[p.id]) {
          alerted[p.id] = true;
          if ("Notification" in window && Notification.permission === "granted") new Notification("liqwatch: " + p.mkt + " " + p.side + " is " + pct(d) + " from liquidation");
          document.title = "! " + p.mkt + " near liquidation";
        }
      } else if (limit > 0 && d > limit * 1.1) alerted[p.id] = false;
    });
  }


  // ---- Top-trader board ------------------------------------------------------------------
  async function pool(items, n, fn) {
    const out = []; let i = 0;
    await Promise.all(Array.from({ length: n }, async () => { while (i < items.length) { const k = i++; out[k] = await fn(items[k]); } }));
    return out;
  }
  async function scanBoard() {
    const btn = $("scan"); btn.disabled = true; $("bmsg").textContent = "Reading top-traders lists...";
    try {
      const lists = await Promise.all(Object.keys(MARKETS).map((k) =>
        getJSON(PERPS + "/top-traders?marketMint=" + MARKETS[k].mint + "&year=" + new Date().getUTCFullYear() + "&week=current").catch(() => null)));
      const owners = LiqWatch.topTraderOwners(lists.filter(Boolean));
      let done = 0;
      const wp = await pool(owners, 4, async (owner) => {
        try { const j = await getJSON(PERPS + "/positions?walletAddress=" + owner); return { owner, dataList: j.dataList || [] }; }
        catch (e) { return { owner, dataList: [], failed: true }; }
        finally { done++; $("bmsg").textContent = "Read " + done + " of " + owners.length + " wallets..."; }
      });
      const rows = LiqWatch.boardRows(wp, prices);
      const failed = wp.filter((w) => w.failed).length;
      const withPos = wp.filter((w) => (w.dataList || []).length).length;
      $("bmsg").textContent = "Scanned " + owners.length + " wallets at " + new Date().toLocaleTimeString() + ": " + withPos + " have open positions, " + rows.length + " positions in total" + (failed ? ", " + failed + " wallets could not be read" : "") + ".";
      const tb = document.querySelector("#bd tbody"); tb.innerHTML = "";
      rows.slice(0, 40).forEach((r) => {
        const tr = document.createElement("tr");
        const cell = (t, c) => { const td = document.createElement("td"); td.textContent = t; if (c) td.className = c; tr.appendChild(td); return td; };
        cell(r.owner.slice(0, 4) + "..." + r.owner.slice(-4), "mono");
        cell((r.pos.side === "long" ? "Long " : "Short ") + r.pos.mkt + " @ " + px(r.pos.entry));
        cell(fmt(r.pos.sizeUsd, 0)); cell(isFinite(r.pos.leverage) ? fmt(r.pos.leverage, 1) + "x" : "-");
        cell(px(r.price)); cell(px(r.pos.venueLiq));
        const st = status(r.distance);
        cell(r.distance <= 0 ? "past liq. price" : pct(r.distance), st === "danger" || st === "liquidated" ? "danger" : st === "watch" ? "hi" : "");
        const td = document.createElement("td"); const b = document.createElement("button"); b.className = "ghost"; b.textContent = "Watch";
        b.onclick = () => { wallet = r.owner; $("wallet").value = wallet; store("liqwatch.wallet", wallet); loadWallet(wallet); window.scrollTo(0, 0); };
        td.appendChild(b); tr.appendChild(td); tb.appendChild(tr);
      });
    } catch (e) { $("bmsg").textContent = "Could not complete the scan: " + e.message; }
    btn.disabled = false;
  }
  $("scan").addEventListener("click", scanBoard);

  $("f").addEventListener("submit", (e) => {
    e.preventDefault();
    const entry = parseFloat($("entry").value), size = parseFloat($("size").value);
    const p = { id: Date.now() + "-" + Math.random().toString(36).slice(2, 6), source: "manual", mkt: $("mkt").value, side: $("side").value, entry,
      qty: size / entry, collateral: parseFloat($("coll").value), mmr: parseFloat($("mmr").value) / 100, alert: parseFloat($("alert").value) || 0 };
    if (!isFinite(LiqWatch.liquidationPrice(p))) { alert("Please check the numbers: entry, size and collateral must be positive."); return; }
    manual.push(p); store("liqwatch.manual", manual); render(); loadVol(p.mkt);
  });
  $("wf").addEventListener("submit", (e) => { e.preventDefault(); wallet = $("wallet").value.trim(); store("liqwatch.wallet", wallet); loadWallet(wallet); });
  $("lside").addEventListener("change", render); $("lmmr").addEventListener("input", render);
  $("notify").addEventListener("click", () => { if ("Notification" in window) Notification.requestPermission().then(() => { $("notify").textContent = "Alerts: " + Notification.permission; }); });

  if (wallet) { $("wallet").value = wallet; loadWallet(wallet, false); }
  render(); loadPrices(); loadPools(); Object.keys(MARKETS).forEach(loadVol);
  setInterval(loadPrices, 10000); setInterval(loadPools, 60000);
  setInterval(() => { if (wallet && !DEMO) loadWallet(wallet, true); }, 30000);
})();
