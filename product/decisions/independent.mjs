// Derive the winning sets by walking bit masks. Keep ratios exact by cross-multiplying.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { measurements as data } from "../public/decision-data.js";
const file = readFileSync(new URL("../../comparisons/rollout_gate/ledger.csv.gz", import.meta.url));
const ports = "ATL DEN DFW JFK LAX MCO ORD SEA SFO".split(" ");
assert.deepEqual(ports, data.ports);
const blocks = Array.from({ length: 3 }, () =>
  Array.from({ length: 16 }, () => ports.map(() => Array(6).fill(0))),
);
const records = gunzipSync(file).toString().trim().split("\n").slice(1);
assert.equal(records.length, 245 * 9 * 16);
for (const line of records) {
  const [date, s, origin, m, n, , b, c, u, v] = line.split(",");
  const t = date < "2025-07" ? 0 : date < "2025-09" ? 1 : 2;
  const target = blocks[t][s][ports.indexOf(origin)];
  [m, n, b, c, u, v].forEach((x) => assert(Number.isInteger(+x)));
  [+n, +b, c - b, +u, +v, +m].forEach((a, i) => (target[i] += a));
}
const [a, b, test] = blocks;
assert.deepEqual(data.first, a[0]);
assert.deepEqual(data.second, b[0]);
assert.deepEqual(data.evaluation, test);
const sum = (list, f) => list.reduce((s, x) => s + f(x), 0);
const candidates = [];
function better(x, y, criterion) {
  if (!y) return true;
  if (criterion !== "hits") {
    const delta = x.num * y.den - y.num * x.den;
    if (delta) return delta > 0;
  }
  if (x.point !== y.point) return x.point > y.point;
  if (x.subset.length !== y.subset.length) return x.subset.length < y.subset.length;
  return x.subset.join("") < y.subset.join("");
}
for (let mask = 0; mask < 512; mask++) {
  const subset = ports.map((_, j) => j).filter((j) => mask & (1 << j));
  const point = sum(subset, (j) => a[0][j][2] + b[0][j][2]);
  let num = 1,
    den = 1,
    safe = true;
  for (const s of [...a, ...b]) {
    const n = sum(s, (r) => r[0]);
    const change = sum(subset, (j) => s[j][2] - s[j][3]);
    if (subset.some((j) => s[j][2] < s[j][3])) safe = false;
    if (change * den < n * num) {
      num = change;
      den = n;
    }
  }
  candidates.push({ subset, point, num, den, safe });
}
for (const c of ["hits", "network", "each"]) {
  assert.equal(data.plan[c].length, 10);
  for (let k = 0; k <= 9; k++) {
    let best;
    for (const x of candidates)
      if (x.subset.length <= k && (c !== "each" || x.safe) && better(x, best, c)) best = x;
    const [ids, point, num, den, permit] = data.plan[c][k];
    assert.deepEqual(ids, best.subset);
    assert.equal(point, best.point);
    assert.equal(permit, best.safe);
    assert(den > 0 && num * best.den === den * best.num);
    for (const s of test) {
      const bound = sum(
        s
          .map((x) => x[2])
          .filter((a) => a > 0)
          .sort((a, b) => b - a)
          .slice(0, k),
        (z) => z,
      );
      const oracle = Math.max(
        ...candidates.filter((x) => x.subset.length <= k).map((x) => sum(x.subset, (j) => s[j][2])),
      );
      assert.equal(bound, oracle);
      assert(sum(ids, (j) => s[j][2]) <= oracle);
    }
  }
}
console.log("512 masks, 30 launch plans and 480 budget-matched hindsight comparisons verified.");
