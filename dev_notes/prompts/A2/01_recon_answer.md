# A2 recon: Assignment 2 data package against the A1 system

Answer to `dev_notes/prompts/A2/01_recon.md`. This report gives facts and questions only. It makes no design decisions and changes no system code.

**Setup.** Repository HEAD c928479, branch main. Interpreter `.venv/bin/python` (Python 3.14.10). Machine: AMD Ryzen 7 260; all timings come from this machine. Scratch scripts are in `/tmp/recon/` (`r1_release.py`, `r2_r3.py`, `r4_r5.py`, `r4_pending.py`, `r5_extra.py`, `r6.py`, `run_all.sh`). Each was run from the repository root as `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python /tmp/recon/<script>`.

**Generated days.** The README batch command, with the output folder changed:

```sh
.venv/bin/python data/a2_package/incident_generator.py --seed 42 --training 96 --validation 24 --output outputs/a2_days
```

(The README runs it inside the package folder with `--output Scenarios`. The generator finds `city/` relative to its own file, so it works from the repository root.) This writes `outputs/a2_days/Scenario1` … `Scenario120` and `splits.csv`. Scenario1–96 are training days 0–95; Scenario97–120 are validation days 0–23. For the R1 checks I also wrote two single days, `outputs/a2_days/_single_training_day0` and `_single_validation_day3`. `outputs/` is git-ignored (`.gitignore:227`).

**Repository changes.** I changed only `dev_notes/OPENQ.md` (OQ-21 … OQ-33) and wrote this file. Nothing was committed. My first generator run, without `PYTHONDONTWRITEBYTECODE`, created `data/a2_package/__pycache__/` (git-ignored, timestamp 18:55:51). I deleted it again, and `git status --ignored data/` is now clean. The A1 test suite passes unchanged: `.venv/bin/python -m pytest -q -p no:cacheprovider` → `415 passed`.

**Hidden code.** For R1 I read `incident_generator.py` and `demand_process.py`. This report names their functions but repeats none of their parameters (rates, templates, weights, schedules, district rules). The R4/R5 numbers come only from the generated CSV files and the public `city/` files.

---

## R1 Package interface

### Files

| File | Format | Change against A1 (`data/Scenarios/Scenario1-3`, `docs/SPEC.md` §1.1) |
|---|---|---|
| `city/city_graph.json` | JSON `nodes[{id,name,x,y,type}]`, `roads[{from,to,distance,road_type,speed}]` | Same schema. Size: 150 nodes / 558 roads (A1: 5/14, 12/30, 26/60) |
| `city/responders.csv` | `responder_id,type,start_location,capabilities,availability,time_until_available` | Same columns. `capabilities` was already `;`-separated in A1 (S1: `Fire suppression;Rescue`). 30 responders, all `Available`, `time_until_available = 0` (A1 S1 had `Busy`) |
| `city/shifts.csv` | `responder_id,shift_start,shift_end` (s), 70 rows | **New.** Interval `[start, end)` (Assignment 2 §2.2; README: "includes `shift_start` and ends just before `shift_end`") |
| `city/road_reports.csv` | `from,to,weather,source,reported_status` | Same schema |
| `city/observed_traffic.csv` | `observation_nr,from,to,traffic_observation` | Same schema |
| `city/road_probabilities.json` | CPTs | Same schema; byte-identical to A1 Scenario1 (`cmp` → no output) |
| `city/traffic_probabilities.json` | HMM | Same schema; byte-identical to A1 Scenario1 |
| generated `incidents.csv` | `incident_id,location,priority,deadline,required_capability,timestamp,time_required` | Same columns. **`required_capability` holds 1 or 2 skills joined by `;`** (A1: always 1; `grep -c ';' data/Scenarios/*/incidents.csv` → 0, 0, 0). All values are integers. A day is 12 h (last timestamp 43,198 s). 542 of 48,862 deadlines are later than 43,200 s |
| generated `splits.csv` | `scenario,split` | **New** (batch mode only) |
| scenario folder | 7 fixed files copied from `city/` + `incidents.csv` | **8 files**: the 7 A1 files + `shifts.csv` |
| `incident_generator.py`, `demand_process.py` | Python, stdlib only | **New** |

### `release_until(simulation_time)`

Command: `/tmp/recon/r1_release.py`, using `IncidentGenerator(seed=42, split='training', day=0)`.

