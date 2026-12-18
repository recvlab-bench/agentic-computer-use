# SPDX-License-Identifier: GPL-2.0-or-later
"""Run a bounded slice of the 240-case Qt offscreen matrix. Linux, no display."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "artifacts/desktop-receiver-bench.tar"
SHA = "ed3efae36bf41511eaee1b0816160974473034cbfcf162bf24bccd294204bdd4"
SIZE = 240


def unpack(archive, parent):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA:
            raise ValueError("benchmark digest differs")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:") as tar:
            members = tar.getmembers()
            if len(members) != 15 or any(not item.isfile() for item in members):
                raise ValueError("unexpected source inventory")
            tar.extractall(parent, filter="data")
    return parent / "desktop-receiver-bench"


def scenario(template, index):
    # Alternate actor order on adjacent rows. Every ten rows cover all join points.
    if type(index) is not int or not 0 <= index < SIZE:
        raise ValueError("case index out of range")
    slots = list(itertools.permutations(sorted(template["slots"])))[index // 10]
    return dict(template, slots=list(slots), join=6 + index // 2 % 5,
                order=["p2", "p1"] if index % 2 else ["p1", "p2"])


def call(src, *argv):
    result = subprocess.run([sys.executable, "-B", *argv], cwd=src, text=True,
                            stdout=subprocess.PIPE, timeout=60, check=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def run_one(src, folder, index, template):
    folder.mkdir(mode=0o700)
    spec = folder / "scenario.json"
    spec.write_text(json.dumps(scenario(template, index), separators=(",", ":"), sort_keys=True) + "\n")
    output = folder / "run"
    trial, qt = call(src, "benchmark.py", "--scenario", spec, "--out", output)
    digest = hashlib.sha256(spec.read_bytes()).hexdigest()
    if (trial["scenario_sha256"] != digest or trial["backend"] != "qt-offscreen"
            or qt != {"platform": "offscreen", "qt": "6.11.2"}):
        raise ValueError("scenario or platform drift")
    args = ["--backend", "qt-offscreen", "--run-id", trial["run"]]
    typing, = call(src, "verify_3506.py", "--scenario", spec, *args, output / "typing.jsonl")
    cursor, = call(src, "verify_2194.py", *args, output / "cursor.jsonl")
    for record, kind in ((typing, "typing/1"), (cursor, "cursor/1")):
        if (record["schema"], record["run"], record["backend"], record["status"]) != (
                kind, trial["run"], "qt-offscreen", "supported"):
            raise ValueError("mismatched verifier receipt")
    (folder / "results.json").write_text(json.dumps([trial, qt, typing, cursor], indent=2) + "\n")
    return {"case": index, "scenario_sha256": digest, "edits": typing["edits"],
            "clicks": typing["clicks"], "outcomes": typing["outcomes"],
            "action_pairs": cursor["action_pairs"], "canary_pairs": cursor["canary_pairs"],
            "dispatch_to_edit_ns": typing["dispatch_to_edit_ns"]}


def cpu_seconds():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + children.ru_utime + children.ru_stime


def batch(start, count, keep=None):
    if (type(start) is not int or type(count) is not int
            or not 0 <= start < start + count <= SIZE):
        raise ValueError("choose a nonempty interval inside [0, 240)")
    if keep is not None:
        keep = Path(keep).absolute()
        keep.mkdir(mode=0o700, parents=True, exist_ok=False)
    before_wall = time.monotonic_ns()
    before_cpu = cpu_seconds()
    rows = []
    with tempfile.TemporaryDirectory() as work:
        src = unpack(ARCHIVE, Path(work))
        template = json.loads((src / "meadow.json").read_bytes())
        for i in range(start, start + count):
            folder = (keep or Path(work)) / f"case-{i:03d}"
            rows.append(run_one(src, folder, i, template))
    workload = "".join(row["scenario_sha256"] + "\n" for row in rows).encode("ascii")
    return {"schema": "receiver-cpu/1", "archive_sha256": SHA, "backend": "qt-offscreen",
            "python": sys.version.split()[0], "qt": "6.11.2",
            "start": start, "count": count, "workload_sha256": hashlib.sha256(workload).hexdigest(),
            "edits": sum(row["edits"] for row in rows), "clicks": sum(row["clicks"] for row in rows),
            "verifier_passes": 2 * len(rows), "wall_ns": time.monotonic_ns() - before_wall,
            "cpu_seconds": round(cpu_seconds() - before_cpu, 6), "trials": rows}


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--keep", type=Path, help="retain raw evidence in a new directory")
    args = parser.parse_args()
    print(json.dumps(batch(args.start, args.count, args.keep), sort_keys=True))
