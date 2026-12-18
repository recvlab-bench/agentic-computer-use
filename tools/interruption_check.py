# SPDX-License-Identifier: GPL-2.0-or-later
"""CPU-only offline verifier for the human interruption and rapid-burst contract."""
import argparse
import json
from pathlib import Path
import sys

SCHEMA = "interruption-trace/1"
VERDICTS = frozenset({
    "dispatched",
    "confirmed",
    "received",
    "preempted_by_human",
    "refused_stale",
})
ACTOR_KINDS = frozenset({"human", "agent"})
MUTATING_ACTIONS = frozenset({"type"})
REQUIRED_FIELDS = frozenset({
    "schema",
    "seq",
    "actor_id",
    "actor_kind",
    "generation",
    "action",
    "dispatched_at_ms",
    "human_input_at_ms",
    "human_hold_ms",
    "receiver_text_before",
    "receiver_text_after",
    "sender_confirmed",
    "modifiers_down",
    "verdict",
    "sender_receiver_delta",
})


def _is_int(value):
    return type(value) is int


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_record(record, index):
    errors = []
    if not isinstance(record, dict):
        return [{"code": "SCHEMA", "seq": None, "detail": f"record {index}: expected JSON object"}]
    missing = sorted(REQUIRED_FIELDS - set(record))
    if missing:
        errors.append({"code": "SCHEMA", "seq": record.get("seq"),
                       "detail": f"record {index}: missing fields {', '.join(missing)}"})
        return errors
    seq = record["seq"]
    if record["schema"] != SCHEMA:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": f"unexpected schema {record['schema']!r}"})
    if not _is_int(seq) or seq < 1:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "seq must be an integer >= 1"})
    if not isinstance(record["actor_id"], str) or not record["actor_id"]:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "actor_id must be a non-empty string"})
    if record["actor_kind"] not in ACTOR_KINDS:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": f"invalid actor_kind {record['actor_kind']!r}"})
    if not _is_int(record["generation"]) or record["generation"] < 0:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "generation must be an integer >= 0"})
    if not isinstance(record["action"], str) or not record["action"]:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "action must be a non-empty string"})
    if not _is_number(record["dispatched_at_ms"]) or record["dispatched_at_ms"] < 0:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "dispatched_at_ms must be >= 0"})
    h_ts = record["human_input_at_ms"]
    if h_ts is not None and (not _is_number(h_ts) or h_ts < 0):
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "human_input_at_ms must be null or >= 0"})
    if not _is_number(record["human_hold_ms"]) or record["human_hold_ms"] < 0:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "human_hold_ms must be >= 0"})
    if not isinstance(record["receiver_text_before"], str) or not isinstance(record["receiver_text_after"], str):
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "receiver text fields must be strings"})
    if type(record["sender_confirmed"]) is not bool:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "sender_confirmed must be a boolean"})
    mods = record["modifiers_down"]
    if not isinstance(mods, list) or any(not isinstance(m, str) or not m for m in mods):
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "modifiers_down must be a list of non-empty strings"})
    if record["verdict"] not in VERDICTS:
        errors.append({"code": "SCHEMA", "seq": seq, "detail": f"invalid verdict {record['verdict']!r}"})
    delta = record["sender_receiver_delta"]
    if delta is not None and (not isinstance(delta, str) or not delta):
        errors.append({"code": "SCHEMA", "seq": seq, "detail": "sender_receiver_delta must be null or non-empty string"})
    return errors


