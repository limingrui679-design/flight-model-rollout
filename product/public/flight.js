// Historical schedule replay. Adapted from flight-model-rollout (see flight-license.txt).
export const AIRPORTS = Object.freeze(["ATL", "DEN", "DFW", "JFK", "ORD", "SFO"]);
const DEST = [...AIRPORTS, "LAX", "MCO", "SEA"];
const MONTHS = [
  "2024-06",
  "2024-07",
  "2024-08",
  "2024-09",
  "2024-10",
  "2024-11",
  "2024-12",
  "2025-01",
];
const GROUPS = { Q4: MONTHS.slice(4, 7), Q3: MONTHS.slice(1, 4), JJAS: MONTHS.slice(0, 4) };
export const PERIODS = Object.freeze(["Q4", "Q3", "JJAS", ...MONTHS]);
const STATUS = ["completed", "completed", "cancelled", "diverted", "inconsistent_clock"];
const cache = new Map();
const indexed = (make) => Object.fromEntries(AIRPORTS.map((key) => [key, make(key)]));
const descending = (key) => (a, b) => b[key] - a[key] || a.tie - b.tie;
const check = (ok, message) => {
  if (!ok) throw new RangeError(message);
};
const pct = (value) => Number.isInteger(value) && value >= 0 && value <= 100;
const two = (n) => String(n).padStart(2, "0");

async function fetchMonth(month) {
  const url = new URL("./bts-" + month + ".json", import.meta.url);
  const response = await fetch(url);
  if (!response.ok) throw new Error("Could not load the " + month + " flight archive.");
  return response.json();
}

function decode(archive, expected) {
  const { month, days, gates, rates, carriers } = archive;
  check(month === expected, "Wrong flight archive");
  const roster = Object.entries(days).map(([date, packed]) => {
    check(date.startsWith(month + "-") && packed.length > 0, "Invalid service day");
    const traffic = indexed(() => 0);
    const ids = new Set();
    const rows = packed.map(([a, n, o, d, t, b, c, bucket, stage, y], tie) => {
      const origin = AIRPORTS[o],
        destination = DEST[d],
        carrier = carriers[a];
      const hhmm = String(t).padStart(4, "0");
      const id = [date, carrier, n, origin, destination, hhmm].join("|");
      check(
        !ids.has(id) &&
          origin &&
          carrier &&
          destination &&
          rates[b] >= 0 &&
          c >= 0 &&
          c <= 1e10 &&
          pct(bucket) &&
          bucket < 100 &&
          [0, 25, 100].includes(stage) &&
          STATUS[y],
        "Duplicate or invalid flight " + id,
      );
      ids.add(id);
      traffic[origin]++;
      return {
        id,
        date,
        carrier,
        number: n,
        flight: carrier + " " + n,
        origin,
        destination,
        time: hhmm.slice(0, 2) + ":" + hhmm.slice(2),
        baseline: rates[b] / 1e10,
        challenger: c / 1e10,
        bucket,
        stage,
        tie,
        status: STATUS[y],
        delay: y < 2 ? y : null,
      };
    });
    return {
      date,
      rows,
      traffic,
      baseline: rows.slice().sort(descending("baseline")),
      challenger: rows.slice().sort(descending("challenger")),
    };
  });
  const reviews = gates.map(([date, origin, labels, gap, before, after, action]) => ({
    date,
    origin,
    labels,
    gap,
    before,
    after,
    action,
  }));
  return { roster, reviews };
}

// supply an optional async month=>json loader in local/offline tests
export async function loadFlights(period = "Q4", loader = fetchMonth) {
  check(PERIODS.includes(period), "Unknown study period");
  const months = GROUPS[period] || [period];
  const archives = await Promise.all(
    months.map((month) => {
      const read = async () => decode(await loader(month), month);
      if (loader !== fetchMonth) return read();
      if (!cache.has(month))
        cache.set(
          month,
          read().catch((error) => {
            cache.delete(month);
            throw error;
          }),
        );
      return cache.get(month);
    }),
  );
  const days = archives.flatMap((a) => a.roster);
  const reviews = new Map();
  for (const { reviews: list } of archives) for (const g of list) reviews.set(g.date + g.origin, g);
  return {
    period,
    months: months.slice(),
    days,
    gates: [...reviews.values()].sort((a, b) => a.date.localeCompare(b.date)),
    start: days[0].date,
    end: days.at(-1).date,
    scheduled: days.reduce((n, d) => n + d.rows.length, 0),
    revision: months[0] < "2024-10" ? "original" : "revised",
  };
}

