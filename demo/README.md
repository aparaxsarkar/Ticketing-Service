# Live demo

A web page that runs the real ticket service and shows, second by second, who gets a ticket and who fails.
It is slide 25 of the presentation (about 3 minutes). Backup screenshots are on slide 31.

## Run it on Windows (PowerShell)

1. Start **Docker Desktop** and wait until it says it is running. Plug the laptop in.
2. Get a fresh copy. The repository history changed, so do not reuse an older clone:
   ```
   cd $HOME
   git clone https://github.com/aparaxsarkar/Ticketing-Service ticket-demo
   cd ticket-demo
   ```
3. Start the demo:
   ```
   python demo/demo.py
   ```
4. When it prints `Open http://127.0.0.1:8000`, open that address in a browser.
5. When finished, press **Ctrl+C** in PowerShell.

On a Mac it is the same, with `python3` instead of `python`. It needs Python 3.9+ and Docker, nothing to
`pip install`. The first start may need the internet to fetch or build the Docker images; after that it does not.

## What to click, and what you should see

The page is titled **Can the ticket site survive?** Green bars are users who got a ticket, red bars are users
who failed, and the yellow line is requests hitting the servers. Wait for each step to finish before the next.

| Step | Click | You should see | About |
|---|---|---|---|
| 1 | **1. Kill a server** | Four servers up, then `app2` goes down. A short patch of red, then green: **RECOVERED** | 35 s |
| 2 | Retries per user **0**, then **2. Send the flash crowd** | Red during the crowd, then green: **RECOVERED** | 55 s |
| 3 | Retries **3** (or the class's choice), then **2. Send the flash crowd** | Red stays, yellow line stays near 190: **STILL STUCK** | 55 s |
| 4 | Same number, tick **circuit breaker**, send again | Red for a while, then green: **RECOVERED** | 55 s |

**If the class picks the number:** 0 recovers, 2 or more should stay stuck. With 1 it is close to the line,
so do not promise a result.

**Time:** the four steps take about 3.3 minutes by themselves, so talk while they run. If short, skip step 2.

## Before presenting
1. Run all four steps once.
2. Record that run as a backup: open **Snipping Tool**, choose the video (record) option, and select the
   browser window area.
3. Keep the page open in a browser tab and switch to it from the slides with **Alt+Tab**.
4. Do not run experiments at the same time.

## If something goes wrong
- **Docker error on the page or in PowerShell:** check Docker Desktop is running, then start the demo again.
- **"Address already in use":** another copy of the demo is still open. Close that window and start again.
- **A button does nothing:** a step is still running. Wait for it to finish.
- **Containers left running afterwards:** in the `ticket-demo` folder run `docker compose -f .compose.yml down`.
- **Still failing during the talk:** show the screenshots on slide 31, or your recording.

The demo has been tested on macOS. The experiments ran on Windows, but the demo page itself has not been tried
there yet, so do the practice run early.
