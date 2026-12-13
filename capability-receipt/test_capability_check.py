import json, subprocess, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).parent
SCRIPT = HERE / "capability_check.py"
class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.ledger = self.d / "receipts.jsonl"
        self.register = self.d / "REG.md"; self.register.write_text("entry 2026-12-12\n")
        self.skills = self.d / "skills"
        for n in ("a", "b"):
            (self.skills / n).mkdir(parents=True)
            (self.skills / n / "SKILL.md").write_text("- loaded: 1\n- helped: 1\n")
        self.ev = self.d / "ev.py"; self.ev.write_text("x=1\n")
    def run_check(self, day="2026-12-12"):
        r = subprocess.run([sys.executable, str(SCRIPT), "--ledger", str(self.ledger),
            "--register", str(self.register), "--skills-dir", str(self.skills), "--date", day],
            capture_output=True, text=True)
        return r.returncode, r.stdout
    def write(self, obj): self.ledger.write_text(json.dumps(obj) + "\n")
    def test_new_pass(self):
        self.write({"date":"2026-12-12","kind":"new","capability":"x","evidence_path":str(self.ev)})
        self.assertEqual(self.run_check()[0], 0)
    def test_missing_receipt_flags(self):
        self.assertEqual(self.run_check()[0], 1)
    def test_new_without_evidence_flags(self):
        self.write({"date":"2026-12-12","kind":"new","capability":"x","evidence_path":"/nonexistent"})
        self.assertEqual(self.run_check()[0], 1)
    def test_none_with_search_passes(self):
        self.write({"date":"2026-12-12","kind":"none","searched":["GitHub","HN","papers"],"reason":"nothing adoptable"})
        self.assertEqual(self.run_check()[0], 0)
    def test_none_without_search_flags(self):
        self.write({"date":"2026-12-12","kind":"none","searched":["GitHub"],"reason":"x"})
        self.assertEqual(self.run_check()[0], 1)
    def test_stale_register_flags(self):
        self.register.write_text("entry 2026-12-01\n")
        self.write({"date":"2026-12-12","kind":"new","capability":"x","evidence_path":str(self.ev)})
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("STALE", out)
    def test_counter_decay_flags(self):
        (self.skills / "b" / "SKILL.md").write_text("no counters\n")
        (self.skills / "c").mkdir(); (self.skills / "c" / "SKILL.md").write_text("none\n")
        self.write({"date":"2026-12-12","kind":"new","capability":"x","evidence_path":str(self.ev)})
        rc, out = self.run_check(); self.assertEqual(rc, 1); self.assertIn("COUNTERS", out)
    def test_bad_ledger_exit2(self):
        self.ledger.write_text("not json\n")
        self.assertEqual(self.run_check()[0], 2)
if __name__ == "__main__": unittest.main()
