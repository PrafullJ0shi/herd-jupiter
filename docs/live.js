// Live strip: recomputes the three trend inputs from Binance 1h candles and the price from the
// Jupiter Perps API, keeps the wallet-based inputs from the snapshot, and says which is which.
(function () {
  "use strict";
  const MINT = { SOL: "So11111111111111111111111111111111111111112", BTC: "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh", ETH: "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs" };
  const BN = { SOL: "SOLUSDT", BTC: "BTCUSDT", ETH: "ETHUSDT" };
  const el = document.getElementById("live");
  const j = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  async function run() {
    try {
      const snap = await j("data/herd.json");
      const parts = [];
      for (const m of ["SOL", "BTC", "ETH"]) {
        const [st, kl] = await Promise.all([j("https://perps-api.jup.ag/v1/market-stats?mint=" + MINT[m]), j("https://data-api.binance.vision/api/v3/klines?symbol=" + BN[m] + "&interval=1h&limit=200")]);
        const t = HerdLib.trend(kl);
        const wallet = snap.meter[m].inputs.slice(0, -3).map((i) => i.value);
        const s = HerdLib.score(wallet.concat(t.inputs), t.highVol);
        parts.push(m + " $" + Number(st.price).toLocaleString(undefined, { maximumFractionDigits: 2 }) + ": " + HerdLib.label(s) + " (" + (s >= 0 ? "+" : "") + s.toFixed(1) + ")");
      }
      el.textContent = "Live now, " + new Date().toLocaleTimeString() + ": " + parts.join(" · ") + ". Trend and price are live; wallet inputs are from the snapshot above.";
    } catch (e) { el.textContent = "Live prices could not load (" + e.message + "). The reading above is the snapshot."; }
  }
  run(); setInterval(run, 60000);
})();