// Integer largest remainders. For weighted scenarios, saturate a full airport first,
// recalculate the denominator and redistribute unused seats to eligible airports.
export function quotas(traffic, budget, weights = {}) {
  const assigned = indexed(() => 0);
  const multiplier = indexed((k) => weights[k] ?? 100);
  check(
    AIRPORTS.every(
      (k) =>
        Number.isInteger(traffic[k]) &&
        traffic[k] >= 0 &&
        Number.isInteger(multiplier[k]) &&
        multiplier[k] >= 0 &&
        multiplier[k] <= 10000,
    ),
    "Invalid traffic or weight",
  );
  check(
    Number.isInteger(budget) &&
      budget >= 0 &&
      budget <= AIRPORTS.reduce((a, k) => a + traffic[k], 0),
    "Daily budget exceeds the scheduled roster",
  );
  let left = budget;
  while (left > 0) {
    const open = AIRPORTS.filter((k) => assigned[k] < traffic[k]);
    const w = indexed((k) => (traffic[k] - assigned[k]) * multiplier[k]);
    let total = open.reduce((s, k) => s + w[k], 0);
    if (!total) {
      for (const k of open) w[k] = traffic[k] - assigned[k];
      total = open.reduce((s, k) => s + w[k], 0);
    }
    const full = open.filter((k) => left * w[k] >= (traffic[k] - assigned[k]) * total);
    if (full.length) {
      for (const k of full) {
        left -= traffic[k] - assigned[k];
        assigned[k] = traffic[k];
      }
      continue;
    }
    const target = left;
    for (const k of open) {
      const n = Math.floor((target * w[k]) / total);
      left -= n;
      assigned[k] += n;
    }
    // open begins in alphabetical order; stable sort preserves that tie rule.
    open.sort((a, b) => ((target * w[b]) % total) - ((target * w[a]) % total));
    for (let i = 0; i < left; i++) assigned[open[i]]++;
    left = 0;
  }
  return assigned;
}

function choose(ordered, n, limits) {
  if (!limits) return ordered.slice(0, n);
  const remaining = { ...limits },
    chosen = [];
  for (const row of ordered) {
    if (remaining[row.origin] > 0) {
      chosen.push(row);
      remaining[row.origin]--;
    }
    if (chosen.length === n) break;
  }
  check(chosen.length === n, "Lost daily capacity");
  return chosen;
}

const metric = () => ({
  slots: 0,
  hits: 0,
  falseAlerts: 0,
  incomplete: 0,
  recall: 0,
  exposed: 0,
  labeled: 0,
  brier: 0,
  ece: 0,
  bins: Array.from({ length: 10 }, (_, i) => ({
    lo: i / 10,
    hi: (i + 1) / 10,
    n: 0,
    predicted: 0,
    observed: 0,
  })),
});
const aggregate = () => ({
  scheduled: 0,
  delays: 0,
  completed: 0,
  both: 0,
  baseline: metric(),
  challenger: metric(),
  policy: metric(),
  shuffled: metric(),
  addedCount: 0,
  removedCount: 0,
  addedUnknown: 0,
  removedUnknown: 0,
  addedHits: 0,
  removedHits: 0,
});
const MODELS = ["baseline", "challenger", "policy", "shuffled"];
function evaluate(m, p, y, exposed) {
  m.exposed += exposed;
  if (y === null) return;
  m.labeled++;
  m.brier += (p - y) ** 2;
  const bin = m.bins[Math.min(9, Math.floor(p * 10))];
  bin.n++;
  bin.predicted += p;
  bin.observed += y;
}
function tally(m, row) {
  m.slots++;
  if (row.delay === null) m.incomplete++;
  else if (row.delay === 1) m.hits++;
  else m.falseAlerts++;
}
function complete(a) {
  for (const key of MODELS) {
    const m = a[key];
    m.recall = a.delays ? m.hits / a.delays : 0;
    m.precision = m.slots > m.incomplete ? m.hits / (m.slots - m.incomplete) : 0;
    m.per100 = m.slots ? (100 * m.hits) / m.slots : 0;
    m.low = m.hits;
    m.high = m.hits + m.incomplete;
    if (m.labeled) {
      m.brier /= m.labeled;
      for (const bin of m.bins) {
        m.ece += Math.abs(bin.predicted - bin.observed) / m.labeled;
        bin.predicted = bin.n ? bin.predicted / bin.n : null;
        bin.observed = bin.n ? bin.observed / bin.n : null;
      }
    } else {
      m.brier = null;
      m.ece = null;
      m.bins = [];
    }
    check(m.hits + m.falseAlerts + m.incomplete === m.slots, "Outcome accounting failed");
  }
  a.slots = a.policy.slots;
  a.delta = a.policy.hits - a.baseline.hits;
  a.low = a.delta - a.removedUnknown;
  a.high = a.delta + a.addedUnknown;
  a.swapped = a.addedCount;
  check(
    a.delta === a.addedHits - a.removedHits &&
      a.both + a.addedCount === a.slots &&
      a.both + a.removedCount === a.baseline.slots,
    "Overlap accounting failed",
  );
  return a;
}

