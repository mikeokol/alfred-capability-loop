import hashlib, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).parent
SCRIPT = HERE / "capability_check.py"
LOOP = HERE.parent / "capability-loop" / "capability_loop.py"
DAY = "2026-12-12"

class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.ledger = self.d / "receipts.jsonl"
        self.register = self.d / "REG.md"; self.register.write_text(f"entry {DAY}\n")
        self.skills = self.d / "skills"
        for n in ("a", "b"):
            (self.skills / n).mkdir(parents=True)
            (self.skills / n / "SKILL.md").write_text("- loaded: 1\n- helped: 1\n")
        self.ev = self.d / "ev.py"; self.ev.write_text("x=1\n")
        # Isolated HOME: production --daily/--registry defaults must not leak in.
        self.env = dict(os.environ, ALFRED_CHECK_TEST="1", HOME=str(self.d / "home"))
    def run_cli(self, *args, env=None):
        r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                           capture_output=True, text=True, env=env or self.env)
        return r.returncode, r.stdout + r.stderr
    def run_check(self, day=DAY, extra=(), env=None):
        return self.run_cli("--ledger", self.ledger, "--register", self.register,
                            "--skills-dir", self.skills, "--date", day, *extra, env=env)
    def write(self, obj):
        rows = obj if isinstance(obj, list) else [obj]
        self.ledger.write_text("".join(json.dumps(r) + "\n" for r in rows))
    def new_receipt(self, day=DAY, ev=None, **kw):
        r = {"date": day, "kind": "new", "capability": "x",
             "evidence_path": str(ev or self.ev)}
        r.update(kw); return r
    def none_receipt(self, day=DAY, **kw):
        r = {"date": day, "kind": "none", "searched": ["GitHub", "HN", "papers"],
             "reason": "nothing adoptable"}
        r.update(kw); return r

    # --- original behaviour ---
    def test_new_pass(self):
        self.write(self.new_receipt()); self.assertEqual(self.run_check()[0], 0)
    def test_missing_receipt_flags(self):
        self.assertEqual(self.run_check()[0], 1)
    def test_new_without_evidence_flags(self):
        self.write(self.new_receipt(ev="/nonexistent"))
        self.assertEqual(self.run_check()[0], 1)
    def test_none_with_search_passes(self):
        self.write(self.none_receipt()); self.assertEqual(self.run_check()[0], 0)
    def test_none_without_search_flags(self):
        self.write(self.none_receipt(searched=["GitHub"]))
        self.assertEqual(self.run_check()[0], 1)
    def test_stale_register_flags(self):
        self.register.write_text("entry 2026-12-01\n")
        self.write(self.new_receipt())
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("STALE", out)
    def test_counter_decay_flags(self):
        (self.skills / "b" / "SKILL.md").write_text("no counters\n")
        (self.skills / "c").mkdir(); (self.skills / "c" / "SKILL.md").write_text("none\n")
        self.write(self.new_receipt())
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("COUNTERS", out)
    def test_bad_ledger_exit2(self):
        self.ledger.write_text("not json\n")
        self.assertEqual(self.run_check()[0], 2)

    # --- C1: evidence must be a real, non-self, non-reused file ---
    def test_c1_dir_ledger_checker_evidence_flag(self):
        for ev in ("~", ".", str(self.ledger), str(SCRIPT)):
            self.write(self.new_receipt(ev=ev))
            rc, out = self.run_check()
            self.assertEqual(rc, 1, f"{ev}: {out}")
    def test_c1_record_new_refuses_bad_evidence_and_stores_sha(self):
        for ev in ("~", ".", str(self.ledger), str(SCRIPT), "/nonexistent/x.py"):
            rc, out = self.run_cli("--ledger", self.ledger, "--date", DAY, "record-new",
                                   "--capability", "x", "--evidence-path", ev)
            self.assertEqual(rc, 2, f"{ev}: {out}")
        rc, out = self.run_cli("--ledger", self.ledger, "--date", DAY, "record-new",
                               "--capability", "x", "--evidence-path", self.ev)
        self.assertEqual(rc, 0, out)
        row = json.loads(self.ledger.read_text())
        self.assertEqual(row["evidence_sha256"],
                         hashlib.sha256(self.ev.read_bytes()).hexdigest())
        self.assertEqual(self.run_check()[0], 0)
        # tampered evidence after recording flags
        self.ev.write_text("x=2\n")
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("sha256", out)
    def test_c1_evidence_reuse_across_days(self):
        self.write([self.new_receipt("2026-12-11"), self.new_receipt(DAY)])
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("reused", out)
        self.ledger.unlink()
        self.run_cli("--ledger", self.ledger, "--date", "2026-12-11", "record-new",
                     "--capability", "x", "--evidence-path", self.ev)
        rc, _ = self.run_cli("--ledger", self.ledger, "--date", DAY, "record-new",
                             "--capability", "x", "--evidence-path", self.ev)
        self.assertEqual(rc, 2)

    # --- C2: none needs >=3 distinct sources, streak limit ---
    def test_c2_none_distinct_sources_and_type(self):
        self.write(self.none_receipt(searched=["HN", "HN", "HN"]))
        self.assertEqual(self.run_check()[0], 1)
        self.write(self.none_receipt(searched="abc"))
        self.assertEqual(self.run_check()[0], 1)
        rc, _ = self.run_cli("--ledger", self.d / "l2.jsonl", "--date", DAY, "record-none",
                             "--searched", "HN,HN,HN", "--reason", "x")
        self.assertEqual(rc, 2)
    def test_c2_none_streak_flags_and_refuses(self):
        self.write([self.none_receipt(d) for d in ("2026-12-10", "2026-12-11", DAY)])
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("NONE STREAK", out)
        self.write([self.none_receipt(d) for d in ("2026-12-10", "2026-12-11")])
        rc, _ = self.run_cli("--ledger", self.ledger, "--date", DAY, "record-none",
                             "--searched", "a,b,c", "--reason", "x")
        self.assertEqual(rc, 2)

    # --- C3/X3: future receipts and production --date ---
    def test_c3_future_receipt_flags(self):
        self.write([self.new_receipt(), self.none_receipt("2026-12-20")])
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("FUTURE", out)
    def test_x3_date_override_needs_test_env(self):
        self.write(self.new_receipt())
        env = dict(os.environ, HOME=str(self.d / "home")); env.pop("ALFRED_CHECK_TEST", None)
        rc, out = self.run_check(env=env)
        self.assertEqual(rc, 2); self.assertIn("test-only", out)
        rc, _ = self.run_cli("--ledger", self.d / "l3.jsonl", "--date", "2027-01-01",
                             "record-none", "--searched", "a,b,c", "--reason", "x", env=env)
        self.assertEqual(rc, 2)

    # --- C4/C5: structured register dates only ---
    def test_c4_prose_dates_do_not_refresh_register(self):
        self.write(self.new_receipt())
        for txt in ("entry 2026-11-01\nrevisit 2099-01-01\n",
                    "entry 2026-11-01\ntouched 2026-12-12, no finds\n",
                    "## Run note — 2026-11-01 ET\nrevisit 2026-12-12\n"):
            self.register.write_text(txt)
            self.assertEqual(self.run_check()[0], 1, txt)
        self.register.write_text("## Run note — 2026-12-12 ~19:53 ET (wave)\n"
                                 "### G-1 · x\n- **First-seen:** 2026-12-12 run\n")
        self.assertEqual(self.run_check()[0], 0)
        self.register.write_text("entry 2026-12-12\nentry 2099-01-01\n")
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("future", out)
    def test_c5_impossible_register_date_no_crash(self):
        self.write(self.new_receipt())
        self.register.write_text("entry 2026-02-30\n")
        rc, out = self.run_check()
        self.assertEqual(rc, 1); self.assertNotIn("Traceback", out)

    # --- C6/C7: skills dir and counter format ---
    def test_c6_missing_or_empty_skills_dir_flags(self):
        self.write(self.new_receipt())
        rc, _ = self.run_cli("--ledger", self.ledger, "--register", self.register,
                             "--skills-dir", self.d / "nope", "--date", DAY)
        self.assertEqual(rc, 1)
        empty = self.d / "empty"; empty.mkdir()
        rc, _ = self.run_cli("--ledger", self.ledger, "--register", self.register,
                             "--skills-dir", empty, "--date", DAY)
        self.assertEqual(rc, 1)
    def test_c7_comment_and_prose_counters_do_not_count(self):
        self.write(self.new_receipt())
        (self.skills / "a" / "SKILL.md").write_text("<!-- loaded: 0 -->\n<!-- helped: 0 -->\n")
        (self.skills / "b" / "SKILL.md").write_text("This skill was never loaded: 0 times.\n")
        rc, out = self.run_check()
        self.assertEqual(rc, 1); self.assertIn("with_counters=0", out)
        (self.skills / "a" / "SKILL.md").write_text("- loaded: 3\n")  # helped missing
        (self.skills / "b" / "SKILL.md").write_text("- loaded: 3\n")
        self.assertEqual(self.run_check()[0], 1)

    # --- C8: thresholds cannot loosen ---
    def test_c8_threshold_loosening_clamped_and_flagged(self):
        self.write(self.new_receipt())
        self.register.write_text("entry 2020-01-01\n")
        for n in ("a", "b"):
            (self.skills / n / "SKILL.md").write_text("no counters\n")
        rc, out = self.run_check(extra=("--max-register-age-days", "100000",
                                        "--min-counter-frac", "0"))
        self.assertEqual(rc, 1); self.assertIn("LOOSENING IGNORED", out)
        # tightening still works
        self.register.write_text("entry 2026-12-11\n")
        for n in ("a", "b"):
            (self.skills / n / "SKILL.md").write_text("- loaded: 1\n- helped: 1\n")
        self.assertEqual(self.run_check(extra=("--max-register-age-days", "0"))[0], 1)

    # --- C9: non-object ledger line ---
    def test_c9_non_object_ledger_line_exit2_no_traceback(self):
        self.ledger.write_text("[]\n")
        rc, out = self.run_check()
        self.assertEqual(rc, 2); self.assertNotIn("Traceback", out)

    # --- C10: cross-ledger disagreement, both routes ---
    def test_c10_check_daily_registry_cross_check(self):
        self.write(self.new_receipt())
        daily = self.d / "daily.jsonl"
        daily.write_text(json.dumps({"date": DAY, "curriculum_task": "x",
                                     "skill_delta": "none:busy", "check_result": "pass"}) + "\n")
        rc, out = self.run_check(extra=("--daily", daily))
        self.assertEqual(rc, 1); self.assertIn("DISAGREEMENT", out)
        daily.write_text(json.dumps({"date": DAY, "curriculum_task": "x",
                                     "skill_delta": "new:a", "check_result": "pass"}) + "\n")
        self.assertEqual(self.run_check(extra=("--daily", daily))[0], 0)
        registry = self.d / "registry.jsonl"
        registry.write_text(json.dumps({"name": "a", "loaded": 0, "helped": 0}) + "\n")
        rc, out = self.run_check(extra=("--registry", registry))
        self.assertEqual(rc, 1); self.assertIn("COUNTER DISAGREEMENT", out)
    @unittest.skipUnless(LOOP.exists(), "capability_loop.py not beside capability-receipt")
    def test_c10_loop_audit_receipts_cross_check(self):
        steps = self.d / "a.py"; steps.write_text("print('ok')\n")
        reg, daily = self.d / "reg.jsonl", self.d / "daily.jsonl"
        reg.write_text(json.dumps({"name": "a", "trigger": "t", "steps_path": str(steps),
                                   "check_cmd": "python3 {steps} | grep -qx ok",
                                   "created": DAY, "loaded": 0, "helped": 0}) + "\n")
        daily.write_text(json.dumps({"date": DAY, "curriculum_task": "x",
                                     "skill_delta": "none:busy", "check_result": "pass"}) + "\n")
        self.write(self.new_receipt())
        def audit(*extra):
            r = subprocess.run([sys.executable, str(LOOP), "audit", "--registry", reg,
                                "--daily", daily, "--today", DAY, *extra],
                               capture_output=True, text=True, env=self.env)
            return r.returncode, r.stdout + r.stderr
        self.assertEqual(audit()[0], 0)  # without --receipts the disagreement is invisible
        rc, out = audit("--receipts", self.ledger)
        self.assertEqual(rc, 1); self.assertIn("RECEIPT-DISAGREE", out)

if __name__ == "__main__":
    unittest.main()
