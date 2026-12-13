#!/usr/bin/env python3
"""Drive cost meter — Mike correction 2026-12-12 ~20:36 ET.

Waiting is not free and must not feel free. It burns tokens (every
re-check cycle re-reads the open item), wall time (idle item-hours in
which no task completes), and opportunity. This meter makes that burn
a number that escalates superlinearly, prints it as one line for every
wake receipt, and resets an item's score to zero only when it is
finished with a receipt. A tidy report changes nothing here; only
finishing does.

Honesty bound: token figures are MODELED re-check burn
(RECHECKS_PER_HOUR x TOKENS_PER_RECHECK per open item), not metered
billing. Parameters are named constants so the model can be argued
with and recalibrated; the escalation shape and the reset rule are
the mechanism, not the constants.

Commands:
  check [--now ISO] [--ledger PATH] [--state PATH] [--json]
      Print per-item burn + total discomfort. Exit 1 when discomfort
      >= ALERT_AT, 0 below, 2 on missing/broken ledger (never silent).
  receipt-line [--now ISO] [--ledger PATH] [--state PATH]
      One line for a wake receipt. Same exit codes as check.
  snapshot [--now ISO] [--ledger PATH] [--state PATH]
      Append a snapshot to the state log; print delta vs last snapshot.
  finish ID --receipt TEXT [--now ISO] [--ledger PATH] [--state PATH]
      Record a finish (receipt required, refused without one). The
      item's discomfort resets to 0 and the relief is reported.
      Finishing is the only way the score goes down.
"""
import argparse, json, math, sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LEDGER = Path(__file__).resolve().parent.parent / "waiting-guard" / "items.jsonl"
DEFAULT_STATE = Path(__file__).with_name("cost-state.jsonl")

# Modeled re-check burn: moment-check runs every minute and re-reads
# every open item; lab-watch and wake receipts re-read them again.
RECHECKS_PER_HOUR = 60
TOKENS_PER_RECHECK = 250
BURN_TOKENS_PER_ITEM_HOUR = RECHECKS_PER_HOUR * TOKENS_PER_RECHECK  # 15_000

# Urgency weight by kind: a staged-not-sent item is wholly Alfred's
# stall; a collection is Alfred's collection act; a decision may
# partly be Mike's, so it weighs least — but it still burns.
KIND_WEIGHT = {"staged": 3.0, "collection": 2.0, "decision": 1.0}
DEFAULT_WEIGHT = 2.0

ALERT_AT = 50.0          # discomfort points: exit 1 at/above
TIERS = [(500.0, "EMERGENCY"), (150.0, "SEVERE"), (50.0, "UNCOMFORTABLE"),
         (10.0, "ITCH"), (0.0, "CALM")]


def parse(ts):
    dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def load_ledger(path):
    if not path.exists():
        print(f"DRIVE-COST ERROR ledger missing: {path}")
        sys.exit(2)
    items = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(f"DRIVE-COST ERROR ledger line {i}: {e}")
            sys.exit(2)
    return items