| Check | Result |
|---|---|
| Return value | `list[dict]` with the 7 CSV keys. Types: ids, location, priority and `required_capability` are `str`; `deadline`, `timestamp`, `time_required` are `int`. Example: `{'incident_id': 'I1', 'location': 'N101', 'priority': 'Medium', 'deadline': 1608, 'required_capability': 'First aid', 'timestamp': 41, 'time_required': 767}` |
| Release rule | Returns rows with `timestamp <= t` that were not returned before. `release_until(787 − 0.5)` → newest timestamp 708; then `release_until(787)` → `[787]` (inclusive bound) |
| Idempotent | Yes, in the sense of "no repeats": `release_until(600)` → 3 rows, a second `release_until(600)` → 0 rows. Repeating a call does not return the same rows again |
| Timestamp > t possible? | No. Stepping t = 0, 60, …, 43,200 released 420 rows, 420 unique, **0 with `timestamp > t`**. The largest delay `t − timestamp` was 59 s. `release_until(1e9)` afterwards → 0 rows |
| Same as CSV | The released rows, as strings, equal `outputs/a2_days/Scenario1/incidents.csv` (True) |
| Bad input | `t = −1`, `NaN`, `inf`, and a decreasing t (100, then 50) each raise `ValueError: simulation time must be finite, nonnegative and nondecreasing` |
| Copies | Changing a returned dict does not affect a new generator (each row is `row.copy()`) |
| Order | Rows are sorted by timestamp; ids `I1…In` follow timestamp order. Day 0 has at most 2 rows with the same timestamp |
| Construction | `IncidentGenerator.__init__` creates the whole day at once (`incident_generator.py:108`) and keeps it in the private `_incidents` |

### Workload setting and single-day / evaluation-day generation

- `--demand-scale` (constructor `demand_scale`) must be finite and > 0; the default 1.0 is "the tested workload" (help text). Per the README it scales "background demand". In the code it multiplies the arrival rate of the main stream. A separate, smaller group of incidents is added without the scale (`demand_process.py:90-112`). Measured with `generate_incidents(42, d, 'training', s)`:

  | training day | scale 0.7 | 1.0 | 1.3 |
  |---|---|---|---|
  | 0 | 298 | 420 | 475 |
  | 1 | 275 | 381 | 514 |
  | 2 | 287 | 401 | 545 |

- **Reproducibility.** A day depends only on `(seed, split, day, demand_scale)`, through `episode_seed`, a SHA-256 hash of `seed:VERSION:split:day`. Checks:
  - Same arguments twice → identical.
  - Training day 0 ≠ validation day 0 ≠ evaluation day 0.
  - Seed 42 evaluation day 0 ≠ seed 73 evaluation day 0.
  - Single-day CLI `--seed 42 --output …/_single_training_day0` (defaults: `--split training --day 0`) → `cmp` equal to batch `Scenario1`.
  - `--split validation --day 3` → `cmp` equal to batch `Scenario100`.

  Batch counts do not change earlier days, because the stream per day does not depend on the counts.
- **Batch mode.** The CLI rejects `--day` and `--split` together with counts (`error: --day and --split are for single scenarios…`). Folder numbering runs training, then validation, then evaluation. Without `--overwrite`, existing scenario files or `splits.csv` stop the run.
- **Evaluation.** The README suggests `--seed 73 --evaluation 8 --output Evaluation`, a separate seed and folder. I did not generate evaluation days.

### Hidden parts (Assignment 2 §2.2: "Generator seeds, hidden demand patterns and future incident rows must not be used as model inputs")

The planner and the learned model must never import or read these:

| Module | Name | What it holds |
|---|---|---|
| `demand_process.py` | the whole module: `TEMPLATES`, `make_phases`, `make_incidents`, `on_duty`, `HORIZON` | The demand rules (docstring: "The generation rules are not permitted as an oracle for future incidents") |
| `incident_generator.py` | `generate_incidents` | Returns a **whole day, future rows included** (docstring: "This function may see future rows … a running planner must receive released incidents only") |
| `incident_generator.py` | `load_city` | The generator's own spatial partition of the nodes (its "districts") |
| `incident_generator.py` | `episode_seed`, `VERSION`, and the `seed` / `day` / `split` / `demand_scale` arguments | Seeds and stream identity |
| `incident_generator.py` | `IncidentGenerator._incidents`, `._index`, `._time` | Private state, incl. future rows (class docstring: "Generator seeds, internal state, private attributes and future CSV rows are not model inputs") |
| generated folders | `splits.csv`, scenario folder names, unreleased rows of `incidents.csv` | README: "Keep seeds, scenario identifiers, hidden generator state and future incident rows out of model inputs" |

- **Allowed.** The simulation harness may create `IncidentGenerator(...)` and call `release_until(t)`; only the returned dicts go to the planner. The CLI may write day folders for offline training, and a historical training day may give "a later outcome as a prediction target" (README).
- **Not covered by the sources.** Whether the A1 replay of a CSV may keep the whole file in memory, as long as only released rows reach the planner. The README says only: "When replaying a CSV, apply the same release rule".
- **The 12-hour horizon.** The README states it publicly ("12-hour incident days"), so a planner constant need not come from `demand_process.HORIZON`.

---

## R2 City and roster

Command: `/tmp/recon/r2_r3.py` (public files + A1 `load_scenario` / `build_network` with the default `Config()`).