def verify_trace(records):
    """Evaluate a sequence of trace records against INV-1 through INV-4."""
    violations = []
    if not records:
        violations.append({"code": "SCHEMA", "seq": None, "detail": "trace is empty"})
        return {
            "schema": SCHEMA,
            "records": 0,
            "passed": False,
            "violation_codes": ["SCHEMA"],
            "violations": violations,
        }

    prev_seq = 0
    prev_text_after = None
    last_human_takeover = None  # (seq, human_input_at_ms, generation)
    agent_modifiers = {}
    preempted_seen = False

    for index, record in enumerate(records):
        schema_errors = _validate_record(record, index)
        if schema_errors:
            violations.extend(schema_errors)
            continue

        seq = record["seq"]
        if seq <= prev_seq:
            violations.append({"code": "SCHEMA", "seq": seq,
                               "detail": f"seq {seq} is not strictly greater than {prev_seq}"})
        prev_seq = seq

        before = record["receiver_text_before"]
        after = record["receiver_text_after"]
        if prev_text_after is not None and before != prev_text_after:
            violations.append({"code": "SCHEMA", "seq": seq,
                               "detail": f"receiver_text_before {before!r} != prior after {prev_text_after!r}"})
        prev_text_after = after

        actor_id = record["actor_id"]
        actor_kind = record["actor_kind"]
        generation = record["generation"]
        verdict = record["verdict"]
        mutated = after != before
        mods = record["modifiers_down"]
        delta = record["sender_receiver_delta"]

        if actor_kind == "human":
            if record["human_input_at_ms"] is None:
                violations.append({"code": "INV-1", "seq": seq,
                                   "detail": "human record missing human_input_at_ms"})
            if record["human_hold_ms"] != 0:
                violations.append({"code": "INV-1", "seq": seq,
                                   "detail": f"human input held for {record['human_hold_ms']} ms (must be 0)"})
            if record["human_input_at_ms"] is not None:
                last_human_takeover = (seq, record["human_input_at_ms"], generation)
                preempted_seen = True
            continue

        # Agent record checks
        agent_modifiers[actor_id] = list(mods)

        # INV-2: Zero stale queued agent edits after human takeover
        if last_human_takeover is not None:
            _, takeover_ms, takeover_gen = last_human_takeover
            is_stale = generation < takeover_gen or record["dispatched_at_ms"] <= takeover_ms
            if is_stale:
                if mutated:
                    violations.append({"code": "INV-2", "seq": seq,
                                       "detail": f"stale agent {actor_id!r} mutated receiver after human takeover"})
                if verdict not in {"preempted_by_human", "refused_stale"}:
                    violations.append({"code": "INV-2", "seq": seq,
                                       "detail": f"stale agent {actor_id!r} has verdict {verdict!r} after takeover"})

        # INV-3: Zero stuck modifier or button state on preemption
        if verdict == "preempted_by_human":
            preempted_seen = True
            if mods:
                violations.append({"code": "INV-3", "seq": seq,
                                   "detail": f"agent {actor_id!r} retained modifiers {mods!r} on preemption"})

        # INV-4: Explicit sender-vs-receiver delta
        if mutated and not record["sender_confirmed"] and delta is None:
            violations.append({"code": "INV-4", "seq": seq,
                               "detail": "receiver mutated without sender confirmation and no sender_receiver_delta"})
        if (not mutated and record["sender_confirmed"] and verdict == "confirmed"
                and record["action"] in MUTATING_ACTIONS and delta is None):
            violations.append({"code": "INV-4", "seq": seq,
                               "detail": "confirmed mutating action had no receiver effect without sender_receiver_delta"})
        if verdict in {"preempted_by_human", "refused_stale"} and mutated:
            violations.append({"code": "INV-4", "seq": seq,
                               "detail": f"non-delivering verdict {verdict!r} mutated receiver text"})
        if verdict == "dispatched" and mutated:
            violations.append({"code": "INV-4", "seq": seq,
                               "detail": "dispatched-only verdict mutated receiver text"})

    # INV-3 post-check: no agent may still hold modifiers after a preemption/takeover boundary
    if preempted_seen:
        for actor_id, mods in sorted(agent_modifiers.items()):
            if mods:
                violations.append({"code": "INV-3", "seq": prev_seq,
                                   "detail": f"agent {actor_id!r} still holds modifiers {mods!r} after preemption"})

    return {
        "schema": SCHEMA,
        "records": len(records),
        "passed": len(violations) == 0,
        "violation_codes": sorted({v["code"] for v in violations}),
        "violations": violations,
    }


def load_jsonl(path):
    records = []
    for line_no, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            records.append(json.loads(stripped))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
    return records


def verify_file(path):
    return verify_trace(load_jsonl(path))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="path to JSONL trace file")
    args = parser.parse_args(argv)
    report = verify_file(args.trace)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
