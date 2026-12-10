The session was interrupted: the laptop ran out of RAM and PyCharm crashed
while you were working on portion 2. State of a2/speed:
- portion 1 is committed (4d531fd);
- src/erp/allocation.py has your uncommitted portion 2 changes (memoised
  evaluation, about 430 lines); no new test file exists yet.

Continue 03c from portion 2. First review the uncommitted allocation.py and
keep it if it is sound. Then finish portion 2 and continue with portions 3–5.

New rules for memory, in addition to 03c:
- Run every Python command that simulates a day, records problems or runs
  more than one test file with a memory cap and a time limit, for example:
  bash -c 'ulimit -v 3000000; timeout 1800 python …'
- Never run more than 2 Python processes at the same time. In portion 5 the
  grid runs with at most 2 parallel jobs. Do not run the full test suite while
  another heavy command is running.
- Do not keep AllocationProblem objects alive across planner calls: each one
  carries its evaluation cache. For the property tests that use problems from a
  generated day, record at most 20 problems, and drop their caches after use.
- Measure and report the peak resident memory (resource.getrusage, ru_maxrss)
  of the portion 5a equivalence run and of every timing run. Add it to
  timing.py and outputs/a2_timing_speed.md. If one process needs more than
  1 GB, lower _STATE_CAP and _COMP_CAP and report the change.
- If a command is stopped by the memory cap, do not retry it with a higher
  cap. Make the command smaller and say so in your reply.

The output format of 03c stays the same. Also tell me which command was
running when the session was interrupted, if you can tell.
