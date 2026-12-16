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
| `e2-failover/` | What happens to users when a server dies? | Aparajita |
| `e3-retry-storm/` | Do retries help recovery or prevent it? | Aparajita |
| `e1-scaling/` | How many servers are enough? | Kudzi |
| `e4-capacity-model/` | Can a model fitted on small sizes estimate a size left out? | Kudzi |

Each folder has `run.py` (measure) and `analyze.py` (graphs and tables).
`common/` holds the service, load script and shared harness. `demo/` is the live demo.

```
python3 run_all.py --smoke          # ~25 min check that everything works
python3 run_all.py                  # the full study, ~10 hours
python3 e3-retry-storm/analyze.py   # graphs for one experiment
```
Finished runs are skipped, so an interrupted run resumes where it stopped.

## Results (one Apple M5 laptop, 5 repeats per setting, 750 runs)
Raw per-run data is in `*/results/machine1/`; graphs and tables are in `*/figures/machine1/`.

| Experiment | Finding |
|---|---|
| E1 scaling | 1, 2, 4 servers: 60, 120, 240 bookings/s (near-perfect scaling). 6 and 8 servers: 253 and 258, where the shared store is the limit. Past capacity, throughput collapses: 1 server offered 75/s (capacity 60) completes 7/s. |
| E4 capacity model | 6 servers measured 253/s. Models fitted on 1, 2, 4, 8 servers estimate 6 (held out): USL 239 (-5%), design bound 303 (+20%), measured-ceiling bound 258 (+2%). |
| E2 failover | Killing 1 of 4 servers at 120 users/s: 896 users failed with no checks, 77 with active checks, 3 with passive checks (which keep re-probing the dead server every 10 s). |
| E3 retry storms | With 2 or more retries per user, only 2 of 60 runs recovered after a crowd of 2 s or more. Backoff with jitter: 3 of 60. Circuit breaker: 75 of 75. The rule "normal load x (1 + retries) vs capacity" matched 28 of 30 conditions. |

**Report and slides** are in [`deliverables/`](deliverables/). The raw zips from the Windows laptop are in
[`kudzi-zips/`](kudzi-zips/). To run the live demo, see [`demo/README.md`](demo/README.md).

**Second machine.** All four experiments were repeated on a Windows 11 laptop (results in each folder under `results/kudzi/`).
Capacity with 1, 2, 4 and 8 servers was 57, 110, 224 and 272 bookings/s. The failover and retry conclusions matched.

## Second-machine run on Windows (Kudzi)
Runs the whole study. About 25 minutes for the check, then about 11 hours unattended.

1. Install Docker Desktop, Git and Python 3.9+. Start Docker Desktop.
2. In PowerShell, run `docker info --format "{{.NCPU}} CPUs, {{.MemTotal}} bytes"`.
   You need at least 8 CPUs and about 8 GB (8000000000 bytes). If it shows less, create
   `%UserProfile%\.wslconfig` containing the three lines below, run `wsl --shutdown`, and restart Docker.
   ```
   [wsl2]
   processors=8
   memory=8GB
   ```
3. Plug in. Settings > System > Power: set sleep when plugged in to **Never**, and pause Windows Update.
   Close heavy apps.
4. In PowerShell:
   ```
   cd $HOME
   git clone https://github.com/aparaxsarkar/Ticketing-Service
   cd Ticketing-Service
   python run_all.py --smoke
   ```
   It must end with `ALL DONE, incomplete: none`. If it does not, send the screen output.
5. Start the full run and leave it:
   ```
   python run_all.py --machine kudzi
   ```
   If it is interrupted, run the same command again; finished runs are skipped.
6. When it ends (or if asked to stop early), zip each results folder:
   ```
   Compress-Archive -Path e1-scaling\results\kudzi -DestinationPath e1-kudzi.zip -Force
   Compress-Archive -Path e2-failover\results\kudzi -DestinationPath e2-kudzi.zip -Force
   Compress-Archive -Path e3-retry-storm\results\kudzi -DestinationPath e3-kudzi.zip -Force
   Compress-Archive -Path e4-capacity-model\results\kudzi -DestinationPath e4-kudzi.zip -Force
   ```
   Send the four zip files on WhatsApp (attach as documents).

## Design choices that affect the numbers
- Each booking costs **8 ms of replica CPU** and holds the store lock for **3.3 ms**. Both are
  set in time, so capacity is predictable and the shared bottleneck is designed in.
- Each replica is limited to 0.5 CPU and handles one request at a time.
- Client timeout is 1 s per attempt.
- All containers share one machine; CPU sets keep store, balancer, replicas and load generator apart.
