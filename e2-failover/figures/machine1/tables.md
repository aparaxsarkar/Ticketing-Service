### Killing 1 of 4 replicas at 120 users/s

| Setup | Failed users (95% CI) | Last error, s after kill (30 s window) | Seconds with errors | Error rate | Runs |
|---|---|---|---|---|---|
| nginx, no checks | 896 ± 1 | never (in 30 s) | 29.0 | 20.2% | 5 |
| nginx, passive checks | 3 ± 0 | 22.0 ± 0.0 | 3.0 | 0.1% | 5 |
| HAProxy, no checks | 896 ± 2 | never (in 30 s) | 29.0 | 20.2% | 5 |
| HAProxy, active checks | 77 ± 6 | 3.0 ± 0.0 | 3.0 | 1.7% | 5 |