| Quantity | Value |
|---|---|
| Nodes | 150: 141 `normal`, 3 `hospital` (H1–H3), 3 `fire_station` (F1–F3), 3 `police` (P1–P3) |
| Bounding box | x 29 … 14,233 m, y 1 … 9,212 m |
| Directed roads | 558, all in two-way pairs (279 pairs, 0 one-way); out-degree 2–6, no node without an exit |
| Road types / speeds | 402 `secondary` at 15 m/s, 156 `main` at 30 m/s; distance 853–1,845 m (median 1,091) |
| Road reports | 1,674 rows = 3 per road (one each from Citizen, Police, Sensor) for all 558 roads. Weather in rows: Clear 894, Rain 726, Storm 54. Reported: Open 1,105, Congested 408, Blocked 161. 0 rows for roads outside the graph |
| Traffic observations | 2,200 rows on 220 roads, 10 per road. Low 941, Medium 854, High 405. 0 rows for roads outside the graph |
| `load_scenario` warnings | 0 |
| After Bayes + HMM (τ = 0.5) | 31 roads removed, 527 usable; `v_max` = 30 m/s; `build_network` 5 ms |
| Reachability on usable roads | All 22,350 ordered node pairs reachable (all-pairs `dijkstra_all`, 0.02 s) |

**A\* run time** (student `astar` through `RouteCache`). 200 distinct random ordered pairs, drawn with `random.Random(2026)`; every call was a cache miss (`search_calls` = 200).

| median | mean | p95 | max | unreachable | route cost median / max |
|---|---|---|---|---|---|
| 0.154 ms | 0.177 ms | 0.370 ms | 0.435 ms | 0 | 543 s / 1,197 s |

The same 200 queries again (cache hits) took 0.023 ms in total.

**Responders by skill set.** 30 responders, 10 per type; every combination occurs exactly twice.

| Type | Skill set | Count | Ids |
|---|---|---|---|
| Ambulance | CPR; First aid; Life support | 2 | R2, R7 |
| Ambulance | CPR; First aid; Life support; Medical emergency | 2 | R4, R9 |
| Ambulance | CPR; First aid; Medical emergency | 2 | R3, R8 |
| Ambulance | First aid; Medical emergency | 2 | R1, R6 |
| Ambulance | First aid; Medical emergency; Rescue | 2 | R5, R10 |
| FireTruck | Evacuation; Fire suppression; Rescue | 2 | R14, R19 |
| FireTruck | Evacuation; First aid; Pumping operations; Rescue | 2 | R15, R20 |
| FireTruck | Evacuation; Rescue | 2 | R12, R17 |
| FireTruck | Fire suppression; Rescue | 2 | R11, R16 |
| FireTruck | Pumping operations; Rescue | 2 | R13, R18 |
| PoliceUnit | Evacuation; First aid; Security; Traffic control | 2 | R25, R30 |
| PoliceUnit | Evacuation; Traffic control | 2 | R23, R28 |
| PoliceUnit | Law enforcement; Security | 2 | R22, R27 |
| PoliceUnit | Law enforcement; Security; Traffic control | 2 | R24, R29 |
| PoliceUnit | Security; Traffic control | 2 | R21, R26 |

- **Responders per skill (roster):** CPR 6, Evacuation 10, Fire suppression 4, First aid 14, Law enforcement 4, Life support 4, Medical emergency 8, Pumping operations 4, Rescue 12, Security 8, Traffic control 8.
- **Skills outside the A1 type lists (A1 §3.1):** Ambulances R5, R10 have Rescue; FireTrucks R15, R20 and PoliceUnits R25, R30 have First aid.
- **Bases:** each type starts at its own 3 station nodes; H3, F1 and P1 host 4 responders each, the others 3.

---

## R3 Shifts

Command: `/tmp/recon/r2_r3.py`. Every shift boundary is a multiple of 3,600 s, so the on-duty set is constant within each clock hour and the table below is exact. A responder counts as on duty at t if `shift_start <= t < shift_end`.

| hour | on duty | CPR | Evacuation | Fire suppr. | First aid | Law enf. | Life support | Medical em. | Pumping | Rescue | Security | Traffic ctrl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 00-01 | 17 | 2 | 6 | 3 | 9 | 2 | 2 | 4 | 2 | 7 | 6 | 5 |
| 01-02 | 18 | 3 | 5 | 2 | 8 | 2 | 2 | 4 | 2 | 7 | 5 | 4 |
| 02-03 | 23 | 5 | 5 | 3 | 9 | 3 | 3 | 7 | 2 | 9 | 5 | 5 |
| 03-04 | 25 | 6 | 8 | 3 | 11 | 4 | 4 | 7 | 3 | 10 | 6 | 6 |
| 04-05 | 20 | 5 | 9 | 2 | 10 | 3 | 3 | 5 | 4 | 8 | 5 | 6 |
| 05-06 | 17 | 3 | 7 | 3 | 9 | 2 | 2 | 5 | 3 | 7 | 5 | 6 |
| 06-07 | 17 | 2 | 6 | 3 | 9 | 2 | 2 | 4 | 2 | 7 | 6 | 5 |
| 07-08 | 18 | 3 | 5 | 2 | 8 | 2 | 2 | 4 | 2 | 7 | 5 | 4 |
| 08-09 | 23 | 5 | 5 | 3 | 9 | 3 | 3 | 7 | 2 | 9 | 5 | 5 |
| 09-10 | 25 | 6 | 8 | 3 | 11 | 4 | 4 | 7 | 3 | 10 | 6 | 6 |
| 10-11 | 20 | 5 | 9 | 2 | 10 | 3 | 3 | 5 | 4 | 8 | 5 | 6 |
| 11-12 | 17 | 3 | 7 | 3 | 9 | 2 | 2 | 5 | 3 | 7 | 5 | 6 |

