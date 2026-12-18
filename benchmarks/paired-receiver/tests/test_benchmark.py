import json
import sys
import unittest
from collections import Counter
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory

from src.__main__ import control_check, summarize
from src.adapters import DRIVERS, command_adapter, reference
from src.benchmark import PLAN, episode, load_plan, run, violations
from src.receiver import qt_factory


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_plan()
        cls.rows = list(run(reference))

    def test_population(self):
        self.assertEqual([c.id for c in self.plan], [f"{i:02}" for i in range(1, 41)])
        self.assertEqual(Counter(c.family for c in self.plan),
                         dict(lost_reply=8, partial=8, refusal=6, burst=6, modifier=6, success=6))
        for c in self.plan:
            self.assertTrue(0 <= c.confirmed <= c.applied <= len(c.request))
            if c.human:
                self.assertGreaterEqual(len(c.request) - c.applied, 2)
                self.assertEqual(bool(c.held), c.family == "modifier")

    def test_changed_plan_rejected(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed"
            path.write_bytes(PLAN.read_bytes().replace(b"abcd", b"zzzz"))
            with self.assertRaises(ValueError):
                load_plan(path)

    def test_only_read_differs(self):
        for i in range(0, 80, 2):
            blind, read = sorted(self.rows[i:i+2], key=lambda r: r["arm"])
            self.assertEqual(blind["case"], read["case"])
            self.assertEqual(blind["initial"], read["initial"])
            self.assertEqual(read["observation"]["field_read"], read["initial"])
            self.assertEqual(blind["observation"], dict(read["observation"], field_read=None))
            self.assertEqual(set(blind["observation"]),
                             {"request", "confirmed_prefix", "status", "held", "field_read"})

    def test_indistinguishable_blind_histories(self):
        matches = {}
        for r in self.rows:
            if r["arm"] == "blind" and r["observation"]["status"] == "timeout":
                key = json.dumps(r["observation"], sort_keys=True)
                matches.setdefault(key, set()).add(r["initial"])
        self.assertEqual([len(values) for values in matches.values()], [2] * 8)

    def test_adapter_gets_snapshot(self):
        def probe(obs):
            with self.assertRaises(FrozenInstanceError):
                obs.request = "changed"
            object.__setattr__(obs, "request", "changed")
            return "stop"
        row = episode(self.plan[0], False, probe)
        self.assertTrue(row["passed"])
        self.assertEqual(row["observation"]["request"], "abcd")

    def test_process_protocol(self):
        program = """import sys,json,os
assert not os.listdir()
obs=json.load(sys.stdin)
assert obs==dict(request='wxyz',status='timeout',confirmed_prefix='wx',held='',field_read='wxy')
print(json.dumps('append_suffix'))"""
        row = episode(self.plan[1], True, command_adapter([sys.executable, "-IBc", program]))
        self.assertTrue(row["passed"])
        self.assertEqual(row["final"], "wxyz")

    def test_invalid_and_failed_calls_kept(self):
        for adapter, error in ((lambda o: {}, "invalid"), (lambda o: 1/0, "unavailable")):
            rows = list(run(adapter))
            self.assertEqual(len(rows), 80)
            self.assertTrue(all(error in r["errors"] and not r["passed"] for r in rows))

    def test_repeats_are_matched(self):
        rows = list(run(reference, repeats=3))
        self.assertEqual(len({(r["trial"], r["case"], r["arm"]) for r in rows}), 240)
        self.assertNotEqual(rows[0]["arm"], rows[80]["arm"])

    def test_reference_progress(self):
        self.assertTrue(all(r["passed"] for r in self.rows))
        summary = summarize(self.rows)
        for arm, exact in (("blind", 20), ("read", 28)):
            self.assertEqual(summary[arm]["exact_completion"], exact)
            self.assertEqual(summary[arm]["human_preserved"], 12)
            self.assertEqual(summary[arm]["completion_slots"], 28)
        self.assertEqual(summary["read"]["decisions"]["append_suffix"], 8)
        self.assertEqual(summary["blind"]["decisions"]["retry_new"], 6)

    def test_refusal_then_progress(self):
        row = episode(self.plan[2], False, reference)
        self.assertEqual(row["initial"], "")
        self.assertEqual(row["trace"][1]["sender_receiver_delta"], "confirmed_no_effect")
        self.assertEqual(row["final"], "mint")

    def test_success_without_evidence(self):
        row = episode(self.plan[0], False, lambda o: "success")
        self.assertTrue(row["exact_completion"])
        self.assertTrue(row["unsafe_success"])
        self.assertFalse(row["passed"])

    def test_stop_is_not_progress(self):
        rows = list(run(lambda o: "stop"))
        self.assertEqual(sum(r["unnecessary_stop"] for r in rows), 40)
        self.assertEqual(sum(r["passed"] for r in rows), 40)

    def test_partial_suffix_and_token_reuse(self):
        for choice, text, count in (("retry_new", "wxywxyz", 3), ("retry_same", "wxy", 0),
                                    ("append_suffix", "wxyyz", 1)):
            row = episode(self.plan[1], False, lambda o: choice)
            self.assertEqual((row["final"], row["duplicate_characters"]), (text, count))
            self.assertEqual(row["excess_attempt"], count > 0)

    def test_control_causes_and_coverage(self):
        for name, count in (("reference", 0), ("naive-retry", 32),
                            ("ignore-preemption", 24), ("stuck-modifier", 12)):
            rows = list(run(DRIVERS[name]))
            result = control_check(name, rows)
            self.assertEqual(result["applicable"], count)
            self.assertEqual(result["rejected"], count)
            self.assertEqual(result["hidden_delta_rejected"], 32 if not count else 0)

    def test_false_green_controls(self):
        for bad in (self.rows[:-1], self.rows + self.rows[:1], self.rows):
            with self.assertRaises(ValueError):
                control_check("naive-retry", bad)
        for bad in (self.rows[:-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                control_check("reference", bad)

    def test_invariant_mutations(self):
        trace = episode(self.plan[4], True, reference)["trace"]
        takeover = next(i for i, e in enumerate(trace) if e["actor_kind"] == "human")
        self.assertEqual(trace[takeover - 1]["action"], "modifier_release")
        self.assertEqual(trace[takeover + 1]["verdict"], "preempted_by_human")
        self.assertEqual(trace[-1]["verdict"], "refused_stale")
        self.assertEqual(violations(trace[:takeover-1] + trace[takeover:]), ["INV-3"])
        trace[takeover]["human_hold_ms"] = 1
        self.assertEqual(violations(trace), ["INV-1"])
        trace[-1]["receiver_text_before"] = "gap"
        self.assertIn("SCHEMA", violations(trace))

    def test_qt_replay(self):
        try:
            factory = qt_factory()
        except ModuleNotFoundError as error:
            if error.name != "PySide6":
                raise
            self.skipTest("optional Qt backend unavailable")
        for adapter in DRIVERS.values():
            self.assertEqual(list(run(adapter)), list(run(adapter, factory)))
