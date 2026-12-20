import { measurements } from "./decision-data.js";

const signed = (n, d = 0) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(d);
const month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const day = (x) => month[Number(x.slice(5, 7)) - 1] + " " + Number(x.slice(8));
function node(tag, attr = {}, value = "") {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attr)) e.setAttribute(k, v);
  e.textContent = value;
  return e;
}
const source =
  "https://github.com/limingrui679-design/flight-model-rollout/tree/7ef616a0d592d7f7ce8c3893e41fec708731075a/comparisons/rollout_gate";
const { ports, plan, evaluation, first, second } = measurements;
const methods = [
  ["hits", "Past hits"],
  ["network", "Worst block"],
  ["each", "Each airport"],
];
const study = {
  name: "launch",
  tab: "release",
  tabs: ["release", "audit", "calibration"],
  title: "Which airports get the new model if rollout capacity is limited?",
  cta: "Set a limit",
  icon: '<path d="M3 19H43M5 15L40 3M14 12L23 4M21 10L32 14"/>',
  fields: [
    [
      "budget",
      "Maximum airports",
      Array.from({ length: 10 }, (_, k) => [k, k === 0 ? "0 · keep current" : String(k)]),
      3,
    ],
    ["rule", "Selection rule", methods, "hits"],
    ["seed", "Q4 tie order", evaluation.map((_, i) => [i, i === 0 ? "Original" : "Order " + i]), 0],
  ],
  inspect({ budget, rule, seed }) {
    const ledger = evaluation[seed],
      k = +budget;
    const [ids, previous, num, den] = plan[rule][k];
    const total = (rows, idx, which) =>
      rows.reduce((a, r, i) => a + (!which || which.includes(i) ? r[idx] : 0), 0);
    const gain = total(ledger, 2, ids),
      base = total(ledger, 1);
    const changed = ids.map((i) => ports[i]).join(" + ");
    const lo = gain - total(ledger, 3, ids),
      hi = gain + total(ledger, 4, ids);
    const ceiling = ledger
      .map((r) => r[2])
      .filter((n) => n > 0)
      .sort((a, b) => b - a)
      .slice(0, k)
      .reduce((a, b) => a + b, 0);
    const values = methods.map(([m, label]) => [label, total(ledger, 2, plan[m][k][0])]);
    const series = evaluation.map((rows) => total(rows, 2, ids));
    const reasons = {
      hits: "Rank sets by verified historical gains.",
      network:
        "Maximise the worst network gain rate across two historical blocks, 16 tie orders and adverse missing outcomes.",
      each: "Maximise that same floor while requiring nonnegative lower bounds at each switched airport in every history.",
    };
    return {
      symmetric: true,
      legend: "Extra Q4 delay hits at 9,612 alerts",
      bars: [...values, ["Hindsight", ceiling]].map(([a, b]) => [a, b, signed(b)]),
      caption:
        "Versus " +
        base.toLocaleString("en-US") +
        " incumbent hits. Hindsight uses the same airport limit after seeing Q4. It is an upper bound on verified hits.",
      series,
      active: +seed,
      explain:
        "Chosen set over 16 tie orders, " +
        signed(Math.min(...series)) +
        " to " +
        signed(Math.max(...series)) +
        ". The dot marks this order.",
      headline: (changed || "No switches") + " · " + signed(gain) + " verified hits",
      note:
        reasons[rule] +
        " April–August 2025 gave " +
        signed(previous) +
        " hits with a worst change of " +
        signed((100 * num) / den, 2) +
        " per 100 slots. After the September gap, incomplete Q4 outcomes put the change between " +
        signed(lo) +
        " and " +
        signed(hi) +
        " hits.",
      csv: [
        [
          "airport",
          "rule",
          "limit",
          "tie_order",
          "switch",
          "apr_jun_delta",
          "jul_aug_delta",
          "q4_departures",
          "slots",
          "base_hits",
          "candidate_hits",
          "base_only_unknown",
          "candidate_only_unknown",
          "chosen_delta",
          "lower",
          "upper",
        ],
        ...ledger.map(([slots, h, delta, u, v, n], i) => {
          const use = ids.includes(i);
          return [
            ports[i],
            rule,
            k,
            seed,
            Number(use),
            first[i][2],
            second[i][2],
            n,
            slots,
            h,
            h + delta,
            u,
            v,
            use ? delta : 0,
            use ? delta - u : 0,
            use ? delta + v : 0,
          ];
        }),
      ],
    };
  },
};
function populate(box, card) {
  const q = new URLSearchParams(location.search);
  const linked = q.get("view") === study.name;
  const form = node("form", { "aria-label": study.title });
  form.addEventListener("submit", (e) => e.preventDefault());
  const plot = node("div", { class: "decision-plot" });
  const result = node("div", { class: "decision-result" });
  const text = node("div", { role: "status", "aria-atomic": "true" });
  const headline = node("strong");
  const note = node("p");
  const links = node("div", { class: "decision-links" });
  const more = node("details", { class: "decision-table" });
  const label = node("summary", {}, "View rows");
  const inner = node("div", {
    class: "decision-scroller",
    role: "region",
    tabindex: "0",
    "aria-label": "Table of results",
  });
  more.append(label, inner);
  const download = node("a", {}, "Export CSV");
  const link = node(
    "a",
    { target: "_blank", rel: "noopener", "aria-label": "Share view in a new tab" },
    "Share view ↗",
  );
  const files = node(
    "a",
    {
      href: source,
      target: "_blank",
      rel: "noopener",
      "aria-label": "Study files on GitHub in a new tab",
    },
    "Study files ↗",
  );
  links.append(download, link, files);
  text.append(headline, note);
  result.append(text, links);
  const fields = {};
  const values = () => Object.fromEntries(new FormData(form));
  for (const [key, label, choices, initial] of study.fields) {
    const wrap = node("label", {}, label);
    const select = node("select", { name: key });
    const options = typeof choices === "function" ? choices(values()) : choices;
    for (const [v, title] of options) select.add(new Option(title, String(v)));
    const value = linked ? q.get(key) : null;
    select.value =
      value != null && [...select.options].some((o) => o.value === value) ? value : String(initial);
    fields[key] = select;
    wrap.append(select);
    form.append(wrap);
  }
  function draw(event) {
    if (study.update) study.update(fields, event?.target?.name);
    const selection = values();
    const v = study.inspect(selection);
    const chart = node("div", { class: "decision-bars" });
    const scale = Math.max(...v.bars.map((row) => Math.abs(row[1]))) || 1;
    for (const [name, x, label] of v.bars) {
      const row = node("div", { class: "decision-row" });
      const track = node("span", {
        "aria-hidden": "true",
        class: "decision-track" + (v.symmetric ? " split" : ""),
      });
      const bar = node("i", { class: x < 0 ? "loss" : "" });
      bar.style.width = (Math.abs(x) / scale) * (v.symmetric ? 50 : 100) + "%";
      track.append(bar);
      row.append(node("span", {}, name), track, node("b", {}, label));
      chart.append(row);
    }
    plot.replaceChildren(node("strong", {}, v.legend), chart, node("small", {}, v.caption));
    if (v.series?.length) {
      const trace = node("div", { class: "decision-trace", "aria-hidden": "true" });
      const largest = Math.max(...v.series.map((x) => Math.abs(x))) || 1;
      for (const [i, value] of v.series.entries()) {
        const bar = node("i", {
          class: (value < 0 ? "loss " : value === 0 ? "tie " : "") + (i === v.active ? "active" : ""),
        });
        bar.style.height = Math.max(1, (Math.abs(value) * 25) / largest) + "px";
        trace.append(bar);
      }
      plot.append(trace, node("small", {}, v.explain));
    }
    more.hidden = !v.csv?.length;
    inner.replaceChildren();
    function fill() {
      if (!more.open || !v.csv?.length || inner.childElementCount) return;
      const table = node("table");
      const header = table.createTHead().insertRow();
      for (const text of v.csv[0])
        header.append(node("th", { scope: "col" }, text.replaceAll("_", " ")));
      const body = table.createTBody();
      for (const row of v.csv.slice(1)) {
        const tr = body.insertRow();
        for (const value of row) tr.insertCell().textContent = String(value);
      }
      inner.append(table);
    }
    more.ontoggle = fill;
    fill();
    headline.textContent = v.headline;
    note.textContent = v.note;
    const dest = new URL(location.pathname, location.origin);
    dest.search = new URLSearchParams({ view: study.name, ...selection });
    dest.hash = study.tab;
    link.href = dest.href;
    // All CSV fields come from the checked ledger or a closed list of choices.
    download.hidden = !v.csv?.length;
    if (v.csv?.length) {
      download.download = [study.name, ...Object.values(selection)].join("-") + ".csv";
      download.href =
        "data:text/csv;charset=utf-8," +
        encodeURIComponent(v.csv.map((r) => r.join(",")).join("\r\n") + "\r\n");
    } else {
      download.removeAttribute("href");
      download.removeAttribute("download");
    }
  }
  form.addEventListener("change", draw);
  box.append(form, plot, result, more);
  draw();
  if (linked) card.open = true;
}
export function showDecision(tab) {
  const host = document.getElementById("decision");
  const related = document.getElementById("follow-up");
  if (!host || !related) return;
  // Preserve the chosen settings while exploring other tabs.
  const active = study.tabs.includes(tab);
  const position = active ? document.getElementById("work") : host;
  if (related.previousElementSibling !== position) position.after(related);
  host.hidden = !active;
  if (!active || host.childElementCount) return;
  const card = node("details", { class: "decision-card" });
  const summary = node("summary");
  const glyph = node("span", { class: "decision-glyph", "aria-hidden": "true" });
  glyph.innerHTML =
    '<svg viewBox="0 0 46 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">' +
    study.icon +
    "</svg>";
  summary.append(
    glyph,
    node("span", { class: "decision-question" }, study.title),
    node("span", { class: "decision-open" }, study.cta),
    node("span", { class: "decision-close" }, "Close"),
  );
  const box = node("div", { class: "decision-body" });
  card.append(summary, box);
  host.append(card);
  populate(box, card);
}
