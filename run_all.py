#!/usr/bin/env python3
"""Run every experiment, then make the graphs. Safe to re-run: finished runs are skipped.

  python3 run_all.py [--machine NAME] [--smoke]
"""
import subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ["e1-scaling", "e4-capacity-model", "e2-failover", "e3-retry-storm"]
args = sys.argv[1:]
failed = list(ORDER)
for attempt in (1, 2):
    still = []
    for folder in failed:
        print(f"===== {time.strftime('%T')} {folder} (attempt {attempt})", flush=True)
        if subprocess.run([sys.executable, "-u", str(ROOT / folder / "run.py"), *args]).returncode:
            still.append(folder)
        else:
            print(f"===== {time.strftime('%T')} {folder} finished", flush=True)
    failed = still
print(f"ALL DONE, incomplete: {failed or 'none'}", flush=True)
sys.exit(1 if failed else 0)
