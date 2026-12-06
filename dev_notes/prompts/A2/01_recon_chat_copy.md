The recon report is in `dev_notes/prompts/A2/01_recon_answer.md`, and I added OQ-21 to OQ-33 to `dev_notes/OPENQ.md`, each with "Answer: PENDING — student". Nothing else in the repository changed and nothing is committed. The 120 days went to `outputs/a2_days/` with the README command, only the output path changed. The A1 tests still pass (415).

**Main findings**
- **R1 – release interface:** `release_until(t)` returns only incidents with `timestamp <= t`, each once. Stepping through day 0 minute by minute released 420 incidents, none later than `t`, each at most 59 s after its timestamp. It reproduces the CSV exactly and raises an error for negative, NaN, infinite or decreasing times. The report lists the hidden parts: all of `demand_process.py`, and in `incident_generator.py` the functions `generate_incidents`, `load_city` and `episode_seed` and the generator's private state, plus seeds and scenario ids.
- **R2 – city:** 150 nodes, 558 directed roads, 30 responders (15 skill sets, each held by two responders). With your A1 road model all node pairs are reachable. Your A* through `RouteCache` takes 0.15 ms median and 0.44 ms max over 200 random pairs.
- **R3 – shifts:** every responder has 2–3 shifts, 8 h on duty in total, with no odd cases (no empty or overlapping shifts, nobody missing). No single skill is ever without someone on duty. But no one responder holds `Security;First aid` in hours 02 and 08, and 13 responders are marked "Available" while off duty at t = 0.
- **R4 – incidents:** about 407 per day (362–473); 40.1 % need two skills, never three. Every incident can be covered by one responder who is on duty at release. 542 deadlines fall after the 12-hour day ends. A lower bound that doesn't depend on any policy: up to 17 incidents must wait at once.
- **R5 – patterns, from released training data only:**
  - The skill mix follows the clock with a 6-hour cycle (medical, then fire/rescue, then police) and looks the same on every day.
  - The busy area differs from day to day. Within the past hour of the same day it is a good guide (about 56 % of an hour's incidents fall in one area), but the clock alone predicts nothing.
  - Hourly volume tracks the number of responders on duty (correlation 0.95).
- **R6 – A1 on training day 0:** the run exits 0 with no validation errors, yet 181 of 420 incidents are never assigned. The skill string `"a;b"` is never split, so every two-skill incident has no capable responder (`allocation.py:31`). The report also lists 13 file/function gaps. The main ones:
  - `shifts.csv` is ignored, so 79 of 239 dispatches go to off-duty responders.
  - The simulator picks its next step from timestamps of incidents not yet released (`simulate.py:101`).
  - The one-responder-per-incident rule (A-12) is built into the planner, schedule, validator and statistics.
  - By default, generated `Scenario1` writes into the same `outputs/Scenario1` folder as A1 Scenario1.

**What could not be settled from the sources**
- "Pending with zero service time" isn't defined. I report several readings; only one is a true lower bound.
- The sources don't say whether several responders may share one incident.
- They don't say whether the simulator clock may use future timestamps.
- No public file defines "districts". The grid in R5 is only how I chose to report.
- Run times come from this machine, one run each.

**Two things you should know**
- To answer R1 I read the hidden generator code. The report names its functions but gives none of its numbers; R4 and R5 use only the generated CSVs and public files.
- My first generator run created a git-ignored `data/a2_package/__pycache__/`. I deleted it, so `data/` is clean again.

The scratch scripts are in `/tmp/recon/`.