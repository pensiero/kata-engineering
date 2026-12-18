---
name: review
description: A fresh-eyes review at any scope — a change, a whole project, several projects, or the practice itself — for defects, needless complexity, inconsistency (names, layout, UI, wording) and docs that no longer tell the truth. Use when asked to review, check, audit, health-check or harmonize, and for a review of the practice ("dream"): what the agents' history across projects says to remove or change in the instructions.
---

# Review

## Method

- **Your own view first.** Read the work itself (code, product, docs) before
  any plan, earlier review, commit message or the author's reasoning, and
  write your findings down; only then compare. Read theirs first and you
  inherit their framing.
- **Use it as the owner will**: run it, open the page, click through,
  reconcile the numbers with their source.
- **Look for** defects (wrong behaviour, lost data, broken edge cases,
  swallowed errors), complexity that has not earned its place, one job done
  two ways, names and wording that mislead someone who knows the product but
  not the code, docs that no longer match, invariants without a check.
- **Each finding**: the evidence (file and line, or what you saw), the
  consequence, a concrete fix. No findings is a valid result; never make one
  up. Skip style unless asked.
- **Then act**: fix what is plainly a small bug; put what needs the owner's
  decision in the tracker as items (`tracker` skill); the rest goes in a
  short summary.

## Harmonize

Consistency pays where its absence costs something. Inside one product it
usually does: one name for one thing, the same titles, icons and patterns.
Across projects built at different times for different purposes it usually
does not, and sameness there is not a goal.

- Names use the product's words, not engineering verbs. A misleading name
  costs more than a rename; churn for symmetry costs more than it gives. No
  folder for one file, no splitting a file that reads well whole, no aliases
  kept "for safety".
- A rename reaches every reference (imports, scripts, docs, comments), keeps
  history (`git mv`), leaves nothing when you grep for the old name, and
  passes the tests.
- Say what you would leave alone, so that is a visible decision too.

## The practice

How agents work across the owner's projects, reviewed to make the
instructions smaller and truer. By hand at first, on a schedule once it has
earned it, and always after the model changes.

1. **Read** across the registered projects (`~/.kata/projects.json`):
   trackers (the owner's replies, reopened and dropped items), git logs
   (`Learned:` commits, reverts, fix after fix), agent transcripts
   (`~/.claude/projects`, `~/.codex/sessions`), memory folders, and every
   instruction file with its size.
2. **Measure**, and append one entry to `~/.kata/vitals.json`, counts only:
   the model, words always loaded, the owner's replies, short replies and bare
   "ok"s, corrections per closed item, reopen rate, instruction sizes.
3. **Find**, removals first:
   - rules no longer needed: never relevant, contradicted, or whose reason is
     gone. After a model change, rules whose reason is about the model are
     retired on trial: removed, and restored with a `Learned:` commit if the
     mistake comes back;
   - prose rules that could be a check, a script, or a removed cause;
   - the same correction in two or more projects: one line for the owner's
     file or `KATA.md`, and the project copies deleted;
   - asking too much (questions approved unchanged) or too little
     (corrections after decisions taken alone);
   - files over budget: `KATA.md` 650 words, the owner's file 250, each skill
     as `tests/test_budget.py` says, a project's instruction file 200 lines.
4. **Act.** Inside a project, apply what can be undone, commit it as
   `Learned: …`, and leave a done item in its tracker. Changes to the owner's
   file, `KATA.md` or a Kata skill are proposals: items asking the owner, in
   Kata Engineering's own tracker, each saying what it removes as well as what
   it adds.
