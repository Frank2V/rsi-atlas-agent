"""Node A validation diagnostic. Only shallow readings enter the substitutions."""

import argparse
import json
import statistics
from pathlib import Path

CELLS = ("00", "10", "01", "11")


def substitute(row, cell):
    """First digit selects the daily mean. Second digit selects the pattern."""
    if cell not in CELLS or len(row["upper"]) != 192:
        raise ValueError("Expected a two-day contrast on node A")
    trace = row["upper"]
    days = (trace[144:168], trace[168:192])
    i, j = map(int, cell)
    day = days[j]
    if i != j:
        shift = statistics.fmean(days[i]) - statistics.fmean(day)
        day = [value + shift for value in day]
    return {**row, "upper": trace[:168] + day}


def inputs(public, directory):
    rows = json.loads((public / "assets/validation.json").read_text())["samples"]
    directory.mkdir()
    for key in CELLS:
        path = directory / key
        path.mkdir()
        data = {"samples": [substitute(row, key) for row in rows]}
        file = path / "inputs.json"
        file.write_text(json.dumps(data, allow_nan=False))
        # The isolated prediction user needs to read this public mount even
        # when the host used a private umask. Its parent can stay private.
        path.chmod(0o755)
        file.chmod(0o644)


def effects(losses):
    """Input is station MSE for each cell, indexed by panel and station."""
    import numpy as np

    from compare import draws, interval

    if set(losses) != set(CELLS):
        raise ValueError("Need all four conditions")
    values = np.stack([losses[key] for key in CELLS])
    if (
        values.ndim != 3
        or values.shape[1] != 2
        or values.shape[2] < 2
        or not np.isfinite(values).all()
        or (values < 0).any()
    ):
        raise ValueError("Expected finite MSEs for two panels and paired stations")

    old, level, pattern, observed = values
    mean_gain = ((old - level) + (pattern - observed)) / 2
    pattern_gain = ((old - pattern) + (level - observed)) / 2
    interaction = (level - observed) - (old - pattern)
    if not np.allclose(mean_gain + pattern_gain, old - observed, rtol=0, atol=1e-10):
        raise ValueError("Contributions do not recover the reduction in MSE")

    # All contrasts are linear in station MSE. Pair them before resampling.
    indices = draws(old.shape[1])

    def report(change):
        return {
            "panels": change.mean(axis=1).tolist(),
            "average": float(change.mean()),
            "paired_95_interval": interval(change.mean(axis=0)[indices].mean(axis=1)),
        }

    return {
        "units": "degC^2",
        "panel_mse": {k: losses[k].mean(axis=1).tolist() for k in CELLS},
        "mean_contribution": report(mean_gain),
        "pattern_contribution": report(pattern_gain),
        "change_in_pattern_benefit": report(interaction),
    }


def score(public, directory, selected):
    import numpy as np

    from compare import episodes, station_errors

    # episodes validates the entire key set and aligns rows by seed and ID.
    reference, sites, _ = episodes(public, selected)
    losses = {}
    for key in CELLS:
        errors, _, _ = episodes(public, directory / f"{key}.json")
        if key == "11" and not np.allclose(reference, errors, rtol=0, atol=1e-8):
            raise ValueError("Observed replay differs from the selected predictions")
        losses[key] = station_errors(errors, sites)[:, :, 0]
    return effects(losses)


def main():
    from replay import verify

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inputs").add_argument("destination", type=Path)
    measure = commands.add_parser("score")
    measure.add_argument("predictions", type=Path)
    measure.add_argument("selected", type=Path)
    args = parser.parse_args()
    public = verify(Path(__file__).resolve().parent / "tasks/node_a")
    if args.command == "inputs":
        if args.destination.resolve().is_relative_to(public.parents[1]):
            parser.error("Write outside tasks/")
        inputs(public, args.destination)
    else:
        result = score(public, args.predictions, args.selected)
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
