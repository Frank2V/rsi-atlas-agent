"""Compare two development predictions on the same stations and panels."""

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np


def load_errors(public, path):
    """Check the development contract before indexing by panel and sample."""
    module = importlib.util.spec_from_file_location("visible", public / "visible.py")
    check = importlib.util.module_from_spec(module)
    module.loader.exec_module(check)
    expected = check.visible(public, path)
    targets = json.loads((public / "assets/validation_targets.json").read_text())[
        "labels"
    ]
    rows = json.loads(path.read_text())["records"]
    index = {(r["seed"], r["sample_id"]): r["prediction"] for r in rows}
    keys = sorted(targets)
    errors = np.array(
        [
            [np.subtract(index[int(seed), k], targets[k]["target"]) for k in keys]
            for seed in expected
        ]
    )
    sites = [targets[k]["site"] for k in keys]
    result = station_errors(errors, sites)
    if not np.allclose(
        np.sqrt(result[:, :, 0].mean(axis=1)),
        list(expected.values()),
        atol=1e-12,
        rtol=0,
    ):
        raise ValueError("Independent station aggregation disagrees with visible.py")
    return result


def station_errors(errors, sites):
    """Return total, daily level and within-day MSE per panel and station."""
    site = np.asarray(sites)
    if errors.ndim != 3 or errors.shape[1:] != (len(site), 24) or not len(site):
        raise ValueError("Expected panels of 24-hour episode errors and matching sites")
    daily = errors.mean(axis=-1)
    pieces = np.stack(
        (np.mean(errors**2, axis=-1), daily**2, np.var(errors, axis=-1)), axis=-1
    )
    return np.stack(
        [pieces[:, site == s].mean(axis=1) for s in sorted(set(sites))], axis=1
    )


def paired(control, candidate):
    """Positive changes favor the candidate. Draw a site once for both methods and panels."""
    if control.shape != candidate.shape:
        raise ValueError("Unpaired results")
    n = control.shape[1]
    rng = np.random.default_rng(20270102)
    idx = rng.integers(n, size=(20000, n))

    def bootstrap(data):
        return np.sqrt(data[:, idx, 0].mean(axis=2)).mean(axis=0)

    interval = np.quantile(bootstrap(control) - bootstrap(candidate), [0.025, 0.975])
    per_panel = np.sqrt(control[:, :, 0].mean(1)) - np.sqrt(candidate[:, :, 0].mean(1))
    per_site = (np.sqrt(control[:, :, 0]) - np.sqrt(candidate[:, :, 0])).mean(0)
    return {
        "stations": n,
        "panel_rmse_gain_degC": per_panel.tolist(),
        "mean_gain_degC": float(per_panel.mean()),
        "paired_site_interval_degC": interval.tolist(),
        "median_site_gain_degC": float(np.median(per_site)),
        "sites_improved": int(np.sum(per_site > 0)),
        "level_mse_reduction_degC2": float((control - candidate)[:, :, 1].mean()),
        "shape_mse_reduction_degC2": float((control - candidate)[:, :, 2].mean()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node", choices=list("abc"))
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    public = Path(__file__).resolve().parent / "tasks" / f"node_{args.node}" / "public"
    print(
        json.dumps(
            paired(
                load_errors(public, args.control), load_errors(public, args.candidate)
            ),
            indent=2,
        )
    )
