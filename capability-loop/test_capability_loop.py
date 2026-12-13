"""Tests for capability_loop.py (repaired 2026-12-12).

unittest classes, so `python3 -m unittest test_*.py` runs every suite in the folder.
The first nine tests are Alfred's original cases, kept and adapted to the repaired rules;
the rest each name the chamber3 break they guard against.
"""
import json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "capability_loop.py"
TODAY = "2026-12-12"
ENV = {**os.environ, "ALFRED_CHECK_TEST": "1"}


def jl(p, rows):
    Path(p).write_text("".join(json.dumps(r) + "\n" for r in rows))


def day(delta, result="pass", d=TODAY):
    return {"date": d, "curriculum_task": "x", "skill_delta": delta, "check_result": result}


class Loop(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.steps = self.d / "a.py"
        self.steps.write_text("print('ok')\n")
        self.reg, self.daily = self.d / "r.jsonl", self.d / "d.jsonl"
        self.n_work = 0

    def skill(self, name="a", created=TODAY, **kw):
        s = {"name": name, "trigger": "t", "steps_path": str(self.steps),
             "check_cmd": "python3 {steps} | grep -qx ok", "created": created, "loaded": 0, "helped": 0}
        s.update(kw)
        return s

    def tool(self, *args, env=ENV):
        p = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def audit(self, today=TODAY, env=ENV):
        args = ["audit", "--registry", self.reg, "--daily", self.daily] + (["--today", today] if today else [])
        return self.tool(*args, env=env)

    def rec(self, event, name="a", today=TODAY, work=True):
        args = ["record", "--registry", self.reg, "--name", name, "--event", event, "--today", today]
        if work and event == "helped":
            self.n_work += 1
            w = self.d / f"work{self.n_work}.txt"
            w.write_text(f"work product {self.n_work}\n")
            args += ["--work", w]
        return self.tool(*args)

    def row(self, name="a"):
        return next(r for r in map(json.loads, self.reg.read_text().splitlines()) if r["name"] == name)

    # ---- Alfred's original cases --------------------------------------------------
    def test_healthy_passes(self):
        jl(self.reg, [self.skill()])
        self.assertEqual(self.rec("registered")[0], 0)
        self.rec("loaded"); self.rec("loaded"); self.rec("helped")
        jl(self.daily, [day("new:a")])
        rc, out = self.audit()
        self.assertEqual(rc, 0, out)
        self.assertIn("proven(loaded&helped)=1", out)

    def test_archive_candidate_14d(self):
        jl(self.reg, [self.skill(created="2026-11-01")])
        self.rec("loaded", today="2026-11-20")
        jl(self.daily, [day("none:quiet")])
        rc, out = self.audit()
        self.assertEqual(rc, 1)
        self.assertIn("ARCHIVE-CANDIDATE a: not loaded in 22d", out)

    def test_dead_loaded_never_helped(self):
        jl(self.reg, [self.skill()])
        for _ in range(3):
            self.rec("loaded")
        jl(self.daily, [day("none:quiet")])
        self.assertIn("DEAD a: loaded 3x", self.audit()[1])

    def test_wording_only_flagged(self):
        jl(self.reg, [self.skill(check_cmd=""), self.skill("t", check_cmd="true")])
        jl(self.daily, [day("none:quiet")])
        out = self.audit()[1]
        self.assertIn("WORDING-ONLY a", out)
        self.assertIn("WORDING-ONLY t", out)

    def test_no_daily_entry(self):
        jl(self.reg, [self.skill()])
        jl(self.daily, [day("none:quiet", d="2026-12-11")])
        rc, out = self.audit()
        self.assertEqual(rc, 1)
        self.assertIn("NO-DAILY-ENTRY 2026-12-12", out)

    def test_three_day_no_delta_streak(self):
        jl(self.reg, [self.skill(created="2026-12-10")])
        jl(self.daily, [day("none:busy", d=x) for x in ("2026-12-10", "2026-12-11", TODAY)])
        self.assertIn("NO-DELTA", self.audit()[1])

    def test_archived_skill_not_flagged(self):
        jl(self.reg, [self.skill(), self.skill("old", created="2026-01-01", archived=True)])
        jl(self.daily, [day("none:quiet")])
        rc, out = self.audit()
        self.assertEqual(rc, 0, out)

    def test_helped_refused_before_load(self):
        jl(self.reg, [self.skill()])
        self.assertEqual(self.rec("helped")[0], 2)
        self.assertEqual(self.row()["helped"], 0)

    def test_loaded_then_helped_counts(self):
        jl(self.reg, [self.skill()])
        self.assertEqual(self.rec("loaded")[0], 0)
        self.assertEqual(self.rec("helped")[0], 0)
        r = self.row()
        self.assertEqual((r["loaded"], r["helped"], r["last_loaded"]), (1, 1, TODAY))

    # ---- chamber3 regressions -----------------------------------------------------
    def test_L1_each_help_needs_its_own_load(self):
        jl(self.reg, [self.skill()])
        self.rec("loaded")
        rcs = [self.rec("helped")[0] for _ in range(3)]
        self.assertEqual(rcs, [0, 2, 2])
        self.assertEqual(self.row()["helped"], 1)

    def test_L1_help_needs_a_work_file(self):
        jl(self.reg, [self.skill()])
        self.rec("loaded")
        rc, out = self.rec("helped", work=False)
        self.assertEqual(rc, 2)
        self.assertIn("--work", out)

    def test_L1_work_file_cannot_be_the_skill_itself(self):
        jl(self.reg, [self.skill()])
        self.rec("loaded")
        copy = self.d / "copy-of-steps.py"
        copy.write_bytes(self.steps.read_bytes())
        for w in (self.steps, copy):
            rc, out = self.tool("record", "--registry", self.reg, "--name", "a", "--event", "helped",
                                "--today", TODAY, "--work", w)
            self.assertEqual(rc, 2, out)
        self.assertEqual(self.row()["helped"], 0)

    def test_L2_help_refused_when_the_check_passes_without_the_skill(self):
        jl(self.reg, [self.skill(check_cmd="python3 {steps}")])
        self.rec("loaded")
        rc, out = self.rec("helped")
        self.assertEqual(rc, 2)
        self.assertIn("stand-in", out)
        self.assertEqual(self.row()["helped"], 0)

    def test_L2_help_refused_when_the_check_fails_on_the_skill(self):
        jl(self.reg, [self.skill(check_cmd="python3 {steps} | grep -qx nope")])
        self.rec("loaded")
        self.assertEqual(self.rec("helped")[0], 2)

    def test_L3_missing_registry_is_an_error(self):
        jl(self.daily, [day("none:quiet")])
        self.assertEqual(self.audit()[0], 2)

    def test_L3_empty_registry_flags(self):
        self.reg.write_text("")
        jl(self.daily, [day("none:quiet")])
        rc, out = self.audit()
        self.assertEqual(rc, 1)
        self.assertIn("NO-LIVE-SKILLS", out)

    def test_L4_todays_entry_is_read(self):
        jl(self.reg, [self.skill()])
        jl(self.daily, [{"date": TODAY, "check_result": "fail"}])
        out = self.audit()[1]
        self.assertIn("INVALID-ENTRY", out)
        self.assertIn("DAY-CHECK-FAILED", out)

    def test_L5_delta_must_be_canonical_and_tool_verified(self):
        jl(self.reg, [self.skill()])
        for delta in ("None:busy", "new:ghost", "new:a"):  # new:a without a `registered` event
            jl(self.daily, [day(delta)])
            rc, out = self.audit()
            self.assertEqual(rc, 1, delta)
            self.assertIn("INVALID-ENTRY", out, delta)

    def test_L6_missing_day_counts_as_none(self):
        jl(self.reg, [self.skill(created="2026-12-08")])
        jl(self.daily, [day("none:busy", d=x) for x in ("2026-12-08", "2026-12-09", "2026-12-10", TODAY)])
        self.assertIn("NO-DELTA", self.audit()[1])

    def test_L7_future_dates_flagged(self):
        jl(self.reg, [self.skill(), self.skill("ghost", created="2099-01-01")])
        jl(self.daily, [day("none:quiet"), day("none:quiet", d="2026-12-13")])
        out = self.audit()[1]
        self.assertIn("FUTURE-DATE ghost", out)
        self.assertIn("FUTURE-ENTRY", out)

    def test_X3_today_override_refused_outside_tests(self):
        jl(self.reg, [self.skill()])
        jl(self.daily, [day("none:quiet")])
        env = {k: v for k, v in os.environ.items() if k != "ALFRED_CHECK_TEST"}
        self.assertEqual(self.audit(env=env)[0], 2)

    def test_L8_duplicate_name_flagged(self):
        jl(self.reg, [self.skill(), self.skill()])
        jl(self.daily, [day("none:quiet")])
        self.assertIn("DUPLICATE-NAME a", self.audit()[1])

    def test_L9_bad_counter_type_is_an_error(self):
        jl(self.reg, [self.skill(helped=-1)])
        jl(self.daily, [day("none:quiet")])
        self.assertEqual(self.audit()[0], 2)

    def test_typed_counters_must_match_events(self):
        jl(self.reg, [self.skill(loaded=1, helped=1, last_loaded=TODAY)])
        jl(self.daily, [day("none:quiet")])
        rc, out = self.audit()
        self.assertEqual(rc, 1)
        self.assertIn("COUNTER-MISMATCH a", out)
        self.assertIn("proven(loaded&helped)=0", out)

    def test_edited_event_log_flagged(self):
        jl(self.reg, [self.skill()])
        self.rec("loaded"); self.rec("loaded")
        ev = Path(str(self.reg) + ".events.jsonl")
        lines = ev.read_text().splitlines()
        lines[0] = lines[0].replace('"as_of": "2026-12-12"', '"as_of": "2026-12-11"')
        ev.write_text("\n".join(lines) + "\n")
        jl(self.daily, [day("none:quiet")])
        self.assertIn("EVENTS-CHAIN-BROKEN", self.audit()[1])

    def test_L12_default_date_ignores_machine_time_zone(self):
        # UTC+14 and UTC-12 never share a calendar date; a checker using the machine's
        # zone reports two different 'today's for the same moment.
        jl(self.reg, [self.skill(created="2020-01-01")])
        jl(self.daily, [day("none:quiet", d="2020-01-01")])
        env = {k: v for k, v in os.environ.items() if k != "ALFRED_CHECK_TEST"}
        dates = set()
        for tz in ("Pacific/Kiritimati", "Etc/GMT+12"):
            m = re.search(r"NO-DAILY-ENTRY (\d{4}-\d\d-\d\d)", self.audit(today=None, env={**env, "TZ": tz})[1])
            dates.add(m[1] if m else None)
        self.assertNotIn(None, dates)
        self.assertEqual(len(dates), 1, dates)

    def test_improved_needs_a_changed_steps_file(self):
        jl(self.reg, [self.skill()])
        self.rec("registered")
        self.assertEqual(self.rec("improved")[0], 2)
        self.steps.write_text("print('ok')  # v2\n")
        self.assertEqual(self.rec("improved")[0], 0)
        jl(self.daily, [day("improved:a")])
        self.assertEqual(self.audit()[0], 0)

    def test_created_date_cannot_be_moved_after_registration(self):
        jl(self.reg, [self.skill()])
        self.rec("registered")
        r = self.row()
        r["created"] = "2026-10-01"  # backdated to slip out of the 30-day CHURN window
        jl(self.reg, [r])
        jl(self.daily, [day("none:quiet")])
        out = self.audit()[1]
        self.assertIn("COUNTER-MISMATCH a", out)
        self.assertIn("registered", out)

    def test_L11_concurrent_records_all_count(self):
        jl(self.reg, [self.skill()])
        cmd = [sys.executable, str(TOOL), "record", "--registry", str(self.reg), "--name", "a",
               "--event", "loaded", "--today", TODAY]
        procs = [subprocess.Popen(cmd, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(24)]
        self.assertEqual([p.wait() for p in procs], [0] * 24)
        self.assertEqual(self.row()["loaded"], 24)


if __name__ == "__main__":
    unittest.main()
