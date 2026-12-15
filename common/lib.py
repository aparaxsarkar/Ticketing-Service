"""Shared harness: stack, load generator, resumable run loop. Standard library + Docker only."""
import argparse, collections, gzip, json, math, os, platform, random, statistics, subprocess, sys, threading, time, urllib.request
from pathlib import Path

COMMON = Path(__file__).resolve().parent
ROOT = COMMON.parent
PROJ = "ticketstorm"
CPU_MS, LOCK_MS, REPLICA_CPUS = 8, 3.3, 0.5
K6_IMAGE = "grafana/k6:2.4.0"


# ---------------------------------------------------------------- docker
def sh(*args, check=True, timeout=120, **kw):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(args)}\n{r.stderr[-2000:]}")
    return r


def wait_docker(limit=3600):
    """Block until the Docker engine answers (it may restart or update during a long run)."""
    start = time.time()
    while True:
        try:
            if sh("docker", "info", check=False, timeout=30).returncode == 0:
                return
        except subprocess.TimeoutExpired:
            pass
        if time.time() - start > limit:
            raise RuntimeError("Docker did not come back")
        print("  waiting for Docker...", flush=True)
        if sys.platform == "darwin":
            subprocess.run(["open", "-ga", "Docker"], check=False)
        time.sleep(20)


def cpusets():
    n = int(sh("docker", "info", "-f", "{{.NCPU}}").stdout)
    if n < 8:
        sys.exit("Give Docker at least 8 CPUs (Docker Desktop > Settings > Resources).")
    return {"redis": "0", "lb": "1", "app": "2-5", "k6": f"6-{min(n, 10) - 1}"}


def ensure_images():
    if sh("docker", "image", "inspect", "ticket-app", check=False).returncode:
        sh("docker", "build", "-t", "ticket-app", str(COMMON / "app"), timeout=900)
    for image in ("redis:7-alpine", "nginx:1.27-alpine", "haproxy:3.0-alpine", K6_IMAGE):
        if sh("docker", "image", "inspect", image, check=False).returncode:
            sh("docker", "pull", image, timeout=900)


# ---------------------------------------------------------------- stack
def lb_config(mode, n):
    names = [f"app{i}" for i in range(1, n + 1)]
    if mode.startswith("nginx"):
        fails = "max_fails=0" if mode == "nginx-none" else "max_fails=1 fail_timeout=10s"
        servers = "".join(f"    server {s}:8000 {fails};\n" for s in names)
        return f"""events {{ worker_connections 16384; }}
http {{
  access_log off;
  upstream app {{
{servers}  }}
  server {{
    listen 80 backlog=4096;
    location / {{
      proxy_pass http://app;
      proxy_connect_timeout 500ms;
      proxy_next_upstream off;
    }}
  }}
}}
"""
    check = " check inter 1s fall 2 rise 2" if mode == "haproxy-active" else ""
    servers = "".join(f"  server {s} {s}:8000{check}\n" for s in names)
    return f"""global
  maxconn 20000
defaults
  mode http
  retries 0
  no option abortonclose
  timeout connect 500ms
  timeout client 60s
  timeout server 60s
  timeout check 1s
frontend web
  bind *:80
  default_backend app
frontend stats
  bind *:8404
  stats enable
  stats uri /
  stats refresh 1s
backend app
  balance roundrobin
{servers}"""


