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
from forcing import CELLS, effects, inputs, score, substitute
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


class TestShallowSignal(unittest.TestCase):
    def test_only_last_day_changes(self):
        sample = {
            "upper": [0] * 144 + [2, 4] * 12 + [4, 10] * 12,
            "history": [6] * 168,
            "sample_id": "one",
        }
        initial = json.dumps(sample)
        for key, day in {
            "00": [2, 4],
            "10": [6, 8],
            "01": [0, 6],
            "11": [4, 10],
        }.items():
            result = substitute(sample, key)
            self.assertEqual(
                result, {**sample, "upper": sample["upper"][:168] + day * 12}
            )
        self.assertEqual(json.dumps(sample), initial)
        with self.assertRaises(ValueError):
            substitute({**sample, "upper": [1] * 336}, "11")

    def test_input_directory_contains_only_label_free_rows(self):
        public = Path(__file__).parent / "tasks/node_a/public"
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "days"
            inputs(public, folder)
            self.assertEqual(
                {
                    p.relative_to(folder).as_posix()
                    for p in folder.rglob("*")
                    if p.is_file()
                },
                {f"{c}/inputs.json" for c in CELLS},
            )
            rows = json.loads((public / "assets/validation.json").read_text())
            self.assertEqual(json.loads((folder / "11/inputs.json").read_text()), rows)
            for c in CELLS:
                data = json.loads((folder / c / "inputs.json").read_text())
                self.assertEqual(set(data), {"samples"})
                for x, original in zip(data["samples"], rows["samples"], strict=True):
                    self.assertEqual(set(x), {"upper", "history", "sample_id"})
                    y = np.array(x["upper"][-24:])
                    old, new = np.array(original["upper"][-48:]).reshape(2, 24)
                    level = (old, new)[int(c[0])]
                    wave = (old, new)[int(c[1])]
                    self.assertAlmostEqual(y.mean(), level.mean())
                    np.testing.assert_allclose(
                        y - y.mean(), wave - wave.mean(), atol=1e-12, rtol=0
                    )

    def test_adverse_and_order_dependent_changes(self):
        # Level improves at both patterns. The pattern helps only at the new mean.
        d = effects({k: np.full((2, 3), v) for k, v in zip(CELLS, [9, 4, 16, 1])})
        self.assertEqual(d["mean_contribution"]["average"], 10)
        self.assertEqual(d["pattern_contribution"]["average"], -2)
        self.assertEqual(d["change_in_pattern_benefit"]["average"], 10)
        self.assertEqual(d["change_in_pattern_benefit"]["paired_95_interval"], [10, 10])

    def test_draws_pair_cells_and_panels(self):
        x = np.array([[4, 9, 16], [16, 9, 4]])
        y = x[::-1]
        d = effects({"00": x, "10": y, "01": x, "11": y})
        for k in (
            "mean_contribution",
            "pattern_contribution",
            "change_in_pattern_benefit",
        ):
            self.assertEqual(d[k]["paired_95_interval"], [0, 0])
        with self.assertRaises(ValueError):
            effects({"00": x, "10": x, "01": x})
        with self.assertRaises(ValueError):
            effects(
                {"00": x, "10": x, "01": x, "11": np.full_like(x, np.nan, dtype=float)}
            )

    def test_observed_replay_matches_selected_by_id(self):
        public = Path(__file__).parent / "tasks/node_a/public"
        obs = json.loads((public / "assets/validation_targets.json").read_text())[
            "labels"
        ]
        rows = [
            {"seed": s, "sample_id": k, "prediction": v["target"]}
            for s in (17, 43)
            for k, v in obs.items()
        ]
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            selected = folder / "selected.json"
            selected.write_text(json.dumps({"records": rows}))
            for cell in CELLS:
                (folder / (cell + ".json")).write_text(
                    json.dumps({"records": rows[::-1]})
                )
            self.assertEqual(
                score(public, folder, selected)["mean_contribution"]["average"], 0
            )
            rows[0]["prediction"][0] += 2e-8
            (folder / "11.json").write_text(json.dumps({"records": rows}))
            with self.assertRaisesRegex(ValueError, "Observed replay"):
                score(public, folder, selected)

    def test_public_starter_from_one_fit_per_panel(self):
        public = Path(__file__).parent / "tasks/node_a/public"
        m = TestPhysicalControls.program("a")

        def read(file):
            return json.loads((public / "assets" / (file + ".json")).read_text())

        train = read("train")["samples"]
        validation = read("validation")["samples"]
        labels = read("train_targets")["labels"]
        truth = read("validation_targets")["labels"]
        target = np.array([truth[r["sample_id"]]["target"] for r in validation])
        sites = [truth[r["sample_id"]]["site"] for r in validation]
        models = [m.fit(train, labels, seed) for seed in (17, 43)]
        loss = {}
        for key in CELLS:
            x = [substitute(row, key) for row in validation]
            errors = np.stack([m.predict(x, model) - target for model in models])
            loss[key] = station_errors(errors, sites)[:, :, 0]
        d = effects(loss)
        self.assertAlmostEqual(d["mean_contribution"]["average"], 0.12940921, places=7)
        self.assertAlmostEqual(
            d["pattern_contribution"]["average"], 0.03285054, places=7
        )
        change = d["change_in_pattern_benefit"]
        self.assertAlmostEqual(change["average"], -0.00529141, places=7)
        self.assertLess(change["paired_95_interval"][0], 0)
        self.assertGreater(change["paired_95_interval"][1], 0)


if __name__ == "__main__":
    unittest.main()
