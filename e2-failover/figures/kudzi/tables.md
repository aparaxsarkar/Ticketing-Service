### Killing 1 of 4 replicas at 120 users/s

| Setup | Failed users (95% CI) | Last error, s after kill (30 s window) | Seconds with errors | Error rate | Runs |
|---|---|---|---|---|---|
| nginx, no checks | 868 ± 6 | never (in 30 s) | 25.2 | 19.9% | 5 |
| nginx, passive checks | 3 ± 1 | never (in 30 s) | 2.6 | 0.1% | 5 |
| HAProxy, no checks | 867 ± 7 | never (in 30 s) | 25.2 | 19.9% | 5 |
| HAProxy, active checks | 77 ± 9 | 3.2 ± 1.4 | 3.0 | 1.8% | 5 |