// Selection depends only on schedule scores, archived UTC release decisions and supplied rollout settings.
// Outcomes enter the arithmetic after all four daily queues have been formed.
export function simulate(data, options = {}) {
  const {
    budget = 10,
    allocation = "airport",
    mode = "route",
    rollback = null,
    shares = {},
    weights = {},
    start = null,
  } = options;
  check(pct(budget), "Budget must be an integer percentage from 0 to 100");
  check(["airport", "pooled"].includes(allocation), "Choose airport or pooled allocation");
  check(["route", "blend", "staged"].includes(mode), "Unknown rollout mode");
  for (const [map, label] of [
    [shares, "share"],
    [weights, "weight"],
  ]) {
    check(
      map &&
        typeof map === "object" &&
        !Array.isArray(map) &&
        Object.keys(map).every((k) => AIRPORTS.includes(k)),
      "Invalid airport " + label,
    );
  }
  check(Object.values(shares).every(pct), "Shares must be integer percentages");
  check(
    Object.values(weights).every((v) => Number.isInteger(v) && v >= 0 && v <= 10000),
    "Invalid quota weight",
  );
  for (const value of [start, rollback])
    if (value != null)
      check(
        data.days.some((d) => d.date === value),
        "Date outside selected service period",
      );
  check(!start || !rollback || start <= rollback, "Rollback must follow rollout");
  const limits = indexed((k) => shares[k] ?? 100);
  const result = aggregate();
  const airports = indexed(() => aggregate());
  const daily = [],
    added = [],
    removed = [];
  for (const day of data.days) {
    const { date, traffic, rows } = day;
    const n = Math.floor((rows.length * budget) / 100);
    const quota = allocation === "airport" ? quotas(traffic, n, weights) : null;
    const active = (!start || date >= start) && (!rollback || date < rollback);
    const scores = new Float64Array(rows.length),
      exposure = new Float64Array(rows.length);
    let isBase = true,
      isTrial = true;
    for (const row of rows) {
      const share = active ? Math.min(limits[row.origin], mode === "staged" ? row.stage : 100) : 0;
      const x = mode === "blend" ? share / 100 : Number(row.bucket < share);
      const p =
        x === 0
          ? row.baseline
          : x === 1
            ? row.challenger
            : row.baseline * (1 - x) + row.challenger * x;
      exposure[row.tie] = x;
      scores[row.tie] = p;
      if (x !== 0) isBase = false;
      if (x !== 1) isTrial = false;
    }
    const picked = {
      baseline: choose(day.baseline, n, quota),
      challenger: choose(day.challenger, n, quota),
      shuffled: choose(rows, n, quota),
    };
    picked.policy = isBase
      ? picked.baseline
      : isTrial
        ? picked.challenger
        : choose(
            rows.slice().sort((a, b) => scores[b.tie] - scores[a.tie] || a.tie - b.tie),
            n,
            quota,
          );
    const baseSet = new Set(picked.baseline),
      policySet = new Set(picked.policy);
    check(baseSet.size === n && policySet.size === n, "Duplicate daily alert");
    const summary = aggregate();
    const counts = indexed(() => 0);
    for (const row of rows) {
      const y = row.delay,
        p = scores[row.tie],
        x = exposure[row.tie];
      for (const a of [result, airports[row.origin], summary]) {
        a.scheduled++;
        if (y !== null) {
          a.completed++;
          a.delays += y;
        }
        evaluate(a.baseline, row.baseline, y, 0);
        evaluate(a.challenger, row.challenger, y, 1);
        evaluate(a.policy, p, y, x);
      }
    }
    for (const key of MODELS) {
      for (const row of picked[key]) {
        for (const a of [result, airports[row.origin], summary]) tally(a[key], row);
        if (key === "policy") counts[row.origin]++;
      }
    }
    for (const key of ["policy", "baseline"]) {
      for (const row of picked[key]) {
        const incoming = key === "policy";
        if (incoming ? baseSet.has(row) : policySet.has(row)) {
          if (incoming) for (const a of [result, airports[row.origin], summary]) a.both++;
          continue;
        }
        const prefix = incoming ? "added" : "removed";
        for (const a of [result, airports[row.origin], summary]) {
          a[prefix + "Count"]++;
          if (row.delay === null) a[prefix + "Unknown"]++;
          if (row.delay === 1) a[prefix + "Hits"]++;
        }
        const detail = { ...row, score: scores[row.tie], exposure: exposure[row.tie] };
        (incoming ? added : removed).push(detail);
      }
    }
    if (quota)
      check(
        AIRPORTS.every((k) => counts[k] === quota[k]),
        "Incorrect daily quotas",
      );
    daily.push({ ...complete(summary), date, counts, quota });
  }
  for (const origin of AIRPORTS) complete(airports[origin]);
  check(added.length === removed.length, "Queue sizes differ");
  return {
    ...complete(result),
    period: data.period,
    days: daily.length,
    added,
    removed,
    airports,
    daily,
    gates: data.gates,
    settings: {
      budget,
      allocation,
      mode,
      shares: limits,
      weights: { ...weights },
      start,
      rollback,
    },
  };
}
