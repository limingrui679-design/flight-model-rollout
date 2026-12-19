"""Generate the public comparison module directly from the verified results."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(data):
    core = {k: v for k, v in data.items() if k not in ("details", "rows")}
    d = data["details"]
    views = []

    def add(title, caption, rows=None, metric=None, unit=None, digits=None):
        active = rows if rows is not None else data["rows"]
        if len({r[0] for r in active}) != len(active) or len(active) < 2:
            raise ValueError(title)
        for r in active:
            if len(r) == 4 and not r[3][0] <= r[1] <= r[3][1]:
                raise ValueError(r)
        views.append(
            {
                "name": title,
                "note": caption,
                "rows": active,
                "metric": metric or data["metric"],
                "unit": data["unit"] if unit is None else unit,
                "digits": data["digits"] if digits is None else digits,
            }
        )

    tag, teaser, button = (
        "Model checks",
        "Test airport differences, then see how tied scores change January’s result.",
        "Test assumptions",
    )
    add(
        "Matched alerts",
        "Both groups have identical candidate counts by date, destination and time band. Negative values favor the original model. Intervals resample whole weeks.",
    )
    for mode in ["pooled", "quota"]:
        compare = []
        for period, rec in d["quarters"].items():
            for name, match in [("All routes", "original"), ("Matched", "matched")]:
                v = rec[match][mode]
                compare.append(
                    [
                        period + " · " + name,
                        v["new_minus_original"],
                        f"Original group {v['delta_per100'][0]:+.2f}, new group {v['delta_per100'][1]:+.2f}",
                        v["intervals"][2],
                    ]
                )
        add(
            mode.capitalize() + " · group gap",
            "Subtract the original group’s change from the new group’s change. A positive gap can occur even if both groups lost alerts.",
            compare,
            "Gap in model effects per 100 alerts",
        )
    for period, rec in d["quarters"].items():
        add(
            period + " · matching choices",
            "Run four additional hash seeds and vary only the departure band at seed zero. Changes of sign caution against a geographic explanation.",
            [
                [
                    f"{v['band_hours']} h · seed {v['seed']}",
                    v["pooled"]["new_minus_original"],
                    f"{v['slots'][0]:,} slots per group and {v['rosters'][0]:,} candidates",
                ]
                for v in [rec["matched"]] + rec["sensitivity"]
            ],
            "Pooled gap per 100 alerts",
        )
    # Keep indices 0–4 stable so shared links to the schedule experiment still work.
    if len(views) != 5:
        raise ValueError("Check public view links before inserting a new comparison.")
    evidence = json.loads((HERE.parent / "boundary/results.json").read_bytes())
    january, q4 = evidence["2025-01"], evidence["Q4"]
    labels = {"fixed": "Fixed", "averaged": "Averaged"}
    rate = "Extra verified delays per 100 alerts"
    method = (
        "Keep both forecasts and daily budgets fixed. Give each flight tied for the last k slots "
        "in a group of t an inclusion probability of k/t. Pair both models on each date. "
        "Use 10,000 draws of seven-day blocks unless the chart varies block length."
    )

    def day(name, report, policy="quota", rule="averaged", block=7):
        r = report[policy][rule]
        ci = r[f"ci95_{block}d"]
        detail = (
            f"{r['delta']:+,.2f} delays across {report['slots']:,} alerts · "
            f"95% per 100: {ci[0]:+.2f} to {ci[1]:+.2f}"
        )
        return [name, r["per100"], detail, ci]

    def panel(title, finding, note, rows, metric=rate, how=method):
        add(title, note, rows, metric)
        views[-1].update(
            heading="How much does the order of tied flights matter?",
            finding=finding,
            method=how,
            boundary="A lead counts additional verified delays found by the challenger. "
            "Unresolved flights keep their queue positions. The download includes bounds for their outcomes.",
            code="https://github.com/limingrui679-design/flight-model-rollout/tree/main/product/validation/boundary",
            source="US DOT · October 2024 to January 2025",
            file="boundary.json",
        )

    panel(
        "Airport quotas",
        "In January, 1,471 of 1,897 baseline alerts came from ties at the cutoff. Averaging over those ties "
        "reduces the lead from 32 to 23.50 verified delays. Only the Q4 advantage stays clear across both rules.",
        "Fixed uses the published key. Averaged gives every tied flight the same chance. "
        "The January interval now includes zero, even though the mean remains positive.",
        [
            day(f"{period} · {name}", z, rule=rule)
            for period, z in [("Jan", january), ("Q4", q4)]
            for rule, name in labels.items()
        ],
    )
    panel(
        "Pooled alerts",
        "With a single queue in January, the challenger finds fewer delays under both tie rules.",
        "A pooled queue can move alerts between airports. Each daily budget stays unchanged.",
        [
            day(f"{period} · {name}", z, "pooled", rule)
            for period, z in [("Jan", january), ("Q4", q4)]
            for rule, name in labels.items()
        ],
    )
    panel(
        "Block length",
        "January has 31 dates. The sign of the lower endpoint depends on how many days move together.",
        "Each pair uses airport quotas. All three averaged rows have the same point estimate. "
        "The intervals represent different assumptions about dependence across dates.",
        [
            day(f"{n}d · {name}", january, rule=rule, block=n)
            for n in [1, 7, 14]
            for rule, name in labels.items()
        ],
    )
    panel(
        "Alert budget",
        "A larger budget changes which ties need splitting. January's quota interval clears zero at 20% capacity.",
        "Ties are averaged within airports. Treat the 5% and 20% budgets as sensitivity checks.",
        [
            day(f"{period} · {cap}%", z[key])
            for period, key in [("Jan", "2025-01"), ("Q4", "Q4")]
            for cap, z in [
                (5, evidence["capacity_sensitivity"]["5"]),
                (10, evidence),
                (20, evidence["capacity_sensitivity"]["20"]),
            ]
        ],
    )
    panel(
        "Monthly quotas",
        "The Q4 average hides a weaker October. November and December carry much of the advantage.",
        "Each month uses its own dates, 10% capacity and averaged ties. Treat month-by-month differences as exploratory.",
        [
            day(name, evidence[key])
            for key, name in [
                ("2024-10", "Oct 2024"),
                ("2024-11", "Nov 2024"),
                ("2024-12", "Dec 2024"),
                ("2025-01", "Jan 2025"),
            ]
        ],
    )
    panel(
        "Allocation effect",
        "Switching from one queue to airport quotas changes the relative performance of the two models.",
        "Subtract the pooled lead from the quota lead on the same dates. Positive values mean the challenger "
        "does better relative to the incumbent under quotas.",
        [
            day(f"{period} · {name}", z, "interaction", rule)
            for period, z in [("Jan", january), ("Q4", q4)]
            for rule, name in labels.items()
        ],
        "Quota lead minus pooled lead per 100 alerts",
    )
    lotteries = []
    for policy, name in [("quota", "Quotas"), ("pooled", "Pooled")]:
        rec = january[policy]
        x = rec["lottery"]
        win = x["p_win"]
        chance = (
            ">99.99%" if win > 0.9999 else "<0.01%" if win < 0.0001 else f"{win:.2%}"
        )
        lotteries.append(
            [
                name,
                rec["averaged"]["delta"],
                f"Middle 95%: {x['q025']:+d} to {x['q975']:+d} · Chance of a lead: {chance}",
                [x["q025"], x["q975"]],
            ]
        )
    panel(
        "Tie lottery",
        "Keep January's flights fixed. Randomly ordering ties alone leaves the quota challenger ahead "
        "in 99.13% of draws. Changing the service dates asks a different question.",
        "Points are expected counts and whiskers are the middle 95% of possible tie draws. "
        "These frequencies describe these exact flights under a uniform lottery.",
        lotteries,
        "Extra verified delays in January · counts",
        "Compute the exact distribution of hits in each split tie. Combine independent draws across queues "
        "by integer convolution. All recorded flights and their outcomes remain fixed.",
    )
    core.update(
        {
            "key": "flight",
            "tag": tag,
            "teaser": teaser,
            "action": button,
            "filter": "Measure",
            "code": "https://github.com/limingrui679-design/flight-model-rollout/tree/main/product/validation/extension",
            "views": views,
        }
    )
    return core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--public", type=Path, default=(HERE / "../../public").resolve()
    )
    a = parser.parse_args()
    src = HERE / "results.json"
    module = build(json.loads(src.read_text(encoding="utf-8")))
    text = (
        "// Generated by views.py from extension and boundary results.\nexport default "
        + json.dumps(module, ensure_ascii=False, indent=2, allow_nan=False)
        + ";\n"
    )
    js = a.public / "extension.js"
    raw = a.public / "extension.json"
    boundary = HERE.parent / "boundary/results.json"
    public_boundary = a.public / "boundary.json"
    if a.check:
        if (
            js.read_text(encoding="utf-8") != text
            or raw.read_bytes() != src.read_bytes()
            or public_boundary.read_bytes() != boundary.read_bytes()
        ):
            raise SystemExit("The public views or the machine-readable results changed")
    else:
        js.write_text(text, encoding="utf-8")
        raw.write_bytes(src.read_bytes())
        public_boundary.write_bytes(boundary.read_bytes())
    print(
        len(module["views"]),
        "public views checked" if a.check else "public views generated",
    )


if __name__ == "__main__":
    main()
