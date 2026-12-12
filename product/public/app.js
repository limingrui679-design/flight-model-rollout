import {
  start,
  $,
  all,
  e,
  f,
  pct,
  delta,
  sum,
  clamp,
  valid,
  num,
  b,
  sel,
  inp,
  seg,
  stats,
  table,
  bar,
  svg,
  chart,
  intro,
  get,
  toast,
  download,
} from "./studio.js";

import { loadFlights, simulate, AIRPORTS as ports, PERIODS } from "./flight.js";
const airports = {
  ATL: [423, 205, "Atlanta"],
  DEN: [212, 139, "Denver"],
  DFW: [284, 222, "Dallas–Fort Worth"],
  JFK: [526, 119, "New York"],
  ORD: [387, 111, "Chicago"],
  SFO: [58, 134, "San Francisco"],
};
const mt = ["route", "blend", "staged"],
  periods = PERIODS.map((p) => [
    p,
    { Q4: "Oct–Dec 2024", Q3: "Jul–Sep 2024", JJAS: "Jun–Sep 2024" }[p] || p,
  ]),
  pc = (x) => (x == null ? "—" : pct(x));
function airMap(r, s) {
  const coords = Object.entries(airports),
    lines = coords
      .map(([k, [x, y]], i) =>
        coords
          .slice(i + 1)
          .map(([t, [u, v]]) =>
            s.port === k || s.port === t
              ? `<path d="M${x} ${y} Q ${(x + u) / 2} ${Math.min(y, v) - 64} ${u} ${v}" class="route"/>`
              : "",
          )
          .join(""),
      )
      .join("");
  const land =
    "M55 20 L76 30 82 17 126 32 210 42 271 42 332 43 355 62 386 59 377 89 399 102 409 70 428 82 433 103 458 100 483 82 519 71 536 36 555 42 568 66 544 88 553 99 521 128 516 157 525 168 475 217 473 235 503 277 499 312 481 296 456 250 433 242 406 251 387 244 384 259 366 252 349 244 326 250 305 262 300 296 277 286 254 252 234 243 222 255 191 225 152 222 146 233 105 219 76 203 44 190 27 137 23 99 42 66Z";
  return svg(
    590,
    330,
    `<defs><pattern id="dot" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="1" fill="#3a586c"/></pattern></defs><rect width="590" height="330" fill="url(#dot)"/><path d="${land}" fill="#1c394e" stroke="#507186"/>${lines}${coords
      .map(([k, [x, y, name]]) => {
        let a = r.airports[k],
          on = s.port === k;
        return `<g data-a="port" data-v="${k}" role="button" tabindex="0" aria-pressed="${on}" transform="translate(${x} ${y})"><circle r="${Math.sqrt(a.scheduled / r.scheduled) * 53}" fill="${on ? "#fcb63a" : "#51d1de"}" opacity=".28"/><circle r="7" fill="${on ? "#ffc459" : "#77e2f4"}" stroke="#07202e" stroke-width="3"/><title>${name}</title><rect x="-55" y="14" rx="3" width="110" height="29" fill="#061826"/><text text-anchor="middle" y="35">${k} ${s.show ? delta(a.delta) : (s.shares[k] ?? 100) + "%"}</text></g>`;
      })
      .join("")}`,
    "Schematic US map. Select an airport to change deployment settings.",
  );
}
function controls(s, r, d) {
  let k = s.port,
    m = r.airports[k];
  return `<div class="flightgrid"><section class="atc panel"><div class="apart"><strong>US domestic · 6 origins</strong><small>${f(r.scheduled)} scheduled</small></div>${airMap(r, s)}<small>Circle area shows departures. Lines link controls schematically. Labels show ${s.show ? "the change in captured delays." : "the challenger exposure cap."}</small><div class="row ports">${ports.map((t) => b(t, "port", t, t === k ? "chosen" : "")).join("")}</div></section><aside class="panel stack"><div class="apart"><h2>${k} · ${airports[k][2]}</h2><small>${f(m.scheduled)} flights</small></div>${seg("Challenger share (%)", "share", s.shares[k] ?? 100, [0, 25, 50, 75, 100])}
 ${
   s.allocation === "airport"
     ? seg("Quota weight × traffic", "weight", s.weights[k] ?? 100, [
         [0, "0"],
         [50, "0.5"],
         [100, "1"],
         [150, "1.5"],
         [200, "2"],
       ])
     : "<p>One network queue. Flight scores compete for all slots.</p>"
 }
 ${sel("Release method", "mode", s.mode, [
   ["route", "Stable traffic split"],
   ["blend", "Probability blend"],
   ["staged", "Historical release gates"],
 ])}
 <div class="dates">${["start", "rollback"].map((t) => inp(t === "start" ? "Launch day" : "Rollback day", t, s[t] || "", 'type="date" min="' + d.start + '" max="' + d.end + '"')).join("")}</div>
 <small>Leave dates blank for the full period. A rollback restores the baseline that morning.</small>${b(s.show ? "Hide outcomes" : "Reveal outcomes", "reveal", "", "primary")}</aside></div>`;
}
function outcome(s, r, alt) {
  let use = r.policy,
    a = r.baseline,
    scope = s.allocation === "airport" ? "Airport quotas" : "Pooled queue";
  const cumul = (x) => {
      let h = 0;
      return x.daily.map((row) => (h += row.delta));
    },
    series = [cumul(r), cumul(alt)];
  return `<section id="result" class="stack panel"><span class="eyebrow">Outcomes · ${scope}</span>${stats(
    [
      ["Additional delays caught", delta(r.delta), f(use.hits) + " vs " + f(a.hits)],
      ["Wider disruption range", delta(r.low) + " to " + delta(r.high), "Unknown outcomes"],
      ["Slots reassigned", f(r.swapped), f(r.slots) + " in total"],
      [
        "Other allocation",
        delta(alt.delta),
        s.allocation === "airport" ? "Pooled queue" : "Airport quotas",
      ],
    ],
  )}
 <div class="two"><div><h2>Cumulative change in hits</h2>${chart(
   [
     [series[0], "#007283"],
     [series[1], "#c05c0c", true],
   ],
   [
     [0, r.daily[0].date.slice(5)],
     [r.days - 1, r.daily.at(-1).date.slice(5)],
   ],
   "Cumulative difference in delayed arrivals flagged over the service window",
 )}<small>Solid teal · current rule &nbsp; Dashed orange · alternative rule</small></div><div class="stack"><h2>What changed in the queue?</h2><p>New alerts included <b>${f(r.addedHits)}</b> delayed flights. The ${f(r.removedHits)} delayed flights that lost an alert offset that gain. ${r.addedUnknown + r.removedUnknown} changed alerts lack a reliable arrival label.</p><p>${r.delta * alt.delta < 0 ? "Changing the queue reverses the preferred model. Each airport’s cutoff moves when capacity is reserved locally." : "Compare the two allocation rules at the same capacity. The observed benefit depends on which flights cross the cutoff."}</p>${b("Audit changed flights", "_tab", "audit")}</div></div>
 ${table(
   ["Ranking", "Hits", "False alerts", "Unlabeled", "Recall", "Precision", "Hits / 100 slots"],
   [
     ["Release", use],
     ["Baseline", a],
     ["Full challenger", r.challenger],
     ["Shuffled", r.shuffled],
   ].map(([t, x]) => [
     t,
     x.hits,
     x.falseAlerts,
     x.incomplete,
     pc(x.recall),
     x.slots > x.incomplete ? pc(x.precision) : "—",
     x.slots ? f(x.per100, 2) : "—",
   ]),
 )}
 <small>Observed delayed arrivals flagged, with no assumed impact from acting on an alert. The range assigns opposite extremes to missing labels in the two sets of changed alerts.</small></section>`;
}
function audit(s, r) {
  const list = r[s.side].filter((x) => s.filter === "all" || x.origin === s.filter);
  if (s.page && s.page * 12 >= list.length) s.page = 0;
  const p = list.slice(s.page * 12, s.page * 12 + 12);
  return `<div class="stack panel"><div class="apart"><h2>Which flights crossed the cutoff?</h2>${sel("Origin", "filter", s.filter, ["all", ...ports])}</div>${seg(
    "Change relative to baseline",
    "side",
    s.side,
    [
      ["added", "Gained alert"],
      ["removed", "Lost alert"],
    ],
  )}
 ${table(
   ["Service date", "Flight", "Route", "Time", "Baseline", "Challenger", "Status", "Delay"],
   p.map((x) => [
     x.date,
     x.flight,
     x.origin + " – " + x.destination,
     x.time,
     pc(x.baseline),
     pc(x.challenger),
     x.status,
     x.delay === null ? "Unknown" : x.delay ? "Yes" : "No",
   ]),
 )}
 <div class="apart">${b("Previous", "page", s.page - 1, "", !s.page ? "disabled" : "")}<span>${list.length ? s.page * 12 + 1 : 0}–${s.page * 12 + p.length} of ${list.length}</span>${b("Next", "page", s.page + 1, "", (s.page + 1) * 12 >= list.length ? "disabled" : "")}</div></div>`;
}
function calibration(s, r) {
  let m = r.policy,
    g = r.gates.filter((x) => x.origin === s.port);
  return `<div class="two"><section class="panel stack"><h2>Probability calibration</h2>${table(
    ["Scorer", "Brier", "ECE", "Hits"],
    [
      ["Baseline", r.baseline],
      ["Full challenger", r.challenger],
      ["Release", m],
    ].map(([t, x]) => [t, f(x.brier, 4), pc(x.ece), x.hits]),
  )}<p>Every labeled flight counts toward probability error. Only the top of each queue can earn hits.</p>${table(
    ["Release bin", "Flights", "Mean risk", "Observed"],
    m.bins
      .filter((x) => x.n)
      .map((x) => [pct(x.lo, 0) + "–" + pct(x.hi, 0), f(x.n), pc(x.predicted), pc(x.observed)]),
  )}</section>
 <section class="panel stack"><div class="apart"><h2>Historical gates</h2>${sel("Origin", "port", s.port, ports)}</div><p>Shadow review uses 150 or more mature labels across seven days. A Brier difference ≤ −0.001 can promote after cooldown. A gap ≥ 0.005 triggers rollback. Custom settings only change serving.</p>${table(
   ["UTC", "Labels", "Gap", "Share", "Action"],
   g.map((x) => [
     x.date,
     x.labels,
     f(x.gap, 4),
     x.before + "–" + x.after + "%",
     x.action.replaceAll("_", " "),
   ]),
   "gates",
 )}</section></div>`;
}
const defaults = {
  tab: "release",
  period: "Q4",
  port: "ORD",
  show: false,
  allocation: "airport",
  mode: "route",
  shares: {},
  weights: {},
  start: null,
  rollback: null,
  budget: 10,
  side: "added",
  filter: "all",
  page: 0,
};
// Run links contain only values that can be set on the release desk or ledger.
// Reject a partial configuration as a whole instead of mixing it with defaults.
function validState(v, tab) {
  if (!v || typeof v !== "object" || Array.isArray(v)) return false;
  const keys = Object.keys(defaults);
  if (Object.keys(v).length !== keys.length || !keys.every((k) => Object.hasOwn(v, k)))
    return false;
  if (
    v.tab !== tab ||
    !["release", "audit", "calibration"].includes(tab) ||
    !PERIODS.includes(v.period) ||
    !ports.includes(v.port) ||
    !["airport", "pooled"].includes(v.allocation) ||
    !mt.includes(v.mode) ||
    typeof v.show !== "boolean" ||
    !Number.isInteger(v.budget) ||
    v.budget < 1 ||
    v.budget > 50 ||
    !["added", "removed"].includes(v.side) ||
    !["all", ...ports].includes(v.filter) ||
    !Number.isSafeInteger(v.page) ||
    v.page < 0 ||
    v.page > 100000
  )
    return false;
  for (const [map, choices] of [
    [v.shares, [0, 25, 50, 75, 100]],
    [v.weights, [0, 50, 100, 150, 200]],
  ]) {
    if (
      !map ||
      typeof map !== "object" ||
      Array.isArray(map) ||
      Object.entries(map).some(([k, n]) => !ports.includes(k) || !choices.includes(n))
    )
      return false;
  }
  const span = {
    Q4: ["2024-10", "2024-12"],
    Q3: ["2024-07", "2024-09"],
    JJAS: ["2024-06", "2024-09"],
  };
  const [first, last] = span[v.period] || [v.period, v.period];
  for (const day of [v.start, v.rollback]) {
    if (day === null) continue;
    if (typeof day !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
    const when = new Date(day + "T00:00:00Z");
    if (
      !Number.isFinite(when.getTime()) ||
      when.toISOString().slice(0, 10) !== day ||
      day.slice(0, 7) < first ||
      day.slice(0, 7) > last
    )
      return false;
  }
  return !v.start || !v.rollback || v.start <= v.rollback;
}
start({
  validState,
  brand: "Flight Model Rollout",
  icon: svg(
    34,
    34,
    '<circle cx="17" cy="17" r="15" stroke="#78e7ed" fill="none"/><path fill="#ffbe59" d="M4 22L30 7 21 30 16 20Z"/>',
    "",
  ),
  tabs: [
    ["release", "Release desk"],
    ["audit", "Alert ledger"],
    ["calibration", "Calibration"],
  ],
  defaults,
  sources:
    '<p>US BTS scheduled flights · June 2024 through January 2025. Fixed forecasts for six origins. The revised scorer starts in October. January gates restart in shadow. The daily alert allowance rounds down before optional airport quotas. A stable hash determines ties and split traffic. Blend interpolates the two forecasts. Staged release caps the historical gate at your share.</p><div class="row"><a href="flight-source.json">Archive manifest</a><a href="flight-license.txt">License</a></div>',
  method:
    "Retrospective alert allocation. All scheduled flights compete. Unknown arrival statuses are evaluated separately. No prevented delays assumed.",
  async render(s) {
    let d = await loadFlights(s.period),
      r = simulate(d, s),
      other = s.allocation === "airport" ? "pooled" : "airport",
      alt = s.show ? simulate(d, { ...s, allocation: other }) : null;
    const head = intro(
      "Historical replay · " +
        (PERIODS.indexOf(s.period) === 1 || s.period === "JJAS" || s.period.startsWith("2024-0")
          ? "Initial"
          : "Revised") +
        " challenger",
      s.tab === "release"
        ? "Who gets tomorrow’s alerts?"
        : s.tab === "audit"
          ? "Follow the changed alerts"
          : "Check the release decision",
      s.tab === "release"
        ? "Choose a daily alert budget and how to share it. Select an origin to phase in the new model, then reveal recorded arrivals."
        : "Review the same release plan across the selected dates.",
    );
    const top = `<div class="tools">${sel("Schedule", "period", s.period, periods)}${seg(
      "Queue",
      "allocation",
      s.allocation,
      [
        ["airport", "Airport quotas"],
        ["pooled", "One pool"],
      ],
    )}${inp("Daily capacity · " + s.budget + "%", "budget", s.budget, 'type="range" min="1" max="50"')}<div><span class="eyebrow">Alert slots</span><h2>${f(r.slots)}</h2></div></div>`;
    return {
      html:
        head +
        top +
        (s.tab === "release"
          ? controls(s, r, d) + (s.show ? outcome(s, r, alt) : "")
          : !s.show
            ? `<section class="panel stack"><h2>Your outcomes are hidden</h2><p>Make your rollout choice in Release desk or test the current plan.</p>${b("Reveal outcomes", "reveal", "", "primary")}</section>`
            : s.tab === "audit"
              ? audit(s, r)
              : calibration(s, r)),
      label: s.period + " · " + s.mode + " / " + s.allocation,
      metrics: {
        Schedule: s.period,
        Allocation: s.allocation,
        "Daily capacity": s.budget + "%",
        Slots: r.slots,
        ...(s.show
          ? { "Extra hits": r.delta, "Other queue": alt.delta, Brier: f(r.policy.brier, 4) }
          : { Outcome: "Hidden" }),
      },
      report: s.show
        ? { ...r, alternative: { delta: alt.delta, low: alt.low, high: alt.high } }
        : { scheduled: r.scheduled, slots: r.slots, settings: r.settings },
    };
  },
  act(s, k, v) {
    if (k === "reveal") {
      s.show = !s.show;
      if (s.show && s.tab === "release")
        setTimeout(() => $("#result")?.scrollIntoView({ block: "start" }), 120);
      return;
    }
    if (k === "port" || k === "page") {
      s[k] = k === "page" ? +v : v;
      return;
    }
    s.page = 0;
    if (["side", "filter"].includes(k)) {
      s[k] = v;
      return;
    }
    if (k === "share" || k === "weight") s[k + "s"][s.port] = +v;
    else if (k === "start" || k === "rollback") {
      s[k] = v || null;
      if (s.start && s.rollback && s.rollback < s.start)
        throw Error("Rollback must follow launch.");
    } else {
      s[k] = k === "budget" ? num(v, 1, 50) : v;
      if (k === "period") s.start = s.rollback = null;
    }
    s.show = false;
  },
});
