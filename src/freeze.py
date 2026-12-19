"""Write the frozen challenger to disk.

After this runs, step 4 loads coefficients from the file rather than refitting.
Nothing about the model can change in response to a holdout number, because the
holdout is only opened once this file exists and is committed.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from evaluate import build_examples
from model import fit
from dataset import load
from split import TRAIN_END, assert_sealed, training_only

FROZEN_PATH = Path(__file__).resolve().parent.parent / "data" / "frozen_model.json"


def main():
    feats, _, _ = load()
    tr = training_only(feats)
    assert_sealed(tr)
    model = fit(build_examples(tr, horizon=3))
    content = {
        "train_end": TRAIN_END,
        "horizon": 3,
        "model": model,
        "excluded_features": {
            "contagion_2d": (
                "Zero signal on training data: contagion was 0 before 15 of 16 "
                "training onsets and caught 0 of 4 shocks. Also hypothesised "
                "from a holdout event, so a holdout result for it cannot count "
                "as validation. Reported as exploratory only."
            )
        },
    }
    # Hash the model CONTENT only. An earlier version folded the fit timestamp
    # into the digest, which made it change on every re-run and verify nothing.
    body = json.dumps(content, indent=2, sort_keys=True)
    payload = dict(content)
    payload["sha256"] = hashlib.sha256(body.encode()).hexdigest()[:16]
    payload["fitted_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    FROZEN_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True))
    print(f"frozen -> {FROZEN_PATH}")
    print(f"  sha256 {payload['sha256']}")
    print(f"  {json.dumps(model['w'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
