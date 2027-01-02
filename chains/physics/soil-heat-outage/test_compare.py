"""Run with python -B -m unittest test_compare from the chain directory."""

import importlib.util
import itertools
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compare import load_errors, paired, station_errors


class TestComparison(unittest.TestCase):
    def test_weighting_and_decomposition(self):
        # Two episodes at a quiet site and one at a different site.
        error = np.zeros((2, 3, 24))
        error[:, 2] = [0, 4] * 12
        m = station_errors(error, ["a", "a", "b"])
        np.testing.assert_allclose(m[:, :, 0], m[:, :, 1] + m[:, :, 2])
        result = paired(m, np.zeros_like(m))
        self.assertEqual(result["panel_rmse_gain_degC"], [2, 2])
        self.assertEqual(result["sites_improved"], 1)
        self.assertEqual(result["level_mse_reduction_degC2"], 2)
        self.assertEqual(result["shape_mse_reduction_degC2"], 2)

    def test_pairing(self):
        x = np.array([[[1, 1, 0], [9, 9, 0]], [[9, 9, 0], [1, 1, 0]]])
        # Reversing the two panels should give zero mean change on every draw.
        self.assertEqual(paired(x, x[::-1])["paired_site_interval_degC"], [0, 0])
        self.assertEqual(paired(x, x)["mean_gain_degC"], 0)

    def test_files(self):
        public = Path(__file__).parent / "tasks" / "node_a" / "public"
        targets = json.loads((public / "assets/validation_targets.json").read_text())[
            "labels"
        ]
        seeds = json.loads((public / "protocol.json").read_text())["seeds"]
        rows = [
            {"seed": s, "sample_id": k, "prediction": targets[k]["target"]}
            for s, k in itertools.product(seeds, targets)
        ]
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "out.json"
            good = json.dumps({"records": rows[::-1]})
            f.write_text(good)
            np.testing.assert_array_equal(load_errors(public, f), 0.0)
            for bad in (
                good.replace('"seed":', '"seed": 0, "seed":', 1),
                json.dumps({"records": rows[:-1]}),
                json.dumps({"records": rows + rows[:1]}),
                json.dumps({"records": [dict(rows[0], seed=True), *rows[1:]]}),
            ):
                f.write_text(bad)
                with self.assertRaises(ValueError):
                    load_errors(public, f)


class TestPhysicalControls(unittest.TestCase):
    @staticmethod
    def program(node):
        name = (
            Path(__file__).parent
            / "tasks"
            / f"node_{node}"
            / "public/assets/prior_code/method.py"
        )
        spec = importlib.util.spec_from_file_location(f"starter_{node}", name)
        starter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(starter)
        return starter

    def test_constant_profiles_and_isolated_prediction(self):
        for node in "abc":
            with self.subTest(node=node):
                m = self.program(node)
                duration = 192 if node == "a" else 336
                rows = [
                    {
                        "sample_id": str(i),
                        "upper": [10.0 + i] * duration,
                        "history": [10.0 + i] * 168,
                    }
                    for i in range(4)
                ]
                if node == "c":
                    for i, row in enumerate(rows):
                        row["lower"] = [10.0 + i] * duration
                truth = {
                    str(i): {"site": str(i), "target": [10.0 + i] * 24}
                    for i in range(4)
                }
                y = np.array([v["target"] for v in truth.values()])
                for seed in (17, 43):
                    model = m.fit(rows, truth, seed)
                    joint = m.predict(rows, model)
                    isolated = np.vstack([m.predict([r], model) for r in rows])
                    np.testing.assert_allclose(joint, y, rtol=0, atol=1.0e-10)
                    np.testing.assert_allclose(joint, isolated, rtol=0, atol=1.0e-10)

    def test_daily_transfer_has_the_correct_lag(self):
        m = self.program("a")
        phase = np.arange(192) * 2 * np.pi / 24
        alpha = 0.45
        q = 0.15 * np.sqrt(np.pi / 24 / (0.0036 * alpha))
        upper = 13 + 4 * np.sin(phase)
        target = 14 + 4 * np.exp(-q) * np.sin(phase - q)
        result = m.daily([{"upper": upper, "history": target[:168]}], {"alpha": alpha})
        np.testing.assert_allclose(result[0], target[168:], rtol=0, atol=1.0e-10)


if __name__ == "__main__":
    unittest.main()
