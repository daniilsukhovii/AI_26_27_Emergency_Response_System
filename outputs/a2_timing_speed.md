# A2 planner speed (D-25 options 1–3): measurements

Branch a2/speed. Machine: 16 cores, 7.5 GB RAM. Every run: seed 73, split evaluation, `--after-job on-site`, Δ = 15 s, H = 43 200 s, generator source, `simulate_day` only (no validator). Every command ran under `ulimit -v 3000000` with at most 2 runs at a time.

## 5a. Equivalence on a full day (eval day 0, scale 1.0, --a1-kernels, node limit 50)

Commands:

```bash
python src/experiments/timing.py --modes a1 --days 0 --scales 1.0 --csp-node-limit 50 --limit 1800 --jobs 1 --out outputs/a2_speed/eq_cache.md
python src/experiments/timing.py --modes a1 --days 0 --scales 1.0 --csp-node-limit 50 --limit 1800 --jobs 1 --reference --out outputs/a2_speed/eq_ref.md
```

| path | completed | wall time | planner calls | CSP nodes | calls at node limit | assignments | unhandled | call p50 / p99 / max | peak RSS | SHA-256 decisions | SHA-256 whole SimulationResult |
|---|---|---|---|---|---|---|---|---|---|---|---|
| memoised (default) | yes | 59.9 s | 3139 | 99848 | 1762 | 392 | 3 | 10.4 / 133.1 / 150.2 ms | 144 MB | `8dd782b88c2cbef6` | `4647b4865fc3b762` |
| reference (--reference) | yes | 259.3 s | 3139 | 99848 | 1762 | 392 | 3 | 46.5 / 314.6 / 481.1 ms | 42 MB | `8dd782b88c2cbef6` | `4647b4865fc3b762` |

Identical SimulationResult (repr hash, event log included): **yes**. Speed-up of the whole day: **4.3×**.

## 5b. Grid with the cache (stopped after 15 min; sim time reached is reported)

```bash
python src/experiments/timing.py --modes a1 greedy --days 0 1 --scales 1.0 1.3 --csp-node-limit 50 200 1000 5000 --limit 900 --jobs 2 --out outputs/a2_speed/grid.md
```

Setting: seed 73, split evaluation, `--after-job on-site`, Δ = 15 s, H = 43 200 s; generator source; `simulate_day` only (no validator, no statistics). Wall-time limit 900 s per run; 2 runs in parallel, one process each.