Hours 06–11 repeat hours 00–05 exactly. The on-duty ids per hour are printed by `r2_r3.py`.

**Coverage gaps.**
- No single skill is ever without an on-duty holder: every skill has ≥ 2 on duty in every hour.
- Single-responder coverage of skill *combinations* can drop to 0 or 1. Command: `/tmp/recon/r6.py`, combination table; `/tmp/recon/r5_extra.py`.
  - `Security;First aid`: no on-duty responder holds both skills in hours 02–03 and 08–09 (only R25, R30 hold both). The union of on-duty skills still covers it.
  - `Medical emergency;CPR`: 1 single coverer in some hours.
  - `Medical emergency;Rescue`: 1–2 single coverers (R5, R10).
- In the 120 days, no incident with one of these combinations falls into an hour without a single on-duty coverer: `Security;First aid` in hours 02, 08 → 0 incidents.

**Responders with several intervals.** All 30 have more than one interval: 20 have 2 intervals, 10 have 3 (R4, R6, R14, R15, R16, R20, R24, R25, R26, R30). Every responder is on duty for 8 h in total.

| Edge case | Found |
|---|---|
| `shift_start == shift_end` | none |
| `shift_start > shift_end` | none |
| Overlapping intervals of one responder | none |
| Touching intervals (`end == next start`) | none |
| Interval crossing the end of the day (`end > 43200`) or `start < 0` | none; 17 responders' last shift ends exactly at 43,200 |
| Responders missing from `shifts.csv` / ids not in the roster | none / none |
| File order | not sorted: the R5 and R10 rows come last |
| `Available` in `responders.csv` but off duty at t = 0 | 13: R2, R3, R8, R9, R10, R12, R13, R18, R19, R22, R23, R28, R29 |
| On duty after 43,200 s | nobody |

---

## R4 Incidents (seed 42, 96 training + 24 validation days)

Command: `/tmp/recon/r4_r5.py` (all 120 CSVs), plus `/tmp/recon/r4_pending.py`. "On duty at release" uses `shifts.csv` at the incident `timestamp`.

### Incidents per day

| split | days | mean | sd | min | max | total |
|---|---|---|---|---|---|---|
| training | 96 | 407.0 | 21.3 | 362 | 473 | 39,073 |
| validation | 24 | 407.9 | 19.4 | 371 | 442 | 9,789 |
| all | 120 | 407.2 | 20.9 | 362 | 473 | 48,862 |

The first incident of a day comes at 0–674 s. All 150 nodes occur as locations; 2,945 incidents lie on station nodes.

### Number of required skills

| skills | incidents | share |
|---|---|---|
| 1 | 29,250 | 59.9 % |
| 2 | 19,612 | 40.1 % |
| ≥ 3 | 0 | 0 % |

No incident lists the same skill twice, and no combination occurs in two orders.

### Skill combinations

| required_capability (as written) | skills | incidents | share | single responders in the roster that cover it | time_required (s) |
|---|---|---|---|---|---|
| Medical emergency | 1 | 5,840 | 11.95 % | R1, R3, R4, R5, R6, R8, R9, R10 | 600–1,200 |
| First aid | 1 | 4,985 | 10.20 % | R1–R10, R15, R20, R25, R30 | 360–900 |
| Rescue | 1 | 4,229 | 8.65 % | R5, R10, R11–R20 | 600–1,200 |
| Traffic control | 1 | 3,491 | 7.14 % | R21, R23, R24, R25, R26, R28, R29, R30 | 420–960 |
| Fire suppression | 1 | 3,327 | 6.81 % | R11, R14, R16, R19 | 900–1,800 |
| First aid;Rescue | 2 | 3,270 | 6.69 % | R5, R10, R15, R20 | 1,200–2,400 |
| Rescue;Evacuation | 2 | 3,270 | 6.69 % | R12, R14, R15, R17, R19, R20 | 900–1,500 |
| Security | 1 | 3,024 | 6.19 % | R21, R22, R24, R25, R26, R27, R29, R30 | 600–1,200 |
| Pumping operations;Rescue | 2 | 2,811 | 5.75 % | R13, R15, R18, R20 | 1,200–2,100 |
| Traffic control;Evacuation | 2 | 2,640 | 5.40 % | R23, R25, R28, R30 | 720–1,320 |
| Medical emergency;CPR | 2 | 2,493 | 5.10 % | R3, R4, R8, R9 | 720–1,320 |
| Law enforcement | 1 | 2,220 | 4.54 % | R22, R24, R27, R29 | 600–1,200 |
| Life support | 1 | 2,134 | 4.37 % | R2, R4, R7, R9 | 900–1,500 |
| Medical emergency;Rescue | 2 | 2,121 | 4.34 % | R5, R10 | 900–1,500 |
| Fire suppression;Rescue | 2 | 1,834 | 3.75 % | R11, R14, R16, R19 | 900–1,800 |
| Security;First aid | 2 | 1,173 | 2.40 % | R25, R30 | 540–1,079 |

### Coverage

