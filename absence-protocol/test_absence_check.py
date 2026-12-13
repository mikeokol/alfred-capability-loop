"""Tests for absence_check.py (repaired 2026-12-12).

unittest classes, so `python3 -m unittest test_*.py` runs every suite in the folder.
The first six tests are Alfred's original cases; test 5 changes meaning on purpose: old
decisions that were never resolved now count. The rest each name the chamber3 break
they guard against.
"""
import hashlib, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "absence_check.py"
NOW = "2026-12-12T19:49:00-05:00"
ENV = {**os.environ, "ALFRED_CHECK_TEST": "1"}
SHA = hashlib.sha256(b"Mike's message").hexdigest()


class Absence(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.sp, self.lp = self.d / "state.json", self.d / "decisions.jsonl"
        self.lp.write_text("")

    def state(self, when, evidence=True):
        s = {"last_mike_response": when}
        if evidence:
            s["evidence"] = {"source": "test", "message_sha256": SHA}
        self.sp.write_text(json.dumps(s))

    def log(self, rows):
        self.lp.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def tool(self, *args, env=ENV):
        p = subprocess.run([sys.executable, str(TOOL), "--state", str(self.sp), "--log", str(self.lp),
                            *map(str, args)], capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def check(self, now=NOW, env=ENV):
        return self.tool("--now", now, "check", env=env)

    # ---- Alfred's original cases --------------------------------------------------
    def test_1_normal_mode(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"ts": "2026-12-11T10:00:00-05:00", "decision": "a"}] * 2)
        rc, out = self.check()
        self.assertEqual(rc, 0, out)
        self.assertIn("NORMAL MODE", out)

    def test_2_absence_mode(self):
        self.state("2026-12-05T19:49:00-05:00")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        for s in ("ABSENCE MODE", "probable outcome", "ONE consolidated list", "Parallax"):
            self.assertIn(s, out)

    def test_3_48h_boundary(self):
        self.state("2026-12-10T19:49:00-05:00")
        self.assertEqual(self.check()[0], 1)
        self.state("2026-12-10T19:55:00-05:00")
        self.assertEqual(self.check()[0], 0)

    def test_4_pile_of_six_flags(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"ts": "2026-12-10T10:00:00-05:00", "decision": str(i)} for i in range(6)])
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("DECISION-PILE FLAG: 6 open", out)
        self.assertIn("NORMAL MODE", out)

    def test_5_old_decisions_count_until_resolved(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"ts": "2026-12-01T10:00:00-05:00", "decision": str(i)} for i in range(9)])
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("9 open", out)
        ids = [l.split("\t")[0] for l in self.tool("--now", NOW, "list-open")[1].splitlines()]
        self.assertEqual(len(ids), 9)
        for i in ids:
            self.assertEqual(self.tool("--now", NOW, "resolve-decision", i, "--how", "assumed",
                                       "--note", "assumed yes; falsifier: Mike says no")[0], 0)
        rc, out = self.check()
        self.assertEqual(rc, 0, out)

    def test_6_missing_state_exit_2(self):
        self.sp = self.d / "nope.json"
        rc, out = self.check()
        self.assertEqual(rc, 2)
        self.assertIn("ERROR", out)

    # ---- chamber3 regressions -----------------------------------------------------
    def test_A3_future_last_response_is_an_error(self):
        self.state("2099-01-01T00:00:00+00:00")
        self.assertEqual(self.check()[0], 2)

    def test_A3_future_decision_is_an_error(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"ts": "2099-01-01T00:00:00+00:00", "decision": "x"}])
        self.assertEqual(self.check()[0], 2)

    def test_A4_bare_record_response_refused(self):
        self.state("2026-12-05T19:49:00-05:00")
        before = self.sp.read_text()
        self.assertEqual(self.tool("--now", NOW, "record-response")[0], 2)
        self.assertEqual(self.sp.read_text(), before)

    def test_A4_record_response_uses_mikes_message_time(self):
        self.state("2026-12-05T19:49:00-05:00")
        rc, _ = self.tool("--now", NOW, "record-response", "--source", "imessage",
                          "--message-ts", "2026-12-11T13:49:00-05:00", "--sha256", SHA)
        self.assertEqual(rc, 0)
        self.assertIn("silence_hours=30.0", self.check()[1])

    def test_A4_record_response_refuses_a_future_message(self):
        self.state("2026-12-05T19:49:00-05:00")
        rc, _ = self.tool("--now", NOW, "record-response", "--source", "imessage",
                          "--message-ts", "2026-12-13T19:49:00-05:00", "--sha256", SHA)
        self.assertEqual(rc, 2)

    def test_A4_unevidenced_state_flags(self):
        self.state("2026-12-12T18:49:00-05:00", evidence=False)
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("RESPONSE-UNEVIDENCED", out)

    def test_A2_lists_are_refused_and_counted(self):
        self.state("2026-12-12T18:49:00-05:00")
        rc, _ = self.tool("--now", NOW, "record-decision", "1) a 2) b 3) c")
        self.assertEqual(rc, 2)
        self.log([{"ts": "2026-12-12T10:00:00-05:00", "decision": "1) a\n2) b\n3) c\n4) d\n5) e\n6) f"}])
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("6 open", out)

    def test_parked_decisions_reopen_on_their_date(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"id": "d-1", "ts": "2026-12-12T10:00:00-05:00", "decision": str(i)} for i in range(1)] +
                 [{"id": f"d-{i}", "ts": "2026-12-12T10:00:00-05:00", "decision": str(i)} for i in range(2, 7)])
        self.assertEqual(self.tool("--now", NOW, "resolve-decision", "d-1", "--how", "parked",
                                   "--until", "2026-12-20T09:00:00-05:00")[0], 0)
        self.assertEqual(self.check()[0], 0)
        self.assertIn("6 open", self.check(now="2026-12-20T10:00:00-05:00")[1])

    def test_parking_is_capped_at_30_days(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"id": f"d-{i}", "ts": "2026-12-12T10:00:00-05:00", "decision": str(i)} for i in range(6)])
        rc, _ = self.tool("--now", NOW, "resolve-decision", "d-0", "--how", "parked",
                          "--until", "2099-01-01T00:00:00+00:00")
        self.assertEqual(rc, 2)
        with open(self.lp, "a") as f:  # the same park, hand-written into the log
            f.write(json.dumps({"id": "d-0", "ts": NOW, "resolved": "parked", "until": "2099-01-01T00:00:00+00:00"}) + "\n")
        rc, out = self.check()
        self.assertEqual(rc, 1)
        self.assertIn("6 open", out)

    def test_resolution_needs_its_evidence(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.log([{"id": "d-1", "ts": "2026-12-12T10:00:00-05:00", "decision": "x"}])
        self.assertEqual(self.tool("--now", NOW, "resolve-decision", "d-1", "--how", "mike")[0], 2)
        self.assertEqual(self.tool("--now", NOW, "resolve-decision", "d-1", "--how", "assumed")[0], 2)
        self.assertEqual(self.tool("--now", NOW, "resolve-decision", "d-1", "--how", "mike", "--sha256", SHA)[0], 0)

    def test_A5_missing_log_is_an_error(self):
        self.state("2026-12-12T18:49:00-05:00")
        self.lp = self.d / "nope.jsonl"
        self.assertEqual(self.check()[0], 2)

    def test_X3_now_override_refused_outside_tests(self):
        self.state("2026-12-12T18:49:00-05:00")
        env = {k: v for k, v in os.environ.items() if k != "ALFRED_CHECK_TEST"}
        self.assertEqual(self.check(env=env)[0], 2)


if __name__ == "__main__":
    unittest.main()
