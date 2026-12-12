import "./check-comparison.mjs";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { AIRPORTS, PERIODS, loadFlights, simulate, quotas } from "./public/flight.js";
const read = (p) => readFileSync(new URL(p, import.meta.url), "utf8");
const csv = (p) => {
  const lines = read(p).trim().split(/\r?\n/),
    h = lines.shift().split(",");
  return lines.map((line) => Object.fromEntries(line.split(",").map((v, i) => [h[i], v])));
};
const memo = new Map(),
  calculations = new Map();
const source = JSON.parse(read("./public/flight-source.json"));
for (const x of source.assets) {
  const text = read("./public/" + x.file);
  assert.equal(createHash("sha256").update(text).digest("hex"), x.sha256);
  memo.set(x.month, JSON.parse(text));
}
const data = {};
for (const period of PERIODS) data[period] = await loadFlights(period, (m) => memo.get(m));
const inspect = (period, budget, allocation) => {
  const key = [period, budget, allocation].join("/");
  if (!calculations.has(key)) calculations.set(key, simulate(data[period], { budget, allocation }));
  return calculations.get(key);
};
let rows = 0,
  calibration = 0,
  scanned = 0,
  days = 0;
const sha = (s) => createHash("sha256").update(s).digest("hex");
for (const x of source.assets) {
  const archive = data[x.month];
  assert.equal(archive.scheduled, x.scheduled);
  for (const day of archive.days) {
    let last = "";
    for (const r of day.rows) {
      assert.equal(r.bucket, Math.floor((parseInt(sha(r.id).slice(0, 16), 16) / 2 ** 64) * 100));
      const next = sha("alert-desk-v1|" + r.id);
      assert.ok(next > last);
      last = next;
      scanned++;
    }
    days++;
  }
}
for (const v of csv("./checks/decision-audit.csv")) {
  const [period, pct, allocation] = v.scenario.split(" / ");
  const r = inspect(period, parseInt(pct), allocation);
  for (const [attr, field] of Object.entries({
    slots: "slots",
    both: "both",
    swapped: "swapped_each",
    removedHits: "baseline_only_delays",
    addedHits: "challenger_only_delays",
    removedUnknown: "baseline_only_incomplete",
    addedUnknown: "challenger_only_incomplete",
    delta: "net_completed_delays",
    low: "disruption_low",
    high: "disruption_high",
  }))
    assert.equal(r[attr], +v[field], v.scenario + " " + attr);
  for (const [key, name] of [
    ["added", "challenger_example"],
    ["removed", "baseline_example"],
  ])
    assert.equal(
      r[key]
        .filter((x) => x.delay === 1)
        .map((x) => x.id)
        .sort()[0],
      v[name],
    );
  rows++;
}
for (const v of csv("./checks/alert-capacity.csv")) {
  const r = inspect("Q4", +v.cap_percent, v.allocation),
    m = r[v.model];
  assert.deepEqual(
    [r.days, r.scheduled, r.slots, r.delays, m.hits, m.falseAlerts, m.incomplete],
    [
      +v.dates,
      +v.scheduled,
      +v.alerts,
      +v.completed_delays,
      +v.hits,
      +v.false_alerts,
      +v.incomplete,
    ],
  );
  assert.equal((m.recall * 100).toFixed(4), v.recall);
  assert.equal(m.per100.toFixed(4), v.hits_per_100_slots);
  rows++;
}
for (const [period, source] of Object.entries(JSON.parse(read("./checks/gates.json")))) {
  const r = simulate(data[period], { mode: "staged" });
  for (const k of ["all", ...AIRPORTS]) {
    const scope = k === "all" ? r : r.airports[k];
    if (k !== "all") assert.equal(scope.policy.exposed, source.exposed[k]);
    for (const [name, key] of [
      ["baseline", "historical"],
      ["challenger", "immediate"],
      ["policy", "staged"],
    ]) {
      const m = scope[name],
        ref = source.metrics[k][key];
      assert.equal(m.labeled, ref.labeled);
      assert.ok(Math.abs(m.brier - ref.brier) < 1e-9 && Math.abs(m.ece - ref.ece_10) < 1e-9);
      calibration++;
    }
  }
}
for (const period of PERIODS) {
  const full = simulate(data[period], {
    budget: 17,
    allocation: "airport",
    weights: { ATL: 0, ORD: 550 },
    mode: "blend",
    shares: { DFW: 50, DEN: 0 },
    rollback: data[period].days[7].date,
  });
  for (const [i, d] of full.daily.entries()) {
    assert.equal(
      Object.values(d.counts).reduce((a, b) => a + b, 0),
      Math.floor((d.scheduled * 17) / 100),
    );
    assert.deepEqual(d.counts, d.quota);
    if (i >= 7) assert.equal(d.swapped, 0);
  }
}
const base = simulate(data.Q4, { shares: Object.fromEntries(AIRPORTS.map((k) => [k, 0])) });
assert.deepEqual(
  [base.delta, base.low, base.high, base.added.length, base.removed.length],
  [0, 0, 0, 0, 0],
);
for (const budget of [0, 100]) assert.equal(simulate(data["2025-01"], { budget }).swapped, 0);
for (const o of [
  { budget: -1 },
  { budget: 5.5 },
  { budget: 101 },
  { mode: "random" },
  { shares: { ATL: 101 } },
  { shares: { CDG: 0 } },
  { weights: { ATL: -10 } },
  { allocation: "x" },
  { rollback: "2024-12-99" },
])
  assert.throws(() => simulate(data.Q4, o));
await assert.rejects(() => loadFlights("wrong"));
const traffic = { ATL: 1, DEN: 2, DFW: 3, JFK: 4, ORD: 5, SFO: 8 };
for (let n = 0; n <= 23; n++)
  for (const weights of [
    {},
    { ATL: 10000, JFK: 0, DFW: 5 },
    Object.fromEntries(AIRPORTS.map((k) => [k, 0])),
  ]) {
    const q = quotas(traffic, n, weights);
    assert.ok(AIRPORTS.every((k) => q[k] <= traffic[k] && q[k] >= 0));
    assert.equal(
      Object.values(q).reduce((s, x) => s + x, 0),
      n,
    );
  }
console.log({
  scanned,
  days,
  archivedComparisons: rows,
  calibrationAndExposureChecks: calibration,
  pooledDelta: inspect("Q4", 10, "pooled").delta,
  airportDelta: inspect("Q4", 10, "airport").delta,
  JanuaryAirportDelta: inspect("2025-01", 10, "airport").delta,
  status: "PASS",
});