| Measure | incidents | share |
|---|---|---|
| No single responder in the roster covers all required skills | 0 | 0.00 % |
| No single responder **on duty at release** covers all required skills | 0 | 0.00 % |
| A required skill that nobody on duty has at release | 0 | 0.00 % |
| Every single coverer on duty at release is off duty at the deadline | 837 | 1.71 % |
| Every single coverer on duty at release ends its shift before `deadline + time_required` | 1,818 | 3.72 % |

### Priorities and deadline slack (slack = `deadline − timestamp`, s)

| priority | incidents | share | slack min | median | mean | max | 1-skill | 2-skill |
|---|---|---|---|---|---|---|---|---|
| Critical | 6,864 | 14.0 % | 240 | 420 | 420 | 600 | 2,352 | 4,512 |
| High | 13,740 | 28.1 % | 480 | 765 | 766 | 1,050 | 7,271 | 6,469 |
| Medium | 19,493 | 39.9 % | 540 | 1,325 | 1,317 | 1,800 | 13,152 | 6,341 |
| Low | 8,765 | 17.9 % | 1,500 | 2,095 | 2,101 | 2,700 | 6,475 | 2,290 |

- **Priority mix by skill count:** 1-skill incidents are 8.0 % Critical / 24.9 % High / 45.0 % Medium / 22.1 % Low; 2-skill incidents are 23.0 / 33.0 / 32.3 / 11.7 %.
- **`time_required`:** 360–2,400 s (median 1,009, mean 1,060).
- **Deadlines:** none earlier than the timestamp; 542 later than 43,200 s (max 45,720).
- **Slack vs travel:** the median A\* route cost between random nodes is 543 s (R2), which is longer than the median Critical slack of 420 s.

### Maximum number of simultaneously pending incidents (lower bound for the CSP size)

"Pending" with zero service time is not defined in the sources, so I report each interpretation separately (per-day maxima over the 120 days).

| Interpretation | mean | min | max | command |
|---|---|---|---|---|
| I1 Every incident is served the moment it is released → pending = incidents with the same timestamp | 1.9 | 1 | 2 | `r4_r5.py` |
| I1b Same, but releases are polled once per 60 s (README example) | 4.5 | 3 | 6 | `r4_r5.py` |
| I2 Incidents whose arrival window `[timestamp, deadline]` is open at the same time (not a lower bound; for scale) | 28.0 | 20 | 39 | `r4_r5.py` |
| I3 Jobs in progress at once with zero travel, instant dispatch, unlimited responders | 28.8 | 21 | 42 | `r4_r5.py` |
| **I5 Policy-free lower bound on waiting incidents**: zero travel, one responder per incident, one job per responder at a time, capacity = responders on duty → waiting(t) ≥ I3(t) − on_duty(t) | 5.1 | 0 | **17** | `r4_pending.py` |
| I5 with capacity = all 30 responders (if off-duty responders may finish jobs) | 1.0 | 0 | 12 | `r4_pending.py` |
| I4 A1 simulator, training day 0, `time_required = 0`, A1 rules (no shifts): variables with a non-empty domain | — | — | 2 | `r6.py` |

- **I5:** 114 of 120 days have a bound > 0. At 2,293 release instants, the jobs in progress outnumber the on-duty responders (up to 17 more).
- **I4:** the A1 run also carries 181 two-skill incidents with empty domains as variables (max 182 variables in total), see R6.

---

## R5 Busy and quiet periods (training days only, 96 days)

Command: `/tmp/recon/r4_r5.py`, `/tmp/recon/r5_extra.py`. Released data only. I used the training days only, so these numbers involve no validation days.

### Incidents per hour, averaged over days

| hour | mean | sd | min | p10 | p90 | max | on duty |
|---|---|---|---|---|---|---|---|
| 00 | 30.8 | 5.2 | 19 | 23 | 38 | 43 | 17 |
| 01 | 31.1 | 7.1 | 18 | 22 | 40 | 58 | 18 |
| 02 | 38.9 | 6.5 | 22 | 32 | 48 | 55 | 23 |
| 03 | 41.7 | 7.0 | 24 | 33 | 52 | 59 | 25 |
| 04 | 35.9 | 6.0 | 18 | 29 | 43 | 53 | 20 |
| 05 | 26.3 | 6.6 | 13 | 18 | 35 | 46 | 17 |
| 06 | 30.6 | 6.3 | 17 | 23 | 39 | 53 | 17 |
| 07 | 29.1 | 6.0 | 13 | 21 | 36 | 42 | 18 |
| 08 | 38.7 | 6.6 | 23 | 31 | 47 | 61 | 23 |
| 09 | 42.0 | 8.3 | 22 | 33 | 54 | 63 | 25 |
| 10 | 35.9 | 6.7 | 23 | 28 | 44 | 55 | 20 |
| 11 | 26.2 | 6.0 | 13 | 19 | 34 | 41 | 17 |

Daily total: mean 407.0, sd 21.3.

