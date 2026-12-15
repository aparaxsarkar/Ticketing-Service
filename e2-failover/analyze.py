#!/usr/bin/env python3
"""E2 graphs and tables."""
import gzip, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
from plot import *

machine, res, out = setup("e2-failover")
MODES = ["nginx-none", "nginx-passive", "haproxy-none", "haproxy-active"]
LABEL = {"nginx-none": "nginx, no checks", "nginx-passive": "nginx, passive checks",
         "haproxy-none": "HAProxy, no checks", "haproxy-active": "HAProxy, active checks"}
data = runs(res)
fig, axes = plt.subplots(2, 2, figsize=(12.5, 5.8), sharex=True, sharey=True)
axes = axes.flatten()
rows, summary = [], {}
for i, m in enumerate(MODES):
    ds = [d for d in data if d["mode"] == m]
    length = min(len(d["timeline"]) for d in ds) - 1
    fails = [mean_ci([d["timeline"][s][0] - d["timeline"][s][1] for d in ds])[0] for s in range(length)]
    axes[i].fill_between(range(length), fails, step="mid", color=COLORS[3], alpha=0.8)
    axes[i].axvline(ds[0]["kill_at"], color="black", ls="--", lw=1)
    axes[i].set_title(LABEL[m], loc="left")
    kill = ds[0]["kill_at"]
    last, errwin = [], []
    for d in ds:
        bad = [s for s, (u, ok, _) in enumerate(d["timeline"][:length]) if s >= kill - 1 and u - ok > 0]
        last.append((max(bad) + 1 - kill) if bad else 0)
        errwin.append(len(bad))
    failed = mean_ci([d["failed_after_kill"] for d in ds])
    ongoing = sum(1 for v in last if v >= length - kill - 2)
    recovery = "never (in 30 s)" if ongoing > len(ds) / 2 else f"{mean_ci(last)[0]:.1f} ± {mean_ci(last)[1]:.1f}"
    rows.append([LABEL[m], f"{failed[0]:.0f} ± {failed[1]:.0f}", recovery, f"{mean_ci(errwin)[0]:.1f}",
                 f"{mean_ci([d['error_rate'] * 100 for d in ds])[0]:.1f}%", len(ds)])
    summary[m] = dict(label=LABEL[m], failed=failed, recovery=recovery, error_seconds=mean_ci(errwin))
for a in axes[2:]:
    a.set_xlabel("seconds (dashed line: a replica is killed)")
fig.supylabel("failed users per second")
fig.suptitle("What users see when a server dies", fontweight="bold")
save(fig, out / "failover_timeline.png")
fig, ax = plt.subplots(figsize=(9, 4.8))
vals = [summary[m]["failed"] for m in MODES]
ax.bar([LABEL[m].replace(", ", "\n") for m in MODES], [v[0] for v in vals], yerr=[v[1] for v in vals], capsize=4, color=[COLORS[3], COLORS[1], COLORS[3], COLORS[2]])
for i, v in enumerate(vals):
    ax.text(i, v[0] + v[1], f" {v[0]:.0f}", ha="center", va="bottom")
ax.set(ylabel="users who failed after the kill", title="Health checks decide the damage")
save(fig, out / "failover_failed.png")
write(res, out, dict(machine=machine, runs=len(data), modes=summary), [
    ("Killing 1 of 4 replicas at 120 users/s", ["Setup", "Failed users (95% CI)", "Last error, s after kill (30 s window)", "Seconds with errors", "Error rate", "Runs"], rows)])
