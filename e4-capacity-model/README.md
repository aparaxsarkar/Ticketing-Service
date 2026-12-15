# E4: capacity model

Builds two models from E1, saves their prediction for 6 replicas, and only then measures 6 replicas. Run E1 first with the same --machine.

```
python3 e4-capacity-model/run.py [--machine NAME] [--reps N] [--smoke]
python3 e4-capacity-model/analyze.py [--machine NAME]
```

Raw results: `results/<machine>/` (one JSON summary and one per-user `.gz` file per run). Graphs and tables: `figures/<machine>/`.
