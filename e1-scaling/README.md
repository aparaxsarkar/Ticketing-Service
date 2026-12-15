# E1: scaling

1, 2, 4 and 8 replicas. First a saturation test (fixed users) to find the maximum throughput, then fixed arrival rates from 25 to 400 users/s. HAProxy without health checks, so overloaded servers are not ejected.

```
python3 e1-scaling/run.py [--machine NAME] [--reps N] [--smoke]
python3 e1-scaling/analyze.py [--machine NAME]
```

Raw results: `results/<machine>/` (one JSON summary and one per-user `.gz` file per run). Graphs and tables: `figures/<machine>/`.
