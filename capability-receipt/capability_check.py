#!/usr/bin/env python3
"""Daily capability receipt checker (Mike Dec 12 2026: capability directives decay).

Every day must close with ONE receipt in receipts.jsonl:
  {"date":"2026-12-12","kind":"new","capability":"...","evidence_path":"~/workspace/...",
   "evidence_sha256":"<sha256 of evidence file at record time>","source":"..."}
  {"date":"2026-12-12","kind":"none","searched":["GitHub trending","HN",...],"reason":"..."}

Fail-closed repair 2026-12-12 (chamber3 breaks C1-C10, X3):
  * --date is a test-only override (ALFRED_CHECK_TEST=1); production uses today's
    America/New_York date. Threshold flags may only tighten the defaults
    (--max-register-age-days <= 2, --min-counter-frac >= 0.5); loosening is
    clamped to the default and flagged, test mode or not.
  * 'new' evidence must be a non-empty regular file - not a directory, not the
    ledger, not this checker, not the register - and not reused (same path or
    same sha256) on another day. record-new stores evidence_sha256; check
    verifies it when present (absent = legacy/hand-written, still path-checked).
  * 'none' needs searched as a list of >=3 DISTINCT non-empty source strings
    plus a reason, and may not run 3+ consecutive days (mirrors loop NO-DELTA).
  * Future-dated receipts flag. Register freshness counts only structured
    dated entries (run-note headings, First-seen lines, bare 'entry DATE'
    lines); future or impossible structured dates flag, other date-shaped
    prose is ignored. Missing/empty skills dir flags. Skill counters need
    both '- loaded: N' and '- helped: N' lines (or a '**Counters:**' line);
    comments and prose do not count.
  * Non-object / malformed ledger lines are exit 2, never a traceback.
  * Cross-ledger (C10): --daily/--registry cross-check today's receipt
    against the capability_loop daily entry and SKILL.md counters against
    registry counters. Defaults point at the production loop files and apply
    only when those files exist; explicitly passed missing files are exit 2.
    The folded route is capability_loop audit --receipts <this ledger>.

Exit: 0 pass, 1 flag, 2 bad input/state (never silent pass).
"""
import argparse, fcntl, hashlib, json, os, re, sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
HOME = Path.home()
TZ = ZoneInfo("America/New_York")
TEST_ENV = "ALFRED_CHECK_TEST"
DEFAULT_MAX_REGISTER_AGE = 2
DEFAULT_MIN_COUNTER_FRAC = 0.5
MAX_NONE_STREAK = 2  # a 3rd consecutive 'none' day flags / is refused
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STRUCTURED_DATE_RES = [
    re.compile(r"^## Run note\s*[—-]\s*~?(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"^-\s+\*\*First-seen:\*\*\s*(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"^entry\s+(\d{4}-\d{2}-\d{2})\s*$"),
]
COUNTER_RES = {
    "loaded": [re.compile(r"(?m)^\s*-\s+loaded:\s*(\d+)\b"),
               re.compile(r"(?m)^\*\*Counters:\*\*.*?\bloaded:\s*(\d+)\b")],
    "helped": [re.compile(r"(?m)^\s*-\s+helped:\s*(\d+)\b"),
               re.compile(r"(?m)^\*\*Counters:\*\*.*?\bhelped:\s*(\d+)\b"),
               re.compile(r"(?m)^.*·\s*helped:\s*(\d+)\b")],
}


class StateError(Exception):
    """Bad input or state: exit 2, never PASS."""


def expand(p):
    return Path(p.replace("~", str(HOME), 1)) if isinstance(p, str) and p.startswith("~") else Path(p)


def parse_date(s, what):
    if not isinstance(s, str) or not DATE_RE.match(s):
        raise StateError(f"{what}: expected a YYYY-MM-DD string, got {s!r}")
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise StateError(f"{what}: not a real date: {s!r}")


def as_of(override):
    if override is None:
        return datetime.now(TZ).date(), False
    if os.environ.get(TEST_ENV) != "1":
        raise StateError(f"--date is a test-only override (needs {TEST_ENV}=1); "
                         "production runs use today's America/New_York date")
    return parse_date(override, "--date"), True


def read_ledger(path):
    """Receipts list; missing ledger = no receipts (check flags the missing day)."""
    p = Path(path)
    if not p.exists():
        return []
    if not p.is_file():
        raise StateError(f"ledger is not a regular file: {path}")
    rows = []
    for i, line in enumerate(p.read_text(errors="strict").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError as e:
            raise StateError(f"bad ledger line {i}: not JSON ({e})")
        if not isinstance(obj, dict):
            raise StateError(f"bad ledger line {i}: not a JSON object")
        parse_date(obj.get("date"), f"ledger line {i} date")
        rows.append(obj)
    return rows


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def evidence_problems(ep, ledger, register):
    """Return (resolved_path_or_None, [problems]) for an evidence_path value."""
    if not isinstance(ep, str) or not ep.strip():
        return None, [f"evidence_path missing/not a string: {ep!r} (prose does not count)"]
    p = expand(ep)
    try:
        rp = p.resolve()
    except (OSError, RuntimeError):
        return None, [f"evidence_path unresolvable: {ep!r}"]
    problems = []
    if not rp.is_file():
        problems.append(f"evidence_path is not an existing regular file: {ep!r} "
                        "(directories and prose do not count)")
        return rp, problems
    if rp.stat().st_size == 0:
        problems.append(f"evidence file is empty: {ep!r}")
    banned = {Path(ledger).resolve(): "the receipt ledger itself",
              Path(__file__).resolve(): "the checker itself"}
    if register:
        banned[Path(register).resolve()] = "the growth-finds register"
    if rp in banned:
        problems.append(f"evidence_path is {banned[rp]}: {ep!r} - self-reference is not evidence")
    return rp, problems


def none_problems(r):
    problems = []
    searched = r.get("searched")
    if not isinstance(searched, list) or not all(isinstance(s, str) and s.strip() for s in searched):
        problems.append("receipt kind=none searched must be a list of non-empty source strings")
    else:
        distinct = {s.strip().lower() for s in searched}
        if len(distinct) < 3:
            problems.append(f"receipt kind=none with {len(distinct)} distinct searched source(s): "
                            ">=3 distinct sources required (repeats do not count)")
    if not isinstance(r.get("reason"), str) or not r["reason"].strip():
        problems.append("receipt kind=none without reason")
    return problems


def none_streak(receipts, day):
    """Consecutive calendar days ending at `day` whose receipt kind is 'none'."""
    kinds = {}
    for r in receipts:
        kinds.setdefault(r["date"], []).append(r.get("kind"))
    streak, d = 0, day
    while kinds.get(d.isoformat()) == ["none"]:
        streak += 1
        d -= timedelta(days=1)
    return streak


def skill_counters(text):
    """(loaded, helped) ints from counter-format lines only, else (None, None) parts."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out = {}
    for key, res in COUNTER_RES.items():
        out[key] = None
        for rx in res:
            m = rx.search(text)
            if m:
                out[key] = int(m[1])
                break
    return out["loaded"], out["helped"]


def cross_check(flags, receipts, day, daily, registry, skills_dir):
    """C10: receipt vs loop daily entry; SKILL.md counters vs registry counters."""
    today = [r for r in receipts if r["date"] == day.isoformat()]
    if daily is not None:
        rows = []
        for i, line in enumerate(Path(daily).read_text(errors="strict").splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError as e:
                raise StateError(f"daily line {i}: not JSON ({e})")
            if not isinstance(obj, dict):
                raise StateError(f"daily line {i}: not a JSON object")
            rows.append(obj)
        entries = [e for e in rows if e.get("date") == day.isoformat()]
        if today and entries:
            delta = str(entries[-1].get("skill_delta", ""))
            kind = today[0].get("kind")
            if kind == "new" and delta.startswith("none:"):
                flags.append(f"LEDGER DISAGREEMENT {day}: receipt says kind=new, "
                             f"capability_loop daily says {delta!r}")
            elif kind == "none" and (delta.startswith("new:") or delta.startswith("improved:")):
                flags.append(f"LEDGER DISAGREEMENT {day}: receipt says kind=none, "
                             f"capability_loop daily says {delta!r}")
    if registry is not None:
        reg = {}
        for i, line in enumerate(Path(registry).read_text(errors="strict").splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError as e:
                raise StateError(f"registry line {i}: not JSON ({e})")
            if isinstance(obj, dict) and isinstance(obj.get("name"), str):
                reg[obj["name"]] = obj
        sd = Path(skills_dir)
        if sd.is_dir():
            for skill_md in sorted(sd.glob("*/SKILL.md")):
                name = skill_md.parent.name
                if name not in reg:
                    continue
                loaded, helped = skill_counters(skill_md.read_text(errors="ignore"))
                if loaded is None and helped is None:
                    continue
                rl, rh = reg[name].get("loaded", 0), reg[name].get("helped", 0)
                if (loaded is not None and loaded != rl) or (helped is not None and helped != rh):
                    flags.append(f"COUNTER DISAGREEMENT {name}: SKILL.md says loaded={loaded} "
                                 f"helped={helped}, registry says loaded={rl} helped={rh}")


def check(ledger, register, skills_dir, day, max_register_age, min_counter_frac,
          daily=None, registry=None):
    flags = []
    # Thresholds may only tighten; loosening is clamped and flagged (C8).
    if max_register_age > DEFAULT_MAX_REGISTER_AGE:
        flags.append(f"THRESHOLD LOOSENING IGNORED: --max-register-age-days {max_register_age} "
                     f"> default {DEFAULT_MAX_REGISTER_AGE}; using {DEFAULT_MAX_REGISTER_AGE}")
        max_register_age = DEFAULT_MAX_REGISTER_AGE
    if min_counter_frac < DEFAULT_MIN_COUNTER_FRAC:
        flags.append(f"THRESHOLD LOOSENING IGNORED: --min-counter-frac {min_counter_frac} "
                     f"< default {DEFAULT_MIN_COUNTER_FRAC}; using {DEFAULT_MIN_COUNTER_FRAC}")
        min_counter_frac = DEFAULT_MIN_COUNTER_FRAC

    receipts = read_ledger(ledger)
    future = sorted({r["date"] for r in receipts if date.fromisoformat(r["date"]) > day})
    if future:
        flags.append(f"FUTURE RECEIPT(S): dated after {day}: {', '.join(future)} - "
                     "receipts may not be filed for future days")
    today = [r for r in receipts if r["date"] == day.isoformat()]
    if not today:
        flags.append(f"NO CAPABILITY RECEIPT for {day}: neither new capability nor explicit none filed")
    elif len(today) > 1:
        flags.append(f"{len(today)} receipts for {day}: exactly one daily receipt required")
    else:
        r = today[0]
        if r.get("kind") == "new":
            if not isinstance(r.get("capability"), str) or not r["capability"].strip():
                flags.append("receipt kind=new without capability name")
            rp, problems = evidence_problems(r.get("evidence_path", ""), ledger, register)
            flags += [f"receipt kind=new {p}" for p in problems]
            if rp is not None and rp.is_file():
                digest = sha256_file(rp)
                recorded = r.get("evidence_sha256")
                if recorded is not None and recorded != digest:
                    flags.append("receipt kind=new evidence_sha256 mismatch: evidence file "
                                 "changed since record-new (or sha was hand-written)")
                for other in receipts:
                    if other["date"] == day.isoformat() or other.get("kind") != "new":
                        continue
                    op = other.get("evidence_path")
                    same_path = isinstance(op, str) and expand(op).resolve() == rp
                    if same_path or other.get("evidence_sha256") == digest:
                        flags.append(f"receipt kind=new evidence reused: same evidence already "
                                     f"filed on {other['date']} - one file, one day")
                        break
        elif r.get("kind") == "none":
            flags += none_problems(r)
            streak = none_streak(receipts, day)
            if streak > MAX_NONE_STREAK:
                flags.append(f"NONE STREAK: {streak} consecutive 'none' days ending {day} "
                             f"(max {MAX_NONE_STREAK}) - 'none' is not a permanent safe harbour")
        else:
            flags.append(f"receipt kind invalid: {r.get('kind')!r}")

    # Register staleness: structured dated entries only (C4/C5).
    rp = Path(register)
    if not rp.is_file():
        flags.append(f"growth-finds register missing: {register}")
    else:
        valid, bad = [], []
        for line in rp.read_text(errors="ignore").splitlines():
            for rx in STRUCTURED_DATE_RES:
                m = rx.match(line)
                if m:
                    try:
                        valid.append(date.fromisoformat(m[1]))
                    except ValueError:
                        bad.append(m[1])
                    break
        if bad:
            flags.append(f"growth-finds register has impossible structured date(s): {', '.join(bad)}")
        future_entries = sorted({d for d in valid if d > day})
        if future_entries:
            flags.append("growth-finds register has future-dated structured entr"
                         f"{'y' if len(future_entries) == 1 else 'ies'}: "
                         f"{', '.join(map(str, future_entries))} (after {day}) - not counted as fresh")
        past = [d for d in valid if d <= day]
        if not past:
            flags.append("growth-finds register has no structured dated entries "
                         "(run-note heading / First-seen / 'entry DATE') on or before today")
        else:
            newest = max(past)
            age = (day - newest).days
            print(f"register_newest={newest} age_days={age}")
            if age > max_register_age:
                flags.append(f"GROWTH-FINDS STALE: newest structured entry {newest}, {age}d old "
                             f"(max {max_register_age}d)")

    # Skill counter coverage (C6/C7).
    sd = Path(skills_dir)
    if not sd.is_dir():
        flags.append(f"skills dir missing/not a directory: {skills_dir} - counter check cannot pass")
        skills = []
    else:
        skills = sorted(sd.glob("*/SKILL.md"))
        if not skills:
            flags.append(f"skills dir has no */SKILL.md: {skills_dir} - counter check cannot pass")
    if skills:
        with_counters = []
        for s in skills:
            loaded, helped = skill_counters(s.read_text(errors="ignore"))
            if loaded is not None and helped is not None:
                with_counters.append(s)
        frac = len(with_counters) / len(skills)
        print(f"skills={len(skills)} with_counters={len(with_counters)} frac={frac:.2f}")
        if frac < min_counter_frac:
            flags.append(f"SKILL COUNTERS DECAYED: {len(with_counters)}/{len(skills)} skills carry "
                         f"loaded+helped counters (min frac {min_counter_frac})")

    cross_check(flags, receipts, day, daily, registry, skills_dir)

    for f in flags:
        print(f"FLAG: {f}")
    print("CAPABILITY-CHECK " + ("FLAG" if flags else "PASS") + f" date={day} flags={len(flags)}")
    return 1 if flags else 0


def record(ledger, day, entry, register=None):
    """Validate against existing receipts, then append under lock. Refusals exit 2."""
    lp = Path(ledger)
    lp.parent.mkdir(parents=True, exist_ok=True)
    with open(str(lp) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        receipts = read_ledger(ledger)
        if any(r["date"] == day.isoformat() for r in receipts):
            raise StateError(f"receipt for {day} already filed: exactly one daily receipt; "
                             "edit the ledger by hand only to correct a named error")
        if entry["kind"] == "new":
            if not entry["capability"].strip():
                raise StateError("record-new needs a non-empty --capability")
            rp, problems = evidence_problems(entry["evidence_path"], ledger, register)
            if problems:
                raise StateError("record-new refused: " + "; ".join(problems))
            digest = sha256_file(rp)
            for other in receipts:
                if other.get("kind") != "new":
                    continue
                op = other.get("evidence_path")
                if (isinstance(op, str) and expand(op).resolve() == rp) \
                        or other.get("evidence_sha256") == digest:
                    raise StateError(f"record-new refused: evidence already filed on "
                                     f"{other['date']} - one file, one day")
            entry["evidence_sha256"] = digest
        else:
            problems = none_problems(entry)
            if problems:
                raise StateError("record-none refused: " + "; ".join(problems))
            streak = none_streak(receipts + [entry], day)
            if streak > MAX_NONE_STREAK:
                raise StateError(f"record-none refused: would be {streak} consecutive 'none' days "
                                 f"(max {MAX_NONE_STREAK}) - file a new capability or escalate")
        with open(lp, "a") as fh:
            fh.write(json.dumps(entry) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    print(f"recorded {entry['date']} kind={entry['kind']}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=str(HERE / "receipts.jsonl"))
    ap.add_argument("--register", default=str(HOME / "workspace/continuity/GROWTH-FINDS-REGISTER.md"))
    ap.add_argument("--skills-dir", default=str(HOME / "workspace/custom-skills"))
    ap.add_argument("--date", default=None,
                    help=f"YYYY-MM-DD, test-only override (needs {TEST_ENV}=1); default today America/New_York")
    ap.add_argument("--max-register-age-days", type=int, default=DEFAULT_MAX_REGISTER_AGE,
                    help="may only tighten (<= default); loosening is clamped and flagged")
    ap.add_argument("--min-counter-frac", type=float, default=DEFAULT_MIN_COUNTER_FRAC,
                    help="may only tighten (>= default); loosening is clamped and flagged")
    ap.add_argument("--daily", default=None,
                    help="capability_loop daily log to cross-check (default: production path if it exists)")
    ap.add_argument("--registry", default=None,
                    help="capability_loop registry to cross-check counters (default: production path if it exists)")
    sub = ap.add_subparsers(dest="cmd")
    rn = sub.add_parser("record-new")
    rn.add_argument("--capability", required=True)
    rn.add_argument("--evidence-path", required=True)
    rn.add_argument("--source", default="")
    ro = sub.add_parser("record-none")
    ro.add_argument("--searched", required=True, help="comma-separated >=3 distinct sources")
    ro.add_argument("--reason", required=True)
    a = ap.parse_args()
    try:
        day, overridden = as_of(a.date)
        if a.cmd == "record-new":
            return record(a.ledger, day,
                          {"date": day.isoformat(), "kind": "new", "capability": a.capability,
                           "evidence_path": a.evidence_path, "source": a.source},
                          register=a.register)
        if a.cmd == "record-none":
            return record(a.ledger, day,
                          {"date": day.isoformat(), "kind": "none",
                           "searched": [s.strip() for s in a.searched.split(",") if s.strip()],
                           "reason": a.reason})
        daily, registry = a.daily, a.registry
        if daily is None:
            cand = HOME / "workspace/tools/capability-loop/daily.jsonl"
            daily = str(cand) if cand.is_file() else None
        elif not Path(daily).is_file():
            raise StateError(f"--daily not found: {daily}")
        if registry is None:
            cand = HOME / "workspace/tools/capability-loop/registry.jsonl"
            registry = str(cand) if cand.is_file() else None
        elif not Path(registry).is_file():
            raise StateError(f"--registry not found: {registry}")
        if overridden:
            print(f"as-of {day} (TEST OVERRIDE)")
        return check(a.ledger, a.register, a.skills_dir, day,
                     a.max_register_age_days, a.min_counter_frac, daily, registry)
    except StateError as e:
        print(f"CAPABILITY-CHECK ERROR: {e}")
        return 2
    except Exception as e:  # never a traceback-as-verdict
        print(f"CAPABILITY-CHECK ERROR: internal {type(e).__name__}: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
