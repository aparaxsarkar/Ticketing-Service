# E2: failure

One of 4 replicas is killed at second 10 of a steady 120 users/s. Compares nginx without checks, nginx with passive checks, HAProxy without checks and HAProxy with active checks.

```
python3 e2-failover/run.py [--machine NAME] [--reps N] [--smoke]
python3 e2-failover/analyze.py [--machine NAME]
```

Raw results: `results/<machine>/` (one JSON summary and one per-user `.gz` file per run). Graphs and tables: `figures/<machine>/`.
