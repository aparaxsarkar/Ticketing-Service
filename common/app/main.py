"""Ticket-booking replica.

Each booking costs a fixed amount of replica CPU, then takes the inventory lock in the shared
store for a fixed time. Both costs are set in time (not loop counts) so runs are repeatable.
"""
import hashlib
import os
import socket
import time

import redis
from fastapi import FastAPI

CPU_MS = float(os.getenv("CPU_MS", "8"))
LOCK_MS = float(os.getenv("LOCK_MS", "3.3"))
db = redis.Redis(host="redis", socket_timeout=30)
app = FastAPI()


def work(seconds):
    end = time.thread_time() + seconds
    while time.thread_time() < end:
        hashlib.sha256(b"ticket" * 100).digest()


@app.get("/health")
async def health():
    return {"ok": True}


# Deliberately single-threaded: one request at a time per replica, the rest queue.
@app.post("/book")
async def book():
    work(CPU_MS / 1000)
    # MULTI runs atomically: the store serves nobody else while this seat is being committed.
    tx = db.pipeline(transaction=True)
    tx.execute_command("DEBUG", "SLEEP", LOCK_MS / 1000)
    tx.decr("seats")
    seat = tx.execute()[-1]
    return {"seat": seat, "replica": socket.gethostname()}