| day | scale | run | completed | wall time | sim time reached (s) | planner calls | call p50 / p99 / max | calls at node limit | CSP nodes | pending max / mean | peak RSS | result SHA-256 (first 12) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1.0 | --a1-kernels, limit 50 | yes | 64.9 s | 43200 | 3139 | 11.0 ms / 158.3 ms / 189.1 ms | 1762 (56.1 %) | 99848 | 29 / 10.3 | 145 MB | 8dd782b88c2c |
| 1 | 1.0 | --a1-kernels, limit 50 | yes | 2.4 min | 43200 | 3097 | 32.9 ms / 194.0 ms / 246.6 ms | 2920 (94.3 %) | 148253 | 32 / 18.3 | 160 MB | 1d86617ff5fa |
| 0 | 1.3 | --a1-kernels, limit 50 | yes | 115.5 s | 43200 | 3056 | 25.5 ms / 189.3 ms / 242.4 ms | 2385 (78.0 %) | 122640 | 46 / 19.2 | 164 MB | 401fc221d5cf |
| 1 | 1.3 | --a1-kernels, limit 50 | yes | 3.8 min | 43200 | 2590 | 66.1 ms / 313.5 ms / 375.0 ms | 2010 (77.6 %) | 103694 | 70 / 38.5 | 181 MB | 6be8c96e7a8a |
| 0 | 1.0 | --a1-kernels, limit 200 | yes | 3.7 min | 43200 | 3149 | 25.3 ms / 325.8 ms / 466.2 ms | 1569 (49.8 %) | 339310 | 29 / 10.0 | 211 MB | 60171355ccc7 |
| 1 | 1.0 | --a1-kernels, limit 200 | yes | 8.2 min | 43200 | 3078 | 149.2 ms / 363.4 ms / 570.5 ms | 2870 (93.2 %) | 580094 | 31 / 18.0 | 214 MB | 4d2255dad2ca |
| 0 | 1.3 | --a1-kernels, limit 200 | yes | 7.5 min | 43200 | 3100 | 113.6 ms / 434.9 ms / 803.2 ms | 2402 (77.5 %) | 497638 | 46 / 19.3 | 223 MB | 4da5a7b8523d |
| 1 | 1.3 | --a1-kernels, limit 200 | yes | 13.4 min | 43200 | 2644 | 295.6 ms / 907.4 ms / 1.2 s | 2108 (79.7 %) | 428690 | 69 / 36.0 | 271 MB | d887e2bb644b |
| 0 | 1.0 | --a1-kernels, limit 1000 | no (stopped) | 15.0 min | 37050 | 2633 | 108.5 ms / 1.4 s / 1.5 s | 1255 (47.7 %) | 1339016 | 28 / 9.4 | 178 MB | - |
| 1 | 1.0 | --a1-kernels, limit 1000 | no (stopped) | 15.0 min | 15450 | 1137 | 786.0 ms / 1.7 s / 3.1 s | 1041 (91.6 %) | 1053087 | 28 / 18.5 | 173 MB | - |
| 0 | 1.3 | --a1-kernels, limit 1000 | no (stopped) | 15.0 min | 19695 | 1326 | 434.8 ms / 2.2 s / 2.8 s | 904 (68.2 %) | 1012525 | 32 / 14.3 | 183 MB | - |
| 1 | 1.3 | --a1-kernels, limit 1000 | no (stopped) | 15.0 min | 11110 | 811 | 1.1 s / 2.8 s / 3.5 s | 740 (91.4 %) | 750798 | 31 / 22.5 | 167 MB | - |
| 0 | 1.0 | --a1-kernels, limit 5000 | no (stopped) | 15.0 min | 12939 | 889 | 1.7 ms / 7.4 s / 7.8 s | 289 (32.5 %) | 1555893 | 19 / 6.5 | 122 MB | - |
| 1 | 1.0 | --a1-kernels, limit 5000 | no (stopped) | 15.0 min | 6060 | 408 | 1.6 s / 8.0 s / 8.4 s | 289 (71.0 %) | 1489066 | 28 / 15.8 | 132 MB | - |
| 0 | 1.3 | --a1-kernels, limit 5000 | no (stopped) | 15.0 min | 12195 | 823 | 270.9 ms / 9.4 s / 10.3 s | 262 (31.9 %) | 1704895 | 26 / 8.8 | 177 MB | - |
| 1 | 1.3 | --a1-kernels, limit 5000 | no (stopped) | 15.0 min | 4500 | 305 | 1.3 s / 17.3 s / 17.4 s | 214 (70.4 %) | 1122232 | 24 / 15.4 | 158 MB | - |
| 0 | 1.0 | --planner greedy | yes | 2.6 s | 43200 | 2956 | 0.0 ms / 0.1 ms / 0.7 ms | 0 (0.0 %) | 0 | 28 / 10.7 | 40 MB | d83e65df2e97 |
| 1 | 1.0 | --planner greedy | yes | 4.6 s | 43200 | 2561 | 0.1 ms / 0.1 ms / 1.1 ms | 0 (0.0 %) | 0 | 42 / 22.5 | 41 MB | 78e8ead1b3b5 |
| 0 | 1.3 | --planner greedy | yes | 3.4 s | 43200 | 2706 | 0.0 ms / 0.1 ms / 0.8 ms | 0 (0.0 %) | 0 | 47 / 18.0 | 41 MB | e6f14bdcb086 |
| 1 | 1.3 | --planner greedy | yes | 7.7 s | 43200 | 2269 | 0.1 ms / 0.4 ms / 1.8 ms | 0 (0.0 %) | 0 | 77 / 42.8 | 42 MB | 5495acb58b80 |

## Seconds per simulated day (mean over the days measured)

| run | scale 1.0 | scale 1.3 |
|---|---|---|
| --a1-kernels, limit 50 | 103.0 s | 2.9 min |
| --a1-kernels, limit 200 | 5.9 min | 10.4 min |
| --a1-kernels, limit 1000 | ≥ 29.7 min | ≥ 45.6 min |
| --a1-kernels, limit 5000 | ≥ 78.5 min | ≥ 98.6 min |
| --planner greedy | 3.6 s | 5.5 s |

## Core-hours for the runs of SPEC_A2 §9 (360 day-runs)

Day-runs: Baseline (§9.6 step 2): B-onsite + B-return = 120; Forecast mode (§9.6 step 4), the new system only = 60; Ablations 1-6 (§9.5), 30 days at scale 1.0 each = 180. Core-hours = seconds per day × day-runs; elapsed hours with P jobs = core-hours / P (ideal). The team CSP is the default planner of every §9 system; the A1 kernels are its proxy until the team kernels can be measured (its domains also hold pairs, so it is expected to be slower).