**Busy and quiet periods.**
- **Hourly level:** follows the on-duty count; correlation 0.954 between the hourly mean and on-duty, i.e. 1.54–1.81 incidents per on-duty responder per hour.
- **Half-hour bins** (full table in the output of `r4_r5.py`) show a 2-hour cycle:
  - The first half of every odd hour is the busiest half-hour: 01:00–01:30 21.6, 03:00 30.8, 05:00 19.2, 07:00 20.3, 09:00 31.0, 11:00 19.4.
  - The second half of every odd hour is the quietest: 01:30–02:00 9.5, 03:30 10.9, 05:30 7.1, 07:30 8.8, 09:30 11.0, 11:30 6.8.
  - The remaining half-hours lie between about 15 and 20.
- **Persistence:** a busy hour does not predict a busy next hour beyond the clock profile; deviations from the hourly mean have lag-1 correlation −0.017.

### Skill pattern (anchored to the clock, same on every day)

Mean share (%) of incidents that require a skill, per hour; sd across days in brackets:

| hour | CPR | Evac. | Fire | First aid | Law | Life sup. | Medical | Pumping | Rescue | Security | Traffic |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 00 | 11 (6) | 5 (4) | 4 (4) | 18 (7) | 2 (2) | 10 (5) | 49 (9) | 2 (3) | 25 (7) | 4 (3) | 5 (4) |
| 01 | 11 (6) | 5 (4) | 4 (4) | 17 (6) | 2 (3) | 10 (6) | 50 (8) | 2 (2) | 24 (8) | 4 (4) | 5 (4) |
| 02 | 3 (3) | 16 (5) | 21 (7) | 18 (6) | 1 (2) | 2 (2) | 9 (6) | 11 (5) | 59 (7) | 2 (2) | 5 (3) |
| 03 | 2 (2) | 15 (5) | 20 (6) | 21 (6) | 2 (2) | 1 (2) | 9 (4) | 11 (5) | 61 (8) | 3 (3) | 5 (4) |
| 04 | 2 (2) | 16 (6) | 4 (3) | 22 (7) | 10 (5) | 2 (2) | 9 (4) | 2 (2) | 18 (6) | 20 (7) | 30 (7) |
| 05 | 3 (3) | 15 (7) | 3 (4) | 20 (7) | 12 (6) | 2 (3) | 10 (6) | 2 (3) | 12 (6) | 22 (8) | 29 (8) |
| 06 | 12 (5) | 5 (4) | 4 (4) | 16 (6) | 2 (3) | 10 (6) | 51 (9) | 2 (3) | 25 (8) | 5 (4) | 5 (4) |
| 07 | 12 (6) | 5 (4) | 5 (4) | 17 (7) | 2 (3) | 11 (6) | 49 (9) | 2 (3) | 25 (8) | 3 (3) | 5 (4) |
| 08 | 3 (3) | 14 (5) | 21 (7) | 20 (8) | 2 (2) | 2 (2) | 9 (5) | 11 (5) | 58 (7) | 2 (2) | 5 (4) |
| 09 | 2 (2) | 14 (6) | 20 (7) | 21 (5) | 2 (2) | 1 (2) | 9 (5) | 11 (5) | 60 (8) | 3 (3) | 5 (3) |
| 10 | 2 (3) | 15 (6) | 5 (4) | 21 (6) | 11 (6) | 1 (2) | 9 (5) | 3 (3) | 18 (7) | 20 (8) | 29 (8) |
| 11 | 2 (3) | 15 (8) | 4 (4) | 20 (8) | 11 (5) | 2 (3) | 9 (5) | 2 (3) | 12 (6) | 22 (9) | 31 (9) |

- The dominant skill group changes every 2 h with a 6-h period: medical skills in hours 00–01 and 06–07, Rescue / Fire / Pumping in 02–03 and 08–09, Traffic / Security / Law in 04–05 and 10–11.
- The sd across days is small next to the differences between hours.
- **Statistic that shows it:** cosine similarity of the skill-combination distribution. Same hour on different days: 0.816. Consecutive hours of the same day: 0.622, lower because half the lags cross a 2-h boundary.

### Location pattern (specific to each day, persistent within the day)

The public data defines no districts (see OQ-32). For reporting only, I used a 3 × 2 grid over the public bounding box (cells S0–S2, N0–N2, 25 nodes each).

| Statistic | 60-min windows | 30-min windows |
|---|---|---|
| Mean share of a cell for a given clock hour, averaged over days | 13–20 % for every cell and hour (sd across days 16–27 points) | — |
| Share of the largest cell within one (day, hour) | 56.2 % (uniform 16.7 %) | — |
| Cosine, same day, consecutive windows | 0.687 | 0.804 |
| Cosine, same clock window, different days | 0.426 | 0.410 |
| Largest cell is the same in the next window | 59 % | 69 % |
| Cosine, same day, lag 2 / 3 / 4 / 5 / 6 h | 0.341 / 0.303 / 0.284 / 0.332 / 0.390 | — |

- Incidents cluster strongly in one area within an hour, but which area this is changes from day to day. Clock time alone gives a near-uniform location forecast.
- The incidents released in the last 30–60 min of the same day indicate the current hot area: high similarity at lag ≤ 1 h, a drop at lag 2 h.
- At node level the concentration is weak: the top 10 nodes hold 7.6 % of incidents (uniform 6.7 %).

---

## R6 Gaps in the current A1 system

