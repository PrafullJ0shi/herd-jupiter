const test = require("node:test");
const assert = require("node:assert");
const H = require("../docs/herd-lib.js");

test("lean is +1 all long, -1 all short, 0 even, null when empty", () => {
  assert.strictEqual(H.lean(5, 0), 1); assert.strictEqual(H.lean(0, 5), -1);
  assert.strictEqual(H.lean(3, 3), 0); assert.strictEqual(H.lean(0, 0), null);
});

test("score averages only inputs with data and applies the 0.75 high-volatility factor", () => {
  assert.strictEqual(H.score([0.6, 0.2, null], false), 40);
  assert.strictEqual(H.score([0.6, 0.2, null], true), 30);
  assert.strictEqual(H.score([null], false), 0);
});

test("labels use Herd's +30 / -30 bands", () => {
  assert.strictEqual(H.label(30), "BUY"); assert.strictEqual(H.label(29.9), "WAIT");
  assert.strictEqual(H.label(-30), "SELL");
});

test("trade plan: stop 3 ATR, TP1 2R, TP2 4R, 48 h time stop", () => {
  const p = H.plan("SELL", 100, 1);
  assert.deepStrictEqual(p, { entry: 100, stop: 103, tp1: 94, tp2: 88, timeStopH: 48 });
  assert.strictEqual(H.plan("WAIT", 100, 1), null);
});

test("trend inputs are clipped to [-1, 1] and ATR is positive on a steady rise", () => {
  const k = []; for (let i = 0; i < 200; i++) { const c = 100 * Math.exp(0.001 * i + (i % 2 ? 0.002 : -0.002)); k.push([i, c, c * 1.003, c * 0.997, c]); }
  const t = H.trend(k);
  t.inputs.forEach((x) => assert.ok(x >= -1 && x <= 1));
  assert.ok(t.atr > 0); assert.ok(t.r24 > 0);
});