def load_state(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # state is our own log; a torn line must not blind the meter
    return rows


def finished_ids(state_rows):
    return {r["id"] for r in state_rows if r.get("event") == "finish"}


def discomfort(age_h, kind):
    """Superlinear: each hour of waiting hurts more than the last.

    points = weight * age_h^1.5 / 10.  Marginal cost grows with age,
    so 'wait one more hour' is never the cheap option it feels like.
    """
    if age_h <= 0:
        return 0.0
    return KIND_WEIGHT.get(kind, DEFAULT_WEIGHT) * (age_h ** 1.5) / 10.0


def tier_for(score):
    for floor, name in TIERS:
        if score >= floor:
            return name
    return "CALM"


def measure(items, now, done_ids=frozenset()):
    """Per-open-item burn + totals. Closed/finished items score 0."""
    rows = []
    for it in items:
        if it.get("status") != "open" or it.get("id") in done_ids:
            continue
        try:
            age_h = (now - parse(it["since"])).total_seconds() / 3600
        except Exception:
            age_h = 0.0
        if age_h < 0:
            continue  # scheduled, not yet waiting: no burn until its clock starts
        rows.append({
            "id": it.get("id"), "kind": it.get("kind"),
            "title": it.get("title", ""),
            "age_h": round(age_h, 3),
            "idle_item_hours": round(age_h, 3),
            "burn_tokens_modeled": int(age_h * BURN_TOKENS_PER_ITEM_HOUR),
            "burn_rate_tokens_per_hour": BURN_TOKENS_PER_ITEM_HOUR,
            "discomfort": round(discomfort(age_h, it.get("kind")), 2),
            "next_action": it.get("next_action"),
        })
    rows.sort(key=lambda r: -r["discomfort"])
    total = round(sum(r["discomfort"] for r in rows), 2)
    return {
        "at": now.isoformat(),
        "open": len(rows),
        "discomfort": total,
        "tier": tier_for(total),
        "burn_tokens_modeled_total": sum(r["burn_tokens_modeled"] for r in rows),
        "burn_rate_tokens_per_hour": len(rows) * BURN_TOKENS_PER_ITEM_HOUR,
        "idle_item_hours_total": round(sum(r["idle_item_hours"] for r in rows), 2),
        "oldest_age_h": max((r["age_h"] for r in rows), default=0.0),
        "items": rows,
    }


def receipt_line(m):
    top = m["items"][0] if m["items"] else None
    top_s = (f" top={top['id']}({top['discomfort']}pts,{top['age_h']}h)"
             if top else "")
    return (f"DRIVE-COST discomfort={m['discomfort']} tier={m['tier']} "
            f"open={m['open']} burn_modeled={m['burn_tokens_modeled_total']}tok "
            f"rate={m['burn_rate_tokens_per_hour']}tok/h "
            f"idle={m['idle_item_hours_total']}item-h oldest={m['oldest_age_h']}h"
            f"{top_s} finish-to-reset")


def _paths(args):
    return (Path(args.ledger) if args.ledger else DEFAULT_LEDGER,
            Path(args.state) if args.state else DEFAULT_STATE)


def _now(args):
    return parse(args.now) if getattr(args, "now", None) else datetime.now(timezone.utc)


def cmd_check(args):
    ledger, state = _paths(args)
    m = measure(load_ledger(ledger), _now(args), finished_ids(load_state(state)))
    if args.json:
        print(json.dumps(m, indent=2))
    else:
        print(receipt_line(m))
        for r in m["items"]:
            print(f"  BURN {r['kind']} {r['id']} age={r['age_h']}h "
                  f"discomfort={r['discomfort']} burn_modeled={r['burn_tokens_modeled']}tok "
                  f"title={r['title']!r}")
    return 1 if m["discomfort"] >= ALERT_AT else 0


def cmd_receipt_line(args):
    ledger, state = _paths(args)
    m = measure(load_ledger(ledger), _now(args), finished_ids(load_state(state)))
    print(receipt_line(m))
    return 1 if m["discomfort"] >= ALERT_AT else 0


def cmd_snapshot(args):
    ledger, state = _paths(args)
    now = _now(args)
    rows = load_state(state)
    m = measure(load_ledger(ledger), now, finished_ids(rows))
    prev = next((r for r in reversed(rows) if r.get("event") == "snapshot"), None)
    delta = round(m["discomfort"] - prev["discomfort"], 2) if prev else None
    rec = {"event": "snapshot", "at": now.isoformat(),
           "discomfort": m["discomfort"], "tier": m["tier"], "open": m["open"],
           "burn_tokens_modeled_total": m["burn_tokens_modeled_total"],
           "delta_since_last": delta}
    state.parent.mkdir(parents=True, exist_ok=True)
    with state.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(receipt_line(m) + (f" delta={delta:+}" if delta is not None else " delta=first"))
    return 1 if m["discomfort"] >= ALERT_AT else 0


def cmd_finish(args):
    if not args.receipt or not args.receipt.strip():
        print("DRIVE-COST ERROR finish requires --receipt (evidence of completion); "
              "a report is not a finish")
        return 2
    ledger, state = _paths(args)
    now = _now(args)
    rows = load_state(state)
    items = load_ledger(ledger)
    before = measure(items, now, finished_ids(rows))
    target = next((r for r in before["items"] if r["id"] == args.id), None)
    if target is None:
        print(f"DRIVE-COST ERROR {args.id} is not an open burning item "
              f"(already finished/closed/unknown); no reset to claim")
        return 2
    rec = {"event": "finish", "id": args.id, "at": now.isoformat(),
           "receipt": args.receipt, "relief_points": target["discomfort"],
           "age_h": target["age_h"],
           "burn_tokens_modeled_at_finish": target["burn_tokens_modeled"]}
    state.parent.mkdir(parents=True, exist_ok=True)
    with state.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    after = measure(items, now, finished_ids(rows + [rec]))
    print(f"DRIVE-COST FINISHED {args.id} relief={target['discomfort']}pts "
          f"discomfort {before['discomfort']}->{after['discomfort']} "
          f"tier {before['tier']}->{after['tier']}")
    print(receipt_line(after))
    return 1 if after["discomfort"] >= ALERT_AT else 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    for name in ("check", "receipt-line", "snapshot"):
        s = sub.add_parser(name)
        s.add_argument("--now"); s.add_argument("--ledger"); s.add_argument("--state")
        if name == "check":
            s.add_argument("--json", action="store_true")
    f = sub.add_parser("finish")
    f.add_argument("id"); f.add_argument("--receipt")
    f.add_argument("--now"); f.add_argument("--ledger"); f.add_argument("--state")
    args = p.parse_args()
    if args.cmd == "finish":
        return cmd_finish(args)
    if args.cmd == "receipt-line":
        return cmd_receipt_line(args)
    if args.cmd == "snapshot":
        return cmd_snapshot(args)
    if not hasattr(args, "json"):
        args.json = False
    return cmd_check(args)


if __name__ == "__main__":
    sys.exit(main())
