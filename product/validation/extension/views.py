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
        "Two quarters",
        "Balance the schedules and the apparent gap between airport groups nearly disappears.",
        "Match flights",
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
        "// Generated from product/validation/extension/results.json by views.py.\nexport default "
        + json.dumps(module, ensure_ascii=False, indent=2, allow_nan=False)
        + ";\n"
    )
    js = a.public / "extension.js"
    raw = a.public / "extension.json"
    if a.check:
        if (
            js.read_text(encoding="utf-8") != text
            or raw.read_bytes() != src.read_bytes()
        ):
            raise SystemExit("The public views or the machine-readable results changed")
    else:
        js.write_text(text, encoding="utf-8")
        raw.write_bytes(src.read_bytes())
    print(
        len(module["views"]),
        "public views checked" if a.check else "public views generated",
    )


if __name__ == "__main__":
    main()
