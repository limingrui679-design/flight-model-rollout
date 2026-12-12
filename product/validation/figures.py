"""Translate checked study outputs into public comparison views."""

import json
import math
import sys
from pathlib import Path


def row(name, val, note, ci=None):
    return [name, val, *(ci or [None, None]), note]


def chart(
    label,
    axis,
    unit,
    note,
    question,
    read,
    rows,
    goal=0,
    step=0.1,
    precision=2,
    lower=False,
):
    assert rows and len({r[0] for r in rows}) == len(rows)
    assert all(math.isfinite(r[1]) and (r[2] is None or r[3] >= r[2]) for r in rows)
    return dict(
        id=label.lower().replace(" ", "-"),
        label=label,
        axis=axis,
        unit=unit,
        note=note,
        question=question,
        read=read,
        rows=rows,
        goal=goal,
        step=step,
        precision=precision,
        direction="le" if lower else "ge",
    )


def story(tag, title, lead, source, method, scope, views):
    return dict(
        tag=tag,
        title=title,
        lead=lead,
        source=source,
        method=method,
        scope=scope,
        views=views,
    )


def build(x):
    assert x["Q4"]["interaction"]["delta"] == 310
    assert all(
        t["quota"]["delta"] - t["pooled"]["delta"] == t["interaction"]["delta"]
        for t in x.values()
    )

    def across(key):
        return [
            row(
                label,
                r[key]["per100"],
                f"{r[key]['delta']:+} delays · {r['slots']:,} slots",
                r[key]["ci95_7d"],
            )
            for label, r in zip(
                ["Q4 2024", "October", "November", "December", "January 2025"],
                [x[k] for k in ["Q4", "2024-10", "2024-11", "2024-12", "2025-01"]],
            )
        ]

    note = "Extra hits per 100 alerts, with paired 95% intervals from seven-day blocks."
    return story(
        "Six airports · 10% daily capacity",
        "Where does a better ranking pay off?",
        "In the fourth quarter, airport quotas let the challenger flag 258 more delayed flights than the baseline. Pool the same 6,331 slots and it flags 52 fewer.",
        "US DOT · BTS on-time records · October 2024 to January 2025",
        "Each day, both scorecards rank the same scheduled flights before arrival outcomes are revealed. We keep the four queues together and resample consecutive dates 10,000 times, wrapping at the end of the period.",
        "A hit means a completed flight arrived at least 15 minutes late. If incomplete flights could also qualify, the January quota difference ranges from −7 to +73. Monthly intervals are exploratory.",
        [
            chart(
                "Airport quotas",
                "Challenger gain with airport quotas",
                "extra hits per 100",
                note,
                "Would you deploy in January?",
                "With ten slots per hundred flights, the gain shrinks from 4.08 hits per hundred slots in Q4 to 1.69 in January. October’s interval crosses zero. Move the target to the gain needed to justify a release.",
                across("quota"),
            ),
            chart(
                "Pooled queue",
                "Challenger gain with one queue",
                "extra hits per 100",
                note,
                "Who competes for a slot?",
                "All six origins compete for the same slots. A score can rank flights well within an airport yet put the wrong airport first in a shared queue.",
                across("pooled"),
            ),
            chart(
                "Interaction",
                "Quota gain minus pooled gain",
                "extra hits per 100",
                note,
                "What is the value of the rule?",
                "Subtract the baseline from the challenger under each policy, then subtract those gains. This measures the change in relative performance when the allocation rule changes.",
                across("interaction"),
            ),
            chart(
                "Block length",
                "January gain under different block lengths",
                "extra hits per 100",
                "The same January estimate with three assumptions about persistence.",
                "Does the evidence depend on the resampling unit?",
                "The one-day interval includes zero. Seven-day blocks keep weekly patterns together but leave few distinct weeks. Treat the positive weekly result cautiously.",
                [
                    row(
                        str(n) + " day" + ("s" if n > 1 else ""),
                        x["2025-01"]["quota"]["per100"],
                        "January 2025 · quota",
                        x["2025-01"]["quota"][f"ci95_{n}d"],
                    )
                    for n in [1, 7, 14]
                ],
            ),
        ],
    )


HERE = Path(__file__).resolve().parent
MODEL = {
    "name": "Flight Model Rollout",
    "key": "flight",
    "ink": "#005d70",
    "pale": "#e0f2f3",
    "bg": "#0a2539",
    "accent": "#53edee",
    "headline": "The same alerts. A different winner.",
    "context": "6,331 slots  /  Q4 2024",
    "cap": "Delay detections: challenger minus baseline",
    "nav": "Airline alerts",
    "repo": "https://github.com/limingrui679-design/flight-model-rollout/tree/main/product/validation",
}


def payload():
    base = json.loads((HERE / "results.json").read_text())
    return dict(**MODEL, **build(base))


if __name__ == "__main__":
    data = payload()
    out = HERE / "evidence.json"
    if "--check" in sys.argv:
        if data != json.loads(out.read_text()):
            raise SystemExit("Public view differs from the study")
    else:
        out.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    print(data["key"], len(data["views"]), "comparisons")
