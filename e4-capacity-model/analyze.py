#!/usr/bin/env python3
"""E4: predicted against measured capacity."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot import *
import models

machine, res, out = setup("e4-capacity-model")
pred = json.loads((res / "prediction.json").read_text())
meas6, ci6 = mean_ci([d["goodput"] for d in runs(res, "sat_n6_*.json")])
train = {int(k): v for k, v in pred["measured"].items()}
p, x1 = pred["usl"], pred["x1"]
ceil_design, ceil_meas = 1000 / pred["lock_ms"], max(train.values())
ns = [n / 4 for n in range(4, 41)]
fig, ax = plt.subplots(figsize=(9, 5.2))
ax.plot(ns, [models.usl(p, n) for n in ns], color=COLORS[1], label="USL (fitted to 1,2,4,8)")
ax.plot(ns, [models.bound(x1, ceil_meas, n) for n in ns], color=COLORS[2], label="bound, measured ceiling")
ax.plot(ns, [models.bound(x1, ceil_design, n) for n in ns], "--", color=COLORS[4], label="bound, design ceiling")
ax.plot(list(train), list(train.values()), "o", color="black", label="measured (used to build models)")
ax.errorbar([6], [meas6], yerr=[ci6], marker="*", ms=18, color=COLORS[3], ls="none", label="measured 6 replicas (held out)")
ax.set(xlabel="replicas", ylabel="maximum bookings / s", title="Models fitted on 1, 2, 4, 8 replicas, checked on 6 (held out)")
ax.legend()
save(fig, out / "prediction.png")
names = dict(usl="Universal Scalability Law (fitted)", bound_measured="Bottleneck bound, measured ceiling",
             bound_design="Bottleneck bound, design ceiling (1/lock time)")
rows = [[names[k], f"{v:.0f}", f"{meas6:.0f} ± {ci6:.1f}", f"{(v - meas6) / meas6 * 100:+.1f}%"] for k, v in pred["predicted"].items()]
summary = dict(machine=machine, measured6=[meas6, ci6], predicted=pred["predicted"], usl=p, x1=x1, written=pred["written"],
               errors={k: (v - meas6) / meas6 * 100 for k, v in pred["predicted"].items()})
write(res, out, summary, [("Capacity of 6 replicas", ["Model", "Estimate/s", "Measured/s", "Error"], rows)])
