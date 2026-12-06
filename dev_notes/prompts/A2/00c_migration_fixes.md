<task>
Fix the accepted findings of the migration audit in
dev_notes/prompts/A2/00b_migration_verify_answer.md exactly as decided below.
Make the changes; do not only describe them.
</task>

<context>
AI practicum. This is a fresh session.
- Read these first: CLAUDE.md; dev_notes/prompts/A2/00_migration.md and
  00a_migration_answers.md, which together specify the migration; then the
  audit answer.
- Work on branch a2/migration.
- Use the repository's .venv interpreter.
- Before changing anything, run the tests. The expected result is
  415 passed; if it differs, stop and report.
- The audit found no behaviour or test differences (C2–C4 PASS). Every
  change below is to documentation, IDs or history notes only.
</context>

<decisions>
MIG-1  accepted. In D-21 (Context), state the real base: 1.00.0 + 3 commits
       on main.
       - cf36b7c: prompt records moved to prompts/A1, plus 00_migration.md.
       - 90fe24a: Assignment2.pdf committed in the root by me, unlike what
         00a said.
       - 5f2db17: 00a.
       The branch then has 6 migration commits plus 86cfbe9 (my Decision line).
MIG-2  modified. The move was allowed: I gave the permission in the chat of
       the migration session. It is not in 00 or 00a, so the audit could not
       see it. Keep docs/assignments/Assignment2.pdf, and keep "at the
       student's request" in D-21 item 3. Add the source after it: "(given in
       the chat of the migration session, not recorded in 00/00a; confirmed
       by the student in 00c)". Also note in D-21 item 3 that the file was
       committed by me in the root first (90fe24a).
MIG-3  accepted. Set the D-21 index status to "accepted". Drop "(pending)"
       from the D-21 Who line. Update the commit count in AQ-25.
MIG-4  accepted. In the SPEC.md top note and in the README mapping, add:
       "bare `Dn` in SPEC §9 and in OQ-02 = A1 assumption n = A-0n (not D-0n)".
       Add this form to AQ-21.
MIG-5  accepted. Add these forms to the same mapping:
       - "decision #n" / "decision n" = A-0n;
       - "trap n" / "traps n and m" = T-0n.
       Do not edit the verbatim A1 text in D-01, D-02 or T-05.
MIG-6  accepted. Replace "`[D add.]` = A-12 ... A-16" with one entry per
       clause:
       - one responder per incident → A-12;
       - static road states → A-13;
       - local weather → A-14;
       - direction-dependent reports → A-15;
       - fractional seconds → A-16.
MIG-7  accepted. In A-04, set Options to "— (not recorded in A1)". Add a line
       outside Options: "Related: OQ-09 (its A1 answer refers to [D 4])".
MIG-8  accepted. Add one line to the ASSUMPTIONS preamble that names the source
       columns:
       - Context = A1 column "Question";
       - Decision = A1 column "Decision";
       - Analysis = A1 column "Consequence / what to say in the defence".
MIG-9  modified. Keep A-05 options 2–3. Add the label "(values of the A1
       sensitivity analysis, SPEC §5.16; A1 does not record them as
       alternatives for the decision)".
MIG-10 modified. Keep the TRAPCASES index column, rename it to "Test
       coverage", and list it as an extension in D-21.
MIG-11 rejected. Markdown escapes inside table cells and the split of the
       "Additionally" sentence were prescribed by step 4. No change.
MIG-12 accepted. Recount the AQ-21 numbers on HEAD after the other fixes, with
       the git grep command the audit used.
MIG-13 accepted. Copy the -999 entries of ASSUMPTIONS.md, OPENQ.md and
       TRAPCASES.md byte-exactly from ../WDD-A1, including the trailing
       whitespace.
</decisions>

<constraints>
- Same constraints as 00_migration.md and 00a:
  - behaviour unchanged;
  - A1 text verbatim;
  - no invented content;
  - no change to "# STUDENT:" functions;
  - nothing in dev_notes/prompts/ is edited.
- One commit per finding, or per group of findings that touch the same lines.
  Commit message: "MIG-n: <what>".
- Add an "Audit" field to D-21 with one line per finding: id, decision, and
  the commit that fixed it.
- Do not change the Decision field of D-21.
- For a rejected finding, change nothing.
- Do not merge, push or tag.
</constraints>

<done_when>
1) 415 passed;
2) the outputs of Scenario1–3 and sensitivity.md are identical to results/;
3) each accepted or modified finding has a commit;
4) the working tree is clean;
5) git diff --stat <commit before 00c> HEAD touches only README.md,
   docs/SPEC.md and dev_notes/*.md (dev_notes/prompts excluded).
</done_when>

<output_format>
For each finding, give: the decision, the commit hash and the files changed.
Then list every deviation from the decisions and its reason.
</output_format>
