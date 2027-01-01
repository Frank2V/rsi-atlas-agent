"""Verify one node and replay the visible starter in isolated containers."""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def verify(node):
    allowed = json.loads((node / "allowlist.json").read_text())
    public = node / "public"
    if public.is_symlink() or any(p.is_symlink() for p in public.rglob("*")):
        raise ValueError("Unexpected symlink")
    actual = {
        p.relative_to(node).as_posix(): digest(p)
        for p in public.rglob("*")
        if p.is_file()
    }
    if actual != allowed:
        raise ValueError("Missing, extra or modified node files")
    rubric = json.loads((public / "rubric.json").read_text())
    weights = list(rubric["weights"].values())
    if len(weights) != 3 or min(weights) <= 0 or sum(weights) != 100:
        raise ValueError("Invalid rubric")
    groups = []
    for split in ("train", "validation"):

        def load(suffix, split=split):
            return json.loads(
                (public / "assets" / (split + suffix + ".json")).read_text()
            )

        inputs = load("")["samples"]
        labels = load("_targets")["labels"]
        origins = load("_map")
        if {r["sample_id"] for r in inputs} != set(labels) or len(labels) != len(
            inputs
        ):
            raise ValueError("Wrong label coverage")
        for x, row in zip(inputs, origins, strict=True):
            y = labels[row["sample_id"]]
            if x["sample_id"] != row["sample_id"] or y["site"] != row["wban"]:
                raise ValueError("Misaligned source map")
            size = 192 if node.name == "node_a" else 336
            dims = {"upper": size, "history": 168}
            if node.name == "node_c":
                dims.update(lower=size, near=size)
            if set(x) != {"sample_id", *dims} or len(y["target"]) != 24:
                raise ValueError("Unknown input channel or wrong target size")
            for k, d in dims.items():
                if k == "near" and x[k] is None:
                    continue
                if len(x[k]) != d or any(
                    type(v) not in (int, float) or not -80 <= v <= 80 for v in x[k]
                ):
                    raise ValueError("Invalid trace")
        groups.append({v["site"] for v in labels.values()})
    if groups[0] & groups[1] or [len(g) for g in groups] != [10, 5]:
        raise ValueError("Station split failed")
    return public


def run(image, mounts, target, script, *args):
    target.mkdir(mode=0o700)
    # The output directory is nested in a private temporary directory.
    target.chmod(0o777)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--cpus=1",
        "--memory=768m",
        "--memory-swap=768m",
        "--pids-limit=128",
        "--tmpfs",
        "/tmp:rw,nosuid,size=256m",
        "--workdir=/out",
        "-e",
        "HOME=/tmp",
    ]
    for key, folder in mounts.items():
        cmd.extend(
            [
                "--mount",
                f"type=bind,src={folder},dst=/{key},readonly",
                "-e",
                f"PC_{key.upper()}=/{key}",
            ]
        )
    cmd.extend(
        [
            "--mount",
            f"type=bind,src={target},dst=/out",
            "-e",
            "PC_OUT=/out",
            "--entrypoint",
            "python",
            image,
            script,
            *args,
        ]
    )
    return subprocess.check_output(cmd, text=True, timeout=60)


def replay(letter, public, image):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        p = shutil.copytree(public, root / "public")
        inputs = root / "inputs"
        inputs.mkdir()
        shutil.copyfile(p / "assets/validation.json", inputs / "inputs.json")
        for f in root.rglob("*"):
            f.chmod(0o755 if f.is_dir() else 0o644)
        program = {"public": p, "program": p / "assets/prior_code"}
        trained = root / "trained"
        run(image, program, trained, "/program/train.py")
        predicted = root / "predictions"
        run(
            image,
            dict(program, trained=trained, inputs=inputs),
            predicted,
            "/program/predict.py",
        )
        raw = run(
            image,
            {"public": p, "predictions": predicted},
            root / "score",
            "/public/visible.py",
            "/predictions/predictions.json",
        )
        scores = json.loads(raw)
        wanted = json.loads((HERE / "calibration/visible.json").read_text())[letter][
            "rmse_degC"
        ]
        if set(scores) != set(wanted) or any(
            not math.isclose(scores[k], v, rel_tol=0, abs_tol=1e-8)
            for k, v in wanted.items()
        ):
            raise ValueError(f"Replay drift in {letter}, got {scores}")
        print(letter, raw.strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node", choices=["a", "b", "c", "all"])
    parser.add_argument("--image", default="soil-heat:v1")
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--require-recorded-image", action="store_true")
    args = parser.parse_args()
    if not args.verify_only:
        image = subprocess.check_output(
            ["docker", "image", "inspect", args.image, "--format", "{{.Id}}"], text=True
        ).strip()
        expected = json.loads((HERE / "image/identity.json").read_text())["image_id"]
        print("Local Docker image", image)
        if image != expected:
            if args.require_recorded_image:
                raise ValueError("The requested recorded image is unavailable")
            print("Different image. This is a portability check only.")
    for n in "abc" if args.node == "all" else args.node:
        public = verify(HERE / "tasks" / ("node_" + n))
        if args.verify_only:
            print(n, "verified")
        else:
            replay(n, public, image)


if __name__ == "__main__":
    main()
