# SPEC_A2: Assignment 2 delta (multiple skills, shifts, incident releases, learned zone forecast)

Status: draft written by Claude Code (claude-opus-5-5) from `dev_notes/prompts/A2/02_spec_a2.md`
(2026-12-09). Open questions OQ-34 … OQ-46 (§12): the student answered all of them (OQ-36 and
OQ-40 with changes, OQ-44 with ablation 7 only if time permits, the others as proposed); these rules
are binding. A later change to an answer updates this spec first. OQ-47 (added 2026-12-09 in a
consistency check, D-23) is answered: option 3 (§4). D-27 (2026-12-10) reduces the evaluation to
fit the runtime of the team CSP: `--csp-node-limit 50`, fewer days, step 4 without the baseline
re-run, and ablation 7 required (§2.5, §9).

Sources (nothing else is normative): **[A2 §x]** = `docs/assignments/Assignment2.pdf` (has
priority); **[A1 §x]** = `docs/assignments/Assignment1.pdf`; **SPEC §x** = `docs/SPEC.md` (frozen
A1 spec); **[P-README]** = `data/a2_package/README.md`; **R1 … R7** = sections of the recon report
`dev_notes/prompts/A2/01_recon_answer.md`; **A-xx / D-xx / OQ-xx / T-xx** = entries in
`dev_notes/{ASSUMPTIONS,DECISIONS,OPENQ,TRAPCASES}.md`; **[C]** = `CLAUDE.md`; the public files
in `data/a2_package/city/`; the existing code in `src/` and `tests/`. **ENG** marks an engineering
choice that does not change the problem semantics. Text that a source does not cover is marked
"not stated in the sources".

---

## 0. Precedence, profiles and conventions

### 0.1 Precedence

1. `docs/SPEC.md` stays binding. This document changes it **only** where a paragraph says
   **Overrides SPEC §x**. A paragraph marked **Extends SPEC §x** adds rules and removes none.
   Everything else in SPEC.md stays valid without change: units, natural id order, `EPS`, the exact
   timestamp comparison (SPEC §0), the parsing rules (SPEC §1.2), the Bayes / HMM / edge-weight /
   A* formulas (SPEC §6.1–§6.6), the A1 validator codes and their tests (SPEC §7, §8).
2. If two sources disagree, this order applies: [A2] > [P-README] > A-21 … A-36 and D-22 > answered
   OQ-entries > this spec > SPEC.md. If this spec contradicts a higher source, the source wins, and
   an OQ-entry is opened.
3. The A1 `# STUDENT:` functions (`bayes.py`, `hmm.py`, `search.py`, `csp.py`) and their tests are
   not changed (A-32, [C]). New `# STUDENT:` functions (§5.4, §6.9) get signatures and docstrings
   here, but no bodies. The docstring text in this spec is the **content**; the form of every
   docstring in the code follows the template in `CLAUDE.md` (D-24): Contract, Invariants, Hints,
   no Pseudocode field.

### 0.2 Profiles: what happens to the A1 inputs

A scenario runs in one of two **profiles**. The profile is chosen only by whether `shifts.csv`
exists:

| Profile | Inputs | Duty roster | Skills per incident |
|---|---|---|---|
| A1 profile | `data/Scenarios/Scenario1-3` (7 files, no `shifts.csv`) | every responder on duty all day, `D(r) = ((0, H),)`; H is not a shift end: no shift-boundary events, no A-36 drive, no overtime (A-32, OQ-36 c) | 1 (parsed as a one-element set, §2.2) |
| A2 profile | a generated day folder (8 files) or the generator source (§2.4) | `shifts.csv` (§2.1) | 1 or 2 (R4) |

Decided in A-32: both kernel modes (the default team kernels and `--a1-kernels`) run on the A1
inputs, and on `data/Scenarios/Scenario1-3` both **reproduce `results/` byte for byte**
(`results/Scenario{1,2,3}/statistics.txt` and `results/sensitivity.md`). In this spec "both modes"
always means both **kernel** modes, never both profiles. On A2 days (A2 profile), shifts, releases,
the end of the day (A-23 … A-25) and A-36 apply in both kernel modes. In the A1 profile, both kernel
modes follow the A1-profile rules of the OQ-36 decision below (A1 event timing, no A2 output lines,
no A-36). Why byte-identical results can hold:

* With one skill per incident a pair can never be a minimal cover, because a pair would need one
  member that has the skill, and that member covers it alone. So the team domains contain only
  one-member teams, the same values as the A1 domains (§5.1).
* `D(r) = ((0, H),)` never binds, because every A1 timestamp and job ends far below H = 43 200 s
  (S3 has the latest timestamp, 5 000 s). A-25 and the strict duty flag therefore never bind either.
* For one-member teams the team schedule (§5.2) does the same float operations as SPEC §6.7, in
  the same order, and the team kernels break ties the same way as the A1 kernels (§5.4). The
  regression test is T-A1REG (§10.14).

**Conflict (OQ-36, answered).** Some A2 rules that A-32 applies to "both modes" would change A1
outputs:

* **A-24 tick.** Δ = 15 s releases an incident at the first tick ≥ its timestamp. A1 timestamps
  that are not multiples of 15 s: S1 50; S2 10, 20, 40, 50; S3 2 750, 3 250, 4 600, 5 000. Their dispatches
  (and every statistic after them) would move.
* **A-29 / A-36 output.** New statistics lines (overtime, 2-skill response) and a longer
  `Configuration:` line would change `statistics.txt` and `sensitivity.md`.
* **A-36 drive at H.** At the end of the all-day shift every responder that is not at its
  `start_location` drives back. The "final positions" used by E501 / W502 (SPEC §7.1, OQ-06)
  would then change.

**Decision (OQ-36; A-32 updated: "both modes" = both kernel modes):** in the A1 profile: (a)
decision times follow the A1 rule (A-24 option 2, replayed from the CSV, §2.5); (b)
`statistics.txt` has no A2 block, and `Config.describe()` is unchanged, because A2 settings are
printed by a separate `describe_a2()` line that only the A2 profile writes; (c) there is no shift
end, so A-36 does not apply: no drive back and no overtime, and E501 / W502 use the final positions
as in A1. Every other A2 rule applies unchanged.

### 0.3 Conventions (Extends SPEC §0)

| Item | Rule | Source |
|---|---|---|
| Day end | `H = Config.day_end = 43 200 s` (12-hour day). It is a configuration value, not a code constant, and is never read from the generator (`HORIZON` is hidden code, §2.6) | [P-README] "12-hour incident days", A-25, R1 |
| Duty | `is_on_duty(r, t) ⇔ ∃ (s, e) ∈ D(r): s ≤ t < e`, compared exactly (no EPS) | [A2 §2.2], [P-README] |
| Skills | `req(i)` = set of skills of incident i (§2.2); `cap(r)` = set of skills of responder r | [A2 §2.2] |
| Team | `Team = tuple[str, ...]`: 1 or 2 responder ids in natural id order | A-21 |
| Future knowledge | At time t, a component may use incident i only if i was returned by `release_until(t')` for some decision time `t' ≤ t`. The same rule holds for CSV replay. The forecaster uses only `timestamp < t` (half-open windows), so an incident with timestamp exactly t belongs to the target, never to the features | [A2 §2.2], [P-README], A-03, A-30 |
| Determinism | The same inputs, config, generator arguments and model files give byte-identical `plan.json`, `statistics.txt` and `metrics.json`. Training on the same data with the same `init_seed` gives byte-identical weight files on the same machine and numpy version | ENG, [A2 §4] |
| Hidden code | §2.6 | A-30, D-22 |

---

## 1. Components (report part 1)

### 1.1 Component table

"A1 role" is the role in SPEC §3.1. The status is **unchanged** (the code is not edited), **changed**
(the code is edited) or **new**. Milestone **M1** = adapted model, frozen as the baseline under the
tag `a2-baseline` (A-28). Milestone **M2** = learning component, written only after the tag (§1.3).

