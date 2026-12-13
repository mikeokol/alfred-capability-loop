#!/usr/bin/env python3
import sys
from datetime import datetime, timezone
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from waiting_guard import check

NOW = datetime(2026, 12, 12, 20, 0, tzinfo=timezone.utc)
def it(kind, since, **kw):
    d = {"kind": kind, "id": "x", "title": "t", "since": since, "status": "open"}
    d.update(kw); return d

cases = [
    ("staged 20m flags", [it("staged", "2026-12-12T19:40:00+00:00")], 1),
    ("staged 10m passes", [it("staged", "2026-12-12T19:50:00+00:00")], 0),
    ("decision 25h no probable flags", [it("decision", "2026-12-11T19:00:00+00:00")], 1),
    ("decision 72h with probable passes",
     [it("decision", "2026-12-09T20:00:00+00:00", probable_outcome_action="assumed no; freed Dec 13")], 0),
    ("collection 2h flags", [it("collection", "2026-12-12T18:00:00+00:00")], 1),
    ("collection 30m passes", [it("collection", "2026-12-12T19:30:00+00:00")], 0),
    ("closed never flags", [it("staged", "2026-12-01T00:00:00+00:00", status="closed")], 0),
    ("unknown kind flags", [it("bogus", "2026-12-12T19:00:00+00:00")], 1),
]
fails = 0
for name, items, want in cases:
    got = len(check(items, NOW))
    ok = got == want
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1
print(f"{len(cases)-fails}/{len(cases)} PASS")
sys.exit(1 if fails else 0)
