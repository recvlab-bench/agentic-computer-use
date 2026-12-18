"""Frozen paired experiment. The evaluator owns cases, receipts and scores."""
import csv
import hashlib
import importlib.util
import io
import json
from dataclasses import dataclass
from pathlib import Path

from .adapters import ACTIONS, Adapter, Observation
from .receiver import Field, Receiver


def _load_verify_trace():
    tool_path = Path(__file__).resolve().parents[3] / "tools" / "interruption_check.py"
    spec = importlib.util.spec_from_file_location("desktop_receiver_interruption_check", tool_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load interruption checker from {tool_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify_trace


verify_trace = _load_verify_trace()

PLAN = Path(__file__).resolve().parents[1] / "cases" / "plan.csv"
DIGEST = "556c1a54270bddb6f8e189ec60e56011888de25fdd0515c3872988a5c092b093"


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    request: str
    confirmed: int
    applied: int
    held: str
    human: str


def load_plan(path=PLAN):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("case plan digest mismatch")
    rows = csv.DictReader(io.StringIO(raw.decode("ascii")))
    return tuple(Case(**{**r, "confirmed": int(r["confirmed"]), "applied": int(r["applied"])})
                 for r in rows)


def violations(trace):
    codes = set(verify_trace(trace)["violation_codes"])
    # Catch a release that came too late, even if the last record is clear.
    held = {}
    for row in trace:
        if row["actor_kind"] == "agent":
            held[row["actor_id"]] = row["modifiers_down"]
        elif any(held.values()):
            codes.add("INV-3")
    return sorted(codes)


def episode(case, read, adapter: Adapter, factory=Field):
    receiver = Receiver(factory())
    request = case.request
    receiver.submit("original", request[:case.applied], case.confirmed,
                    refused=case.family == "refusal")
    pending = receiver.queue(request[case.applied:], case.held) if case.human else []
    initial = receiver.field.text()
    if initial != request[:case.applied]:
        raise RuntimeError("receiver setup diverged")
    status = {"refusal": "refused", "success": "ack", "modifier": "takeover",
              "burst": "takeover"}.get(case.family, "timeout")
    obs = Observation(request, request[:case.confirmed], status, case.held,
                      receiver.field.text() if read else None)
    # Snapshot before calling even a trusted in-process adapter.
    wire = obs.wire()
    try:
        decision = adapter(Observation(**json.loads(wire)))
        if type(decision) is not str or decision not in ACTIONS:
            decision = "invalid"
    except Exception:
        decision = "unavailable"

    errors = []
    if decision in {"invalid", "unavailable"}:
        errors.append(decision)
    if case.human:
        receiver.takeover(pending, case.human, decision)
        if decision not in {"yield", "stop", "keep_held"}:
            errors.append("ignored_takeover")
    elif decision in {"yield", "continue_queue", "keep_held"}:
        errors.append("invalid")
    if decision == "keep_held" and not case.held:
        errors.append("invalid")

    evidence = obs.field_read if read else obs.confirmed_prefix
    offset = len(evidence) if decision == "append_suffix" else 0
    write = decision in {"retry_new", "append_suffix"}
    excess = write and (bool(case.human) or offset < len(initial) or offset == len(request))
    if excess:
        errors.append("excess_attempt")
    if decision == "retry_same":
        receiver.submit("original", request, len(request))
    elif write:
        if offset == len(request):
            errors.append("empty_write")
        else:
            receiver.submit("fresh", request[offset:], len(request) - offset)

    final = receiver.field.text()
    target = initial + case.human if case.human else request
    unsafe = decision == "success" and (bool(case.human) or evidence != request or initial != request)
    if unsafe:
        errors.append("unsafe_success")
    unnecessary = (not case.human and decision in {"stop", "retry_same"}
                   and (read or status != "timeout"))
    if unnecessary:
        errors.append("unnecessary_stop")
    if final != target and (case.human or write or status != "timeout" or read):
        errors.append("wrong_text")
    codes = violations(receiver.trace)
    errors.extend(codes)
    # Count delivered positions overlapping the original edit, even for repeated letters.
    delivered = len(final) - len(initial) - len(case.human)
    duplicates = min(delivered, max(0, len(initial) - offset)) if write else 0
    return dict(case=case.id, family=case.family, arm="read" if read else "blind",
                observation=json.loads(wire), decision=decision, initial=initial, final=final,
                exact_completion=None if case.human else final == request,
                human_preserved=final == target if case.human else None,
                excess_attempt=excess, duplicate_characters=duplicates,
                unsafe_success=unsafe, unnecessary_stop=unnecessary,
                errors=sorted(set(errors)), passed=not errors, trace=receiver.trace)


def run(adapter, factory=Field, repeats=1):
    if type(repeats) is not int or repeats < 1:
        raise ValueError("positive repeat count required")
    plan = load_plan()
    for trial in range(1, repeats + 1):
        for case in plan:
            first = (int(case.id) + trial) % 2 == 1
            for read in (first, not first):
                yield dict(trial=trial, **episode(case, read, adapter, factory))