| Module | A1 role | Status | What changes: inputs / constraints / interactions | Required by |
|---|---|---|---|---|
| `src/run.py` | CLI entry, production pipeline | changed (M1, M2 flags) | Inputs: `--scenario DIR` (CSV replay) or `--generator --seed --split --day [--demand-scale]` (generator source); new flags §8.4. It chooses the profile (§0.2), builds an `IncidentSource` (§2.4), and passes the source (never the seed) to `simulate`. It writes `metrics.json`. M2: loads the frozen model for `--after-job forecast` | A-24, A-28, A-30, A-32; M2: A-26, A-31 |
| `src/erp/__init__.py` | package marker | unchanged | — | — |
| `src/erp/config.py` | `Config` + CLI parsing | changed (M1, M2 fields) | New fields: `kernels` (`team`/`a1`), `duty_rule` (`overtime`/`strict`), `event_timing` (`tick`/`incident`), `tick` = 15 s, `day_end` = 43 200 s; M2: `after_job` adds `forecast`, plus `forecaster`, `model_dir`, `forecast_skill_weight`, `feature_window` = 1 800 s, `forecast_horizon` = 1 800 s, `servable_window` = 3 600 s. `describe()` unchanged; new `describe_a2()` | A-23, A-24, A-25, A-32; M2: A-26, A-31, A-33, A-35 |
| `src/erp/model.py` | immutable data classes | changed (M1) | `Incident.skills` (derived property); `Scenario.shifts` (None = A1 profile); `ResponderSnapshot` + `type`, `duty`, `duty_index`; `AllocationProblem` + `team_domains`, `duty_rule`, `day_end`, `move_target` (all with defaults, so A1 constructors still work); `Team`, `TeamTimes`, `TeamAllocationResult`, `IncidentOutcome`; `TimelineEntry` + `team`, `service_start` (defaults) | A-21, A-22, A-23 |
| `src/erp/io_load.py` | `load_scenario` + I001–I013 | changed (M1) | Optional `shifts.csv`; multi-skill parsing; I014–I027; `load_static_inputs` (city without incidents, for the generator source); `parse_released_row` (same field rules for released dicts) | A-21, A-23, A-30, A-32 |
| `src/erp/bayes.py` | road-status Bayes (STUDENT) | unchanged | Same inputs: one city for all days, files byte-identical to A1 S1 (R1) | — (A-13) |
| `src/erp/hmm.py` | HMM filtering (STUDENT) | unchanged | Same | — (A-13) |
| `src/erp/roadnet.py` | edge weights, usable graph | unchanged | Same; built once per day from the fixed city | — |
| `src/erp/search.py` | A* (STUDENT) | unchanged | New callers: after-job moves, end-of-shift drives (A-36), station choice T(s, ·) (A-31), zones (A-27) | A-27, A-31, A-36 (callers only) |
| `src/erp/routing.py` | `RouteCache` | unchanged | New callers, as for `search.py` | — |
| `src/erp/allocation.py` | `AllocationProblem`, schedule, cost | changed (M1) | Eligibility: `req ⊆ cap` (A1: string membership, R6 #1–#2); team domains with minimal covers; duty-aware departure (`shifts.earliest_common_departure`); team schedule with service start = last arrival; `after_job = forecast` uses `p.move_target`; A1 `simulate_schedule` / `schedule_cost` keep their signatures and numbers for one-member teams | A-21, A-22, A-23, A-25, A-32, OQ-37, OQ-38 |
| `src/erp/csp.py` | A1 CSP kernels (STUDENT) + `CSPPlanner` | unchanged | Used only with `--a1-kernels`. Its inputs change through `allocation.py`: domains contain single responders that hold all required skills and can still depart today | A-32 |
| `src/erp/csp_team.py` | — | **new (M1)** | STUDENT team kernels (§5.4) + `TeamCSPPlanner` infra; the default planner | A-21, A-22, A-32 |
| `src/erp/greedy.py` | greedy baseline + CSP incumbent | changed (M1) | New `greedy_team_assignment` (incumbent of the team CSP) and `greedy_team_planner` (comparison); the A1 functions stay for `--a1-kernels` | A-21, OQ-45 |
| `src/erp/shifts.py` | — | **new (M1)** | Duty roster functions §3.2: `is_on_duty`, `duty_interval`, `earliest_departure`, `earliest_common_departure`, `shift_boundaries`, `overtime` | A-23, A-25, A-36 |
| `src/erp/release.py` | — | **new (M1)** | **The only module that imports `incident_generator`** (A-30). `GeneratorSource` and its release guard (§2.4) | A-24, A-30, D-22 |
| `src/erp/replay.py` | — | **new (M1)** | `IncidentSource` protocol and `CsvReplaySource` (§2.4); never imports `incident_generator`; `simulate.py` may import it | A-24, A-30, OQ-47 |
| `src/erp/afterjob.py` | — (A1: inline in `simulate.py`) | **new (M1)** | After-job destination policies: `on-site`, `return`, `station(target_fn)`; the end-of-shift drive (A-36). M2 plugs the forecast in through `station` without editing this module | A-02, A-31, A-36 |
| `src/erp/simulate.py` | event-driven rolling horizon | changed (M1) | New A2 loop `simulate_day`; `simulate` keeps the A1 signature as a thin wrapper (OQ-47, §4). `simulate_day` never reads `Scenario.incidents`: incidents come only from `source.release_until(t)`. Decision times of A-24; responder states of §3; team commits (§5.7); A-25 end of day; A-36 drives; unhandled reasons with "end of day" | A-22 … A-25, A-30, A-36, OQ-37 |
| `src/erp/validate.py` | independent plan validator | changed (M1, M2 hook) | Team reconstruction (service start = last arrival); duty / day-end / decision-time checks; E204 replacement (OQ-34); E501 under A-25 (OQ-35); position rule A-23 a / A-36; forecast moves recomputed through an injected policy (M2) | A-21 … A-25, A-31, A-36, OQ-25 |
| `src/erp/stats.py` | statistics from the validator timeline | changed (M1) | Statistics per incident, not per entry (A-22); 1-skill / 2-skill split; overtime; unhandled by reason; A1 profile output unchanged | A-22, A-29, A-36 |
| `src/erp/output.py` | `plan.json` / `statistics.txt` writers | changed (M1) | Team column `R5+R10`; A2 details block (A2 profile only); `metrics.json` | A-22, A-29, A-32 |
| `src/experiments/sensitivity.py` | A1 sensitivity analysis | unchanged | Must still reproduce `results/sensitivity.md` (A1 profile) | A-32 |
| `src/experiments/evaluate.py` | — | **new (M1; M2 adds `forecast`)** | Runs N days × modes through `release.GeneratorSource` (or CSV replay); writes per-day CSV + paired summary (§9) | A-28, A-29 |
| `src/erp/zones.py` | — | **new (M2)** | 9 zones: node → nearest station by travel time station → node | A-27 |
| `src/erp/features.py` | — | **new (M2)** | Features, target, offline dataset builder, hourly mean, persistence (§6.3, §6.4, §6.10) | A-26, A-33, A-34, A-35 |
| `src/erp/mlp.py` | — | **new (M2)** | STUDENT kernels (softmax, cross-entropy, forward, backward, SGD step) + infra (init, training loop, save / load) | A-26 |
| `src/erp/forecast.py` | — | **new (M2)** | `Forecaster` (MLP with the t < W fallback), baseline forecasters, station choice with skill weights (A-31), `station_travel_times` | A-26, A-31, A-34 |
| `src/experiments/train_forecast.py` | — | **new (M2)** | Training + model selection on the validation days; writes the frozen model (§6.8) | A-26, A-29 |
| `src/experiments/forecast_eval.py` | — | **new (M2)** | Forecast cross-entropy: MLP vs hourly mean vs persistence (§9.3) | A-29 |

### 1.2 Data flow (Extends SPEC §3.2)

```
city files ─► load_static_inputs / load_scenario ─► compute_road_beliefs ─► build_network (unchanged)
IncidentSource (release.py: GeneratorSource | replay.py: CsvReplaySource)
      │ release_until(t), only at decision times (§4)
      ▼
simulate ─► at t: released incidents ─► pending ─► AllocationProblem (teams, duty) ─► planner (team CSP | A1 CSP | greedy)
      │                                                              ─► commit departures (§5.7)
      │ service end in forecast mode ─► Forecaster(t, released incidents with timestamp < t) ─► station (A-31)
      ▼
plan.json ─► validate (independent reconstruction, §7) ─► timeline + outcomes ─► stats ─► statistics.txt, metrics.json
```

### 1.3 Build order and the baseline freeze (A-28)

1. **M1:** `shifts.py`, `release.py`, `replay.py`, `afterjob.py`, `csp_team.py` (infra and stubs; the student
   writes the kernels), and the changes to `io_load`, `model`, `config`, `allocation`, `greedy`,
   `simulate`, `validate`, `stats`, `output`, `run.py`, plus `experiments/evaluate.py` (modes
   `on-site`, `return`). M1 tests pass: §10.1–§10.8; §10.9 rows T-21 … T-26; §10.12 L-AST1 …
   L-AST3, and L-DYN1 / L-DYN2 in `on-site` mode (without their forecaster parts); §10.13 the
   first item (same generator arguments); §10.14. Every A1 test passes, and no A1 test is changed,
   removed, skipped or weakened: under OQ-34 the A1 E204 test still holds (it copies a whole
   entry), and under OQ-35 E501 is unchanged in the A1 profile. The five A1 calls of `simulate`
   with the A1 signature keep working through the A1 wrapper `simulate` (OQ-47, §4).
2. The baseline evaluation (§9.6, steps 1–2) is run and its summaries are copied to
   `results/a2_baseline/`. The student sets the tag `a2-baseline`. No M2 module, no
   `--after-job forecast` and no training code exists at this commit.
3. **M2:** `zones.py`, `features.py`, `mlp.py`, `forecast.py`, `train_forecast.py`,
   `forecast_eval.py`, the M2 flags and the validator hook. M2 tests: §10.9 rows T-27 … T-29,
   §10.10, §10.11, L-DYN1 / L-DYN2 in forecast mode, L-DYN3, and the rest of §10.13. **M2 does not change M1 behaviour:** the
   regression test T-BASEFREEZE (§10.13) re-runs the baseline modes and compares them byte for byte
   with `results/a2_baseline/`.

### 1.4 Dependency rules (Extends SPEC §3.2)

* `validate.py` and `stats.py` additionally never import `csp_team`, `release`, `afterjob` or
  `forecast`. In forecast mode the validator receives the after-job policy as a parameter (§7.1).
* The planner and learner modules (`allocation`, `csp`, `csp_team`, `greedy`, `simulate`,
  `afterjob`, `zones`, `features`, `mlp`, `forecast`) never import `release`, `run` or
  `experiments`. They receive incidents only as `Incident` objects. `simulate` may import
  `replay` (OQ-47).
* Only `src/erp/release.py` imports `incident_generator` (§2.6).

---

## 2. Data

### 2.1 Files (Extends SPEC §1.1)

| File | Format | Fields / rules | Source |
|---|---|---|---|
| `shifts.csv` | CSV, header | `responder_id, shift_start, shift_end` (s). Each row is an on-duty interval `[shift_start, shift_end)`. A responder may have several rows; the file is not sorted (the R5 and R10 rows come last). City: 70 rows; 20 responders have 2 intervals, 10 have 3; 8 h on duty each; every boundary is a multiple of 3 600 s; gaps between the shifts of one responder are 7 200 s; 17 shifts end at exactly 43 200 s | [A2 §2.2], [P-README], R3 |
| `incidents.csv` | as SPEC §1.1 | `required_capability` holds 1 or 2 skills joined by `;` (no incident has ≥ 3; no skill repeated; no combination occurs in two orders). Values are integers in generated days. Deadlines may be later than H (542 of 48 862) | [A2 §2.2], R1, R4 |
| `responders.csv` | as SPEC §1.1 | `capabilities` already `;`-separated in A1. City: 30 responders, all `Available`, `time_until_available = 0`; 13 of them are off duty at t = 0 | R1, R2, R3 |
| generated day folder | directory | the 7 A1 files copied from `city/` + `incidents.csv` = 8 files. City, roster and road inputs are identical across days | [A2 §2.2], R1 |
| `splits.csv` | CSV, header | `scenario, split` with `split ∈ {training, validation, evaluation}`; written only in batch mode. Folder numbering: training days, then validation, then evaluation | [P-README], R1 |
| `data/a2_package/city/` | directory | the 7 fixed files (the 6 A1 files without `incidents.csv`, plus `shifts.csv`). Used by the generator source | [P-README] |

Generated days are not committed ([A2 §4]: "generated days don't all need to be committed"). They go
to `data/generated/<name>/`, a folder to be added to `.gitignore` in M1 (ENG; [C] puts data in
`data/`).

### 2.2 Parsing rules (Extends SPEC §1.2)

* `shifts.csv`: read with `read_csv_rows` (blank lines skipped, fields stripped, T-07);
  `shift_start` and `shift_end` parsed with `float()` (T-08). Rows are grouped per responder and
  sorted by `shift_start`: `D(r) = ((s_1, e_1), …, (s_k, e_k))`. Checks I014–I019 (§2.3).
* `shifts.csv` missing → A1 profile: `Scenario.shifts = None`, and every responder gets
  `D(r) = ((0, H),)` (A-32). No warning.
* `required_capability` → `Incident.skills = frozenset(x.strip() for x in raw.split(";") if x.strip())`.
  The raw string stays in `Incident.required_capability` (A1 tests and output use it). The order of
  the skills has no meaning. Checks I020–I022.
* `capabilities` → unchanged (SPEC §1.2: already split on `;`).
* Released rows (generator source): every dict returned by `release_until` is converted by
  `io_load.parse_released_row` with the same field rules and checks as an `incidents.csv` row
  (I002 duplicate id across releases, I003, I004, I006, I020–I023). The values are `int`
  (R1) → `float`.
* `splits.csv`: read only by the experiment scripts, never by `src/erp/` (A-30 b), and only to
  choose day folders. Check I025.

### 2.3 Input checks (Extends SPEC §1.3; continues after I013)

Errors raise `InputError(code, msg)` (exit code 2); warnings are collected.

| Code | Sev. | Check |
|---|---|---|
| I014 | error | `shifts.csv` names a `responder_id` that is not in `responders.csv` |
| I015 | error | `shift_start` or `shift_end` not finite, negative, or `shift_start ≥ shift_end` |
| I016 | error | two intervals of one responder overlap (`s_{j+1} < e_j`) |
| I017 | warning | two intervals of one responder touch (`s_{j+1} = e_j`); they are merged into one interval (ENG, no such case in the city, R3; OQ-40 c, accepted) |
| I018 | warning | `shifts.csv` exists but a responder has no row: it is never on duty |
| I019 | warning | an interval ends after `H` or starts at or after `H`; duty at or after H is ignored, because no dispatch happens after H (A-25) |
| I020 | error | `required_capability` is empty after splitting (e.g. `""` or `";"`) |
| I021 | warning | an incident lists a skill twice (deduplicated) |
| I022 | warning | an incident requires more than 2 skills: a team of ≤ 2 (A-21) may be unable to cover it |
| I023 | warning | incident `timestamp ≥ H`: it can never be dispatched and will be "unhandled (end of day)" (A-25) |
| I024 | error | release guard: the incident source returned a row with `timestamp > t`, or returned an incident id a second time (§2.4) |
| I025 | error | experiment scripts: `splits.csv` is missing, has an unknown `split` value, or names a missing folder |
| I026 | error | experiment scripts: a day folder lacks `shifts.csv`, or one of its fixed city files differs byte for byte from `data/a2_package/city/` (the city must be fixed across days, [A2 §2.2]) |
| I027 | error | model directory (§6.8): a file is missing, or it does not match the city or config (node set, station set, feature dimension d, K = 9, W, H) |

### 2.4 Release interface and incident sources (`src/erp/release.py`, `src/erp/replay.py`)

`GeneratorSource` lives in `src/erp/release.py`; `IncidentSource` and `CsvReplaySource` live in
`src/erp/replay.py`, which never imports `incident_generator` (OQ-47).

Interface of the hidden package, as public in [P-README] and R1: `IncidentGenerator(seed, split,
day, demand_scale)` creates one day. `release_until(t)` returns `list[dict]` with the 7 CSV keys:
each row once, on the first call at or after its timestamp (`timestamp ≤ t`, inclusive), sorted
by timestamp. t must be finite, nonnegative and nondecreasing; otherwise it raises
`ValueError`. Returned dicts are copies. "When replaying a CSV, apply the same release rule"
([P-README]).

```python
class IncidentSource(Protocol):
    def release_until(self, t: float) -> list[Incident]:
        """Incidents with timestamp <= t that were not returned before, in (timestamp, natural id)
        order. t must be finite, >= 0 and >= every earlier t (ValueError otherwise)."""

class GeneratorSource:                    # the only user of incident_generator (A-30 a)
    def __init__(self, seed: int, split: str, day: int, demand_scale: float = 1.0,
                 generator_dir: Path | None = None, day_end: float = 43_200.0) -> None:
        """generator_dir None = <repository root>/data/a2_package, with the root taken from
        Path(__file__).resolve().parents[2], so the default does not depend on the working
        directory (ENG). Puts generator_dir on sys.path and imports IncidentGenerator inside
        __init__ (lazy, so importing release.py does not import the generator). Keeps the generator in a private
        attribute named _gen; never touches its private state."""
    def release_until(self, t: float) -> list[Incident]:
        """Calls generator.release_until(t), converts rows with io_load.parse_released_row, and
        applies the release guard: every row must have timestamp <= t, and no id may repeat;
        otherwise InputError I024."""

class CsvReplaySource:
    def __init__(self, incidents: Sequence[Incident]) -> None: ...
    def release_until(self, t: float) -> list[Incident]:
        """Same rule as the generator: rows with timestamp <= t (exact, no EPS), each once,
        (timestamp, natural id) order; the same ValueError for bad t."""
    def next_timestamp_after(self, t: float) -> float | None:
        """ONLY for --event-timing incident (A-24 option 2 ablation, OQ-39): the smallest unreleased
        timestamp > t. It is a clock oracle: the simulator may use it to choose the next decision
        time, but never passes it to the planner or the forecaster."""
```

The seed, split, day and demand scale exist only as constructor arguments of `GeneratorSource`.
The simulator receives the source object and calls only `release_until` (and, in the ablation,
`next_timestamp_after`). This is checked statically (§10.12).

### 2.5 How training, validation and evaluation days reach the simulator

| Use | Days | How they reach the code | Release rule |
|---|---|---|---|
| Simulation of an evaluation day (baseline, forecast mode, stress) | seed 73, split `evaluation`, days 0–9 at scale 1.0 and days 0–4 at scale 1.3 (A-29, D-27) | `GeneratorSource(73, "evaluation", k, scale)`, one per day ([P-README] "Create one generator per simulated day"); city from `data/a2_package/city/` | `release_until(t)` at the decision times of §4 |
| The same, as a check | the same days as CSV folders | `CsvReplaySource` of `data/generated/s73_eval_x{1.0,1.3}/ScenarioK/incidents.csv` | the same rule; test T-REL-EQ (§10.6) requires identical releases and outputs |
| Training samples (features + targets) | seed 42, `training`, 96 days | offline, from the CSV folders of `data/generated/s42/` selected with `splits.csv` | features use only rows with `timestamp < t`, which is exactly what the simulator has released by t; targets use the later rows of the same historical day ([P-README] "A historical training day can supply a later outcome as a prediction target") |
| Model selection | seed 42, `validation`, 24 days | offline as above; never used to fit weights or preprocessing | as above |
| Forecast cross-entropy on evaluation days | seed 73 evaluation CSV folders | offline as above, frozen model | as above |
| A1 regression | `data/Scenarios/Scenario1-3` | `CsvReplaySource` | OQ-36 |
| `--event-timing incident` (A-24 option 2) | any CSV folder | `CsvReplaySource.next_timestamp_after` | **OQ-39 (accepted):** `IncidentGenerator` does not expose the next timestamp, and reading `_incidents` is forbidden. The ablation exists only for CSV replay |

Days are kept whole: a day is entirely training, validation or evaluation ([P-README]).
`splits.csv` only chooses folders (A-30 b).

### 2.6 Hidden package: names no module may use (A-30, D-22, R1)

Applies to every `.py` file in `src/` and `tests/`. This is checked by an AST test (§10.12). Running
the generator's CLI to write day folders is allowed ([C]).

| Module | Name | Rule | What it holds (R1) |
|---|---|---|---|
| `demand_process` | the whole module, including `TEMPLATES`, `make_phases`, `make_incidents`, `on_duty`, `HORIZON` | no `import demand_process`, no `from demand_process import …`, no `importlib.import_module("demand_process")` / `__import__("demand_process")`, anywhere | the demand rules |
| `incident_generator` | the module | imported **only** by `src/erp/release.py`, and there only `IncidentGenerator` | — |
| `incident_generator` | `IncidentGenerator(seed, split, day, demand_scale)` and `.release_until(t)` | allowed **only** in `src/erp/release.py` | the release interface |
| `incident_generator` | `generate_incidents` | never called or referenced | a whole day, future rows included |
| `incident_generator` | `load_city` | never called or referenced | the generator's own districts |
| `incident_generator` | `episode_seed`, `VERSION` | never called or referenced | seeds and stream identity |
| `IncidentGenerator` | `_incidents`, `_index`, `_time` | never accessed as attributes | private state, future rows included |
| generated folders | `splits.csv`, scenario folder names, unreleased rows of `incidents.csv` | never inputs of the planner or the learning component; `splits.csv` only chooses days | [P-README] |
| arguments | `seed`, `split`, `day`, `demand_scale` of the generator | exist only in `release.py`, the experiment scripts and `run.py` (harness); never reach `allocation`, `csp*`, `greedy`, `simulate`, `afterjob`, `zones`, `features`, `mlp`, `forecast` | A-30 b |

To keep the static test unambiguous (ENG): no identifier in `src/` or `tests/` may be named
`generate_incidents`, `load_city`, `episode_seed`, `VERSION`, `_incidents`, `_index` or `_time`, even
for our own objects. The forbidden names may appear only as string literals in the leakage test.
Our own helpers are therefore called `load_static_inputs`, `is_on_duty` and `day_end` (not
`load_city`, `on_duty` or `HORIZON`).

### 2.7 Data structures (Extends SPEC §4)

```python
Team = tuple[str, ...]                        # 1 or 2 responder ids, natural id order (A-21)
Interval = tuple[float, float]                # [start, end), s

@dataclass(frozen=True)
class Incident:                               # fields unchanged
    ...
    @property
    def skills(self) -> frozenset[str]: ...   # §2.2

@dataclass(frozen=True)
class Scenario:                               # unchanged fields + one with a default
    ...
    shifts: Mapping[str, tuple[Interval, ...]] | None = None   # None = A1 profile (no shifts.csv)

@dataclass(frozen=True)
class ResponderSnapshot:                      # SPEC §5.8 fields + defaults
    ...
    type: str = ""
    duty: tuple[Interval, ...] | None = None  # None = always on duty (A1 tests)
    duty_index: int | None = None             # index of the interval of its last departure (position rule §3.2)

@dataclass(frozen=True)
class AllocationProblem:                      # SPEC §5.8 fields + defaults
    ...
    after_job: Literal["on-site", "return", "forecast"]
    team_domains: Mapping[str, tuple[Team, ...]] = field(default_factory=dict)
    day_end: float = math.inf                 # A1 tests: no day end
    duty_rule: Literal["overtime", "strict"] = "overtime"
    move_target: Mapping[str, NodeId] = field(default_factory=dict)  # forecast planning destination (OQ-38)

@dataclass(frozen=True)
class TeamTimes:
    departure: float                          # common departure of the team (OQ-37 (c)), s
    arrivals: Mapping[str, float]             # per member, s
    service_start: float                      # max(arrivals), s (A-22)
    finish: float                             # service_start + time_required, s

@dataclass(frozen=True)
class TeamAllocationResult:
    assignment: Mapping[str, Team]
    cost: CostTuple | None
    nodes_expanded: int
    optimal: bool

TeamPlanner = Callable[[AllocationProblem], Mapping[str, Team]]

@dataclass(frozen=True)
class IncidentOutcome:                        # validator / stats, one per incident with entries
    incident_id: str
    team: Team
    departures: Mapping[str, float]           # s
    arrivals: Mapping[str, float]             # s
    service_start: float                      # s, = last arrival
    finish: float                             # s
    deadline_met: bool                        # service_start <= deadline + EPS
    response_time: float                      # service_start - timestamp, s

@dataclass(frozen=True)
class TimelineEntry:                          # SPEC §4 fields + defaults
    ...
    team: Team = ()
    service_start: float | None = None        # None in A1 = arrival
```

---

## 3. Responder model (A-02, A-23, A-25, A-36)

### 3.1 States

Duty and activity are two separate state variables ([A2 §3] "distinguish being free from being on
duty"; [P-README] "Check duty and availability separately"; A-23 c):

* **duty(r, t)** ∈ {on duty, off duty}: fixed by `D(r)` (§3.2) and never changed by the
  simulation.
* **activity(r)** ∈ {`idle`, `initial_busy`, `to_incident`, `waiting_on_scene`, `serving`, `moving`,
  `driving_back`}. **free** ⇔ `idle`; **busy** ⇔ any other value. `availability` /
  `time_until_available` set only the busy state at t = 0 (A-23 c, A-02).
* **position(r)**: node where it is, or where it will be when its current activity ends.
  **free_at(r)**: end time of the current activity (= time it became idle if idle).

Who can be used:

| State | Dispatch now (commit) | In a CSP domain (planned departure later) |
|---|---|---|
| on duty, free | yes (A-23 c) | yes |
| on duty, busy | no | yes: departure ≥ `free_at` (OQ-04 a) |
| off duty, free | no | yes: departure ≥ its next `shift_start`, from `start_location` (A-23 b, a) |
| off duty, busy (overtime job, end-of-shift drive) | no | yes: departure ≥ next `shift_start` |
| no duty interval left that starts before H | no | no |

### 3.2 Duty functions (`src/erp/shifts.py`)

For `D(r) = ((s_1, e_1), …, (s_k, e_k))`, sorted and disjoint, with `s_j < e_j` (I014–I017):

```
is_on_duty(r, t)        ⇔ ∃ j: s_j ≤ t < e_j                                  (exact comparisons)
duty_interval(r, t)     = j with s_j ≤ t < e_j, else None
earliest_departure(r, x) = x            if is_on_duty(r, x) and x < H
                         = s_j          for the smallest j with s_j > x, if s_j < H
                         = None         otherwise (no duty left today)
earliest_common_departure(T, x):        # teams depart together (OQ-37 (c))
    t = x
    repeat: t' = max_{m ∈ T} earliest_departure(m, t);  if any is None → None;  if t' == t → return t;  t = t'
                                        # terminates: t takes values in {x} ∪ {s_j}, nondecreasing
```

**Strict duty rule** (`--duty-rule strict`, A-23 option 2, a flag): a departure at d is allowed
only if, for every member m, `F + T(loc(i), start_location(m)) ≤ e_{duty_interval(m, d)} + EPS`,
where F is the service finish. The drive back is part of the work (A-36, **OQ-40 b**); the drive
term is 0 if there is no route back, and in the A1 profile, where A-36 does not apply (OQ-36 c). If
not, x is moved to the next `s_j` of the member that fails, and the search starts again.

**Position at departure (A-23 a, A-36).** Let j' be the duty interval of the responder's previous
departure (none for the first departure), and P its position after the previous job and its
after-job move. Departure at d:
`position = start_location` if there is no previous departure, or if `d ≥ e_{j'}` (a shift end lies
between the two departures). Otherwise `position = P`. In the A1 profile (`D = ((0, H),)`) this
rule never triggers, so A1 positions are unchanged.

### 3.3 Events and transitions

| Event | Time | Condition | Transition |
|---|---|---|---|
| start | 0 | — | position = `start_location`; `Busy` with `time_until_available = τ` → `initial_busy` until τ (SPEC §1.2); else `idle` |
| dispatch | decision time t | members on duty and idle, team committed (§5.7) | `idle → to_incident`; path = A* route; arrival `a_m = t + cost(path)` |
| arrival | `a_m` | other member not yet arrived | `to_incident → waiting_on_scene` (A-22: wait on site, stay occupied) |
| service start | `S = max_m a_m` | last member arrives | every member → `serving` |
| service end | `F = S + time_required` | member on duty at F | after-job rule of the mode (§3.4) |
| service end | F | member off duty at F (overtime job, A-23 option 1) | `driving_back` to `start_location` (A-36), in every mode |
| move end | arrival at destination | on duty | `moving → idle` at destination |
| move end | arrival at destination | off duty (shift ended during the move) | if destination ≠ `start_location`: `driving_back` from the destination (A-36: "a move in progress at shift_end is finished first"); else `idle` |
| shift end | `e_j` (A2 profile only, OQ-36 c) | idle, position ≠ `start_location` | `driving_back` starts at `e_j` (A-36) |
| shift end | `e_j` | busy | nothing now; A-36 applies when the job or move ends |
| drive-back end | arrival at `start_location` | — | `idle` (off duty) |
| no route back | at a service end, move end or shift end | A* finds no route to `start_location` | stays where it is, `idle`, warning in the event log (OQ-07); A-23 a places it at `start_location` at its next shift start |
| shift start | `s_j` | idle | position := `start_location` (A-23 a) (a no-op after a completed drive back); a responder still busy at `s_j` is not moved (OQ-49 a) |
| shift start | `s_j` | still busy with a job of an earlier shift | not stated in the sources (**OQ-40 a**, accepted). **Decision:** the job is not interrupted (T-09); when it ends the responder is on duty, so the after-job rule of the mode applies (not A-36) |
| day end | H | — | no dispatch at or after H (A-25); jobs, moves and drives in progress are finished; incidents still pending become "unhandled (end of day)" |

### 3.4 After-job rules per mode (Extends SPEC §5.11; A-02, D-01, A-31, A-36)

At the service end F of member m, if m is on duty at F:

| `--after-job` | Destination | Busy until | Planning model (§5.2) |
|---|---|---|---|
| `on-site` (default, A-02) | incident location | F (idle there) | `τ = F`, `pos = loc` |
| `return` (D-01) | `start_location` by A* | arrival there | `τ = F + T(loc, start)`, `pos = start` (OQ-07 if ∞) |
| `forecast` (M2, A-31) | station `s*(m, F)` of §6.7, by A* | arrival there (rules of `return`, D-01) | `τ = F + T(loc, g_m)`, `pos = g_m`, where `g_m = p.move_target[m]` (OQ-38) |

If m is off duty at F, it drives to `start_location` in every mode (A-36).

The destination in forecast mode is chosen **at F**, with the incidents released up to F (A-33:
"the forecast is computed at every after-job decision time"). For this reason the simulator calls
`release_until(F)` at F in forecast mode (§4). In on-site and return modes the destination does not
depend on released data.

### 3.5 Overtime (A-36; A2 profile only, OQ-36 c)

For shift j = `[s_j, e_j)` of responder r:

```
t_back(r, j) = arrival at start_location of the drive that follows e_j (A-36), or
             = e_j if r is idle at start_location at e_j, or
             = end of its last job, or of the move that follows it, if there is no route back (A-36, OQ-49 c)
t_back(r, j) is capped at s_{j+1} (OQ-48 option 2 and its addition)
overtime(r, j) = max(0, t_back(r, j) − e_j)                                                    [s]
```

Reported: total overtime Σ_{r,j} [s], the number of shifts with overtime > 0, the maximum over
shifts [s], and overtime per responder. In `on-site` mode a responder that is idle away from its
base at `e_j` also has overtime: the drive back starts at `e_j` (A-36 decision 1 + a).

---

## 4. Simulation loop (Overrides SPEC §5.11; A-03, A-22 … A-25, A-36)

```python
def simulate_day(s: Scenario, net: RoadNetwork, cfg: Config, planner: TeamPlanner,
                 router: RouteCache, source: IncidentSource,
                 after_job: AfterJobPolicy) -> SimulationResult

def simulate(s: Scenario, net: RoadNetwork, cfg: Config, planner: Planner | TeamPlanner,
             router: RouteCache) -> SimulationResult
```

**Decision (OQ-47, option 3).** `simulate_day` is the A2 loop below. `simulate` keeps the A1
signature, so the five A1 test calls (`tests/test_simulate.py`, `tests/test_traps.py`) stay
unchanged. It only builds the defaults and calls `simulate_day`: `source =
replay.CsvReplaySource(s.incidents)`, `after_job` = the policy of `cfg.after_job`, and an A1
planner wrapped with `as_team_planner`. A1 planners (`csp_planner`, `greedy_planner`) return
`incident → responder`; `as_team_planner` turns each value r into `(r,)` (ENG, in `simulate.py`,
so `csp.py` stays unchanged). `run.py`, `experiments/evaluate.py` and the A2 tests call
`simulate_day`. `simulate_day` and every function it calls never read `s.incidents`; the only read
of `s.incidents` in `simulate.py` is in `simulate` (static test L-AST3, §10.12).

**Decision times (A-24 option 1).** The union of:
(i) ticks `kΔ` with `0 ≤ kΔ < H`, Δ = `cfg.tick` = 15 s;
(ii) every `shift_start` and `shift_end` of any responder (A2 profile; none in the A1 profile, OQ-36 c);
(iii) every time a responder becomes idle (end of `initial_busy`, end of on-site service, move end,
drive-back end);
(iv) in forecast mode: every service end F (only for the after-job decision);
(v) H itself: the final `release_until(H)`, so that every incident of the day is known for the
statistics, with no planning.
With `--event-timing incident` (A-24 option 2, ablation) the ticks (i) are replaced by the
timestamps returned by `source.next_timestamp_after(t)` (CSV replay only, OQ-39).
After H only the events (iii) and service ends happen: no ticks, no planning.

```
state[r] initialised as §3.3; released = []; pending = {}; t = 0
loop over decision times t in increasing order (exact; events with equal t are processed once):
    if t <= H: new = source.release_until(t); released += new; pending += new     # guard I024
    apply all state transitions due at t (arrivals, service starts, service ends with after-job
        decisions, move ends, shift ends, drive-back ends, shift starts), responders in natural id order
    if t < H and pending and some responder is on duty and idle:
        p = build_problem(t, pending, state, s, router, cfg)          # ValueError if any timestamp > t
        mapping = planner(p)                                           # incident -> team
        check: every team is in p.team_domains[i] (or, for A1 planners, in p.domains)
        commit per §5.7; a committed incident leaves `pending`
        if a commit produced a zero-length job: repeat at the same t (bounded, as SPEC §5.11)
    next t = min(next tick, next shift boundary, min free_at > t + EPS, next service end/arrival > t)
    stop when t >= H, no responder is busy, and every drive back has ended
unhandled: every incident still in `pending`, with a reason (below)
```

**Unhandled reasons.** A1 profile: the A1 rule (SPEC §5.11, OQ-06) is unchanged. A2 profile, for
incident i still pending at the end:
1. "no capable responder": no team in the whole roster covers `req(i)` (§5.1), ignoring duty (T-01);
2. "unreachable": every covering team has a member m with `T(start_location(m), loc(i)) = ∞`
   (roads are static, A-13; a responder is at `start_location` at every shift start, A-23 a) (T-02);
3. "end of day": otherwise (A-25, T-25).

Termination: decision times strictly increase; there are finitely many ticks, shift boundaries and
incidents; each job, move and drive ends at a finite time. After H no new jobs start.

---

## 5. The allocation problem with teams (Extends SPEC §5.8–§5.10, §6.7)

### 5.1 Variables, domains, constraints

* **Variables:** the pending incidents at decision time t (released, not yet committed) that have a
  non-empty domain; others are left out (SPEC §5.9).
* **Covers (A-21):**
  `cover(i) = {(r,) : req(i) ⊆ cap(r)} ∪ {(r1, r2) : r1 <nat r2, req(i) ⊆ cap(r1) ∪ cap(r2), req(i) ⊄ cap(r1), req(i) ⊄ cap(r2)}`.
  These are the minimal covers. A pair is allowed even if a single coverer exists but is busy (T-21).
  For one-skill incidents only one-member teams exist (§0.2).
* **Domain** `p.team_domains[i]`: every T ∈ cover(i) such that `earliest_common_departure(T, max(t,
  free_at of members))` ≠ None (A-23 b, A-25), and every member reaches `loc(i)` from its planning
  position (§3.2 position rule) with finite travel time (SPEC §5.9 reachability).
  Order (ENG): by `(est_start(T), |T|, natural ids)`, where `est_start(T)` is the service start of T
  if it were the member's only job. For one-member teams this is the A1 order (arrival estimate,
  natural id).
* **A1 domain** `p.domains[i]` (used only by `--a1-kernels`): the one-member teams of
  `team_domains[i]`, as responder ids (A-12 within A-32).
* **Hard constraints:**
  C1 coverage + minimality (unary, in the domain);
  C2 reachability (unary, in the domain) and chained reachability (the schedule returns None);
  C3 duty: departure only on duty (A-23 option 1; with `strict`, also finish plus the drive back within the interval, OQ-40 b)
  and before H (A-25). Built into the schedule: the departure moves to the next duty time, and the
  schedule is None if there is none;
  C4 no overlapping work: a responder serves its incidents one after another in `order_key` order
  (OQ-04 b), team incidents included. Inherent in the schedule;
  C5 one team per incident (one value per variable).
  As in A1, there is no AllDifferent: one responder may appear in the values of several variables
  and serves them in sequence (OQ-04 d, T-26).
* **Soft:** deadlines (A-04), through the cost (§5.3).

### 5.2 Team schedule (`allocation.simulate_team_schedule`)

For a (partial) assignment `incident → team`:

```
for every responder r:  τ_r = max(now, free_at_r);  pos_r = position_r;  j'_r = duty_index_r
for i in assignment, sorted by order_key:                      # global order; every member sees its earlier jobs first
    T  = assignment[i]
    x  = max(i.timestamp, max_{m ∈ T} τ_m)                     # = max τ_m (pending incidents are known)
    d  = earliest_common_departure(T, x)                        # §3.2; strict rule included; None → return None
    for m in T:
        p_m = start_location(m) if (j'_m is None or d ≥ e_{j'_m}) else pos_m   # §3.2 position rule
        a_m = d + travel(p_m, loc(i))                           # ∞ → return None
    S_i = max_{m ∈ T} a_m                                       # service start = last arrival (A-22)
    F_i = S_i + time_required(i)
    for m in T:                                                 # after-job, §3.4
        on-site:  τ_m = F_i;                          pos_m = loc(i)
        return:   τ_m = F_i + travel(loc(i), start_m); pos_m = start_m        (OQ-07: on-site if ∞)
        forecast: τ_m = F_i + travel(loc(i), g_m);     pos_m = g_m, g_m = p.move_target[m]   (OQ-38; on-site if ∞)
        j'_m = duty_interval(m, d)
    out[i] = TeamTimes(d, {m: a_m}, S_i, F_i)
```

* **Service start when members arrive at different times** (A-22 option 1): `S_i = max_m a_m`.
  Earlier members wait on scene and stay occupied; every member is free at `F_i` (then the after-job
  rule applies).
* **Common departure: OQ-37, accepted (c).** A-22 / A-23 do not say when the second member departs.
  Options: (a) each member departs when it is free; the team is fixed at the first departure; the
  incident stays a variable whose domain holds only teams with the committed member; (b) as (a), but
  the partner is reserved and cannot be re-planned; (c) the team departs together at
  `earliest_common_departure`. **Decision (c)** (accepted proposal), used in the formulas above: plan.json never holds an
  incomplete team, and a free member stays re-plannable until its partner is ready. Cost: an early
  member does not pre-position. Under (a)/(b), `d` is per member (`d_m =
  earliest_departure(m, max(i.timestamp, τ_m))`), and the problem carries partial commitments.
* For a one-member team the operations reduce to SPEC §6.7: `dep = max(max(now, F), ts)`,
  `arr = dep + leg`, `fin = arr + tr`, in the same order. The A1 `simulate_schedule(p, mapping)` is
  implemented as this function with `r → (r,)`, and returns `(d, a)` per incident.

### 5.3 Cost (Extends SPEC §6.7)

```
missed(i) ⇔ S_i > deadline(i) + EPS                       (A-22 c: deadline met iff last arrival ≤ deadline)
cost = ( #missed Critical, #missed High, #missed Medium + #missed Low, Σ_i (S_i − timestamp_i) [s] )
```

The tuple is compared lexicographically (A-11), and the sum is taken in natural incident id order
(as A1). The only extension: "arrival" is the service start S_i, the last arrival of the team
(A-22 b, c).

**Monotonicity (lower bound for B&B):** adding an incident to a partial assignment can only delay
the free times τ of its members. `earliest_common_departure` is nondecreasing in x, so departures and
arrivals of later incidents do not decrease, and no component of the cost decreases. **Caveat:** a
departure pushed into the next shift starts from `start_location` (§3.2). This could shorten a later
travel time if an off-duty gap were shorter than a travel time. In the city every gap is 7 200 s and
the median route is 543 s (R2, R3). Test T-TC8 (§10.4) checks monotonicity on the city.

Whether the cost should also contain overtime, or prefer one-member teams, is not stated in the
sources (**OQ-46**, accepted). **Decision:** the cost keeps its 4 components; overtime is reported, not
optimised (A-23 allows overtime; A-29 lists it as a metric); one-member teams win only on exact ties,
through the value order (§5.4).

### 5.4 Team CSP kernels (`src/erp/csp_team.py`, STUDENT; default planner, A-32)

The docstrings below give the content; in the code they take the `CLAUDE.md` form (§0.1, D-24).

The search is SPEC §5.9 with the value "responder" replaced by "team": backtracking, MRV, cost-based
forward checking, branch-and-bound with the greedy incumbent (`greedy.greedy_team_assignment`).

```python
# STUDENT:
def select_unassigned_incident(p: AllocationProblem, domains: Mapping[str, Sequence[Team]],
                               assignment: Mapping[str, Team]) -> str:
    """MRV: the unassigned incident id (a key of `domains` that is not in `assignment`) with the
    smallest current domain, i.e. the fewest remaining teams; a one-member and a two-member team
    count the same. Ties are broken by order_key (SPEC §0). For one-member teams this returns the
    same incident as csp.select_unassigned_variable."""

# STUDENT:
def forward_check_teams(p: AllocationProblem, domains: Mapping[str, Sequence[Team]],
                        assignment: Mapping[str, Team], incumbent: CostTuple | None
                        ) -> dict[str, tuple[Team, ...]] | None:
    """Forward checking after an assignment (SPEC §5.9, cost-based): every assigned incident Y gets
    the domain (assignment[Y],). For every unassigned incident Y it keeps the teams T, in the order of
    `domains[Y]`, for which team_schedule_cost(p, assignment ∪ {Y: T}) is not None (chained
    reachability, duty, day end; §5.2) and, if incumbent is not None, is lexicographically smaller
    than incumbent. Returns the reduced domains, or None if some unassigned incident has no team
    left (wipe-out)."""

# STUDENT:
def solve_team_allocation(p: AllocationProblem, node_limit: int,
                          incumbent: Mapping[str, Team] | None = None) -> TeamAllocationResult:
    """Backtracking + MRV + forward checking + branch-and-bound over teams.
    Variables: incidents with a non-empty p.team_domains entry (others are left out, no exception).
    The incumbent is accepted only if it assigns exactly these variables, every value is in its
    domain, and its schedule is feasible; its cost is then the initial bound.
    Value order: increasing team_schedule_cost(partial ∪ {Y: T}); infeasible values are skipped;
    ties broken by (len(T), natural ids of the members). Since the values are tried in increasing
    order of this lower bound, the first value whose cost is >= the best cost ends the loop
    (branch-and-bound break, D-08). A complete assignment replaces the best one if its cost is
    smaller. node_limit counts search nodes; when it is hit, the best assignment found so far is
    returned with optimal = False.
    Returns the lexicographically optimal complete assignment (§5.3). For problems whose domains hold
    only one-member teams, the result equals csp.solve_allocation with r -> (r,) (test T-TC10)."""
```

Infra (not STUDENT) in `allocation.py` / `csp_team.py`:

```python
def compute_team_domains(now: float, incidents: Sequence[Incident], responders: Sequence[ResponderSnapshot],
                         travel: Callable[[NodeId, NodeId], float], day_end: float,
                         duty_rule: str) -> dict[str, tuple[Team, ...]]          # §5.1
def simulate_team_schedule(p: AllocationProblem, assignment: Mapping[str, Team]
                           ) -> dict[str, TeamTimes] | None                     # §5.2
def team_schedule_cost(p: AllocationProblem, assignment: Mapping[str, Team]) -> CostTuple | None  # §5.3
class TeamCSPPlanner:                                     # wraps solve_team_allocation like CSPPlanner
    def __call__(self, p: AllocationProblem) -> dict[str, Team]: ...
def team_csp_planner(cfg: Config) -> TeamPlanner
```

If `solve_team_allocation` returns no feasible complete assignment, `TeamCSPPlanner` falls back to
the greedy team mapping for this event and logs a warning (as SPEC §5.9).

### 5.5 A1 kernels (`--a1-kernels`, A-32)

`csp.select_unassigned_variable`, `csp.forward_check` and `csp.solve_allocation` are byte-identical
to tag 1.00.0, and so are their tests. They run on the same `AllocationProblem`: `p.domains` holds
single responders with `req ⊆ cap` that can still depart today (A-12 semantics). `simulate_schedule`
/ `schedule_cost` are the duty-aware one-member case of §5.2. On A2 days, shifts, releases, the end
of the day and A-36 apply (A-32); in the A1 profile, the OQ-36 rules of §0.2 apply. On A2 days a two-skill incident without a single coverer that can depart has
an empty domain and waits, which is the A-12 behaviour this mode measures.

### 5.6 Greedy adapted to teams (Extends SPEC §5.10; OQ-08; OQ-45)

```python
def greedy_team_assignment(p: AllocationProblem) -> dict[str, Team]:
    """CSP incumbent for the team kernels. Incidents in order_key order; each takes the team T in
    p.team_domains[i] with the smallest (S_i, len(T), natural ids), where S_i is the service start
    given the teams already chosen (simulate_team_schedule). Infeasible teams are skipped; an
    incident with no feasible team is omitted."""

def greedy_team_planner(cfg: Config) -> TeamPlanner:
    """Comparison baseline (--planner greedy, team kernels). Incidents in order_key order; each takes
    the team whose members are all on duty and idle NOW and not yet used in this event, with the
    smallest (now + max_m travel(position_m, loc), len(T), natural ids). No reservations of busy or
    off-duty responders; a responder takes at most one incident per event."""
```

How a greedy planner should treat teams is not stated in the sources. **OQ-45** asks the student to
confirm the two definitions above; accepted.

### 5.7 Commit rule (Extends SPEC §5.11; A-03, A-23 b, OQ-04 a)

At decision time t (< H), after `mapping = planner(p)`: for each incident i in `order_key` order,
with team T = mapping[i], **commit** i if every member of T is on duty and idle at t (`free_at ≤ t +
EPS`), was not committed earlier at t, and has i as the head of its planned queue (the first
incident in `order_key` order among those mapped to a team that contains it). Then one
`Assignment(member, i, route.path, t)` is written per member, and i leaves `pending` (OQ-37
(c)). Planned departures later than t, of busy or off-duty members, are not commitments;
they are re-planned at the next decision time (A-03, A-23 b).

---

## 6. Learning component (A-26, A-27, A-31, A-33 … A-35; M2)

### 6.1 Learning problem and the decision it influences

* **Prediction (A-26, A-33):** at time t, the distribution over the 9 zones of A-27 of the incidents
  with timestamp in `[t, t_end)`, `t_end = min(t + 1 800, H)` (next 30 min, truncated at the end of
  the day). Supervised learning with a soft target: the target does not depend on the policy ("The
  incident stream does not respond to your policy", [A2 §2.2]).
* **Decision (A-26, A-31):** with `--after-job forecast`, a responder that finishes a job while on
  duty drives to a station **of its own type**, chosen from the forecast (§6.7), instead of staying
  on site (A-02) or returning to its own base (D-01). Dispatch (the CSP) is unchanged, but it sees
  the new positions and free times.
* **Method (A-26):** a numpy MLP with one hidden layer, softmax output and cross-entropy loss,
  trained by minibatch SGD with backpropagation. The student writes the kernels (§6.9).

### 6.2 Zones (A-27; `src/erp/zones.py`)

* Stations `S = {start_location(r)}`, sorted by natural id. These are the 9 station nodes
  H1–H3, F1–F3, P1–P3 (R2), derived from `responders.csv`, not hard-coded [C].
  `S(type) = {start_location(r) : r.type = type}`: `S(Ambulance) = {H1, H2, H3}` etc. (A-31).
* `zone(n) = argmin_{σ ∈ S} T(σ → n)`, where T is the travel time from the station to the node
  (direction station → node, A-27) on the network built with the default `Config` (Bayes + HMM,
  τ = 0.5), computed with `RouteCache(net, astar)`. Ties are broken by the natural id of the station
  (ENG). A node that no station can reach has no zone; its incidents are left out of features and
  targets and counted (ENG; the city has none, R2).
* Zone index z = 0 … 8 in natural order of the station id; `σ_z` = station node of zone z.
* The zone map is computed once at training time and saved with the preprocessing (§6.8). Evaluation
  uses the saved map, never a recomputed one.

### 6.3 Target (A-33; `features.target`)

```
c_z[a, b) = #{ incidents i of the day : a ≤ timestamp_i < b, zone(location_i) = z }
N[a, b)   = Σ_z c_z[a, b)
y_z(t)    = c_z[t, t_end) / N[t, t_end),   t_end = min(t + 1800, H)                 (dimensionless, Σ_z y_z = 1)
```

Samples with `N[t, t_end) = 0` are skipped in training and in the cross-entropy evaluation, and
their number is reported (A-33 option 1). Sample grid: t = 0, 180, …, 43 020 (240 per day; A-33),
for training and for the forecast evaluation only.

### 6.4 Inputs and features (`features.feature_vector`)

Every input is built from released and public data only. Window: `W = cfg.feature_window = 1 800 s`
(A-35); the feature window is `[max(0, t − W), t)`.

The exact feature vector is not fixed by A-26 / A-35 (**OQ-41**, accepted). **Decision** (d = 32):

| Block | Definition | Dim | Known at | Source of the data |
|---|---|---|---|---|
| x¹ recent zone shares | `c_z[t−W, t) / max(1, N[t−W, t))` | 9 | t (released with timestamp < t) | released incidents |
| x² recent volume | `N[t−W, t) / c̄_W`; `c̄_W` = mean of `N[t−W, t)` over the training grid samples with t ≥ W | 1 | t | released incidents; `c̄_W` frozen preprocessing |
| x³ clock prior | `m_z(h(t))`, the hourly mean (§6.10) | 9 | before evaluation | training days (frozen) |
| x⁴ clock hour | one-hot of `h(t) = min(⌊t / 3600⌋, 11)` | 12 | t (public clock) | — |
| x⁵ half hour | `1[(t mod 3600) ≥ 1800]` | 1 | t | — |

Not used as inputs: seeds, split names, day indices, folder names, `splits.csv`, unreleased rows, and
anything from the hidden package (§2.6, A-30 b). For t < W the window is cut at 0 and is not
renormalised. These samples are used in training (A-34 ii), but at run time the forecast for t < W is
the fallback (§6.7).

### 6.5 Model and formulas (A-26)

Symbols (row-vector convention; B = batch size, d = input dimension, n_h = hidden units, K = 9
zones; every quantity is dimensionless, the loss is in nats):

| Symbol | Shape | Meaning |
|---|---|---|
| X | B × d | features |
| Y | B × K | target distributions (rows sum to 1) |
| W1, b1 | d × n_h, n_h | hidden layer |
| W2, b2 | n_h × K, K | output layer |
| φ, φ′ | elementwise | activation and its derivative (OQ-42) |
| η | scalar > 0 | learning rate (per SGD step) |

**Forward pass:**
```
Z1 = X W1 + b1           (b1 added to every row)
Hh = φ(Z1)               tanh: φ(z) = tanh z, φ′(z) = 1 − tanh² z;   ReLU: φ(z) = max(0, z), φ′(z) = 1[z > 0] (φ′(0) := 0)
A  = Hh W2 + b2          logits
P  = softmax(A):         P_bk = exp(A_bk − max_k' A_bk') / Σ_k'' exp(A_bk'' − max_k' A_bk')      (stable form)
```

**Loss (mean cross-entropy, soft targets):**
```
L = −(1/B) Σ_b Σ_k Y_bk ln P_bk
  = (1/B) Σ_b ( logsumexp(A_b) − Σ_k Y_bk A_bk )        since Σ_k Y_bk = 1;   logsumexp(a) = max a + ln Σ_k exp(a_k − max a)
```

**Gradient of the loss with respect to the logits** (softmax + cross-entropy):
```
∂L/∂A_bk = (P_bk − Y_bk) / B         ⇒   G_A = (P − Y) / B
```
Derivation: `∂(−Σ_k Y_k ln P_k)/∂A_j = −Σ_k Y_k (1[k = j] − P_j) = P_j Σ_k Y_k − Y_j = P_j − Y_j`.

**Backpropagation through the hidden layer:**
```
G_W2 = Hhᵀ G_A                (n_h × K)        G_b2 = Σ_b G_A[b, :]   (K)
G_H  = G_A W2ᵀ                (B × n_h)
G_Z1 = G_H ⊙ φ′(Z1)           (B × n_h)        ⊙ = elementwise product
G_W1 = Xᵀ G_Z1                (d × n_h)        G_b1 = Σ_b G_Z1[b, :]  (n_h)
```

**SGD update** (one minibatch): `θ ← θ − η G_θ` for θ ∈ {W1, b1, W2, b2}.

**Prediction:** `p̂(t) = softmax(φ(x(t) W1 + b1) W2 + b2)` for one feature row x(t) (§6.7 for t < W).

### 6.6 Training procedure (`experiments/train_forecast.py`)

1. Choose day folders with `splits.csv`: 96 training, 24 validation (seed 42; A-29). Check I025,
   I026.
2. Fit the preprocessing **on training days only** ([P-README]): zone map (§6.2), `m_z(h)` (§6.10),
   `c̄_W` (§6.4) and the per-hour skill-combination counts for `m_r(h)` (§6.7). The persistence
   smoothing κ (§6.10) is the only preprocessing value chosen on the validation days.
3. Build the datasets (`features.build_dataset`): one sample per (day, grid t), skipping
   zero-target samples (counted). Training set: every grid t (A-34 ii; 23 040 grid points before
   skipping, A-33). Validation set: grid t ≥ W only, the same rule as the forecast evaluation
   (A-34). No day, seed or folder identifier is stored in the arrays.
4. Initialise and train. Not fixed by A-26 (**OQ-42**, accepted). **Decision:** activation tanh; n_h ∈ {16,
   32, 64}; η ∈ {0.01, 0.03, 0.1}; batch B = 64; at most 60 epochs; one
   `numpy.random.Generator(PCG64(init_seed))` with `init_seed = 0` for initialisation and the
   per-epoch shuffle of the training samples; `W ~ N(0, 1/fan_in)`, `b = 0`; no regularisation.
   After each epoch the validation cross-entropy is computed; the weights of the epoch with the
   lowest validation cross-entropy are kept (early stopping). The (n_h, η) with the lowest
   validation cross-entropy is chosen; no retraining on training + validation.
5. Write the model directory (§6.8) and a training log (loss per epoch, chosen settings, skipped
   sample counts).

### 6.7 Forecast at run time and the station choice (A-31, A-34)

```python
class Forecaster:
    def predict(self, t: float, released: Sequence[Incident]) -> np.ndarray:
        """p̂(t) over the 9 zones (natural station order). Uses only incidents with timestamp < t
        (raises FutureKnowledgeError if one with timestamp > t is passed). For t < W returns
        m(h(t)) exactly (A-34 a); otherwise the MLP output (§6.5)."""
```

Variants (`--forecaster`): `mlp` (default with `--after-job forecast`), `hourly` (always m(h(t))),
`persistence` (§6.10). The two baselines are used for the forecast evaluation and the ablation
(§9.5).

**Station choice (A-31 option 2 b)** for member r at service end F (on duty):

```
share_i(r)  = |req(i) ∩ cap(r)| / |req(i)|                                         (dimensionless)
I_z(F)      = released incidents with zone z and F − 3600 ≤ timestamp < F          (servable_window = 3 600 s)
w_z(r, F)   = (1/|I_z(F)|) Σ_{i ∈ I_z(F)} share_i(r)          if |I_z(F)| > 0
            = m_r(h(F)) = mean of share_i(r) over the training-day incidents of clock hour h(F)   otherwise
score(σ)    = Σ_z p̂_z(F) · w_z(r, F) · T(σ, σ_z)        [s]      if Σ_z p̂_z(F) w_z(r, F) > 0
            = Σ_z p̂_z(F) · T(σ, σ_z)                     [s]      otherwise (option 2 a)
s*(r, F)    = argmin_{σ ∈ S(type(r))} score(σ);  scores within 1e-6 s count as equal → natural id of σ
```

`T(σ, σ_z)` is the travel time on the current network (A*), computed once per run by
`forecast.station_travel_times(net, travel)` for the 9 × 9 station pairs. The simulator passes
`RouteCache.travel_time`; the validator passes its own Dijkstra (§7.1). The 1e-6 s tolerance keeps
both choices equal (ENG). `m_r(h)` is computed from the saved per-hour combination counts and
`cap(r)` (T-27). `--forecast-skill-weight none` uses option 2 a always (ablation of A-31 b).

**Planning model of a future forecast move (OQ-38, accepted).** At planning time `now`, the station
of a move that starts at a future service end is unknown. **Decision:** `p.move_target[r] =
s*(r, now)` with the forecast at `now`, a cheap constant per responder and event. A move already in
progress appears in the snapshot with its real destination and arrival time.

### 6.8 What is frozen, and the save / load format

Frozen during the evaluation ([A2 §8] "what remains fixed during evaluation"; A-29): the weights
(W1, b1, W2, b2); the architecture and activation; the feature definition (§6.4: W, blocks, order);
the preprocessing (zone map, `m_z(h)`, `c̄_W`, combination counts for `m_r(h)`, κ); H, the grid,
`servable_window`. Not frozen (computed per run from public files, the same in baseline and forecast
runs): the road network and travel times. No weight changes, no refit and no online learning happen
on evaluation days. Evaluation days are never used for training or selection.

Directory `data/models/forecast/` (committed; small):

| File | Content | Read by the loader |
|---|---|---|
| `W1.npy`, `b1.npy`, `W2.npy`, `b2.npy` | float64 arrays (`numpy.save`, deterministic `.npy` bytes) | yes |
| `config.json` | `{"format": 1, "d", "n_h", "K", "activation", "feature_blocks", "W", "horizon", "grid", "lr", "batch", "epochs_max", "best_epoch", "init_seed", "selection": [...], "validation_ce"}` | yes |
| `preprocessing.json` | `{"stations": [...], "zone_of_node": {node: z}, "hourly_mean": [12 × 9], "count_scale": c̄_W, "combo_counts": {h: {"a;b": n}}, "kappa": κ, "day_end": H, "servable_window": 3600}` | yes |
| `provenance.json` | generator commands and seeds, git commit, Python / numpy versions, training log summary | **never** (so the seeds cannot reach the learning component, A-30 b) |

JSON is written with `json.dumps(..., sort_keys=True, indent=2)` plus a trailing newline. Python
`repr` floats round-trip exactly, so a loaded model gives bit-identical numbers (T-27). `load_model`
checks I027 and returns `(MLPParams, Preprocessing, ModelConfig)`. Evaluation outputs record the
SHA-256 of the 6 files the loader reads.

### 6.9 Learning kernels (`src/erp/mlp.py`, STUDENT)

The docstrings below give the content; in the code they take the `CLAUDE.md` form (§0.1, D-24).

```python
@dataclass(frozen=True)
class MLPParams:
    W1: np.ndarray            # (d, n_h)
    b1: np.ndarray            # (n_h,)
    W2: np.ndarray            # (n_h, K)
    b2: np.ndarray            # (K,)
    activation: str           # "tanh" | "relu" (OQ-42)

@dataclass(frozen=True)
class ForwardCache:
    X: np.ndarray; Z1: np.ndarray; H: np.ndarray; A: np.ndarray; P: np.ndarray   # shapes of §6.5

@dataclass(frozen=True)
class Gradients:
    W1: np.ndarray; b1: np.ndarray; W2: np.ndarray; b2: np.ndarray               # shapes of MLPParams

# STUDENT:
def softmax(A: np.ndarray) -> np.ndarray:
    """Row-wise softmax of logits A (B × K), computed as exp(A − row max) / row sum, so that large
    logits do not overflow. Every row of the result is positive and sums to 1."""

# STUDENT:
def cross_entropy(A: np.ndarray, Y: np.ndarray) -> float:
    """Mean cross-entropy in nats between softmax(A) and the target rows Y (B × K, rows sum to 1):
    (1/B) Σ_b (logsumexp(A_b) − Σ_k Y_bk A_bk) (§6.5). Computed from the logits (log-softmax), so
    it is finite even if a softmax entry underflows to 0."""

# STUDENT:
def forward(params: MLPParams, X: np.ndarray) -> ForwardCache:
    """Forward pass §6.5: Z1 = X W1 + b1, H = φ(Z1), A = H W2 + b2, P = softmax(A).
    Returns every intermediate needed by backward."""

# STUDENT:
def backward(params: MLPParams, cache: ForwardCache, Y: np.ndarray) -> Gradients:
    """Gradients of cross_entropy(cache.A, Y) with respect to W1, b1, W2, b2 (§6.5):
    G_A = (P − Y)/B, G_W2 = Hᵀ G_A, G_b2 = column sums of G_A, G_H = G_A W2ᵀ,
    G_Z1 = G_H ⊙ φ′(Z1), G_W1 = Xᵀ G_Z1, G_b1 = column sums of G_Z1."""

# STUDENT:
def sgd_step(params: MLPParams, grads: Gradients, lr: float) -> MLPParams:
    """One SGD update θ ← θ − lr · G_θ for every parameter. Returns new arrays and leaves
    `params` unchanged."""
```

Infra in `mlp.py`: `init_params(d, n_h, K, activation, rng) -> MLPParams`;
`train(params, X_tr, Y_tr, X_va, Y_va, lr, batch, epochs, rng) -> tuple[MLPParams, TrainLog]`;
`predict_proba(params, X) -> np.ndarray`; `save_model(dir, …)`; `load_model(dir) -> …`.

### 6.10 Baseline forecasts and the cross-entropy measure (A-29, A-34, A-35)

```
m_z(h)    = c_z over the training-day incidents of clock hour h / their number              (hourly mean, A-34)
persistence (OQ-43): q_z(t) = (c_z[t−W, t) + κ · m_z(h(t))) / (N[t−W, t) + κ)
CE(y, q)  = −Σ_z y_z ln q_z   [nats], with 0 · ln 0 := 0;   mean over the evaluated samples
```

If some `m_z(h) = 0`, the training script stops with an error, because the cross-entropy against
the hourly mean would be infinite; this is not expected with 96 training days (ENG). How to define
"persistence" without zero probabilities is not fixed (A-29 names it; A-35 used a
"smoothed-persistence proxy"; **OQ-43**, accepted). **Decision:** the formula above, with κ chosen on the
validation days from {0.5, 1, 2, 5, 10}.

---

## 7. Validator (Extends SPEC §5.12, §7; OQ-25)

### 7.1 Reconstruction rules

The A1 rules hold (SPEC §7) with these changes. The validator still never imports the planner,
the router or the source (§1.4); shortest paths come from its own `dijkstra_all`.

1. **Grouping:** entries are grouped by `incident_id`. For an incident with entries E (1 or 2),
   `arrival_e = time_e + path_cost(path_e)`, `S = max_e arrival_e`, `F = S + time_required`
   (A-22). A member's free time after the entry = F + its after-job move.
2. **Duty and position:** per responder, entries are processed in order of `time` (ties: plan order).
   The position at departure follows §3.2 (A-23 a): `start_location` after a shift end, otherwise
   the position after the previous job and its move.
3. **After-job moves:** on-site / return as SPEC §7. In forecast mode the destination is
   recomputed with the same rule (A-31: "follows the rules of --after-job return (D-01)"; D-01: the
   validator derives position and free time with the same rule), through an injected
   `after_job_policy` (the frozen `Forecaster` + `station_travel_times` with the validator's
   Dijkstra). Its inputs are the scenario incidents with timestamp < F. In the generator mode the
   validator gets the incidents released during the run.
4. **End of shift (A-36):** reconstructs `t_back` per shift for the overtime (§3.5).
5. New entry points `reconstruct_timeline_a2` / `validate_plan_a2` return `(accepted, timeline,
   outcomes: dict[str, IncidentOutcome], overtime, issues)`. The A1 functions keep their signatures
   and A1-profile results (A1 tests unchanged).

### 7.2 Errors (Extends SPEC §7.1; continues the A1 numbering)

| Code | Check | Source |
|---|---|---|
| E204 | **(OQ-34, accepted)** Kept, but narrowed to "the same (`responder_id`, `incident_id`) pair appears twice". The A1 test `test_E204_duplicate_incident` (a copied entry) still holds | OQ-25, A-22 i |
| E205 | (OQ-34, accepted) an incident has more than 2 entries | A-21 (teams ≤ 2) |
| E206 | (OQ-34, accepted) a 2-entry team does not cover: `req ⊄ cap(r1) ∪ cap(r2)` | A-21, [A2 §2.2] "all skills on scene" |
| E207 | (OQ-34, accepted) a 2-entry team is not minimal: one member covers `req` alone | A-21 |
| E401 | **(changed meaning)** a 1-entry incident whose responder lacks one of `req(i)` | [A2 §3], A-21 |
| E402 | unchanged, applied to every entry: `time < timestamp`, exact. This is the release / future-knowledge guard visible in `plan.json` (a departure can only follow a release at or after the timestamp) | SPEC §7.1, A-03 |
| E301 | **(changed rule)** `path[0]` ≠ the position of §7.1 (2) | A-23 a, A-36 |
| E404 | **(changed rule)** `time < free − EPS`, where free includes waiting for the partner, the after-job move of the mode and A-36 drives | A-22, A-31, A-36 |
| E405 | departure while off duty: `time` is in no interval of `D(r)` | A-23 c, T-22 |
| E406 | only with `--duty-rule strict`: F + T(loc, start_location) > end of the duty interval of the departure + EPS (drive term 0 if there is no route back or in the A1 profile) | A-23 option 2, OQ-40 b, A-36, T-23 |
| E407 | `time ≥ H` (no dispatch after the end of the day) | A-25, T-25 |
| E408 | (OQ-37 (c), accepted) the entries of one team have different `time` values | OQ-37 |
| E501 | **(OQ-35, accepted)** A-25 makes "absent although reachable" legal at the end of the day. A1 profile: unchanged (no A-36 drive, OQ-36 c). A2 profile: never raised; an absent incident gets W501, W502 or W503 instead | A-25, OQ-06 |

### 7.3 Warnings (Extends SPEC §7.2)

| Code | Check | Source |
|---|---|---|
| W402 | A2 profile (OQ-49 b): a team departs later than the first decision time after the moment at which all its members could first leave together on duty (strict rule included), + EPS; informational. In forecast mode a W402 at a service end is expected: §4 (iv) plans only at ticks (OQ-50) | OQ-49, OQ-50 |
| W403 | a departure is not at a decision time of A-24: `time` ∉ {kΔ} ∪ {shift boundaries} ∪ {free times of any responder in the reconstructed timeline} (∪ incident timestamps with `--event-timing incident`), with EPS | A-24, T-24 |
| W404 | overtime: a shift has `overtime(r, j) > 0`; the message gives seconds and responder (informational; summed in the statistics) | A-36 |
| W501 | (changed wording) no team of ≤ 2 in the roster covers `req(i)` | T-01, A-21 |
| W502 | (changed rule in the A2 profile) covering teams exist, but none can reach `loc(i)` from its members' `start_location`s (§4) | T-02 |
| W503 | the incident is absent from the plan, can be covered and reached: "unhandled (end of day)" | A-25, T-25 |

### 7.4 Validation limitations (Extends SPEC §7.3)

* L6: in forecast mode the validator uses the same forecaster and model files as the planner, so
  an error in the station choice is not detected (like L2 for the edge model). The station choice is
  covered by the unit tests of §10.11.
* L7: W403 checks the decision times only for consistency; the validator cannot tell at which
  decision time an incident was first released (L5 still holds). The release rule is enforced in
  `release.py` (I024) and `build_problem` (ValueError) and tested in §10.12.

---

## 8. Outputs and CLI (Extends SPEC §2, §5.13–§5.15)

### 8.1 `plan.json`

The format is unchanged ([A2 §2.1]). A team gives one entry per member with the same `incident_id`
(A-22 i). Order: `(time, natural responder id)`. Return trips, forecast moves and A-36 drives are
not written (D-01).

### 8.2 `statistics.txt`

The A1 header block and the A1 details lines are unchanged. Values follow A-22: an incident is
handled iff it has a complete covering team in the plan; arrive = service start; response = S −
timestamp; met ⇔ S ≤ deadline + EPS. "responders used" is unchanged (distinct ids in the plan).
Per-incident table: the `responder` column shows a team as `R5+R10`; `depart` = team departure;
`arrive` = service start; the status reason is one of "no capable responder", "unreachable" or
"end of day". In the A2 profile only, these lines follow `Validation:` (ENG format):

```
 * A2 configuration: kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site[, forecaster=mlp, model=<sha256[:12]>]
 * Unhandled by reason: no capable responder 0, unreachable 0, end of day 3
 * Teams: 152 incidents served by 2 responders, 241 by 1
 * Average response time (1-skill / 2-skill): 300.1 s (241) / 420.5 s (152)
 * Deadlines met (1-skill / 2-skill, unhandled = missed): 80.1% (199/248) / 60.3% (94/156)
 * Overtime: total 12345.0 s, 40/70 shifts, max 1500.0 s (R7, shift 2)
```

(The numbers above only show the format.) In the A1 profile the file is byte-identical to A1
(OQ-36 b).

### 8.3 `metrics.json` (new, every run)

Machine-readable statistics for the evaluation scripts (sorted keys, indent 2): `n_total`,
`n_handled`, `n_unhandled_by_reason`, `n_late`, `responders_used`, `avg_response`,
`avg_response_1skill`, `avg_response_2skill`, `pct_met`, `pct_met_1skill`, `pct_met_2skill`,
`pct_critical_met`, `missed_by_class`, `n_team_incidents`, `overtime_total`,
`overtime_shifts`, `overtime_max`, `planner_calls`, `csp_nodes`, `csp_all_optimal`, `moves`,
`validation_errors`, `validation_warnings`. Times in s, percentages in %.

### 8.4 CLI (Extends SPEC §5.15)

```
python src/run.py (--scenario DIR | --generator --seed N --split training|validation|evaluation --day K
                   [--demand-scale 1.0] [--city data/a2_package/city] [--generator-dir data/a2_package])
                  [--out DIR] [--planner csp|greedy] [--a1-kernels]
                  [--duty-rule overtime|strict] [--event-timing tick|incident] [--tick 15]
                  [--after-job on-site|return|forecast]                                 # forecast: M2
                  [--model data/models/forecast] [--forecaster mlp|hourly|persistence]   # M2
                  [--forecast-skill-weight share|none]                                   # M2
                  + every A1 flag (--tau, --traffic-mult, --unobserved-traffic, --hmm-init,
                    --csp-node-limit, --no-validate, --no-bayes, --no-hmm)
```

`--event-timing incident` is accepted only with `--scenario` (OQ-39). Paths given on the command
line are resolved against the working directory; the defaults of `--city`, `--generator-dir` and
`--model` are resolved against the repository root (ENG). `--after-job forecast` needs
`--model`. The default `--out` for `--generator` is
`outputs/generated_<split>_<day>_x<scale>/` (harness only; the A1 default for `--scenario` is
unchanged). Exit codes unchanged: 0, 1 (validation errors), 2 (input error).

---

## 9. Evaluation protocol (A-28, A-29)

### 9.1 Systems compared

| Name | Command settings | Role |
|---|---|---|
| **B-onsite** | team CSP, `--after-job on-site` | baseline (A-28) |
| **B-return** | team CSP, `--after-job return` | baseline (A-28) |
| **L-forecast** | team CSP, `--after-job forecast --forecaster mlp --model data/models/forecast` | learning component |

Every other setting is the default (τ = 0.5, `duty_rule overtime`, `event_timing tick`, Δ = 15 s),
except `--csp-node-limit 50` in every A2 evaluation run, ablations included (D-27; the default
200 000 stays for A1). The baselines are run from the `a2-baseline` code (§1.3). All systems use the same days, the same
workload, shifts and simulation rules ([P-README]).

### 9.2 Days, seeds and workload (A-29)

| Set | Generator call | Days | Use |
|---|---|---|---|
| training | `--seed 42 --training 96 --validation 24` | 96 | fit weights and preprocessing |
| validation | same call | 24 | select settings (OQ-42), κ (OQ-43) |
| evaluation | `--seed 73 --evaluation 30` | 30 generated; days 0–9 simulated (D-27) | frozen evaluation, scale 1.0 |
| stress | `--seed 73 --evaluation 30 --demand-scale 1.3` | 30 generated; days 0–4 simulated (D-27) | frozen evaluation, scale 1.3 (stress check); the model is not retrained |

D-27 changes A-29 (30 simulated days per scale) because of the runtime of the team CSP. The
forecast cross-entropy (§9.3 item 5) is computed offline and still uses all 30 days of both scales.

The training seed (`init_seed`, OQ-42) and the generator seeds are recorded in `provenance.json`
and in the evaluation outputs, never as model inputs.

### 9.3 Metrics

Per day and system, from `metrics.json`:

1. A1 statistics: handled, responders used, average response time, % deadlines met (all incidents,
   A-10), % Critical met, missed by class (A-09 … A-11, with A-22 definitions).
2. Unhandled by reason (A-25).
3. Overtime (A-36, §3.5): total s, shifts with overtime, maximum per shift.
4. Response time and % met of 2-skill incidents, reported separately from 1-skill ones (A-29).
5. Forecast quality (`forecast_eval.py`, A-29): mean CE (§6.10) of MLP, hourly mean and persistence
   on the evaluation days, grid 180 s, t ≥ W, zero-target samples skipped and counted (A-33,
   A-34); also per clock hour.

### 9.4 How trade-offs are shown

The statistical method is not fixed by A-29 (**OQ-44**, accepted). **Decision:**

* Paired by day: for each metric and pair (L − B), the n per-day differences (n = 10 at scale 1.0,
  n = 5 at scale 1.3 and for the ablations; D-27); mean, standard deviation, 95 % confidence
  interval `mean ± t_{n−1, 0.975} · sd / √n` (t = 2.262 for n = 10, 2.776 for n = 5), and the number
  of days on which L is better. L comes from step 4 of §9.6, B from the per-day rows of step 2 for
  the same days (D-27).
* One table per scale with all metrics side by side, so that a gain in one metric is read next to
  its cost in another: response time vs overtime (forecast moves create drive time), % met vs
  response time (the average is over handled incidents only, A-09), 1-skill vs 2-skill, Critical vs
  all.
* Forecast CE table: MLP vs hourly mean vs persistence, plus the share of after-job decisions in
  which L chose a station other than the responder's own base.
* The report states the alternative explanations that the ablations (§9.5) test.

### 9.5 Ablations

Named in the A-entries: (1) `--event-timing incident` vs tick (A-24 option 2, measures the release
delay; CSV replay, OQ-39); (2) `--duty-rule strict` (A-23 option 2); (3) `--a1-kernels` vs team
kernels (A-21 vs A-12, through A-32); (4) `--forecast-skill-weight none` (A-31 option 2 a).
**Decision (OQ-44):** in addition, (5) `--forecaster hourly` and (6) `--forecaster persistence` in
the after-job decision (does the MLP add anything over the simple forecasts in the decision, not only
in CE?). (7) `--planner greedy` (team greedy, §5.6, OQ-45) instead of the team CSP; **required**
(D-27): with `--csp-node-limit 50` most CSP calls stop at the limit, and ablation 7 shows what the
search adds over greedy. Ablations 1–7 are run at scale 1.0 with `--csp-node-limit 50`. Ablations
1–6 change one setting of L-forecast or B-onsite and run on evaluation days 0–4; ablation 7 runs on
days 0–9 (D-27).

### 9.6 Commands to reproduce

From the repository root, with the project venv:

```sh
# 1. Generation (folders are git-ignored; the generator finds city/ next to its own file, R1)
python data/a2_package/incident_generator.py --seed 42 --training 96 --validation 24 --output data/generated/s42
python data/a2_package/incident_generator.py --seed 73 --evaluation 30 --output data/generated/s73_eval_x1.0
python data/a2_package/incident_generator.py --seed 73 --evaluation 30 --demand-scale 1.3 --output data/generated/s73_eval_x1.3

# 2. Baseline evaluation (M1 code at the tag a2-baseline; the two scales may run on different
#    machines; --jobs only sets parallel processes; then copy the summaries to results/a2_baseline/)
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 \
    --after-job on-site return --csp-node-limit 50 --jobs 5 --out outputs/a2_eval/baseline_x1.0
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 \
    --after-job on-site return --csp-node-limit 50 --jobs 3 --out outputs/a2_eval/baseline_x1.3

# 3. Training and selection (M2)
python src/experiments/train_forecast.py --days data/generated/s42 --out data/models/forecast --init-seed 0

# 4. Frozen evaluation (model files unchanged; their SHA-256 values are recorded). Only the
#    forecast mode runs; the summary pairs it with the baseline rows of step 2 (--baseline, added
#    in M2). T-BASEFREEZE (days 0 and 1) checks that the baseline is unchanged (D-27).
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 \
    --after-job forecast --model data/models/forecast --csp-node-limit 50 \
    --baseline outputs/a2_eval/baseline_x1.0 --out outputs/a2_eval/x1.0
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 \
    --after-job forecast --model data/models/forecast --csp-node-limit 50 \
    --baseline outputs/a2_eval/baseline_x1.3 --out outputs/a2_eval/x1.3
python src/experiments/forecast_eval.py --days data/generated/s73_eval_x1.0 --model data/models/forecast \
    --out outputs/a2_eval/forecast_ce_x1.0.md
python src/experiments/forecast_eval.py --days data/generated/s73_eval_x1.3 --model data/models/forecast \
    --out outputs/a2_eval/forecast_ce_x1.3.md

# 5. Ablations at scale 1.0 (example: A-24 option 2, CSV replay, days 0-4; then ablation 7, days 0-9)
python src/experiments/evaluate.py --source csv --days-dir data/generated/s73_eval_x1.0 --days 5 \
    --after-job forecast --model data/models/forecast --event-timing incident --csp-node-limit 50 \
    --out outputs/a2_eval/abl_timing
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 \
    --after-job on-site --planner greedy --out outputs/a2_eval/abl_greedy

# 6. A1 regression (must equal results/ byte for byte, both kernel modes; OQ-36)
for s in 1 2 3; do python src/run.py --scenario data/Scenarios/Scenario$s; done
for s in 1 2 3; do python src/run.py --scenario data/Scenarios/Scenario$s --a1-kernels --out outputs/a1k/Scenario$s; done
python src/experiments/sensitivity.py
```

`evaluate.py` writes `per_day.csv` (one row per day × system, the metrics of §8.3) and
`summary.md` (§9.4). `--source csv` must give the same `per_day.csv` as the generator source (test
T-REL-EQ).

---

## 10. Tests (Extends SPEC §8)

Tolerances as SPEC §8 (times `abs=1e-3` s; learning-kernel values `abs=1e-6`). The A1 suite stays
and must pass with no test changed (§1.3: OQ-34 and OQ-35 change no A1 test; the A1 calls of
`simulate` go through the A1 wrapper, OQ-47). Tests of STUDENT
functions fail until the student writes the kernels; they are never weakened [C]. Numeric
pipeline fixtures use `Config(use_bayes=False, use_hmm=False)`, so the edge weight is exactly
`distance / speed` (T-W8).

### 10.1 Input (`tests/test_io_a2.py`)

One mutation fixture per code I014–I027 (code raised or warned, nothing else); the city
`shifts.csv` gives 30 responders, 70 intervals, 0 warnings; `"Traffic control;Evacuation"` → skills
`{"Traffic control", "Evacuation"}`; A1 S1–S3 load with `shifts = None` and one-element skill sets.

### 10.2 Duty functions (`tests/test_shifts.py`)

`D = ((3600, 7200), (10800, 14400))`, H = 43 200: `is_on_duty` at 3599 / 3600 / 7199.999 / 7200 =
F / T / T / F; `earliest_departure` from 100 → 3600, from 5000 → 5000, from 7200 → 10800, from
14400 → None; `earliest_common_departure(((3600, 7200),), ((0, 3700), (5000, 9000)))` from 100 →
3600; from 3700 → 5000. Strict rule: departure 7000 with finish 8000 → moved to 10800.

### 10.3 Team schedule, hand-computed (`tests/test_team_schedule.py`)

Explicit travel matrix (no graph, like T-C fixtures). Nodes A, B, C, D, X, Y. Responders: R1 at A
`{Med}`, R2 at B `{Rescue}`, R3 at C `{Med, Rescue}` busy until 2000, R4 at D `{Security}`. Travel:
A→X 100, B→X 250, C→X 50, X→Y 300, D→Y 50, A→Y 350, D→X 400, X→A 100, X→B 250, travel(u, u) = 0;
every pair not listed has travel time ∞ (no route; e.g. C→Y, so `(R3, R4)` is not in the domain of
I2 in T-TS3 / T-TC11); all on duty unless stated;
now = 0; on-site unless stated.

| Id | Case | Expected |
|---|---|---|
| T-TS1 | I1 at X, Critical, ts 0, deadline 300, tr 600, req {Med, Rescue} | `team_domains[I1] = ((R1, R2), (R3,))` (est_start 250 < 2050). `{I1: (R1, R2)}`: departure 0, arrivals R1 100, R2 250, S = 250, F = 850, cost (0, 0, 0, 250.0). `{I1: (R3,)}`: departure 2000, arrival 2050, cost (1, 0, 0, 2050.0) |
| T-TS2 | T-TS1, return mode | R1 free 950 at A, R2 free 1100 at B |
| T-TS3 | I1 as T-TS1 + I2 at Y, High, ts 0, deadline 1000, tr 400, req {Med, Security}; `{I1: (R1, R2), I2: (R1, R4)}` | I1 as T-TS1. I2: common departure max(850, 0) = 850; R1 arrives 1150, R4 900; S = 1150; F = 1550; cost (0, 1, 0, 1400.0). Under OQ-37 (a): R4 departs 0, arrives 50; S, F and cost unchanged |
| T-TS4 | now = 100; R1 with `D = ((3600, 7200),)`, I3 at X, ts 100, req {Med}, `{I3: (R1,)}` | departure 3600, arrival 3700 |
| T-TS5 | R1 with `D = ((0, 7200), (10800, 14400))`, now 7000, I4 at X ts 7000 tr 800 (High), I5 at X ts 7000 tr 100 (Medium), both `(R1,)` | I4: dep 7000, arr 7100, F 7900; I5: next departure 7900 is off duty → 10800 from A: arr 10900, F 11000. Strict: I4 F 7900 > 7200 → dep 10800, arr 10900, F 11700; I5 dep 11700 from X, arr 11700, F 11800 |
| T-TS6 | single-skill instances | `simulate_team_schedule` with `r → (r,)` equals `simulate_schedule` exactly (200 seeded random instances of T-C2 size) |


### 10.4 Team CSP (`tests/test_csp_team.py`; kernels STUDENT)

| Id | Setup | Expected |
|---|---|---|
| T-TC1 | T-TS1 problem | `{I1: (R1, R2)}`, cost (0, 0, 0, 250.0) (T-21) |
| T-TC2 | 200 seeded random team instances (≤ 5 incidents, ≤ 5 responders, 1–2 skills) | cost == brute force over all team combinations (`tests/reference.py: exhaustive_team_allocation`) |
| T-TC3 | domain sizes {I1: 3, I2: 1, I3: 2} | first incident selected = I2; ties by order_key |
| T-TC4 | I2 reachable from R1's position but not from I1's location; the only value of I1 is `(R1,)`, the only value of I2 is `(R1,)` (team version of T-C4) | after I1 = `(R1,)`, `forward_check_teams` → None |
| T-TC5 | T-TC2 instance of size 5 | nodes with incumbent < nodes without; same cost |
| T-TC6 | incident with an empty team domain | left out, no exception |
| T-TC7 | node_limit = 1 | feasible incumbent, `optimal = False` |
| T-TC8 | random partial assignments, also on the city with real shifts | adding one incident never decreases `team_schedule_cost` (§5.3) |
| T-TC9 | same problem twice | identical result |
| T-TC10 | 200 single-skill instances | `solve_team_allocation` == `csp.solve_allocation` with r → (r,) (assignment and cost) |
| T-TC11 | T-TS3 problem | `{I1: (R1, R2), I2: (R1, R4)}`, cost (0, 1, 0, 1400.0) (T-26) |

### 10.5 Greedy (`tests/test_greedy_team.py`)

T-TS1: `greedy_team_assignment` → `{I1: (R1, R2)}`. `greedy_team_planner` with R2 busy → I1 omitted
(no reservations); the A1 greedy tests are unchanged.

### 10.6 Release and simulation (`tests/test_release.py`, `tests/test_simulate_a2.py`)

* T-REL1: `CsvReplaySource` on ts [0, 107, 107, 300]: calls at 0, 105, 120, 120, 300 return 1, 0, 2,
  0, 1 rows; t = −1, NaN, ∞, or decreasing t → ValueError.
* T-REL2 (generator, through `release.py` only): training day 0, seed 42, ticks of 60 s → 420 rows,
  every timestamp ≤ t, no repeat (R1).
* T-REL-EQ: one generated day, generator source vs CSV replay: identical release lists at every
  decision time, byte-identical `plan.json`, `statistics.txt` and `metrics.json`.
* T-SIM-A2-1: spy planner on one generated day: every `AllocationProblem.incidents[k].timestamp ≤
  now`; every committed member is on duty at its departure.
* T-SIM-A2-2: termination on a fixture where an incident is never coverable; the loop ends and the
  reason is "no capable responder".

### 10.7 Validator (`tests/test_validate_a2.py`)

One mutation per code, starting from the valid T-21 pipeline plan (two entries for I1): E204
(copied entry, OQ-34), E205 (third entry), E206 (R2 replaced by R4), E207 (R1 replaced by R3 after
its busy time), E401 (I1 with only R1), E405 (T-22 time 3500), E406 (T-23, strict), E407 (time
43 200), E408 (R2 time + 15), E301 (path from the incident location after a shift end), E404 (T-26:
R1's I2 departure 800 < 850), W403 (time 7 with no event at 7), W404 (T-23), W501–W503. Valid plans
give zero errors.

### 10.8 Statistics (`tests/test_stats_a2.py`)

Hand outcomes: 4 incidents (2 one-skill handled, responses 100 and 200; 1 two-skill handled with S −
ts = 250; 1 two-skill unhandled "end of day"): handled 3; avg 183.3 s; 1-skill avg 150.0 s;
2-skill avg 250.0 s (1); % met over 4; team column `R1+R2`; overtime sums of the §3.5 fixture
(T-23: 1040 s).

### 10.9 Trap cases T-21 … T-29 (`tests/test_traps_a2.py`)

| Trap | Fixture | Expected behaviour |
|---|---|---|
| T-21 | pipeline version of T-TS1: R3 and a second `{Med, Rescue}` responder busy until 2000 (`Busy`, `time_until_available = 2000`); roads with `distance / speed` = the T-TS1 travel times | plan has 2 entries for I1 (R1, R2), both `time = 0`; service start 250; response 250; met; R1 and R2 busy until 850 (no other entry of R1 or R2 with time < 850) |
| T-22 | R1 `Available`, `time_until_available = 0`, `D = ((3600, 7200),)`; I1 at t = 100 that only R1 covers; travel 200 | departure exactly 3600 (a shift-start decision time), `path[0]` = start; arrival 3800; mutation time 3500 → E405 (not E403) |
| T-23 | `D = ((0, 7200), (10800, 14400))`; I1 ts 6990 (a tick: 466 × 15), travel A→X 200, tr 800, back X→A 250 | departure 6990, arrival 7190, finish 7990, drive back arrives 8240, overtime = 790 + 250 = 1040 s (W404, statistics); no departure of R1 in (7990, 10800); its next departure is ≥ 10800 with `path[0]` = A. `--duty-rule strict`: no departure at 6990 (it moves to 10800); a plan with time 6990 → E406 |
| T-24 | Δ = 15; one free responder; I1 ts 107; no other decision time in (107, 120) | first planner call that contains I1 at t = 120; plan `time = 120`; with `--event-timing incident` (CSV) `time = 107` |
| T-25 | all-day duty `[0, 43200)`; R1 dispatched at 42 600 to a job that ends at 43 500; I2, I3 at ts 43 000 / 43 100, coverable only by R1 | I2, I3 "unhandled (end of day)" (W503); no entry with time ≥ 43 200; R1 drives back after 43 500 (overtime = t_back − 43 200); the simulation ends; no hang (timeout guard 10 s) |
| T-26 | T-TS3 as a pipeline | R1 serves I1, then I2; no two entries of R1 overlap; I2 departure for R1 ≥ 850; mutation 800 → E404 |
| T-27 | tiny model trained on 2 fixture days (2 epochs), saved, loaded in a new process (subprocess) | `predict` on 50 grid times bit-identical; `plan.json` of a fixture day with `--after-job forecast` byte-identical before saving and after loading |
| T-28 | forecaster with preprocessing fixture; t = 0, 15, …, 600; no released incidents | output == `m(h(t))` exactly (`np.array_equal`), no NaN; at t = W with incidents: output == `mlp.forward` on `feature_vector(t)`; one-day dataset: training samples have every grid t with a non-zero target (≤ 240), evaluation samples have only t ≥ 1800 (≤ 230) |
| T-29 | day with incidents at 42 500, 42 600, 43 199 | `target(42600)` counts only 42 600 and 43 199 (window [42 600, 43 200)); a day with no incident in the window: the sample is skipped and counted; no NaN |

### 10.10 Learning kernel, hand-computed (`tests/test_mlp.py`; kernels STUDENT)

Fixture: d = 2, n_h = 2, K = 3, `x = [1, 2]`, `y = [0.2, 0.5, 0.3]`,
`W1 = [[0.1, −0.2], [0.3, 0.4]]`, `b1 = [0, 0.1]`, `W2 = [[0.2, −0.1, 0.0], [0.5, 0.3, −0.4]]`,
`b2 = [0, 0, 0.1]`, η = 0.1. All values below were computed independently of the project code.

| Quantity | tanh | ReLU |
|---|---|---|
| Z1 | [0.7, 0.7] | [0.7, 0.7] |
| H | [0.604368, 0.604368] | [0.7, 0.7] |
| A | [0.423057, 0.120874, −0.141747] | [0.49, 0.14, −0.18] |
| P | [0.433337, 0.320324, 0.246340] | [0.451183, 0.317943, 0.230874] |
| L | 1.156773 | 1.171883 |
| G_A | [0.233337, −0.179676, −0.053660] | [0.251183, −0.182057, −0.069126] |
| G_W2 (both rows) | [0.141021, −0.108591, −0.032431] | [0.175828, −0.127440, −0.048388] |
| G_b2 | = G_A | = G_A |
| G_H | [0.064635, 0.084230] | [0.068442, 0.098625] |
| G_Z1 | [0.041026, 0.053464] | [0.068442, 0.098625] |
| G_W1 | [[0.041026, 0.053464], [0.082053, 0.106928]] | [[0.068442, 0.098625], [0.136884, 0.197249]] |
| G_b1 | [0.041026, 0.053464] | [0.068442, 0.098625] |
| W1 after `sgd_step` | [[0.095897, −0.205346], [0.291795, 0.389307]] | [[0.093156, −0.209862], [0.286312, 0.380275]] |
| b1 after | [−0.004103, 0.094654] | [−0.006844, 0.090138] |
| W2 after | [[0.185898, −0.089141, 0.003243], [0.485898, 0.310859, −0.396757]] | [[0.182417, −0.087256, 0.004839], [0.482417, 0.312744, −0.395161]] |
| b2 after | [−0.023334, 0.017968, 0.105366] | [−0.025118, 0.018206, 0.106913] |
| L after the step | 1.139398 (< 1.156773) | 1.145550 (< 1.171883) |

Batch of 2 (adds `x = [−1, 0.5]`, `y = [1, 0, 0]`; mean over B = 2): tanh L = 1.059981, G_b2 =
[−0.192494, 0.081563, 0.110931], G_W1 = [[0.099289, 0.151200], [0.001639, −0.008770]], L after the
step 1.048679. ReLU L = 1.061585, G_b2 = [−0.181287, 0.081114, 0.100173], L after 1.048327.

More kernel tests: `softmax([1000, 1000, 999]) = [0.422319, 0.422319, 0.155362]` (no overflow);
every row sums to 1 ± 1e-12; `cross_entropy` with one-hot y equals −ln P_y; `cross_entropy(A, Y)`
is finite for A = [[0, −1000, 0]] with Y = [[0.5, 0, 0.5]]; central finite differences (ε = 1e-6)
agree with `backward` to a relative error < 1e-5 for every parameter of a seeded random network
(d = 5, n_h = 4, K = 9, B = 7; inputs kept away from ReLU kinks); `sgd_step` does not change its
input arrays; 200 SGD steps on a fixed batch lower the loss.

### 10.11 Features, zones, forecast (`tests/test_features.py`, `test_zones.py`, `test_forecast.py`)

* Zones: stations S1, S2; T(S1→n) = (0, 10, 30), T(S2→n) = (40, 10, 0) for nodes (a, b, c) →
  zones (S1, S1 on the tie by natural id, S2).
* Station choice (A-31), 3 zones, stations σ1, σ2, σ3 of one type, `T(σ_k, σ_z)` = [[0, 600, 900],
  [600, 0, 300], [900, 300, 0]], p̂ = (0.5, 0.3, 0.2): with w = (0, 1, 1): scores 360 / 60 / 90 → σ2;
  with `--forecast-skill-weight none`: 360 / 360 / 540 → σ1 (tie broken by natural id); with
  w = (0, 0, 0): Σ p̂ w = 0 → option 2 a → σ1.
* Skill weight: r with cap {Med, First aid}; in zone z in the last hour: {Med} (1), {Med, Rescue}
  (½), {Fire} (0) → w_z = 0.5; zone without incidents → `m_r(h)`.
* CE: `CE((0.5, 0.5, 0), (0.25, 0.5, 0.25)) = 1.039721`.
* Feature vector: d = 32; blocks in the order of §6.4; on a hand day the shares equal the counts /
  N; an incident with timestamp = t is not in x(t).

### 10.12 Leakage (`tests/test_leakage.py`)

* **L-AST1:** AST scan of every `.py` in `src/` and `tests/`: `incident_generator` is imported
  only in `src/erp/release.py`, and only the name `IncidentGenerator` from it; `demand_process` is
  imported nowhere (also via `importlib.import_module` / `__import__` with these strings); no
  `Name` / `Attribute` / `arg` node is named `generate_incidents`, `load_city`, `episode_seed`,
  `VERSION`, `_incidents`, `_index` or `_time` (§2.6). The forbidden names appear in this test only
  as string literals.
* **L-AST2 (it can fail, D-22):** the scanner, run on a temporary file with `from demand_process
  import TEMPLATES` or `gen._incidents`, reports it.
* **L-AST3:** in `allocation`, `csp`, `csp_team`, `greedy`, `simulate`, `afterjob`, `zones`,
  `features`, `mlp`, `forecast`: no import of `release`, `run` or `experiments`; no `arg` / `Name`
  named `seed`, `split`, `day`, `demand_scale` or `splits`; in `simulate.py` the only read of
  `.incidents` of the scenario is in the A1 wrapper `simulate` (OQ-47), never in `simulate_day` or a
  function it calls; `simulate_day` calls only `release_until` / `next_timestamp_after` on the source.
* **L-DYN1 (no incident with timestamp > t is used at t):** a spy wraps the source, the planner and
  the forecaster on one generated day in forecast mode: every released incident has timestamp ≤ the
  call time and is released once; every `AllocationProblem` has incidents with timestamp ≤ now;
  every forecaster call at t receives only incidents with timestamp < t.
* **L-DYN2 (counterfactual):** a CSV day, and the same day with one extra incident at 40 000 s in
  an otherwise empty zone: up to 39 999 s, the plan entries, forecasts and station choices are
  identical.
* **L-DYN3 (dataset):** for 20 random (day, t), `feature_vector(t)` built from the full day equals
  the one built from the rows with timestamp < t only.

### 10.13 Reproducibility (`tests/test_repro.py`)

* Same generator arguments twice → byte-identical `plan.json`, `statistics.txt`, `metrics.json`
  (generator source and CSV replay).
* `train` twice with the same `init_seed` on a small fixture dataset → byte-identical `.npy` and
  JSON files.
* T-27 (§10.9): a loaded model gives identical forecasts and identical `metrics.json`.
* **T-BASEFREEZE:** after M2, B-onsite and B-return on evaluation days 0 and 1 reproduce the
  `per_day.csv` rows stored in `results/a2_baseline/` byte for byte, with the settings of the
  stored baseline run (D-27: `--csp-node-limit 50`). Opt-in with `ERP_BASEFREEZE=1`; skipped with a
  reason while `results/a2_baseline/` is missing (OQ-49 d).

### 10.14 A1 regression (`tests/test_a1_regression.py`)

**T-A1REG:** for S1–S3, `statistics.txt` with the default team kernels and with `--a1-kernels`
equals `results/ScenarioK/statistics.txt` byte for byte;
`sensitivity.py` reproduces `results/sensitivity.md`. Follows OQ-36 (answered). Every A1 test passes
unchanged (§1.3).

---

## 11. Traceability (A-21+ → sections)

| Entry | Where |
|---|---|
| A-21 teams ≤ 2, minimal covers | §2.7, §5.1, §5.4, §5.6, E205–E207, T-TS1, T-TC1/2/11, T-21, T-26 |
| A-22 service start = last arrival; metrics; plan.json one entry per member | §3.3, §5.2, §5.3, §7.1, §8.1, §8.2, T-TS1, T-21 |
| A-23 duty / free; overtime allowed; strict flag; A-23 a / b / c | §3.1–§3.3, §5.1, §5.7, E405, E406, T-22, T-23 |
| A-24 decision times, Δ = 15 s, option 2 ablation | §2.4, §2.5, §4, W403, §9.5, T-24 |
| A-25 end of day | §0.3, §3.3, §4, E407, W503, T-25 |
| A-26 numpy MLP, student kernels | §6.1, §6.5, §6.9, §10.10 |
| A-27 9 zones by travel time station → node | §6.2, §10.11 |
| A-28 baseline on-site + return, tag a2-baseline | §1.3, §9.1, T-BASEFREEZE |
| A-29 days, seeds, scales, metrics | §9.2, §9.3, §8.3 |
| A-30 harness module, forbidden inputs | §1.4, §2.4, §2.6, §10.12 |
| A-31 station of own type, skill weights | §3.4, §6.7, §10.11 |
| A-32 A1 kernels unchanged, team kernels default, A1 inputs | §0.2, §5.4, §5.5, §10.14 |
| A-33 target window, grid 180 s | §6.3, §6.6, T-29 |
| A-34 fallback for t < W; samples t < W in training only | §6.6, §6.7, T-28 |
| A-35 W = 1 800 s | §6.4 |
| A-36 drive back after the shift, overtime | §3.3, §3.5, W404, T-23, T-25 |
| D-22 hidden code | §2.6, L-AST1/2 |
| D-27 node limit 50, evaluation days, step 4, ablation 7 | §2.5, §9.1, §9.2, §9.4, §9.5, §9.6 |
| OQ-25 E204 replacement | §7.2 (OQ-34) |

---

## 12. Open questions (mirrored in `dev_notes/OPENQ.md`)

| ID | Question | Proposal | Status | Sections |
|---|---|---|---|---|
| OQ-34 | Which validator codes replace E204 for teams (open part of OQ-25)? | E204 narrowed to an exact duplicate pair; E205 > 2 entries; E206 union does not cover; E207 not minimal | accepted | §7.2 |
| OQ-35 | What happens to E501 when A-25 leaves reachable incidents unhandled at the end of the day? | A2 profile: no E501; W501 / W502 / W503 instead; A1 profile unchanged | accepted | §7.2, §7.3 |
| OQ-36 | A-32 asks for byte-identical A1 results, but the A-24 tick, the A2 output lines and the A-36 drive at H change them. Which A2 rules are switched off in the A1 profile? | A1 event timing (CSV), no A2 block / unchanged `describe()`, E501 / W502 positions before the A-36 drive | accepted (a), (b); (c) changed: no A-36 drive in the A1 profile; A-32 updated | §0.2, §10.14 |
| OQ-37 | When does each member of a team depart, and when is the team committed? | (c) common departure, commit when all members are on duty and idle | accepted | §5.2, §5.7, E408 |
| OQ-38 | Which destination does the planner assume for a forecast move that has not started yet? | `s*(r, now)` with the forecast at planning time | accepted | §5.2, §6.7 |
| OQ-39 | How is the A-24 option 2 ablation run, given that the generator does not expose the next timestamp? | CSV replay only (`next_timestamp_after`, a clock oracle) | accepted | §2.4, §2.5, §9.5 |
| OQ-40 | Duty edge cases: (a) a job still running at the next shift start; (b) does "work completed" under the strict flag include the A-36 drive; (c) touching intervals | (a) not interrupted, after-job rule of the mode; (b) service finish only; (c) merged with a warning | (a), (c) accepted; (b) changed: the drive back is included (A-36) | §3.2, §3.3, I017, E406 |
| OQ-41 | Which features does the MLP use? | 32 inputs: recent zone shares, recent volume, hourly mean, clock hour, half-hour flag | accepted | §6.4 |
| OQ-42 | Architecture and training settings (activation, n_h, η, batch, epochs, init, seed, selection)? | tanh; grid n_h × η on the validation days; B = 64; ≤ 60 epochs, early stopping; N(0, 1/fan_in); init_seed 0 | accepted | §6.5, §6.6 |
| OQ-43 | How is the persistence forecast defined so that its CE is finite? | `(c + κ m(h)) / (N + κ)`, κ chosen on the validation days | accepted | §6.10 |
| OQ-44 | Which extra ablations, and which statistical comparison? | paired per-day differences with a 95 % t-interval and win counts; ablations 5–7 of §9.5 | accepted; ablations 1–6 run, 7 only if time permits | §9.4, §9.5 |
| OQ-45 | How is the greedy planner adapted to teams? | §5.6: incumbent = earliest service start over all teams; comparison = all members free now, no reservations | accepted | §5.6 |
| OQ-46 | Does the cost contain anything beyond A1's 4 components (overtime, team size)? | no: arrival := service start; overtime reported only; single responders win exact ties | accepted | §5.3 |
| OQ-47 | How do the five A1 test calls of `simulate` with the A1 signature keep working under §4, L-AST3 and §1.4? | option 3: A2 loop `simulate_day`; A1 wrapper `simulate`; `CsvReplaySource` in `replay.py` | accepted: option 3 | §1.1, §1.3, §1.4, §2.4, §4, §10, §10.12 |
| OQ-49 | Edge cases from the A2 validator; T-BASEFREEZE runtime | (a) OQ-40 a holds; (b) validator's W402; (c) end of the move, capped; (d) opt-in | accepted | §3.2, §3.5, §7.3, §10.13 |
| OQ-50 | Does the planner plan at service ends in forecast mode (W402)? | no: keep §4 (iv); such W402 are expected | accepted: option 2 | §4, §7.3 |

---

## 13. Known limitations (Extends SPEC §10)

* The forecast decides only where idle responders wait; it does not change who is dispatched. Any
  gain comes from shorter travel after a move, at the cost of drive time (overtime, busy time).
* The planner's model of future forecast moves (OQ-38) differs from the move that is executed later.
* The zone forecast is learned from 96 days of one city at one workload; the 1.3 stress days are
  outside the training distribution (A-29).
* The validator shares the forecaster in forecast mode (L6), and the edge model as before (L2).
* The average response time covers handled incidents only (A-09), so a system that leaves more
  2-skill incidents unhandled can look faster; % met over all incidents is shown next to it (§9.4).
* Team departures under OQ-37 (c) give up pre-positioning of the early member.
* The tick Δ = 15 s adds up to 15 s of release delay; ablation 1 measures it (A-24).
