"""Shared circuit breaker (stand-in for the one an API gateway would hold).

closed    : everything allowed; opens if >50% of recent results failed
open      : clients fail fast for OPEN_S seconds
half-open : a trickle of probes; a healthy sample closes it, an unhealthy one reopens it
"""
import time
from collections import deque

from fastapi import FastAPI

WINDOW_S, MIN_SAMPLES, THRESHOLD, OPEN_S, PROBES_PER_S = 2.0, 20, 0.5, 2.0, 10
app = FastAPI()
state, since, results, probes = "closed", 0.0, deque(), deque()


@app.get("/allow")
async def allow():
    global state, since
    now = time.monotonic()
    if state == "open" and now - since >= OPEN_S:
        state, since = "half", now
        results.clear()
        probes.clear()
    if state == "closed":
        return {"allow": True}
    if state == "half":
        while probes and now - probes[0] > 1.0:
            probes.popleft()
        if len(probes) < PROBES_PER_S:
            probes.append(now)
            return {"allow": True}
    return {"allow": False}


@app.post("/report")
async def report(ok: int):
    global state, since
    now = time.monotonic()
    results.append((now, ok))
    while results and now - results[0][0] > WINDOW_S:
        results.popleft()
    fails = sum(1 for _, o in results if not o)
    if state == "closed" and len(results) >= MIN_SAMPLES and fails / len(results) > THRESHOLD:
        state, since = "open", now
    elif state == "half" and len(results) >= 5:
        state, since = ("open" if fails / len(results) > THRESHOLD else "closed"), now
        results.clear()
    return {}
