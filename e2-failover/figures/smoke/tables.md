### Killing 1 of 4 replicas at 120 users/s

| Setup | Failed users (95% CI) | Last error, s after kill | Seconds with errors | Error rate | Runs |
|---|---|---|---|---|---|
| nginx, no checks | 898 ± 0 | never (in 30 s) | 29.0 | 20.2% | 1 |
| nginx, passive checks | 3 ± 0 | 22.0 ± 0.0 | 3.0 | 0.1% | 1 |
| HAProxy, no checks | 897 ± 0 | never (in 30 s) | 30.0 | 20.2% | 1 |
| HAProxy, active checks | 80 ± 0 | 3.0 ± 0.0 | 3.0 | 1.8% | 1 |
