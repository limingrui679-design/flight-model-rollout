"""Schedule-only inference. Frozen human-readable coefficients require only Python's standard library."""

import math

from .design import DESTINATIONS, FEATURES, ZONES


def features(row):
    if set(row) != set(FEATURES):
        raise ValueError(
            "supply exactly carrier, origin, destination, hour, minute, weekday, month and scheduled_minutes"
        )
    if (
        row["origin"] not in ZONES
        or row["destination"] not in DESTINATIONS
        or row["origin"] == row["destination"]
    ):
        raise ValueError("unsupported scheduled route")
    if (
        not isinstance(row["carrier"], str)
        or not row["carrier"].isalnum()
        or not 1 <= len(row["carrier"]) <= 4
    ):
        raise ValueError("invalid reporting carrier")
    limits = {
        "hour": (0, 23),
        "minute": (0, 59),
        "weekday": (1, 7),
        "month": (1, 12),
        "scheduled_minutes": (1, 1440),
    }
    if any(
        type(row[k]) is not int or not lo <= row[k] <= hi
        for k, (lo, hi) in limits.items()
    ):
        raise ValueError("schedule field outside supported range")
    o = row["origin"]
    d = row["destination"]
    c = row["carrier"]
    h = row["hour"]
    band = h // 3
    angle = 2 * math.pi * (h + row["minute"] / 60) / 24
    season = 2 * math.pi * (row["month"] - 1) / 12
    tokens = [
        f"origin={o}",
        f"destination={d}",
        f"carrier={c}",
        f"route={o}/{d}",
        f"weekday={row['weekday']}",
        f"clock={band}",
        f"origin_clock={o}/{band}",
        f"destination_clock={d}/{band}",
        f"carrier_clock={c}/{band}",
        f"operator_route={c}/{o}/{d}",
    ]
    numeric = {
        "clock_sin": math.sin(angle),
        "clock_cos": math.cos(angle),
        "season_sin": math.sin(season),
        "season_cos": math.cos(season),
        "duration": row["scheduled_minutes"] / 300,
    }
    return {**dict.fromkeys(tokens, 1.0), **numeric}


def row_features(row):
    return {
        k: int(row[k]) if k not in ("carrier", "origin", "destination") else row[k]
        for k in FEATURES
    }


def estimates(model, row):
    encoded = features(row)
    band = str(row["hour"] // 3)
    pooled = model["pooled_band"].get(band, model["rate"])
    base = model["origin_band"].get(row["origin"] + "/" + band, pooled)
    z = model["intercept"] + sum(
        v * model["weights"].get(k, 0.0) for k, v in encoded.items()
    )
    return base, 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))