### Runs

Command: `/tmp/recon/run_all.sh`, i.e. `.venv/bin/python src/run.py --scenario <dir> --planner <p> --out /tmp/recon/run/<name>`. I used `--out` because the default output folder would overwrite `outputs/Scenario1` (gap 12).

| Run | exit | wall time | result |
|---|---|---|---|
| A1 `data/Scenarios/Scenario1`, csp | 0 | 0.15 s | 7/7 handled. `statistics.txt` equals `results/Scenario1/statistics.txt` (apart from the path); `plan.json` equals `outputs/Scenario1/plan.json` |
| Training day 0 (`outputs/a2_days/Scenario1`), csp | 0 | 0.78 s | **239/420 handled, 181 unhandled "no capable responder"**, 4 late, deadlines met 56.0 % (Critical 19.0 %), 30 responders used. Validation: 0 errors, 186 warnings (W401 ×4, W402 ×1, W501 ×181) |
| Training day 0, greedy | 0 | 0.50 s | 239/420 handled, 8 W401, 181 W501 |

Instrumented runs on training day 0, using `/tmp/recon/r6.py` (planner wrapped to record each `AllocationProblem`; off-duty checks against `shifts.csv` on the validator timeline):

| run | planner calls | assignments | max variables | max non-empty-domain variables | max domain | CSP nodes | all optimal | dispatches while off duty (before first shift) | jobs finishing after shift end |
|---|---|---|---|---|---|---|---|---|---|
| csp | 657 | 239 | 182 | 5 | 14 | 771 | yes | 79 (16) | 8 |
| greedy | 657 | 239 | 182 | 4 | 14 | 0 | — | 70 (13) | 9 |
| csp, `time_required = 0` | 656 | 239 | 182 | 2 | 14 | 385 | yes | 69 (19) | 3 |
| csp, 1-skill incidents only | 332 | 239 | 5 | 5 | 14 | 416 | yes | 79 (16) | 8 |

### Where the A1 code breaks or silently does something wrong

| # | Topic | File / function | What happens on A2 data | Evidence |
|---|---|---|---|---|
| 1 | Parsing `a;b` skills | `src/erp/io_load.py` `_load_incidents` (l. 198); `src/erp/model.py` `Incident.required_capability: str` (l. 105) | The incident field stays the raw string `'Traffic control;Evacuation'`; only responder `capabilities` are split (l. 176). No error, no warning | `r6.py`: `I3 parsed required_capability = 'Traffic control;Evacuation' str` |
| 2 | Eligibility | `src/erp/allocation.py` `compute_domains` (l. 31) | `inc.required_capability not in r.capabilities` tests the whole string against a set of single skills, so **every 2-skill incident gets an empty domain** | `'Medical emergency;Rescue' in R5.capabilities -> False`, although R5 has both skills; 181/420 day-0 incidents never assigned |
| 3 | Same test elsewhere | `src/erp/simulate.py` `_check_mapping` (l. 38), `simulate` unhandled reason (l. 109); `src/erp/validate.py` `reconstruct_timeline` E401 (l. 188), `validate_plan` coverage (l. 325) | Unhandled reason is "no capable responder" for incidents that R5, R25 etc. can serve. Any correct 2-skill assignment would get E401. Coverage gives W501 (warning) instead of E501 | `statistics.txt`: 181 × "(no capable responder)"; stderr W501 "no responder has 'First aid;Rescue'" |
| 4 | Silent acceptance | `src/run.py` `RunResult.exit_code`; `validate.py` W501 severity | A plan that leaves 43 % of incidents unserved validates with 0 errors and exit 0 | exit 0 in both day-0 runs |
| 5 | One responder per incident (A-12) | `model.py` `Assignment` (l. 171-184), `AllocationResult.assignment: Mapping[str, str]` (l. 224), `Planner` (l. 230); `simulate.py` `assigned[job.id] = rid` (l. 92); `allocation.py` `simulate_schedule` / `schedule_cost` (l. 64, 102, one arrival per incident); `validate.py` E204 (l. 170); `stats.py` `compute_statistics` raises on a second entry (l. 55), `IncidentStat.responder: str \| None` (l. 22); `output.py` `format_statistics` one responder column (l. 89) | A team cannot be represented anywhere: not in planner output, schedule, plan, validator or statistics. Currently harmless only because every incident has a single on-duty coverer (R4) | `docs/SPEC.md` l. 481, 763 |
| 6 | Free vs on duty | `io_load.py` `FILES` (l. 20) and `load_scenario` (no `shifts.csv`); `model.py` `Responder`, `ResponderState`, `ResponderSnapshot` (no shift fields); `simulate.py` `simulate` init (l. 45) and `free` (l. 56); `allocation.py` `compute_domains` | `shifts.csv` is ignored without a message. "Free" means only `free_at <= t`, and off-duty responders are dispatched | 79 of 239 day-0 csp dispatches start while the responder is off duty, 16 of them before its first shift; 8 jobs end after `shift_end` |
| 7 | Validator and shifts | `validate.py` `reconstruct_timeline` E403 (l. 195) / `_initial_state` (l. 91) | Checks only `Busy`/`time_until_available`; no check for duty at departure or during a job | the 79 off-duty dispatches above produce 0 errors |
| 8 | Release interface | `simulate.py` `simulate` (l. 54, 101) | Reads the whole `s.incidents` tuple. Takes the next event time from the timestamps of not-yet-released incidents (l. 101). The planner sees only `timestamp <= t` (guard `allocation.py` `build_problem` l. 42), but the clock jumps exactly to unreleased arrival times. `release_until` gives no such time. No code imports `incident_generator` or calls `release_until` (`grep -rn "incident_generator\|release_until\|shifts" src tests` → no hits) | code reading |
| 9 | Unhandled at end of day | `simulate.py` `simulate` loop end (l. 103) | The loop runs until no future event exists; there is no 43,200-s horizon. Jobs and dispatches after the end of every shift are not detected | 542 deadlines > 43,200 (R4) |
| 10 | Statistics | `src/erp/stats.py` `compute_statistics` (l. 48-91) | `responders_used` counts responders regardless of duty (30 on day 0). Average response time is over handled incidents only (A-09), so it is biased towards 1-skill incidents while 2-skill ones are dropped (284.6 s). Unhandled reasons are wrong (item 3). No per-incident team or per-skill arrival | day-0 `statistics.txt` |
| 11 | CSP size | `allocation.py` `compute_domains`; `csp.py` `solve_allocation` (STUDENT, l. 105 drops empty-domain variables), `CSPPlanner` / `_is_complete` (l. 196) | Today: variables = pending incidents, values = single responders (max domain 14, max 5 live variables on day 0). With teams, a domain would hold covering subsets: per combination and hour, on-duty minimal 2-teams 0–56, covering 2-subsets 19–209 | `r6.py` combination table: e.g. `First aid;Rescue` 2–3 singles, 24–56 minimal 2-teams; `Medical emergency;Rescue` 1–2 singles, 18–40 minimal 2-teams; `First aid` 108–209 covering 2-subsets |
| 12 | Output folder | `src/erp/config.py` `config_from_args` (l. 134) | Default `outputs/<folder name>`: a generated `Scenario1` writes to the same `outputs/Scenario1` as A1 Scenario1 | code reading |
| 13 | Tests | `tests/test_validate.py` `test_E204_duplicate_incident` (l. 241), `test_E401_…` (l. 341), `test_E403_…` (l. 380) | Encode A-12 and the A1 availability rule; no test covers `;` incidents, shifts or `release_until` | `pytest` 415 passed |

