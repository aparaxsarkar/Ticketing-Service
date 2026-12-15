#!/usr/bin/env python3
"""E4 capacity model: predict 6 replicas from E1, save the prediction, THEN measure 6 replicas."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import lib
import models

r = lib.Runner("e4-capacity-model", __doc__)
e1 = lib.ROOT / "e1-scaling" / "results" / r.machine
if not all(list(e1.glob(f"sat_n{n}_r*.json")) for n in (1, 2, 4, 8)):
    sys.exit(f"Run e1-scaling first (same --machine): no saturation results in {e1}")
pred = r.out / "prediction.json"
if not pred.exists():
    if list(r.out.glob("sat_n6_*.json")):
        sys.exit("6-replica results exist without a saved prediction; delete them first")
    m = models.predict(lib.capacities(e1, (1, 2, 4, 8)), 6, lib.LOCK_MS)
    m["written"] = time.strftime("%F %T")
    lib.write_atomic(pred, json.dumps(m, indent=2))
    print("prediction saved:", json.dumps(m["predicted"]), flush=True)
jobs = [dict(id=f"open_n6_q{q}_r{i}", n=6, mode="x", rate=q, rep=i) for q in ([50, 400] if r.smoke else lib.RATES) for i in range(r.reps)]
r.run("e4", lib.saturation_jobs((6,), r.reps) + jobs, lib.open_loop_one())
r.finish()