def compose(n, mode, cpus):
    nginx = mode.startswith("nginx")
    target = "/etc/nginx/nginx.conf" if nginx else "/usr/local/etc/haproxy/haproxy.cfg"
    s = f"""name: {PROJ}
services:
  redis:
    image: redis:7-alpine
    cpuset: "{cpus['redis']}"
    mem_limit: 256m
    command: redis-server --save "" --appendonly no --enable-debug-command yes
  breaker:
    image: ticket-app
    cpuset: "{cpus['k6']}"
    command: uvicorn breaker:app --host 0.0.0.0 --port 8001 --log-level warning --no-access-log
  lb:
    image: {'nginx:1.27-alpine' if nginx else 'haproxy:3.0-alpine'}
    cpuset: "{cpus['lb']}"
    mem_limit: 512m
    ulimits: {{nofile: 65535}}
    ports: ["127.0.0.1:8080:80", "127.0.0.1:8404:8404"]
    configs:
      - source: lbcfg
        target: {target}
    depends_on: [{', '.join(f'app{i}' for i in range(1, n + 1))}]
"""
    for i in range(1, n + 1):
        s += f"""  app{i}:
    image: ticket-app
    cpuset: "{cpus['app']}"
    cpus: {REPLICA_CPUS}
    mem_limit: 256m
    ulimits: {{nofile: 65535}}
    environment: {{CPU_MS: "{CPU_MS}", LOCK_MS: "{LOCK_MS}"}}
    command: uvicorn main:app --host 0.0.0.0 --port 8000 --backlog 4096 --log-level warning --no-access-log --timeout-keep-alive 30
"""
    body = lb_config(mode, n).replace("$", "$$")  # '$' is special in compose files
    s += "configs:\n  lbcfg:\n    content: |\n" + "".join(f"      {l}\n" for l in body.splitlines())
    return s


class Stack:
    def __init__(self):
        self.cpus = cpusets()
        self.current = None
        self.file = ROOT / ".compose.yml"

    def dc(self, *a, **kw):
        return sh("docker", "compose", "-f", str(self.file), *a, **kw)

    def wait_ready(self, n):
        deadline, seen = time.time() + 60, set()
        while time.time() < deadline:
            try:
                req = urllib.request.Request("http://127.0.0.1:8080/book", method="POST")
                seen.add(json.load(urllib.request.urlopen(req, timeout=3))["replica"])
                if len(seen) >= n:
                    return
            except Exception:
                time.sleep(0.2)
        raise RuntimeError(f"stack not ready: {len(seen)}/{n} replicas answered")

    def fresh(self, n, mode):
        """Bring up the requested stack with empty queues."""
        apps = [f"app{i}" for i in range(1, n + 1)]
        if self.current != (n, mode):
            self.down()
            self.file.write_text(compose(n, mode, self.cpus))
            self.dc("up", "-d", timeout=300)
            self.current = (n, mode)
        else:
            self.dc("kill", "lb", *apps, "breaker", check=False)
            self.dc("start", "breaker", *apps)
            self.dc("start", "lb")
        self.wait_ready(n)

    def down(self):
        self.current = None
        if self.file.exists():
            self.dc("down", "-t", "0", "--remove-orphans", check=False, timeout=300)


# ---------------------------------------------------------------- load generator
def cpu_snapshot(out):
    r = sh("docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}} {{.MemUsage}}", check=False, timeout=30)
    for line in r.stdout.split("\n"):
        if line.startswith(PROJ) or line.startswith("k6run"):
            name, cpu, mem = line.split()[:3]
            key = name.replace(PROJ + "-", "").rsplit("-", 1)[0]
            out[key] = float(cpu.rstrip("%"))
            units = {"GiB": 1024, "MiB": 1, "KiB": 1 / 1024, "B": 1 / 1024 / 1024}
            unit = next(u for u in units if mem.endswith(u))
            out[key + "_mem_mb"] = round(float(mem[:-len(unit)]) * units[unit], 1)


