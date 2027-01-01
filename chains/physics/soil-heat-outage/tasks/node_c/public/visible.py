"""Visible-only metric. Use on predictions for the labeled development panel."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def visible(root, filename):
    targets = json.loads((root / "assets" / "validation_targets.json").read_text())[
        "labels"
    ]
    seeds = json.loads((root / "protocol.json").read_text())["seeds"]
    data = json.loads(filename.read_text())
    wanted = {(s, k) for s in seeds for k in targets}
    if set(data) != {"records"}:
        raise ValueError("Pass only records")
    errors = {s: defaultdict(list) for s in seeds}
    for r in data["records"]:
        s, k = r["seed"], r["sample_id"]
        if (
            type(s) != int
            or set(r) != {"seed", "sample_id", "prediction"}
            or (s, k) not in wanted
        ):
            raise ValueError("Duplicate or unknown prediction")
        wanted.remove((s, k))
        z = r["prediction"]
        if (
            not isinstance(z, list)
            or len(z) != 24
            or not all(type(v) in (float, int) and -80 <= v <= 80 for v in z)
        ):
            raise ValueError(
                "Predictions must contain 24 finite temperatures in [-80,80]"
            )
        t = targets[k]
        errors[s][t["site"]].append(
            float(np.mean(np.square(np.subtract(z, t["target"]))))
        )
    if wanted:
        raise ValueError("Incomplete results")
    return {
        str(s): float(np.sqrt(np.mean([np.mean(es) for es in errors[s].values()])))
        for s in seeds
    }


if __name__ == "__main__":
    print(
        json.dumps(
            visible(Path(__file__).resolve().parent, Path(sys.argv[1])), sort_keys=True
        )
    )
