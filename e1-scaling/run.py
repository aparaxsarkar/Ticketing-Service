#!/usr/bin/env python3
"""E1 scaling: 1, 2, 4, 8 replicas. Saturation throughput, then an arrival-rate sweep."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "common"))
import lib

r = lib.Runner("e1-scaling", __doc__)
jobs = [dict(id=f"open_n{n}_q{q}_r{i}", n=n, mode="x", rate=q, rep=i)
        for n in (1, 2, 4, 8) for q in ([50, 400] if r.smoke else lib.RATES) for i in range(r.reps)]
r.run("e1", lib.saturation_jobs((1, 2, 4, 8), r.reps) + jobs, lib.open_loop_one())
r.finish()
