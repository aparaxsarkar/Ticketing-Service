#!/usr/bin/env python3
"""E3 retry storm: a short flash crowd hits 2 replicas; does the service recover once it is over?

Part A: retry count x crowd duration (immediate, backoff+jitter, circuit breaker).
Part B: retry count x normal load level.
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import lib

N, BURST, BURST_AT, AFTER, TAIL = 2, 150, 8, 50, 8
BURSTS, RETRIES, LOADS = [1, 2, 3, 4, 6], [0, 1, 2, 3, 5], [0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
LOAD = 0.4  # part A: normal load as a fraction of measured capacity


def vus(rate, retries, backoff, window):
    """Users in flight if every attempt times out, so the generator never runs short."""
    journey = retries + 1 + (sum(min(2, 0.1 * 2 ** i) for i in range(1, retries + 1)) if backoff else 0)
    return int(rate * min(journey, window) * 1.15) + 30


def make_one(cap):
    def one(stack, j, path):
        stack.fresh(N, "haproxy-none")
        rate, T = round(j["load"] * cap), j["burst_s"]
        dur = math.ceil(BURST_AT + T + AFTER)
        backoff = j["policy"] != "immediate"
        env = dict(RATE=rate, DURATION=dur, BURST=BURST, BURST_AT=BURST_AT, BURST_S=T, RETRIES=j["retries"],
                   BACKOFF=int(backoff), BREAKER=int(j["policy"] == "breaker"),
                   MAXVUS=vus(rate, j["retries"], backoff, 60), BURSTVUS=vus(BURST, j["retries"], backoff, T))
        cpu = {}
        users, dropped = lib.k6(stack.cpus, env, mid=lambda: lib.cpu_snapshot(cpu), mid_at=BURST_AT + T + 2)
        tail = lib.summarise(users, dropped, dur - TAIL, dur)
        d = dict(j, rate=rate, capacity=cap, dur=dur, cpu=cpu, burst_rps=BURST, burst_at=BURST_AT,
                 tail_success=1 - tail["error_rate"], recovered=tail["error_rate"] <= 0.05,
                 tail_attempts_per_s=tail["attempts"] / TAIL, **lib.summarise(users, dropped, BURST_AT, dur))
        if dropped > 0.01 * len(users):
            raise RuntimeError(f"load generator dropped {dropped} users")
        lib.save(path, d, users)
    return one


def job(part, policy, retries, burst_s, load, rep):
    return dict(id=f"{part}_{policy}_k{retries}_T{burst_s}_u{load}_r{rep}", part=part, n=N, mode="x",
                policy=policy, retries=retries, burst_s=burst_s, load=load, rep=rep)


r = lib.Runner("e3-retry-storm", __doc__)
# measure this machine's 2-replica capacity first, so E3 does not depend on anyone else's E1
r.run("e3-capacity", lib.saturation_jobs((N,), r.reps), lib.open_loop_one())
cap = lib.capacities(r.out, (N,))[N]
print(f"capacity of {N} replicas: {cap:.0f}/s", flush=True)

a = [job("A", p, k, T, LOAD, i) for p in ("immediate", "backoff") for k in RETRIES for T in BURSTS
     for i in range(r.reps) if not (p == "backoff" and k == 0)]
a += [job("A", "breaker", k, T, LOAD, i) for k in (2, 3, 5) for T in BURSTS for i in range(r.reps)]
b = [job("B", "immediate", k, 4, u, i) for u in LOADS for k in RETRIES for i in range(r.reps)]
if r.smoke:
    a = [j for j in a if j["retries"] in (0, 5) and j["burst_s"] in (1, 6)]
    b = [j for j in b if j["retries"] in (0, 5) and j["load"] in (0.2, 0.7)]
r.run("e3A", a, make_one(cap))
r.run("e3B", b, make_one(cap))
r.finish()
