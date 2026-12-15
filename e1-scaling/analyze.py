#!/usr/bin/env python3
"""E1 graphs and tables."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
from plot import *

machine, res, out = setup("e1-scaling")
NS = [1, 2, 4, 8]
opened, sat = runs(res, "open_*.json"), runs(res, "sat_*.json")
rates = sorted({d["rate"] for d in opened})

def series(n, key, scale=1):
    pts = [(q, mean_ci([d[key] * scale for d in opened if d["n"] == n and d["rate"] == q])) for q in rates]
    pts = [(q, m, c) for q, (m, c) in pts if m == m]
    return [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]

for key, scale, ylabel, title, name, logy in [
    ("goodput", 1, "successful bookings / s", "Throughput stops at each setup's ceiling", "throughput", False),
    ("p99", 1, "p99 latency (ms)", "Past the ceiling, latency hits the 1 s timeout", "latency", True),
    ("error_rate", 100, "failed users (%)", "Failures start where capacity ends", "errors", False)]:
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, n in enumerate(NS):
        x, y, e = series(n, key, scale)
        if logy:  # on a log axis a symmetric bar can cross zero: stop it at the smallest run
            low = [min(d[key] for d in opened if d["n"] == n and d["rate"] == q) for q in x]
            e = [[max(0, min(c, m - lo)) for c, m, lo in zip(e, y, low)], e]
        ax.errorbar(x, y, yerr=e, color=COLORS[i], marker=MARKERS[i], capsize=3, label=f"{n} replica{'s' if n > 1 else ''}")
    if key == "goodput":
        ax.plot(rates, rates, "--", color="#94a3b8", lw=1, label="offered load")
    if logy:
        ax.set_yscale("log")
    ax.set(xlabel="offered load (users / s)", ylabel=ylabel, title=title)
    ax.legend()
    save(fig, out / f"{name}.png")

cap = {n: mean_ci([d["goodput"] for d in sat if d["n"] == n]) for n in NS}
fig, ax = plt.subplots(figsize=(8, 5))
ax.errorbar(NS, [cap[n][0] for n in NS], yerr=[cap[n][1] for n in NS], marker="o", capsize=4, color=COLORS[0], label="measured")
ax.plot(NS, [n * cap[1][0] for n in NS], "--", color="#94a3b8", label="ideal (N x one replica)")
ax.set(xlabel="replicas", ylabel="maximum bookings / s", title="Adding replicas stops helping", xticks=NS)
ax.legend()
save(fig, out / "capacity.png")

def cpu(n, key):
    return mean_ci([d["cpu"].get(key) for d in sat if d["n"] == n])[0]

busy = {n: mean_ci([mean_ci([v for k, v in d["cpu"].items() if k.startswith("app") and "mem" not in k])[0]
                    for d in sat if d["n"] == n])[0] / 50 * 100 for n in NS}
fig, ax = plt.subplots(figsize=(8, 5))
ax.bar([str(n) for n in NS], [busy[n] for n in NS], color=COLORS[0], width=0.6)
for i, n in enumerate(NS):
    ax.text(i, busy[n] + 1, f"{busy[n]:.0f}%", ha="center")
ax.set(xlabel="replicas", ylabel="share of each replica's CPU limit in use (%)", title="At 8 replicas, servers sit waiting on the shared store", ylim=(0, 112))
save(fig, out / "replica_cpu.png")

rows = []
for n in NS:
    m, c = cap[n]
    rows.append([n, f"{m:.0f} ± {c:.1f}", f"{m / cap[1][0]:.2f}x", f"{m / cap[1][0] / n * 100:.0f}%", f"{busy[n]:.0f}%", f"{cpu(n, 'lb'):.1f}%"])
sweep = []
for n in NS:
    for q in rates:
        ds = [d for d in opened if d["n"] == n and d["rate"] == q]
        if ds:
            sweep.append([n, q] + [f"{mean_ci([d[k] for d in ds])[0]:.0f}" for k in ("goodput", "p50", "p95", "p99")]
                         + [f"{mean_ci([d['error_rate'] * 100 for d in ds])[0]:.1f}", len(ds)])
summary = dict(machine=machine, runs=len(opened) + len(sat), capacity={n: cap[n] for n in NS}, busy=busy)
write(res, out, summary, [
    ("Maximum throughput by replica count", ["Replicas", "Bookings/s (95% CI)", "Speed-up", "Efficiency", "Replica CPU in use", "LB CPU"], rows),
    ("Arrival-rate sweep (means)", ["Replicas", "Offered/s", "Goodput/s", "p50 ms", "p95 ms", "p99 ms", "Errors %", "Runs"], sweep)])
