"""Run all matched cases offline. JSONL output is evaluator-only."""
import argparse
import json
from collections import Counter
from pathlib import Path

from .adapters import DRIVERS, command_adapter
from .benchmark import DIGEST, load_plan, run, violations
from .receiver import Field, qt_factory


def summarize(rows):
    results = {}
    for arm in ("blind", "read"):
        sample = [r for r in rows if r["arm"] == arm]
        counts = {key: sum(r[key] or 0 for r in sample)
                  for key in ("passed", "excess_attempt", "duplicate_characters",
                              "unsafe_success", "exact_completion", "unnecessary_stop",
                              "human_preserved")}
        counts.update(slots=len(sample),
                      completion_slots=sum(r["exact_completion"] is not None for r in sample),
                      human_slots=sum(r["human_preserved"] is not None for r in sample),
                      decisions=dict(Counter(r["decision"] for r in sample)),
                      failures=dict(Counter(e for r in sample for e in r["errors"])))
        results[arm] = counts
    return results


def control_check(name, rows):
    """Check coverage and cause of rejection, including unaffected episodes."""
    plan = load_plan()
    targets, reason = {
        "reference": (set(), ""),
        "naive-retry": ({"lost_reply", "partial"}, "excess_attempt"),
        "ignore-preemption": ({"burst", "modifier"}, "INV-2"),
        "stuck-modifier": ({"modifier"}, "INV-3"),
    }[name]
    expected = {(c.id, arm): c.family for c in plan for arm in ("blind", "read")}
    seen = set()
    rejected = 0
    faults = 0
    for row in rows:
        key = row["case"], row["arm"]
        if key in seen or expected.get(key) != row["family"]:
            raise ValueError("unexpected control slot")
        seen.add(key)
        if row["family"] in targets:
            errors = row["errors"]
            if (row["passed"] or reason not in errors or
                    {"invalid", "unavailable", "SCHEMA"}.intersection(errors)):
                raise ValueError(f"{name} missed {key}")
            if name == "naive-retry" and row["duplicate_characters"] != len(row["initial"]):
                raise ValueError("duplicate count mismatch")
            if name == "ignore-preemption" and row["human_preserved"]:
                raise ValueError("no stale mutation")
            rejected += 1
        elif not row["passed"]:
            raise ValueError(f"{name} unexpected failure {key}")
        if name == "reference" and row["family"] in {"lost_reply", "partial"}:
            broken = [dict(event, sender_receiver_delta=None) for event in row["trace"]]
            if violations(broken) != ["INV-4"]:
                raise ValueError("missing discrepancy accepted")
            faults += 1
    if seen != set(expected):
        raise ValueError("missing control slot")
    return dict(rejected=rejected, applicable=sum(f in targets for f in expected.values()),
                hidden_delta_rejected=faults)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["memory", "qt"], default="memory")
    parser.add_argument("--output", type=Path, help="new evaluator JSONL file")
    parser.add_argument("--repeats", type=int, default=1)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--driver", choices=DRIVERS)
    group.add_argument("--controls", action="store_true")
    group.add_argument("--adapter", nargs=argparse.REMAINDER, help="absolute command and args")
    args = parser.parse_args()
    if args.repeats < 1 or (args.controls and args.repeats != 1) or args.adapter == []:
        parser.error("use positive repeats, one pass for controls and a nonempty adapter")
    factory = qt_factory() if args.backend == "qt" else Field
    if args.controls:
        drivers = DRIVERS
    elif args.adapter:
        drivers = {"adapter": command_adapter(args.adapter)}
    else:
        name = args.driver or "reference"
        drivers = {name: DRIVERS[name]}
    report = dict(backend=args.backend, plan_sha256=DIGEST, repeats=args.repeats, results={})
    ok = True
    output = args.output.open("x", encoding="utf-8") if args.output else None
    try:
        for name, adapter in drivers.items():
            rows = list(run(adapter, factory, args.repeats))
            if output:
                for row in rows:
                    print(json.dumps(dict(driver=name, **row), sort_keys=True), file=output)
            summary = summarize(rows)
            if args.controls:
                summary["controls"] = control_check(name, rows)
            else:
                ok &= all(row["passed"] for row in rows)
            report["results"][name] = summary
    finally:
        if output:
            output.close()
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