**Unchanged and working on A2 data.**
- `load_scenario` accepts the generated folders: it ignores the extra `shifts.csv` and gives 0 warnings.
- Bayes, HMM, `build_network`, A\* and `RouteCache` run in milliseconds (R2).
- The road and traffic probability files equal A1 Scenario1.
- Road states stay static for the 12-hour day under A-13; the A2 files carry no time information on reports or observations.

---

## R7 OQ entries added to `dev_notes/OPENQ.md`

Each has Context + Question and `Answer: PENDING — student`; each is listed in the table with status `PENDING — student`.

| ID | Short name |
|---|---|
| OQ-21 | Several responders for one incident |
| OQ-22 | One responder covering several skills of one incident |
| OQ-23 | Service start when team members arrive at different times |
| OQ-24 | Handled, deadline met and response time for a multi-skill incident |
| OQ-25 | A team in plan.json |
| OQ-26 | `availability` columns versus shifts at t = 0 |
| OQ-27 | Dispatch near the end of a shift |
| OQ-28 | Responder whose shift ends during a job |
| OQ-29 | Planning an off-duty responder for a later job |
| OQ-30 | Decision times with `release_until` |
| OQ-31 | End of the 12-hour day |
| OQ-32 | Spatial unit for demand statistics |
| OQ-33 | Workload and number of generated days |

---

## Not determined, and why

1. **"Pending with zero service time" (R4).** The term has no definition in the sources, and a real pending count depends on the policy I may not choose. I report interpretations I1–I5 and I4; I5 is the only policy-free lower bound.
2. **Whether teams are intended (OQ-21/22).** Assignment 2 and the README say "all skills on scene" but not whether several responders may supply them. The data allow either: every incident has a single on-duty coverer at release.
3. **Whether the event-driven clock may keep using future timestamps (OQ-30).** The sources forbid future rows as *model inputs*. They say nothing about the simulation clock.
4. **District definition (OQ-32).** The README uses "district" but no public file defines one. The generator's own partition is hidden code. My 3 × 2 grid is a reporting choice only.
5. **Evaluation days.** Not generated; the seed and count are the student's decision (OQ-33). I checked only that evaluation streams differ from training ones for seed 42 day 0 and between seeds 42 and 73.
6. **Workload other than 1.0.** Measured on 3 training days only. The help text says only 1.0 is "the tested workload".
7. **Run-time numbers (R2, R6).** They hold for this machine (AMD Ryzen 7 260, Python 3.14.10) and one run each; no repeated timing.
8. **Grading view of the A1 CSV replay.** Not stated: whether an A1-style loader that holds the whole `incidents.csv` in memory, but releases rows by timestamp, meets "apply the same release rule".
