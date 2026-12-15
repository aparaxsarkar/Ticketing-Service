# Live demo

```
python3 demo/demo.py     # then open http://127.0.0.1:8000
```

1. **Kill a server**: one of four dies at second 10.
2. **Send the flash crowd** with 0 retries: it recovers.
3. Let the class choose the retry count: 2 or more stays stuck.
4. Same, with the circuit breaker: it recovers.

Each takes 35 to 60 seconds. Needs Docker, not the internet. Do not run it while experiments are running.
Backup screenshots from real runs are in `screenshots/`.
