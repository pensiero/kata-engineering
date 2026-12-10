---
name: build
description: Implement features, fix bugs, start new projects, or bootstrap project structure. Use for any coding task — writing or modifying code on any project, even small edits.
---

# Build Skill

The flow for any coding task: implementing, fixing, starting or restructuring a project.
NOT for: reviewing code (`review` skill), research without implementing, non-coding tasks.

**The rules.** Resolve this skill directory's real path (it is usually symlinked); the rules live two levels up, at the repository root. Read `rules/coding.md` before writing code and `rules/testing.md` before writing tests. This skill gives the order of work; the rules give the how, and are not repeated here.

Scale every phase to the change: a one-line fix is orient, build, verify and close in minutes.

---

## Bootstrap — only for a project with no `ARCHITECTURE.md`

Run it when starting a project, restructuring one, or when asked. A small change in a project without one skips it: make the change, and say at the end that the project could use one.

Coming from `project-kickoff`: its brief (`plans/brief.md`, or the conversation) answers step 2; go to step 3.

1. **What exists.** Empty: go on. Existing code: read its structure, entry points and dependencies, and draft an `ARCHITECTURE.md` of what actually exists (its boundaries, even informal ones, and where they are violated). Show the owner the draft before going on.
2. **What it is for.** What problem, for whom, how long it will live (from the README, the brief, or by asking).
3. **Pick a tier**, recorded as `project_tier` in `ARCHITECTURE.md`'s frontmatter:
   - **light** (scripts, experiments): `ARCHITECTURE.md` (purpose, structure, how to run and test), tests for the baseline in `rules/testing.md`.
   - **standard** (persistence, APIs, several modules): also `CONTRACTS.md` (named invariants, quality gates, verification commands) and schemas for the core data.
   - **full** (production, compliance, complex domains): also coupling and structural-integrity tests, what makes a change major and what that requires, invariants cross-referenced to tests.
4. **Scaffold** from `skills/build/templates/` (guides, not copy-paste): the tier's `ARCHITECTURE.md` and `CONTRACTS.md`, a first test, and, when the project will see several sessions, `DECISIONS.md` and a `TRACKER.json` (`tracker` skill) for its work.

**Architecture docs read in order of understanding:** each section needs only what the sections before it established. New information goes where it belongs in that story, never appended at the bottom. The templates show typical stories; adapt to the project's own.

**Changing tier:** add what the new tier needs, keep what is there, update `project_tier`.

---

## Orient

- Read `ARCHITECTURE.md` and `CONTRACTS.md`, as far as the area you are changing needs.
- If the project has `TRACKER.json`: what is done, next, and waiting on the owner around your task. If it has `DECISIONS.md`: recent entries, so settled questions stay settled.
- Know what "done" looks like, which modules it touches, which invariants apply, and, on a full-tier project, whether the change is major.
- If the approach is unclear, explore before committing to one (`rules/coding.md`, "Clarify, then explore freely").

## Build

Write the code and its tests together, by `rules/coding.md` and `rules/testing.md`. Commit each complete chunk as you go.

## Verify

- The whole test suite passes, new tests included. A failing test means fixing the code, unless the test is wrong, and then say why.
- **standard:** each invariant in `CONTRACTS.md` your change could affect still holds; new boundaries or data structures get invariants; run its verification commands.
- **full:** also the coupling tests, the requirements for a major change, and whether `ARCHITECTURE.md` still describes the system.
- Run the system-wide impact check and the Simplify checklist (`rules/coding.md`) on the diff as a whole. Fix what fails before calling it done.

## Close

1. **Docs**, as `rules/coding.md` ("Docs move with the code") says: stable docs only if the design changed; the tracker and `DECISIONS.md` every time you touched the project.
2. **Lessons.** If the owner corrected you (rejected an approach, restated a preference), make it outlive the session, in one line: project-specific goes in the project's `CLAUDE.md`/`AGENTS.md` or `DECISIONS.md` in the same commit; universal is proposed to the owner as a line for the Kata `rules/`, never added silently. Only when it would have changed how you approached the task from the start; most tasks have none.
3. **Commit** whatever is not committed yet.
4. **Summary**, briefly: what changed, what was verified, what was noted for later.
