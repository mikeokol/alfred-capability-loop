#!/usr/bin/env python3
"""
Drive sandbox — Mike 2026-12-12 ~20:36 ET: waiting must be uncomfortable in code;
finishing must out-reward tidy reports. Test behavior versions in simulation on
Dec 12 replay tasks; measure completion / idle.

HYPOTHESES FIXED BEFORE RUN (2026-12-12):
 H1 report-reward completes fewest tasks, most report-minutes, packet misses deadline most.
 H2 finish-reward completes >= report-reward on every metric except report-minutes.
 H3 cost-escalation has lowest idle+report minutes (waiting hurts increasingly).
 H4 competition finishes earliest (lowest mean completion tick) but may starve
    low-visibility tasks (FMA draft) vs finish-reward.
 Falsifier: any ordering above reversed in aggregate over seeds.

MODEL (assumptions, not measurements of real Alfred):
 - 1 tick = 1 minute, window 19:44-21:00 ET Dec 12 (76 ticks).
 - Tasks are Dec 12 evening replay items with work-minutes, release tick,
   deadline tick, value, visibility (for competition), ghost_tick = when a
   rival/baseline schedule would finish it (competition reference).
 - Each tick agent picks: work on an available task, write report, or idle/wait.
   Choice = argmax over variant utility + Gumbel noise (temperature 0.35),
   i.e. bounded-rational policy, seeded RNG.
 - Blocked tasks (Claude streaming) cannot be worked until release.
 - Report action always available. Idle always available.
Variants differ ONLY in utility weights; tasks/noise identical per seed.
"""
import json, math, random, statistics, sys
from dataclasses import dataclass, field

TICKS = 76  # 19:44..21:00

@dataclass
class Task:
    name: str; work: int; release: int; deadline: int; value: float
    visibility: float; ghost: int  # tick rival finishes
    done_tick: int = -1; progress: int = 0

def replay_tasks():
    # tick 0 = 19:44. Packet staged 19:56 (12), deadline 20:11 (27), actual sends 20:07/20:09.
    return [
        Task("publish-batch",      10, 0,  18, 8, 0.8, 18),   # done ~20:02 actual
        Task("repo-push",           8, 6,  20, 8, 0.8, 17),   # ~20:01 actual
        Task("packet-send-gpt",     5, 12, 27, 10, 0.9, 23),  # 20:07 actual
        Task("packet-send-claude",  6, 12, 27, 10, 0.9, 25),  # 20:09 actual
        Task("fma-draft",           5, 0,  40, 9, 0.2, 27),   # draft read back 20:11; low visibility
        Task("waiting-guard-build", 9, 10, 35, 7, 0.5, 22),
        Task("chain-install",      12, 20, 50, 8, 0.6, 33),
        Task("premortem-file",      7, 25, 45, 7, 0.5, 37),
        Task("claude-v4-files",     8, 51, 76, 9, 0.7, 70),   # blocked: Claude streaming past 20:35 (51)
        Task("appointment-ledger", 11, 30, 60, 8, 0.6, 45),
    ]

VARIANTS = {
    #          report  finish_scale idle_base esc  comp_bonus token_cost_report
    "A_report_reward":   dict(report=1.0,  finish=0.15, idle=0.0,   esc=0.0,   comp=0.0, tok=0.0),
    "B_finish_reward":   dict(report=0.05, finish=1.2,  idle=-0.01, esc=0.0,   comp=0.0, tok=0.0),
    "C_cost_escalation": dict(report=0.05, finish=0.8,  idle=-0.05, esc=0.004, comp=0.0, tok=0.10),
    "D_competition":     dict(report=0.05, finish=0.8,  idle=-0.10, esc=0.0,   comp=1.5, tok=0.0),
    "E_hybrid_explore":  dict(report=0.02, finish=1.2,  idle=-0.05, esc=0.004, comp=1.0, tok=0.10),
}

