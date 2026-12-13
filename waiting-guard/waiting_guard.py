#!/usr/bin/env python3
"""Waiting guard — Mike correction 2026-12-12 ~20:06 ET.

Waiting is a failure state with a clock, not a neutral state. Scans a
ledger of open items (items.jsonl beside this file) and flags:
  staged     staged-not-sent            > 15m (lab-watch cadence; Mike 2026-12-12 ~20:07 ET: in the moment, not days)
  decision   awaiting Mike, no probable-outcome action recorded same day  > 24h
  collection teacher collection outstanding                      > 1h
Exit 1 with named items + next action (owner=Alfred) on any flag.
Exit 2 on missing/broken ledger — never a silent pass.
Commands: check [--now ISO] | add KIND ID TITLE [--since ISO] [--next TEXT]
          [--probable TEXT] | close ID
"""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path

LEDGER = Path(__file__).with_name("items.jsonl")
THRESHOLDS = {"staged": 0.25, "decision": 24.0, "collection": 1.0}

def parse(ts):
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

def load(path=LEDGER):
    if not path.exists():
        print(f"WAITING-GUARD ERROR ledger missing: {path}"); sys.exit(2)
    items = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip(): continue
        try: items.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(f"WAITING-GUARD ERROR ledger line {i}: {e}"); sys.exit(2)
    return items

def save(items, path=LEDGER):
    path.write_text("".join(json.dumps(x) + "\n" for x in items))

def check(items, now):
    flags = []
    for it in items:
        if it.get("status") != "open": continue
        kind = it.get("kind")
        if kind not in THRESHOLDS:
            flags.append((it, None, f"unknown kind {kind!r} — fix ledger entry")); continue
        age_h = (now - parse(it["since"])).total_seconds() / 3600
        if kind == "decision" and it.get("probable_outcome_action"):
            continue  # probable outcome assumed + acted: not waiting
        if age_h > THRESHOLDS[kind]:
            flags.append((it, age_h, it.get("next_action") or default_next(kind)))
    return flags

def default_next(kind):
    return {"staged": "send it now or kill it; staged is not progress",
            "decision": "assume probable outcome, act on reversible part, batch/kill/park the rest",
            "collection": "collect from teacher's own thread now; outstanding act is Alfred's"}[kind]

def cmd_check(args):
    now = parse(args.now) if args.now else datetime.now(timezone.utc)
    items = load()
    flags = check(items, now)
    open_n = sum(1 for x in items if x.get("status") == "open")
    if not flags:
        print(f"WAITING-GUARD PASS open={open_n} flagged=0"); return 0
    print(f"WAITING-GUARD FLAG open={open_n} flagged={len(flags)}")
    for it, age, nxt in flags:
        age_s = f"{age:.1f}h" if age is not None else "?"
        print(f"  FLAG {it['kind']} {it['id']} age={age_s} limit={THRESHOLDS.get(it['kind'],'?')}h "
              f"title={it['title']!r} owner=Alfred next: {nxt}")
    return 1

def cmd_add(args):
    items = load() if LEDGER.exists() else []
    if any(x["id"] == args.id and x.get("status") == "open" for x in items):
        print(f"already open: {args.id}"); return 0
    items.append({"kind": args.kind, "id": args.id, "title": args.title,
                  "since": args.since or datetime.now(timezone.utc).isoformat(),
                  "status": "open", "next_action": args.next,
                  "probable_outcome_action": args.probable})
    save(items); print(f"added {args.kind} {args.id}"); return 0

def cmd_close(args):
    items = load(); n = 0
    for x in items:
        if x["id"] == args.id and x.get("status") == "open":
            x["status"] = "closed"; x["closed_at"] = datetime.now(timezone.utc).isoformat(); n += 1
    save(items); print(f"closed {args.id} ({n})"); return 0 if n else 2

def main():
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd")
    c = sub.add_parser("check"); c.add_argument("--now")
    a = sub.add_parser("add"); a.add_argument("kind", choices=list(THRESHOLDS))
    a.add_argument("id"); a.add_argument("title"); a.add_argument("--since")
    a.add_argument("--next"); a.add_argument("--probable")
    cl = sub.add_parser("close"); cl.add_argument("id")
    args = p.parse_args()
    if args.cmd == "add": return cmd_add(args)
    if args.cmd == "close": return cmd_close(args)
    return cmd_check(args)

if __name__ == "__main__":
    sys.exit(main())
