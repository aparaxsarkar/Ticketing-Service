#!/usr/bin/env python3
"""E2 failure: kill one of 4 replicas under steady load, with no, passive and active health checks."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import lib

MODES = ["nginx-none", "nginx-passive", "haproxy-none", "haproxy-active"]
RATE, KILL_AT, DUR = 120, 10, 40


def one(stack, j, path):
    stack.fresh(4, j["mode"])
    killed = []

    def kill():
        stack.dc("kill", "app2")
        killed.append(True)

    users, dropped = lib.k6(stack.cpus, dict(RATE=RATE, DURATION=DUR, MAXVUS=300), mid=kill, mid_at=KILL_AT)
    if not killed:
        raise RuntimeError("replica was not killed")
    d = dict(j, kill_at=KILL_AT, rate=RATE, **lib.summarise(users, dropped, 3, DUR))
    d["failed_after_kill"] = sum(1 for u in users if u[0] >= KILL_AT - 1 and not u[2])
    lib.save(path, d, users)


r = lib.Runner("e2-failover", __doc__)
r.run("e2", [dict(id=f"{m}_r{i}", n=4, mode=m, rep=i) for m in MODES for i in range(r.reps)], one)
r.finish()
