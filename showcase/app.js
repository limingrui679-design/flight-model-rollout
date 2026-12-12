const el = (id) => document.getElementById(id),
  fmt = new Intl.NumberFormat("en-US");
const label = {
  baseline: "Airport baseline",
  challenger: "Challenger",
  shuffled: "Shuffled control",
};
const sign = (x) => (x > 0 ? "+" : "") + Number(x).toFixed(2);
let active = "challenger",
  rows = [];
function draw() {
  const group = rows.filter(
    (r) =>
      r.cap_percent === el("cap").value && r.allocation === el("scope").value,
  );
  const item = group.find((r) => r.model === active);
  el("budget").textContent =
    fmt.format(item.alerts) +
    " alert slots across 92 service dates · daily limit " +
    el("cap").value +
    "% of scheduled flights";
  const target = el("rows");
  target.replaceChildren();
  el("table").replaceChildren();
  for (const r of [...group].sort((a, b) => +b.hits - +a.hits)) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "row" + (r === item ? " on" : "");
    row.dataset.model = r.model;
    row.setAttribute("aria-pressed", String(r === item));
    const name = document.createElement("span");
    name.textContent = label[r.model];
    const strip = document.createElement("span");
    strip.className = "strip";
    for (const [k, css] of [
      ["hits", "hit"],
      ["false_alerts", "false"],
      ["incomplete", "unknown"],
    ]) {
      const part = document.createElement("i");
      part.className = css;
      part.style.width = (100 * r[k]) / r.alerts + "%";
      strip.append(part);
    }
    const score = document.createElement("span");
    score.textContent = fmt.format(r.hits) + " delays";
    row.append(name, strip, score);
    row.onclick = () => {
      active = r.model;
      draw();
      target.querySelector('[data-model="' + active + '"]').focus();
    };
    target.append(row);
    const tr = document.createElement("tr");
    for (const k of ["model", "alerts", "hits", "false_alerts", "incomplete"]) {
      const td = document.createElement("td");
      td.textContent = k === "model" ? label[r.model] : fmt.format(r[k]);
      tr.append(td);
    }
    el("table").append(tr);
  }
  el("selected").textContent = label[active];
  el("count").textContent = fmt.format(item.hits);
  el("yield").textContent = (+item.hits_per_100_slots).toFixed(2);
  el("recall").textContent = (+item.recall).toFixed(2) + "%";
  el("contrast").textContent =
    active === "baseline"
      ? "The airport baseline is the reference for the paired comparison."
      : "Compared with the airport baseline, this ranking caught " +
        sign(item.delta_vs_baseline) +
        " delays per 100 slots (paired date-bootstrap 95% interval " +
        sign(item.interval_low) +
        " to " +
        sign(item.interval_high) +
        ").";
}
fetch("alert-capacity.csv")
  .then((r) => {
    if (!r.ok) throw Error();
    return r.text();
  })
  .then((t) => {
    const [h, ...lines] = t.trim().split(/\r?\n/),
      keys = h.split(",");
    rows = lines.map((line) =>
      Object.fromEntries(line.split(",").map((v, i) => [keys[i], v])),
    );
    el("cap").onchange = draw;
    el("scope").onchange = draw;
    draw();
  })
  .catch(
    () =>
      (el("status").textContent =
        "Could not load alert outcomes. Reload the page to retry."),
  );
