// Herd Jupiter meter maths. No dependencies; browser (window.HerdLib) and Node.
// The same rules as pipeline/analyse.py: inputs in [-1, 1], score = 100 x mean of the inputs that
// have data, x0.75 when 1-hour volatility over the last 24 h is above 1.5x its 7-day level,
// BUY at +30 or above, SELL at -30 or below. Stop 3 x ATR(14, 1h), TP1 2R, TP2 4R.
(function (root) {
  "use strict";
  const clip = (x) => Math.max(-1, Math.min(1, x));
  function lean(l, s) { return l + s > 0 ? (l - s) / (l + s) : null; }
  function std(a) { const m = a.reduce((x, y) => x + y, 0) / a.length; return Math.sqrt(a.reduce((x, y) => x + (y - m) * (y - m), 0) / a.length); }
  // candles: [[openTime, open, high, low, close], ...] oldest first, at least 170 hourly bars.
  function trend(candles) {
    const cl = candles.map((k) => +k[4]), hi = candles.map((k) => +k[2]), lo = candles.map((k) => +k[3]);
    const rets = []; for (let i = 1; i < cl.length; i++) rets.push(Math.log(cl[i] / cl[i - 1]));
    const sig7 = std(rets.slice(-168)), sig1 = std(rets.slice(-24));
    const tr = []; for (let i = 1; i < cl.length; i++) tr.push(Math.max(hi[i] - lo[i], Math.abs(hi[i] - cl[i - 1]), Math.abs(lo[i] - cl[i - 1])));
    let atr = tr.slice(0, 14).reduce((a, b) => a + b, 0) / 14; for (let i = 14; i < tr.length; i++) atr = (atr * 13 + tr[i]) / 14;
    const n = cl.length - 1, r1 = Math.log(cl[n] / cl[n - 1]), r4 = Math.log(cl[n] / cl[n - 4]), r24 = Math.log(cl[n] / cl[n - 24]);
    return { r1, r4, r24, sig1, sig7, atr, highVol: sig1 > 1.5 * sig7,
      inputs: [clip(r1 / (2 * sig7)), clip(r4 / (2 * sig7 * 2)), clip(r24 / (2 * sig7 * Math.sqrt(24)))] };
  }
  function score(values, highVol) {
    const v = values.filter((x) => x !== null && x !== undefined && isFinite(x));
    if (!v.length) return 0;
    return 100 * v.reduce((a, b) => a + b, 0) / v.length * (highVol ? 0.75 : 1);
  }
  function label(s) { return s >= 30 ? "BUY" : s <= -30 ? "SELL" : "WAIT"; }
  function plan(lbl, price, atr) {
    if (lbl === "WAIT") return null;
    const d = lbl === "BUY" ? 1 : -1, R = 3 * atr;
    return { entry: price, stop: price - d * R, tp1: price + 2 * d * R, tp2: price + 4 * d * R, timeStopH: 48 };
  }
  const api = { clip, lean, trend, score, label, plan };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.HerdLib = api;
})(typeof window !== "undefined" ? window : globalThis);
