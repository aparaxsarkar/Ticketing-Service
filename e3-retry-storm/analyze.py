#!/usr/bin/env python3
"""E3: tipping-point maps, recovery times and timelines."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
from plot import *
from matplotlib.colors import LinearSegmentedColormap

machine, res, out = setup("e3-retry-storm")
data = runs(res, "[AB]_*.json")
cap = data[0]["capacity"]
A = [d for d in data if d["part"] == "A"]
B = [d for d in data if d["part"] == "B"]
CMAP = LinearSegmentedColormap.from_list("rec", ["#dc2626", "#fbbf24", "#16a34a"])

def crowd_end(d):
    return d["burst_at"] + d["burst_s"]

def recovery_time(d):
    """Seconds after the crowd ends until success stays >=95% for the rest of the run (None: never)."""
    tl = d["timeline"][:d["dur"]]
    start = None
    for s in range(int(crowd_end(d)), len(tl)):
        u, ok, _ = tl[s]
        if u and ok / u >= 0.95:
            start = s if start is None else start
        else:
            start = None
    if start is None or not d["recovered"]:
        return None
    return max(0, start - crowd_end(d))

def cell(ds):
    frac = sum(d["recovered"] for d in ds) / len(ds)
    times = [recovery_time(d) for d in ds]
    times = [t for t in times if t is not None]
    return frac, (mean_ci(times)[0] if times else None), len(ds)

def heat(ax, grid, xs, ys, xlabel, ylabel, title):
    z = [[grid[(x, y)][0] if (x, y) in grid else float("nan") for x in xs] for y in ys]
    ax.imshow(z, cmap=CMAP, vmin=0, vmax=1, origin="lower", aspect="auto")
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            if (x, y) in grid:
                frac, t, n = grid[(x, y)]
                text = f"{round(frac * n)}/{n}" + (f"\n{t:.0f}s" if t is not None else "")
                ax.text(i, j, text, ha="center", va="center", fontsize=11, color="black")
    ax.set_xticks(range(len(xs)), xs)
    ax.set_yticks(range(len(ys)), ys)
    ax.set(xlabel=xlabel, ylabel=ylabel, title=title)
    ax.grid(False)

grids, ks = {}, sorted({d["retries"] for d in A})
Ts = sorted({d["burst_s"] for d in A})
for pol in ("immediate", "backoff", "breaker"):
    grid = {}
    for k in ks:
        for T in Ts:
            ds = [d for d in A if d["policy"] == pol and d["retries"] == k and d["burst_s"] == T]
            if pol == "backoff" and k == 0:  # with no retries there is nothing to back off
                ds = [d for d in A if d["policy"] == "immediate" and d["retries"] == 0 and d["burst_s"] == T]
            if ds:
                grid[(T, k)] = cell(ds)
    grids[pol] = grid
TITLES = dict(immediate="Immediate retries", backoff="Backoff + jitter", breaker="Circuit breaker")
for pol, grid in grids.items():
    if grid:
        fig, ax = plt.subplots(figsize=(7.5, 5))
        yk = sorted({k for _, k in grid})
        heat(ax, grid, Ts, yk, "flash crowd length (s)", "retries per user", f"{TITLES[pol]}: runs that recovered")
        save(fig, out / f"map_{pol}.png")
fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
for ax, (pol, grid) in zip(axes, grids.items()):
    if grid:
        heat(ax, grid, Ts, sorted({k for _, k in grid}), "crowd length (s)", "retries", TITLES[pol])
save(fig, out / "map_all.png")

loads, kb = sorted({d["load"] for d in B}), sorted({d["retries"] for d in B})
gridB = {(u, k): cell([d for d in B if d["load"] == u and d["retries"] == k]) for u in loads for k in kb
         if any(d["load"] == u and d["retries"] == k for d in B)}
agree = None
if gridB:
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    heat(ax, gridB, loads, kb, "normal load as a fraction of capacity", "retries per user", "Where theory says it tips (black line)")
    # theory: every attempt times out, so demand = load x (1 + k); stuck when that exceeds capacity
    for i, u in enumerate(loads):
        safe = [j for j, k in enumerate(kb) if u * (1 + k) < 1]
        edge = (max(safe) + 0.5) if safe else -0.5
        ax.plot([i - 0.5, i + 0.5], [edge, edge], color="black", lw=4)
        if i:
            ax.plot([i - 0.5, i - 0.5], [prev, edge], color="black", lw=4)
        prev = edge
    save(fig, out / "map_load.png")
    hits = [(gridB[(u, k)][0] > 0.5) == (u * (1 + k) < 1) for u, k in gridB]
    agree = (sum(hits), len(hits))

def avg_line(ds, fn):
    length = min(len(d["timeline"]) for d in ds) - 2
    return [mean_ci([fn(d["timeline"][s]) for d in ds])[0] for s in range(length)]

longT = max(Ts)
picks = [("immediate", 0, "no retries"), ("immediate", 3, "3 immediate retries"), ("backoff", 3, "3 retries, backoff"), ("breaker", 3, "3 retries, circuit breaker")]
fig, axes = plt.subplots(2, 2, figsize=(13, 6.2), sharex=True, sharey=True)
axes = axes.flatten()
for ax, (pol, k, label) in zip(axes, picks):
    ds = [d for d in A if d["policy"] == pol and d["retries"] == k and d["burst_s"] == longT]
    if not ds:
        continue
    att = avg_line(ds, lambda r: r[2])
    ok = avg_line(ds, lambda r: r[1])
    ax.plot(att, color=COLORS[3], label="attempts sent to servers")
    ax.plot(ok, color=COLORS[2], label="users who succeeded")
    ax.axhline(cap, color="#64748b", ls=":", lw=1.5, label="capacity")
    ax.axvspan(ds[0]["burst_at"], ds[0]["burst_at"] + longT, color="#94a3b8", alpha=0.3, label="flash crowd")
    ax.set_title(label, loc="left")
axes[0].legend(ncol=2, fontsize=11)
for a in axes[2:]:
    a.set_xlabel("time users arrived (s)")
fig.supylabel("per second")
save(fig, out / "timelines.png")

def rows_for(grid, xs):
    ys = sorted({k for _, k in grid})
    return [[k] + [f"{round(grid[(x, k)][0] * grid[(x, k)][2])}/{grid[(x, k)][2]}" +
                   (f" ({grid[(x, k)][1]:.0f} s)" if grid[(x, k)][1] is not None else "") if (x, k) in grid else "-" for x in xs] for k in ys]

tables = [(f"{TITLES[p]}: runs recovered (mean recovery time)", ["Retries \\ crowd s"] + [str(t) for t in Ts], rows_for(g, Ts))
          for p, g in grids.items() if g]
if gridB:
    tables.append(("Retries against normal load (4 s crowd)", ["Retries \\ load"] + [str(u) for u in loads], rows_for(gridB, loads)))
enc = lambda g: {f"{x}|{k}": v for (x, k), v in g.items()}
write(res, out, dict(machine=machine, runs=len(data), capacity=cap, rate_A=A[0]["rate"], bursts=Ts, retries=ks,
                     grids={p: enc(g) for p, g in grids.items()}, loadgrid=enc(gridB), theory_agree=agree), tables)
