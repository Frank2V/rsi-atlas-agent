"""Run with python -B -m unittest test_compare from the chain directory."""

import importlib.util
import itertools
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from compare import (
    compare,
    contrast,
    load_errors,
    paired,
    range_increased,
    station_errors,
)
from replay import stage_inputs, verify, verify_coverage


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


class TestMechanisms(unittest.TestCase):
    def test_early_and_late_are_paired(self):
        x = np.ones((2, 3, 24))
        x[:, :, :6] = 4
        sites = np.array(["b", "a", "a"])
        y = np.zeros_like(x)
        d = contrast(x, y, sites)
        self.assertEqual(d["first_minus_second_degC"], 3)
        self.assertEqual(d["paired_site_interval_degC"], [3, 3])
        # Station gains differ, but the early/late contrast is exactly zero.
        x[:, 0] = 8
        x[:, 1:] = 2
        self.assertEqual(contrast(x, y, sites)["paired_site_interval_degC"], [0, 0])

    def test_forcing_common_sites_and_equal_weight(self):
        # A has two increasing episodes. C has no partner and must drop out.
        sites = np.array(list("aaabbc"))
        inc = np.array([1, 1, 0, 0, 1, 1], dtype=bool)
        x = np.broadcast_to(np.array([1, 1, 2, 2, 3, 70])[None, :, None], (2, 6, 24))
        d = contrast(x, np.zeros_like(x), sites, inc)
        self.assertEqual(d["common_stations"], 2)
        self.assertEqual(
            d["episodes"], {"range_increased": 3, "range_did_not_increase": 2}
        )
        self.assertAlmostEqual(d["first_minus_second_degC"], np.sqrt(5) - 2)
        self.assertEqual(d["paired_site_interval_degC"], [-1, 1])
        inc[3] = True
        self.assertEqual(
            contrast(x, np.zeros_like(x), sites, inc)["status"],
            "insufficient paired stations",
        )

    def test_forcing_uses_correct_endpoints_and_aligns_by_id(self):
        def row(i, change):
            # Adjacent hours outside both windows are irrelevant.
            v = np.zeros(336)
            v[[143, 168, 311]] = 50
            v[144], v[335] = 1, 1 + change
            return {"sample_id": i, "upper": v.tolist()}

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "assets").mkdir()
            (d / "assets/validation.json").write_text(
                json.dumps({"samples": [row("x", 1e-7), row("z", 1), row("y", -1)]})
            )
            self.assertEqual(
                range_increased(d, ["z", "y", "x"]).tolist(), [True, False, False]
            )

    def test_one_influential_station(self):
        x = np.ones((2, 3, 24))
        y = np.full_like(x, 2)
        x[:, 2] = 6
        sites = ["a", "b", "c"]
        d = paired(station_errors(x, sites), station_errors(y, sites), sites)
        self.assertGreater(d["mean_gain_degC"], 0)
        self.assertEqual(d["sites_improved"], 1)
        self.assertEqual(d["by_station_panel_gain_degC"]["c"], [4, 4])
        self.assertAlmostEqual(d["leave_one_station_out_range_degC"][0], -1)
        self.assertAlmostEqual(
            d["leave_one_station_out_range_degC"][1], np.sqrt(18.5) - 2
        )

    def test_sensor_gain_can_coexist_with_a_weaker_method(self):
        public = Path(__file__).parent / "tasks/node_c/public"
        labels = json.loads((public / "assets/validation_targets.json").read_text())[
            "labels"
        ]
        with tempfile.TemporaryDirectory() as td:

            def predictions(name, offset):
                path = Path(td) / name
                rows = [
                    {
                        "seed": seed,
                        "sample_id": key,
                        "prediction": [z + offset for z in labels[key]["target"]],
                    }
                    for seed, key in itertools.product([17, 43], labels)
                ]
                if name == "D":
                    rows.reverse()
                path.write_text(json.dumps({"records": rows}))
                return path

            result = compare(
                public, predictions("U", 3), predictions("D", 2), predictions("S", 1)
            )
            self.assertAlmostEqual(result["starter_to_shallow"]["mean_gain_degC"], -2)
            self.assertAlmostEqual(result["starter_to_both"]["mean_gain_degC"], -1)
            self.assertAlmostEqual(result["shallow_to_both"]["mean_gain_degC"], 1)

    def test_shared_weather_is_allowed_but_reused_station_windows_are_not(self):
        with tempfile.TemporaryDirectory() as td:

            def folder(name, pairs):
                root = Path(td) / name
                (root / "assets").mkdir(parents=True)
                for split in ("train", "validation"):
                    maps = [
                        {"slot": slot, "wban": site + split, "sha256": site + split}
                        for site, slot in pairs
                    ]
                    (root / "assets" / f"{split}_map.json").write_text(json.dumps(maps))
                return root

            a = folder("a", [("p", 1), ("q", 1)])
            b = folder("b", [("p", 2), ("q", 2)])
            c = folder("c", [("p", 3), ("q", 2)])
            verify_coverage([a, b])
            with self.assertRaisesRegex(ValueError, "Reused"):
                verify_coverage([a, b, c])
            with self.assertRaisesRegex(ValueError, "Different"):
                verify_coverage([a, folder("d", [("p", 3)])])

    def test_stage_isolation(self):
        for node in "abc":
            with self.subTest(node=node), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                public = verify(Path(__file__).parent / "tasks" / f"node_{node}")
                stage_inputs(public, root)

                def files(name, root=root):
                    d = root / name
                    return {
                        p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()
                    }

                self.assertEqual(
                    files("train"),
                    {"protocol.json", "assets/train_targets.json", "assets/train.json"},
                )
                self.assertEqual(
                    files("program"), {"train.py", "predict.py", "method.py"}
                )
                self.assertEqual(files("inputs"), {"inputs.json"})
                self.assertEqual(files("predict"), {"protocol.json"})
                self.assertEqual(
                    files("score"),
                    {"visible.py", "protocol.json", "assets/validation_targets.json"},
                )
                self.assertEqual(
                    (root / "inputs/inputs.json").read_bytes(),
                    (public / "assets/validation.json").read_bytes(),
                )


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

    def test_refitting_the_unanchored_control(self):
        m = self.program("a")
        assets = Path(__file__).parent / "tasks/node_a/public/assets"

        def load(name):
            return json.loads((assets / (name + ".json")).read_text())

        train = load("train")["samples"]
        labels = load("train_targets")["labels"]
        valid = load("validation")["samples"]
        obs = load("validation_targets")["labels"]
        target = np.array([obs[r["sample_id"]]["target"] for r in valid])
        sites = np.array([obs[r["sample_id"]]["site"] for r in valid])

        def blend(rows, alpha):
            return (m.daily(rows, {"alpha": alpha}) + m.traces(rows)[1][:, -24:]) / 2

        control, anchored = [], []
        for seed in (17, 43):
            rows, y, w = m.panel(train, labels, seed)
            grid = np.geomspace(0.08, 2.0, 22)
            errors = [m.loss(blend(rows, k) - y, w) for k in grid]
            control.append(blend(valid, grid[np.argmin(errors)]) - target)
            anchored.append(m.predict(valid, m.fit(train, labels, seed)) - target)
        d = contrast(np.array(control), np.array(anchored), sites)
        self.assertAlmostEqual(
            d["hours_1_to_6"]["mean_gain_degC"], 0.15660714, places=7
        )
        self.assertAlmostEqual(
            d["hours_7_to_24"]["mean_gain_degC"], 0.02054859, places=7
        )

    def test_b_has_matched_weather_groups_at_each_site(self):
        public = Path(__file__).parent / "tasks/node_b/public"
        labels = json.loads((public / "assets/validation_targets.json").read_text())[
            "labels"
        ]
        sites = np.array([r["site"] for r in labels.values()])
        inc = range_increased(public, list(labels))
        self.assertEqual((sum(inc), sum(~inc)), (14, 17))
        self.assertEqual(set(sites[inc]), set(sites[~inc]))
        self.assertEqual(len(set(sites)), 5)

    def test_lower_trace_is_unused_by_starter_c(self):
        m = self.program("c")
        assets = Path(__file__).parent / "tasks/node_c/public/assets"

        def rows(split):
            return json.loads((assets / (split + ".json")).read_text())["samples"]

        labels = json.loads((assets / "train_targets.json").read_text())["labels"]
        train, test = rows("train"), rows("validation")

        def remove(samples):
            return [{k: v for k, v in r.items() if k != "lower"} for r in samples]

        for seed in (17, 43):
            model = m.fit(train, labels, seed)
            refit = m.fit(remove(train), labels, seed)
            self.assertEqual(model, refit)
            np.testing.assert_array_equal(
                m.predict(test, model), m.predict(remove(test), refit)
            )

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
