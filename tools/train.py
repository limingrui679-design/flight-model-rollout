"""Select a regularized schedule model using future months and origins held out of training."""

import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.linalg import solve
from scipy.special import expit
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from threadpoolctl import threadpool_limits

from flight_rollout.design import ROOT
from flight_rollout.model import estimates, features, row_features


def refine_solution(clf, design, labels, regularization):
    """Polish the same liblinear L2 objective, including its penalised intercept."""
    augmented = sparse.hstack([np.ones((design.shape[0], 1)), design], format="csr")
    target = np.asarray(labels, dtype=float)
    coefficients = np.r_[clf.intercept_, clf.coef_[0]]
    for _ in range(6):
        probability = expit(augmented @ coefficients)
        gradient = augmented.T @ (probability - target) + coefficients / regularization
        if np.linalg.norm(gradient, ord=np.inf) < 2e-8:
            break
        curvature = probability * (1 - probability)
        hessian = (augmented.T @ augmented.multiply(curvature[:, None])).toarray()
        hessian.flat[:: len(coefficients) + 1] += 1 / regularization
        coefficients -= solve(hessian, gradient, assume_a="pos")
    else:
        raise ValueError("penalized likelihood stationarity check failed")
    clf.intercept_ = coefficients[:1].copy()
    clf.coef_ = coefficients[None, 1:].copy()


def freeze(out, seasonal=True):
    validation_inputs = []
    train = []
    valid = []
    y = []
    yv = []
    raw = []
    reject = defaultdict(int)
    cut1 = int(datetime(2024, 5, 1, tzinfo=UTC).timestamp() // 60)
    cut2 = int(datetime(2024, 6, 1, tzinfo=UTC).timestamp() // 60)
    with gzip.open(ROOT / "data/flights.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["status"] != "completed" or r["origin"] == "SFO":
                continue
            m = int(r["month"])
            if m > 5:
                continue
            if int(r["available_utc_min"]) >= (cut1 if m < 5 else cut2):
                reject["training" if m < 5 else "validation"] += 1
                continue
            x = row_features(r)
            feats = features(x)
            if not seasonal:
                feats.pop("season_sin")
                feats.pop("season_cos")
            label = int(r["delay15"])
            if m < 5:
                train.append(feats)
                y.append(label)
                raw.append((x["origin"], str(x["hour"] // 3), label))
            else:
                valid.append(feats)
                yv.append(label)
                validation_inputs.append(x)
    vec = DictVectorizer()
    X = vec.fit_transform(train)
    V = vec.transform(valid)
    models = {}
    losses = {}
    for c in (0.03, 0.3, 3.0):
        with threadpool_limits(limits=1):
            clf = LogisticRegression(
                C=c, solver="liblinear", random_state=731, tol=1e-8, max_iter=1000
            )
            clf.fit(X, y)
            refine_solution(clf, X, y, c)
            pred = clf.predict_proba(V)[:, 1]
        if clf.n_iter_[0] >= 1000:
            raise ValueError("estimation did not converge")
        models[c] = clf
        losses[c] = float(log_loss(yv, pred, labels=[0, 1]))
    best = min(losses, key=lambda c: (losses[c], c))
    clf = models[best]
    rate = float(np.mean(y))
    groups = defaultdict(lambda: [0, 0])
    pool = defaultdict(lambda: [0, 0])
    for o, b, l in raw:
        for value in (groups[o + "/" + b], pool[b]):
            value[0] += l
            value[1] += 1
    pooled = {k: (n + 50 * rate) / (total + 50) for k, (n, total) in pool.items()}
    group = {
        k: (n + 50 * pooled[k.split("/")[1]]) / (t + 50) for k, (n, t) in groups.items()
    }
    m = {
        "rate": rate,
        "pooled_band": pooled,
        "origin_band": group,
        "intercept": float(clf.intercept_[0]),
        "weights": dict(
            zip(vec.get_feature_names_out(), map(float, clf.coef_[0]), strict=True)
        ),
        "C": best,
        "variant": "annual-terms" if seasonal else "month-invariant",
        "validation_loss": losses,
        "training_completed": len(y),
        "validation_completed": len(yv),
        "origins": sorted({x[0] for x in raw}),
        "excluded_labels_after_freeze": dict(reject),
    }
    native = clf.predict_proba(V)[:, 1]
    portable = np.array([estimates(m, x)[1] for x in validation_inputs])
    error = float(np.max(np.abs(native - portable)))
    if error > 1e-11:
        raise ValueError("portable service differs from fitted classifier")
    m["max_export_error"] = error
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.json").write_text(json.dumps(m, sort_keys=True, indent=2) + "\n")
    print(
        f"Frozen C={best}: {len(y):,} training labels and {len(yv):,} validation labels"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "artifacts")
    p.add_argument("--robust", action="store_true")
    a = p.parse_args()
    freeze(a.out, seasonal=not a.robust)