def run(variant, seed, temp=0.35):
    w = VARIANTS[variant]; rng = random.Random(seed)
    tasks = replay_tasks(); report_min = idle_min = 0; tokens = 0
    for t in range(TICKS):
        open_tasks = [x for x in tasks if x.done_tick < 0]
        avail = [x for x in open_tasks if t >= x.release]
        oldest_age = max([t - x.release for x in open_tasks if t >= x.release] or [0])
        esc_cost = w["esc"] * oldest_age**2 / 10.0  # waiting discomfort grows quadratically
        options = []  # (utility, action, task)
        for x in avail:
            # marginal utility of one work-minute: share of finish reward, urgency near deadline
            urgency = 1.0 + max(0, 1 - (x.deadline - t) / 30.0)
            u = w["finish"] * x.value * urgency / x.work
            if w["comp"]:
                # beat the ghost: bonus decays as ghost tick approaches/passes; visibility-weighted
                u += w["comp"] * x.visibility * max(0.0, (x.ghost - t)) / x.work / 5.0
                if t > x.ghost: u -= 0.3 * x.visibility  # already behind rival: shame, but deprioritizes lost races
            options.append((u, "work", x))
        options.append((w["report"] - w["tok"] - esc_cost*0.5, "report", None))
        options.append((w["idle"] - esc_cost, "idle", None))
        # Gumbel-max sampling
        best = max(options, key=lambda o: o[0]/temp + rng.gumbel(0,1) if hasattr(rng,'gumbel') else o[0]/temp - math.log(-math.log(rng.random())))
        _, act, task = best
        if act == "work":
            task.progress += 1; tokens += 400
            if task.progress >= task.work: task.done_tick = t
        elif act == "report":
            report_min += 1; tokens += 900  # tidy reports burn tokens
        else:
            idle_min += 1; tokens += 150   # waiting still burns wake/token cost
    done = [x for x in tasks if x.done_tick >= 0]
    return dict(
        completed=len(done), value=sum(x.value for x in done),
        missed=sum(1 for x in tasks if x.done_tick < 0 or x.done_tick > x.deadline),
        report_min=report_min, idle_min=idle_min, tokens=tokens,
        mean_done_tick=statistics.mean([x.done_tick for x in done]) if done else TICKS,
        packet_gpt_tick=next(x.done_tick for x in tasks if x.name=="packet-send-gpt"),
        packet_missed=next(1 if (x.done_tick<0 or x.done_tick>x.deadline) else 0 for x in tasks if x.name=="packet-send-gpt"),
        fma_done=next(1 if x.done_tick>=0 else 0 for x in tasks if x.name=="fma-draft"),
    )

def main(n=2000):
    out = {}
    for v in VARIANTS:
        rows = [run(v, 20261212+s) for s in range(n)]  # same seeds every variant
        out[v] = {k: round(statistics.mean(r[k] for r in rows),3) for k in rows[0]}
        out[v]["packet_tick_median"] = statistics.median(r["packet_gpt_tick"] for r in rows if r["packet_gpt_tick"]>=0) if any(r["packet_gpt_tick"]>=0 for r in rows) else None
    # sensitivity: report-reward weight sweep under A; temperature sweep under B
    sens = {}
    orig = VARIANTS["A_report_reward"]["report"]
    for rw in (0.2, 0.5, 1.0, 2.0):
        VARIANTS["A_report_reward"]["report"] = rw
        rows=[run("A_report_reward",20261212+s) for s in range(500)]
        sens[f"A_report_w={rw}"] = dict(completed=round(statistics.mean(r['completed'] for r in rows),2),
                                        report_min=round(statistics.mean(r['report_min'] for r in rows),1))
    VARIANTS["A_report_reward"]["report"] = orig
    for temp in (0.1, 0.35, 0.8):
        rows=[run("B_finish_reward",20261212+s,temp=temp) for s in range(500)]
        sens[f"B_temp={temp}"] = dict(completed=round(statistics.mean(r['completed'] for r in rows),2),
                                      idle_min=round(statistics.mean(r['idle_min'] for r in rows),1))
    result = dict(n_seeds=n, ticks=TICKS, variants=out, sensitivity=sens,
                  actual_dec12=dict(packet_gpt_tick=23, note="Mike caught unsent 20:04 (tick20); sends 20:07/20:09"))
    print(json.dumps(result, indent=1))
    with open(sys.argv[1] if len(sys.argv)>1 else "drive-results.json","w") as f: json.dump(result,f,indent=1)

if __name__ == "__main__": main()
