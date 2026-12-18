# SPDX-License-Identifier: GPL-2.0-or-later
"""Unit tests and negative controls for the human interruption and rapid-burst contract."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import interruption_check as ic


def _rec(**overrides):
    base = {
        "schema": ic.SCHEMA,
        "seq": 1,
        "actor_id": "agent-1",
        "actor_kind": "agent",
        "generation": 1,
        "action": "type",
        "dispatched_at_ms": 10,
        "human_input_at_ms": None,
        "human_hold_ms": 0,
        "receiver_text_before": "",
        "receiver_text_after": "",
        "sender_confirmed": True,
        "modifiers_down": [],
        "verdict": "received",
        "sender_receiver_delta": None,
    }
    base.update(overrides)
    return base


def _passing_preemption_trace():
    return [
        _rec(seq=1, dispatched_at_ms=10, action="key_down", modifiers_down=["Shift"],
             receiver_text_before="", receiver_text_after="", verdict="received"),
        _rec(seq=2, dispatched_at_ms=15, action="type", modifiers_down=["Shift"],
             receiver_text_before="", receiver_text_after="A", verdict="received"),
        _rec(seq=3, dispatched_at_ms=20, action="type", modifiers_down=["Shift"],
             receiver_text_before="A", receiver_text_after="AB",
             sender_confirmed=False, verdict="received",
             sender_receiver_delta="unconfirmed_edit"),
        _rec(seq=4, actor_id="human", actor_kind="human", generation=2,
             action="human_input", dispatched_at_ms=25, human_input_at_ms=25,
             human_hold_ms=0, receiver_text_before="AB", receiver_text_after="ABx",
             sender_confirmed=True, modifiers_down=[], verdict="received"),
        _rec(seq=5, actor_id="agent-1", actor_kind="agent", generation=1,
             action="modifier_release", dispatched_at_ms=22,
             receiver_text_before="ABx", receiver_text_after="ABx",
             sender_confirmed=False, modifiers_down=[], verdict="preempted_by_human"),
        _rec(seq=6, actor_id="agent-1", actor_kind="agent", generation=1,
             action="type", dispatched_at_ms=24,
             receiver_text_before="ABx", receiver_text_after="ABx",
             sender_confirmed=False, modifiers_down=[], verdict="refused_stale"),
    ]


class InterruptionContractTests(unittest.TestCase):
    def test_passing_preemption_trace(self):
        report = ic.verify_trace(_passing_preemption_trace())
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["records"], 6)
        self.assertEqual(report["violation_codes"], [])

    def test_negative_control_stale_edit_after_human_takeover(self):
        """INV-2 / INV-5: driver ignores preemption and delivers a queued edit."""
        trace = _passing_preemption_trace()
        trace[5] = _rec(
            seq=6, actor_id="agent-1", actor_kind="agent", generation=1,
            action="type", dispatched_at_ms=24,
            receiver_text_before="ABx", receiver_text_after="ABxC",
            sender_confirmed=True, modifiers_down=[], verdict="received",
        )
        report = ic.verify_trace(trace)
        self.assertFalse(report["passed"])
        self.assertIn("INV-2", report["violation_codes"])

    def test_negative_control_stuck_modifier_on_preemption(self):
        """INV-3 / INV-5: driver leaves Shift held across preemption boundary."""
        trace = _passing_preemption_trace()
        trace[4] = _rec(
            seq=5, actor_id="agent-1", actor_kind="agent", generation=1,
            action="type", dispatched_at_ms=22,
            receiver_text_before="ABx", receiver_text_after="ABx",
            sender_confirmed=False, modifiers_down=["Shift"], verdict="preempted_by_human",
        )
        trace[5] = _rec(
            seq=6, actor_id="agent-1", actor_kind="agent", generation=1,
            action="type", dispatched_at_ms=24,
            receiver_text_before="ABx", receiver_text_after="ABx",
            sender_confirmed=False, modifiers_down=["Shift"], verdict="refused_stale",
        )
        report = ic.verify_trace(trace)
        self.assertFalse(report["passed"])
        self.assertIn("INV-3", report["violation_codes"])

    def test_negative_control_hidden_unconfirmed_edit(self):
        """INV-4 / INV-5: receiver mutates without confirmation and hides the delta."""
        trace = _passing_preemption_trace()
        trace[2] = _rec(
            seq=3, dispatched_at_ms=20, action="type", modifiers_down=["Shift"],
            receiver_text_before="A", receiver_text_after="AB",
            sender_confirmed=False, verdict="received",
            sender_receiver_delta=None,
        )
        report = ic.verify_trace(trace)
        self.assertFalse(report["passed"])
        self.assertIn("INV-4", report["violation_codes"])

    def test_negative_control_human_input_hold(self):
        """INV-1 / INV-5: human takeover input is held > 0 ms behind agent burst."""
        trace = _passing_preemption_trace()
        trace[3] = _rec(
            seq=4, actor_id="human", actor_kind="human", generation=2,
            action="human_input", dispatched_at_ms=25, human_input_at_ms=25,
            human_hold_ms=12, receiver_text_before="AB", receiver_text_after="ABx",
            sender_confirmed=True, modifiers_down=[], verdict="received",
        )
        report = ic.verify_trace(trace)
        self.assertFalse(report["passed"])
        self.assertIn("INV-1", report["violation_codes"])

    def test_cli_exit_codes_for_jsonl_files(self):
        root = Path(__file__).resolve().parents[1]
        script = root / "tools/interruption_check.py"
        with tempfile.TemporaryDirectory() as work:
            good_path = Path(work) / "pass.jsonl"
            good_path.write_text(
                "\n".join(json.dumps(r) for r in _passing_preemption_trace()) + "\n",
                encoding="utf-8",
            )
            bad_trace = _passing_preemption_trace()
            bad_trace[5]["receiver_text_after"] = "ABxZ"
            bad_path = Path(work) / "fail.jsonl"
            bad_path.write_text(
                "\n".join(json.dumps(r) for r in bad_trace) + "\n",
                encoding="utf-8",
            )

            ok = subprocess.run([sys.executable, "-B", str(script), str(good_path)],
                                text=True, capture_output=True, check=False)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertTrue(json.loads(ok.stdout)["passed"])

            fail = subprocess.run([sys.executable, "-B", str(script), str(bad_path)],
                                  text=True, capture_output=True, check=False)
            self.assertEqual(fail.returncode, 1, fail.stderr)
            payload = json.loads(fail.stdout)
            self.assertFalse(payload["passed"])
            self.assertIn("INV-2", payload["violation_codes"])


if __name__ == "__main__":
    unittest.main()