| run | core-hours | elapsed, 1 job | elapsed, 6 jobs | elapsed, 12 jobs |
|---|---|---|---|---|
| --a1-kernels, limit 50 | 12.0 | 12.0 h | 2.0 h | 60.0 min |
| --a1-kernels, limit 200 | 42.4 | 42.4 h | 7.1 h | 3.5 h |
| --a1-kernels, limit 1000 | ≥ 202.2 | ≥ 202.2 h | ≥ 33.7 h | ≥ 16.8 h |
| --a1-kernels, limit 5000 | ≥ 501.2 | ≥ 501.2 h | ≥ 83.5 h | ≥ 41.8 h |
| --planner greedy | 0.4 | 24.5 min | 4.1 min | 2.0 min |

Peak resident memory per run: max 271 MB (12 jobs need about 12 × that).


### Second equivalence check: node limit 200 (eval day 0, scale 1.0)

`python src/experiments/timing.py --modes a1 --days 0 --scales 1.0 --csp-node-limit 200 --limit 3000 --jobs 1 --reference --out outputs/a2_speed/eq_ref200.md`

| path | wall time | CSP nodes | planner calls | call p50 | peak RSS | SHA-256 whole SimulationResult |
|---|---|---|---|---|---|---|
| memoised (grid run) | 223.1 s | 339310 | 3149 | 25.3 ms | 211 MB | `2c4e8ffbaecbe898` |
| reference | 990.7 s | 339310 | 3149 | 95.6 ms | 42 MB | `2c4e8ffbaecbe898` |

Identical: **yes**. Speed-up: **4.4×**.

## 5c. Per node limit: mean wall time per day and core-hours for SPEC_A2 §9

Mean over the 4 measured day-runs (days 0, 1 × scales 1.0, 1.3); stopped runs are extrapolated linearly to H and marked ≥ (lower bounds: the backlog grows during the day). Day-runs of §9: baseline 120 (B-onsite + B-return, 30 days × 2 scales), forecast mode 60 (30 days × 2 scales), ablations 1–6 180 (30 days at scale 1.0 each) = 360. Elapsed = core-hours / jobs (ideal).

| run | mean wall per day | core-hours (360 day-runs) | elapsed, 1 job | elapsed, 6 jobs | elapsed, 12 jobs | peak RSS (max) |
|---|---|---|---|---|---|---|
| --a1-kernels, limit 50 | 2.3 min | 12.0 | 12.0 h | 2.0 h | 60.0 min | 181 MB |
| --a1-kernels, limit 200 | 8.2 min | 42.4 | 42.4 h | 7.1 h | 3.5 h | 271 MB |
| --a1-kernels, limit 1000 | ≥ 37.7 min | ≥ 202.2 | ≥ 202.2 h | ≥ 33.7 h | ≥ 16.8 h | 183 MB |
| --a1-kernels, limit 5000 | ≥ 88.5 min | ≥ 501.2 | ≥ 501.2 h | ≥ 83.5 h | ≥ 41.8 h | 177 MB |
| --planner greedy | 4.6 s | 0.4 | 24.5 min | 4.1 min | 2.0 min | 42 MB |

For comparison, the uncached reference at node limit 50 on day 0 / scale 1.0 took 259 s and at node limit 200 991 s.

Memory: the largest peak RSS of any run was 271 MB, so `_STATE_CAP` = 20 000 and `_COMP_CAP` = 50 000 were kept (limit: 1 GB per process). 6 jobs need about 1.6 GB, 12 jobs about 3.3 GB; on this 7.5 GB machine 12 jobs leave little room for other programs.

## 5d. Command for the team kernels

Once `src/erp/csp_team.py` has the kernels (until then every team run reports NotImplementedError):

```bash
bash -c 'ulimit -v 3000000; timeout 14400 .venv/bin/python src/experiments/timing.py \
    --modes team --days 0 1 --scales 1.0 1.3 --csp-node-limit 50 200 1000 5000 \
    --limit 900 --jobs 2 --out outputs/a2_timing_team.md'
```

It runs 16 day-runs (about 2 h worst case with 2 jobs) and writes the same tables as above for the team CSP; choose the A2 node limit (D-25 (3)) from its core-hours table. Add `--reference` to one run (`--csp-node-limit 50 --days 0 --scales 1.0`) to check that the cache gives the same result hash with the team kernels too.
