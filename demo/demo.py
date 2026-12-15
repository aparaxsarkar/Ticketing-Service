#!/usr/bin/env python3
"""Live demo: open http://127.0.0.1:8000 . Needs Docker; needs no internet once images exist."""
import collections, csv, io, json, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import lib

state = dict(running=False, status="Ready", title="", series={}, note="")
lock = threading.Lock()
stack = None


def on_user(u):
    arrived, ms, ok, sent = u
    second = int(arrived + ms / 1000)  # shown at the moment the user gets an answer
    with lock:
        row = state["series"].setdefault(second, [0, 0, 0])
        row[0 if ok else 1] += 1
        row[2] += sent


def run(scenario, retries, breaker):
    try:
        lib.wait_docker(120)
        if scenario == "kill":
            state.update(title="Kill 1 of 4 servers (active health checks)", status="Starting 4 servers...")
            stack.fresh(4, "haproxy-active")
            state["status"] = "Load running: 120 users/s. A server dies at second 10."

            def kill():
                stack.dc("kill", "app2")
                state["status"] = "app2 killed. The load balancer should route around it."

            lib.k6(stack.cpus, dict(RATE=120, DURATION=30, MAXVUS=300), mid=kill, mid_at=10, on_user=on_user)
        else:
            state.update(title=f"Flash crowd, {retries} retries" + (", circuit breaker ON" if breaker else ""),
                         status="Starting 2 servers...")
            stack.fresh(2, "haproxy-none")
            state["status"] = "48 users/s normal load. A 4 second flash crowd starts at second 6."
            lib.k6(stack.cpus, dict(RATE=48, DURATION=50, BURST=150, BURST_AT=6, BURST_S=4, RETRIES=retries,
                                    BREAKER=int(breaker), MAXVUS=300, BURSTVUS=700), on_user=on_user)
        last = max(state["series"])
        tail = [state["series"].get(s, [0, 0, 0]) for s in range(last - 8, last - 1)]
        ok, bad = sum(r[0] for r in tail), sum(r[1] for r in tail)
        healthy = ok and ok / (ok + bad) >= 0.95
        state["status"] = "RECOVERED" if healthy else "STILL STUCK: the crowd left long ago, the retries did not"
    except Exception as e:
        state["status"] = f"Demo error: {str(e)[:300]}"
        stack.current = None
    finally:
        state["running"] = False


def servers():
    try:
        text = urllib.request.urlopen("http://127.0.0.1:8404/;csv", timeout=0.5).read().decode()
        rows = csv.DictReader(io.StringIO(text.lstrip("# ")))
        return [dict(name=r["svname"], status=r["status"]) for r in rows if r["svname"].startswith("app")]
    except Exception:
        return []


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/state"):
            with lock:
                body = json.dumps(dict(state, servers=servers())).encode()
            return self.send(body, "application/json")
        self.send((HERE / "index.html").read_bytes(), "text/html; charset=utf-8")

    def do_POST(self):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
        scenario = q.get("scenario")
        retries = q.get("retries", "0")
        if scenario not in ("kill", "crowd") or retries not in "012345" or len(retries) != 1:
            return self.send(b"bad request", "text/plain")
        with lock:
            if state["running"]:
                return self.send(b"busy", "text/plain")
            state.update(running=True, series={}, status="Starting...")
        threading.Thread(target=run, args=(scenario, int(retries), q.get("breaker") == "1"), daemon=True).start()
        self.send(b"ok", "text/plain")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    lib.ensure_images()
    stack = lib.Stack()
    print("Open http://127.0.0.1:8000   (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stack.down()
