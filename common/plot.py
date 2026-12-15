"""Shared statistics and plot style for the analysis scripts."""
import argparse
import json
import math
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
COLORS = ["#2563eb", "#d97706", "#059669", "#dc2626", "#7c3aed", "#475569"]
MARKERS = ["o", "s", "^", "D", "v", "P"]
T95 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26}

plt.rcParams.update({
    "font.size": 13, "axes.titlesize": 14, "axes.titleweight": "bold", "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 100,
    "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False, "lines.linewidth": 2,
})


def mean_ci(xs):
    """Mean and half-width of the 95% confidence interval (Student t)."""
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return (xs[0] if xs else float("nan")), 0.0
    return statistics.mean(xs), T95.get(len(xs) - 1, 2.0) * statistics.stdev(xs) / math.sqrt(len(xs))


def setup(folder):
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="machine1")
    a = ap.parse_args()
    res = ROOT / folder / "results" / a.machine
    fig = ROOT / folder / "figures" / a.machine
    fig.mkdir(parents=True, exist_ok=True)
    return a.machine, res, fig


def runs(res, pattern="*.json"):
    skip = ("environment.json", "prediction.json", "summary.json")
    return [json.loads(p.read_text()) for p in sorted(res.glob(pattern)) if p.name not in skip]


def save(fig, path):
    fig.savefig(path)
    plt.close(fig)


def write(res, fig, summary, tables):
    (fig / "summary.json").write_text(json.dumps(summary, indent=2))
    md = []
    for title, header, rows in tables:
        md += [f"### {title}", "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        md += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]
    (fig / "tables.md").write_text("\n".join(md), encoding="utf-8")
    summary_tables = [dict(title=t, header=h, rows=[[str(c) for c in r] for r in rows]) for t, h, rows in tables]
    (fig / "tables.json").write_text(json.dumps(summary_tables))
    print(f"wrote {fig}")