def k6(cpus, env, mid=None, mid_at=None, on_user=None):
    """Run one load test. Returns (users, dropped). users: (arrival_s, total_ms, ok, attempts)."""
    sh("docker", "rm", "-f", "k6run", check=False)
    cmd = ["docker", "run", "--rm", "-i", "--name", "k6run", "--network", f"{PROJ}_default",
           "--cpuset-cpus", cpus["k6"], "--memory", "5g", "--ulimit", "nofile=65535:65535"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [K6_IMAGE, "run", "--quiet", "--log-format", "raw", "--no-usage-report", "-"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace")
    p.stdin.write((COMMON / "load" / "test.js").read_text(encoding="utf-8"))
    p.stdin.close()
    users, dropped, other, started, errors = [], 0, [], threading.Event(), []

    def read(stream):
        nonlocal dropped
        for line in stream:
            if line.startswith("U,"):
                _, a, ms, ok, sent = line.strip().split(",")
                users.append((float(a), int(ms), int(ok), int(sent)))
                started.set()
                if on_user:
                    on_user(users[-1])
            elif line.startswith("SUMMARY,"):
                dropped = int(float(line.split(",")[1]))
            elif len(other) < 20:
                other.append(line.strip())

    readers = [threading.Thread(target=read, args=(s,), daemon=True) for s in (p.stdout, p.stderr)]
    for t in readers:
        t.start()

    # watchdog: a test that overruns is killed and reported as a failure, never waited on forever
    limit = float(env.get("DURATION", 30)) + 180
    hung = threading.Event()

    def kill_hung():
        hung.set()
        sh("docker", "kill", "k6run", check=False, timeout=30)
        p.kill()

    watchdog = threading.Timer(limit, kill_hung)
    watchdog.start()
    timer = None
    try:
        if mid and started.wait(90):
            first = users[0]
            elapsed = first[0] + first[1] / 1000  # test-clock time at which the first user finished

            def run_mid():
                try:
                    mid()
                except Exception as e:
                    errors.append(e)

            timer = threading.Timer(max(0, mid_at - elapsed), run_mid)
            timer.start()
        p.wait(timeout=limit + 30)
        for t in readers:
            t.join(timeout=60)
    finally:
        watchdog.cancel()
        if timer:
            timer.cancel()
            timer.join(timeout=60)
        if p.poll() is None:
            p.kill()
    if hung.is_set():
        raise RuntimeError("load test hung and was killed")
    if errors:
        raise RuntimeError(f"mid-run action failed: {errors[0]}")
    if p.returncode or not users:
        raise RuntimeError("k6 failed:\n" + "\n".join(other))
    return users, dropped


# ---------------------------------------------------------------- results
def pct(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(math.ceil(q * len(xs))) - 1)]


def summarise(users, dropped, lo, hi):
    """Stats over users who arrived in [lo, hi)."""
    w = [u for u in users if lo <= u[0] < hi]
    good = [u for u in w if u[2]]
    lat = [u[1] for u in w]
    return dict(users=len(w), ok=len(good), goodput=len(good) / (hi - lo), offered=len(w) / (hi - lo),
                error_rate=1 - len(good) / len(w) if w else 1.0, attempts=sum(u[3] for u in w),
                p50=pct(lat, .5), p95=pct(lat, .95), p99=pct(lat, .99), dropped=dropped)


def timeline(users):
    """Per second of arrival time: [users, succeeded, attempts sent]."""
    b = collections.defaultdict(lambda: [0, 0, 0])
    for a, _, ok, sent in users:
        row = b[int(a)]
        row[0] += 1
        row[1] += ok
        row[2] += sent
    return [b.get(s, [0, 0, 0]) for s in range(max(b) + 1)]


def write_atomic(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def save(path, data, users):
    data["timeline"] = timeline(users)
    with gzip.open(path.with_suffix(".users.gz"), "wt") as f:
        f.writelines(f"{a},{ms},{ok},{s}\n" for a, ms, ok, s in users)
    write_atomic(path, json.dumps(data))  # written last: its presence marks the run as done


def load(out, pattern="*.json"):
    return [json.loads(p.read_text()) for p in sorted(out.glob(pattern)) if p.name not in ("environment.json", "prediction.json")]


class Runner:
    def __init__(self, folder, description):
        ap = argparse.ArgumentParser(description=description)
        ap.add_argument("--machine", default="machine1", help="results/<machine>/")
        ap.add_argument("--reps", type=int, default=5)
        ap.add_argument("--smoke", action="store_true", help="a few short runs into results/smoke, to check that everything works")
        a = ap.parse_args()
        self.smoke = a.smoke
        self.reps = 1 if a.smoke else a.reps
        self.machine = "smoke" if a.smoke else a.machine
        self.out = ROOT / folder / "results" / self.machine
        self.out.mkdir(parents=True, exist_ok=True)
        wait_docker()
        ensure_images()
        self.stack = Stack()
        self.missing = []
        info = sh("docker", "info", "-f", "{{.NCPU}} CPUs, {{.MemTotal}} bytes, {{.ServerVersion}}, {{.Architecture}}").stdout.strip()
        write_atomic(self.out / "environment.json", json.dumps(dict(
            host=platform.platform(), docker=info, cpusets=self.stack.cpus, replica_cpus=REPLICA_CPUS,
            cpu_ms=CPU_MS, lock_ms=LOCK_MS, reps=self.reps, k6=K6_IMAGE), indent=2))

    def run(self, name, jobs, one):
        """Run every job that has no result yet; retry failures; two passes."""
        path = lambda j: self.out / (j["id"] + ".json")
        for attempt_pass in (1, 2):
            todo = [j for j in jobs if not path(j).exists()]
            random.Random(attempt_pass).shuffle(todo)
            # one full repeat at a time: an interrupted night still covers every setting
            todo.sort(key=lambda j: (j["rep"], j["n"], j["mode"]))
            t0 = time.time()
            for i, j in enumerate(todo, 1):
                for attempt in range(3):
                    try:
                        one(self.stack, j, path(j))
                        break
                    except Exception as e:
                        print(f"  attempt {attempt + 1} failed for {j['id']}: {str(e)[:600]}", flush=True)
                        self.stack.current = None
                        wait_docker()
                        time.sleep(5)
                eta = (time.time() - t0) / i * (len(todo) - i) / 60
                print(f"{time.strftime('%T')} [{name} pass{attempt_pass}] {i}/{len(todo)} {j['id']}  eta {eta:.0f} min", flush=True)
        self.missing += [j["id"] for j in jobs if not path(j).exists()]

    def finish(self):
        self.stack.down()
        if self.missing:
            print(f"MISSING {len(self.missing)} runs: {self.missing}", flush=True)
            sys.exit(1)
        print("COMPLETE", flush=True)


# ---------------------------------------------------------------- experiment building blocks
def open_loop_one(warm=3, dur=15):
    """E1/E4 run: fixed arrival rate (or fixed users when job has 'vus'), measured after warm-up."""
    def one(stack, j, path):
        stack.fresh(j["n"], "haproxy-none")
        cpu = {}
        env = dict(DURATION=warm + dur)
        if j.get("vus"):
            env["VUS"] = j["vus"]
        else:
            env.update(RATE=j["rate"], MAXVUS=max(100, int(j["rate"] * 1.6)))
        users, dropped = k6(stack.cpus, env, mid=lambda: cpu_snapshot(cpu), mid_at=warm + dur / 2)
        d = dict(j, cpu=cpu, **summarise(users, dropped, warm, warm + dur))
        if dropped > 0.01 * d["users"]:
            raise RuntimeError(f"load generator dropped {dropped} users")
        save(path, d, users)
    return one


def saturation_jobs(ns, reps):
    # closed loop: a fixed number of users per replica, to measure the throughput ceiling
    return [dict(id=f"sat_n{n}_r{r}", n=n, mode="x", vus=8 * n, rep=r) for n in ns for r in range(reps)]


def capacities(out, ns):
    return {n: statistics.mean(d["goodput"] for d in load(out, f"sat_n{n}_r*.json")) for n in ns}


RATES = [25, 50, 75, 100, 150, 200, 250, 300, 350, 400]
