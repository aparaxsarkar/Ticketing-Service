# E3: retry storm

A short flash crowd (150 extra users/s) hits 2 replicas. Sweeps retries against crowd length (immediate, backoff with jitter, circuit breaker), then retries against normal load. A run counts as recovered if at least 95% of users succeed in its last 8 seconds. It measures its own capacity first.

```
python3 e3-retry-storm/run.py [--machine NAME] [--reps N] [--smoke]
python3 e3-retry-storm/analyze.py [--machine NAME]
```

Raw results: `results/<machine>/` (one JSON summary and one per-user `.gz` file per run). Graphs and tables: `figures/<machine>/`.
