// Open-loop load: users arrive at a fixed rate whether or not the service keeps up.
// Each "user" books one ticket and may retry. One log line per user:
//   U,<arrival_s>,<total_ms>,<ok>,<attempts_sent>
import http from 'k6/http';
import { sleep } from 'k6';
import exec from 'k6/execution';

const E = __ENV;
const RATE = +E.RATE || 0, DURATION = +E.DURATION || 20, VUS = +E.VUS || 0;
const BURST = +E.BURST || 0, BURST_AT = +E.BURST_AT || 10, BURST_S = +E.BURST_S || 0;
const RETRIES = +E.RETRIES || 0, BACKOFF = E.BACKOFF === '1', BREAKER = E.BREAKER === '1';
const URL = (E.TARGET || 'http://lb:80') + '/book';
const MAXV = +E.MAXVUS || 500, BURSTV = +E.BURSTVUS || Math.ceil(MAXV / 2);

const scenarios = {};
if (VUS) {
  scenarios.closed = { executor: 'constant-vus', vus: VUS, duration: DURATION + 's' };
} else {
  scenarios.base = { executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s',
    duration: DURATION + 's', preAllocatedVUs: MAXV, maxVUs: MAXV };
  if (BURST && BURST_S) {
    scenarios.burst = { executor: 'constant-arrival-rate', rate: Math.round(BURST * 10), timeUnit: '10s',
      duration: Math.round(BURST_S * 1000) + 'ms', startTime: BURST_AT + 's',
      preAllocatedVUs: BURSTV, maxVUs: BURSTV };
  }
}
export const options = { scenarios, discardResponseBodies: true };

export default function () {
  const arrived = exec.instance.currentTestRunDuration / 1000;
  const t0 = Date.now();
  let ok = 0, sent = 0;
  for (let i = 0; i <= RETRIES; i++) {
    if (i > 0 && BACKOFF) sleep(Math.random() * Math.min(2, 0.1 * 2 ** i)); // full jitter
    if (BREAKER) {
      const a = http.get('http://breaker:8001/allow', { responseType: 'text', timeout: '1s' });
      if (a.status === 200 && !a.json('allow')) break; // fail fast
    }
    const r = http.post(URL, null, { timeout: '1s' });
    sent++;
    ok = r.status === 200 ? 1 : 0;
    if (BREAKER) http.post('http://breaker:8001/report?ok=' + ok, null, { timeout: '1s' });
    if (ok) break;
  }
  console.log(`U,${arrived.toFixed(3)},${Date.now() - t0},${ok},${sent}`);
}

export function handleSummary(data) {
  const d = data.metrics.dropped_iterations;
  return { stdout: `SUMMARY,${d ? d.values.count : 0}\n` };
}
