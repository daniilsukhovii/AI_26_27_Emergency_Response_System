<task>
Make the reproduction commands in README.md match the runs stored in results/,
then commit, tag 2.00.1 and push. Change README.md only: no code, tests,
results or records.
</task>

<context>
Assignment 2 is merged into main and tagged 2.00.0 (03cfb9d). Do not move or
delete 2.00.0. The README still shows commands that differ from the real runs
(D-27). README is graded under "Report, code and reproducibility".
</context>

<fix>
1. Steps 2 and 4: replace the evaluate.py commands with the `Command:` lines,
   copied verbatim, from the summary.md files in results/a2_baseline/* and
   results/a2_eval/* (baseline x1.0 and x1.3, L-forecast x1.0 and x1.3,
   ablations abl1..abl7). Put the ablations under a short "ablations" comment.
   Keep the --jobs note and the CSV replay example only if they still fit.
2. Remove stale text that says the A2 validator or the STUDENT kernels (team
   CSP, MLP) do not exist yet or raise NotImplementedError.
3. Check every flag you write with `python src/experiments/evaluate.py --help`.
   Run nothing else.
</fix>

<git>
On main:
- stage README.md and this prompt file (dev_notes/prompts/A2/05_readme_repro.md);
- commit "A2 README: reproduction commands from results/ (D-27)";
- git tag -a 2.00.1 -m "Assignment 2 submission (README fix)";
- git push origin main 2.00.1.
</git>

<done_when>
- `git diff 2.00.0 2.00.1 --stat` lists only README.md and the prompt file.
- Both tags exist on origin.
- Your answer gives the 2.00.1 commit hash and a short list of README changes.
</done_when>
