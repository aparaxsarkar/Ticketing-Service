### Immediate retries: runs recovered (mean recovery time)

| Retries \ crowd s | 1 | 6 |
|---|---|---|
| 0 | 1/1 (0 s) | 1/1 (5 s) |
| 5 | 1/1 (0 s) | 0/1 |

### Backoff + jitter: runs recovered (mean recovery time)

| Retries \ crowd s | 1 | 6 |
|---|---|---|
| 0 | 1/1 (0 s) | 1/1 (5 s) |
| 5 | 1/1 (0 s) | 0/1 |

### Circuit breaker: runs recovered (mean recovery time)

| Retries \ crowd s | 1 | 6 |
|---|---|---|
| 5 | 1/1 (0 s) | 1/1 (3 s) |

### Retries against normal load (4 s crowd)

| Retries \ load | 0.2 | 0.7 |
|---|---|---|
| 0 | 1/1 (1 s) | 1/1 (10 s) |
| 5 | 0/1 | 0/1 |
