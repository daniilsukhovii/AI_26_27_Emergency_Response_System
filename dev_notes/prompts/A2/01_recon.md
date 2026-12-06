<task>
Survey the Assignment 2 data package and measure how the current (Assignment 1)
system meets it. Report facts and questions only. Do not change system code and
make no design decisions.
</task>

<context>
AI practicum, graded mainly on whether I can explain and defend the system.
Assignment 2 (docs/assignments/Assignment2.pdf) adds four things:
- responders and incidents with several skills;
- responder shifts;
- one large city with an incident generator;
- a learning component (RL or DL).
I make the design decisions myself, in dev_notes/ASSUMPTIONS.md (new entries
start at A-21). I need facts first. Your report is the input for those
entries.
The assignment allows only released incidents and public information as model
inputs. Generator seeds, hidden demand patterns and future incident rows are
forbidden.
</context>

<sources>
- data/a2_package/: the course package, copied unchanged. It contains
  incident_generator.py, demand_process.py, the city, the responder roster,
  shifts.csv and the package README.
- docs/assignments/Assignment2.pdf and Assignment1.pdf.
- docs/SPEC.md (A1, frozen), dev_notes/*, src/, tests/.
If something is not stated in these sources, say so; do not guess.
</sources>

<constraints>
- Do not modify anything under src/, tests/, docs/ or data/a2_package/.
- Generate days only into outputs/a2_days/ (git-ignored). Use the command from
  the package README; with seed 42 it is
  python data/a2_package/incident_generator.py --seed 42 --training 96
  --validation 24 --output outputs/a2_days. Adjust the paths to what the
  README actually says.
- Put scratch scripts in /tmp/recon, outside the repository.
- You may add OQ-entries to dev_notes/OPENQ.md, starting at OQ-21, with
  "Answer: PENDING — student". Change nothing else in the repository. Do not
  commit.
</constraints>

<report_items>
R1 Package interface.
   - Files, their formats and the changes against the A1 formats.
   - release_until(simulation_time): what it returns, whether it is
     idempotent, and whether it can return an incident with a timestamp
     later than simulation_time. Show this by running it.
   - What the workload setting does and how single-day / evaluation-day
     generation works.
   - Which parts of the package are "hidden" in the sense of Assignment 2 §2.2.
     List the exact modules and functions the planner must never import or
     read.
R2 City and roster.
   - Nodes, directed roads, road reports, traffic observations.
   - Run time of one A* query on the large city, using the student astar
     through RouteCache, median and max over 200 random pairs.
   - Responders by skill set: count each combination.
R3 Shifts.
   - On-duty count over the day, per skill (table per hour).
   - Intervals in which a skill has no responder on duty.
   - Responders with several intervals.
   - Edge cases: shift_start == shift_end, overlaps, a shift crossing the end
     of the day, responders missing from shifts.csv.
R4 Incidents (training + validation days, seed 42).
   - Incidents per day: mean, min, max.
   - Distribution of the number of required skills.
   - The skill combinations that occur.
   - Share of incidents that no single responder can cover.
   - Share of incidents with a skill that nobody on duty has at release time.
   - Priorities and deadline slack.
   - The maximum number of simultaneously pending incidents, if you replay a
     day with zero service time. This is a lower bound for the size of the CSP.
R5 Busy and quiet periods.
   - Plot-free description: incidents per hour averaged over days, with its
     spread.
   - Recurring location / skill patterns that are visible in released data
     only. Say which statistics show them.
R6 Gaps in the current system.
   - Run python src/run.py on one generated day (training day 0) and on
     Scenario1.
   - List where the A1 code breaks or silently does something wrong on the new
     data: io_load parsing of "a;b" skills, the "one responder per incident"
     assumption (A-12), free vs on duty, release interface, validator checks,
     statistics, CSP domain size.
   - Give file and function for each. Do not fix anything.
R7 Questions. Each decision the data forces that is not settled by the
   assignment, as an OQ-entry: context + question, no answer. Examples:
   - service start when a team arrives at different times;
   - whether one responder may cover several skills of the same incident;
   - dispatch near the end of a shift (finish the job? return to base?);
   - what "free" means for an off-duty responder in the middle of a job.
</report_items>

<output_format>
Write the report to dev_notes/prompts/A2/01_recon_answer.md and give a short
summary in your reply.
- One section per R1–R7, with tables for the numbers.
- Give the command behind each number.
- Then list the OQ-entries you added.
- Last, list the things you could not determine, with the reason.
</output_format>
