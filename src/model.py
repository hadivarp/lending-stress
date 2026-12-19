"""A deliberately small challenger: L2-regularised logistic regression.

Pure Python on purpose -- no numpy, no sklearn -- so the repository clones and
runs with nothing installed, and so every step of the fit is inspectable.

With 16 training events, capacity is the enemy. Four features is already
aggressive; the L2 penalty is strong and the coefficients are published so a
reader can see exactly how much each one is doing.
"""
import math

FEATURES = ("util", "excess_over_normal", "d_util_3d", "supply_chg_7d")
L2 = 1.0
LEARNING_RATE = 0.5
EPOCHS = 400


def _standardise(rows, features):
    stats = {}
    for f in features:
        vals = [r["features"].get(f) for r in rows]
        vals = [v for v in vals if v is not None]
        mean = sum(vals) / len(vals) if vals else 0.0
        var = sum((v - mean) ** 2 for v in vals) / len(vals) if vals else 1.0
        stats[f] = (mean, math.sqrt(var) or 1.0)
    return stats


def _vector(row, features, stats):
    out = []
    for f in features:
        v = row["features"].get(f)
        mean, sd = stats[f]
        out.append(0.0 if v is None else (v - mean) / sd)
    return out


def _sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def fit(examples, features=FEATURES, l2=L2, epochs=EPOCHS, lr=LEARNING_RATE):
    stats = _standardise(examples, features)
    X = [_vector(r, features, stats) for r in examples]
    y = [r["y"] for r in examples]
    n, d = len(X), len(features)

    # Positives are ~0.1% of rows; without reweighting the fit collapses to
    # "never flag", which is accurate and useless.
    pos = sum(y) or 1
    w_pos = (n - pos) / pos

    w = [0.0] * d
    b = 0.0
    for _ in range(epochs):
        gw = [0.0] * d
        gb = 0.0
        for xi, yi in zip(X, y):
            p = _sigmoid(sum(wj * xj for wj, xj in zip(w, xi)) + b)
            weight = w_pos if yi else 1.0
            err = (p - yi) * weight
            for j in range(d):
                gw[j] += err * xi[j]
            gb += err
        scale = lr / n
        for j in range(d):
            w[j] -= scale * (gw[j] + l2 * w[j])
        b -= scale * gb
    return {"features": list(features), "stats": stats, "w": w, "b": b, "l2": l2}


def predict_proba(model, row):
    x = _vector(row, model["features"], model["stats"])
    return _sigmoid(sum(wj * xj for wj, xj in zip(model["w"], x)) + model["b"])


def describe(model):
    pairs = sorted(zip(model["features"], model["w"]), key=lambda t: -abs(t[1]))
    return "  ".join(f"{f}={w:+.3f}" for f, w in pairs) + f"  bias={model['b']:+.3f}"
