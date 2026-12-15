# Ticketing Service
A study of scalability, fault tolerance and retry storms in a containerized ticketing service.
Cloud Computing final project, Group 3.

A FastAPI booking service runs as stateless replicas behind HAProxy or nginx, sharing seat
inventory in Redis. k6 sends users at a fixed arrival rate. Everything runs in Docker.

## Requirements
- Docker Desktop (or Docker Engine) with **at least 8 CPUs and 8 GB** assigned
- Python 3.9+
- `pip install -r requirements.txt` (only needed for graphs)

## Experiments
| Folder | Question | Owner |
|---|---|---|
| `e1-scaling/` | How many servers are enough? | Kudzi |
| `e2-failover/` | What happens to users when a server dies? | Aparajita |
| `e3-retry-storm/` | Do retries help recovery or prevent it? | Aparajita |
| `e4-capacity-model/` | Can we predict capacity before measuring it? | Kudzi |

Each folder has `run.py` (measure) and `analyze.py` (graphs and tables).
`common/` holds the service, load script and shared harness. `demo/` is the live demo.

```
python3 run_all.py --smoke          # ~25 min check that everything works
python3 run_all.py                  # the full study, ~10 hours
python3 e3-retry-storm/analyze.py   # graphs for one experiment
```
Finished runs are skipped, so an interrupted run resumes where it stopped.

## Second-machine run (Kudzi)
```
git pull
python3 e1-scaling/run.py --machine kudzi && python3 e4-capacity-model/run.py --machine kudzi
git add e1-scaling/results e4-capacity-model/results && git commit -m "Second-machine results" && git push
```
About 2 hours. Keep the laptop plugged in and awake, and close heavy apps.

## Design choices that affect the numbers
- Each booking costs **8 ms of replica CPU** and holds the store lock for **3.3 ms**. Both are
  set in time, so capacity is predictable and the shared bottleneck is designed in.
- Each replica is limited to 0.5 CPU and handles one request at a time.
- Client timeout is 1 s per attempt.
- All containers share one machine; CPU sets keep store, balancer, replicas and load generator apart.
