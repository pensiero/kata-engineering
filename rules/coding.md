# Coding Rules

Read this before writing code. Tests have their own rules: `rules/testing.md`.

---

## First Principle

The simplest solution that works is not a compromise — it is the goal.

Complexity is debt. Every abstraction, every indirection, every extra file is a choice to make the system harder to understand. Sometimes that cost is justified. Usually it isn't.

A well-built system has a natural shape. When you find it, the code feels inevitable — like it couldn't have been written any other way. When you miss it, you feel the friction: things that should be simple aren't, names that should be obvious aren't, changes that should be local aren't.

Seek the natural shape. Remove what obscures it.

### Simplify checklist
For any change, before calling it done:

- **Necessary?** Could the problem be solved without this code?
- **Simplest version?** Could it be shorter, flatter, more direct?
- **Earns its keep?** Does this abstraction have two real use cases, or speculative?
- **Coupling worth it?** New dependency — could you inline it?
- **Stranger-readable?** Without explanation, without conversation context?
- **Inevitable shape?** Or machinery bolted on?

The same holds for docs and instructions: every line an agent is given is read on every session, so each line must earn its place.

---

## Writing Code

### Clarify, then explore freely
- If what is wanted is ambiguous, ask now — not after building the wrong thing
- If the approach is unclear, explore: read, spike, try two approaches in code
- Converge before you finish: keep one, delete the others, and record the rejected one in `DECISIONS.md` if someone might propose it again

### Add less
- Do the least that solves the problem well; every line you add is a line someone maintains
- No abstraction before two concrete use cases: no base class for one implementation, no interface for one consumer, no configuration where a constant would do, nothing "for future flexibility"
- No helper file for one caller, no error handling for impossible cases, no logging before the feature works
- Tests, fixtures, schemas and scripts exist to protect behavior you are changing now; an inline object beats a fixture file until it is reused three times
- Deleting something deletes what only it used (callers, fixtures, package entries) in the same commit

### Schema-first
- Define data structures (types, schemas, interfaces) before the logic
- Anything crossing a boundary (API, storage, module interface) has an explicit shape: schemas are contracts, and make boundaries testable

### One way to do each thing
- Read similar code first; match its naming, organization and style
- If the existing pattern is wrong, say so and propose a migration — never add a second pattern
- One concern per file; a function that is hard to name does too much

### Finish the job
- Fix what is small and within reach of your change (a broken neighbor, a stale comment, a name that misleads); put anything larger in the project's tracker
- Every change traces back to the task: improving something on the way is fine, rebuilding it is a separate task

---

## Before Calling It Done

### System-wide impact check
1. **What fires when this runs?** Callbacks, middleware, hooks, event handlers — trace at least two levels from your change
2. **Can failure leave broken state?** If you persist state before calling something that can fail, what happens on failure? Is retry safe?
3. **What other interfaces expose this?** Alternative entry points, similar APIs. If parity is needed, add it now
4. **Do error strategies align?** Retry logic, fallbacks and framework error handling — do they conflict?

Skip it only for leaf changes with no callbacks, no persisted state and no parallel interfaces.

### Docs move with the code
Project docs are of two kinds, with different disciplines.

**Stable** — what the project is and what must hold true. Change them only when the design really changes, in the same commit as the code:
- `ARCHITECTURE.md` — what the system is, how it is organized, why
- `CONTRACTS.md` — invariants, quality gates, verification
- Schema definitions — data shapes

**Living** — current state. Staleness is a defect and a trap for the next agent, so check them whenever you touched the project, and verify them against the code before acting on them:
- `TRACKER.json` — the project's work: what is done, next, deferred, and what waits on the owner (`tracker` skill)
- `DECISIONS.md` — non-obvious choices and their reasoning
- `plans/<name>.md` — a plan too long for one tracker item, pointed at from its items

A project may still have a `PLAN.md` from before trackers: the `tracker` skill turns it into one, with the owner.

### Commit
- Commits are yours: don't wait to be asked. Commit when a chunk of work is complete — code, tests and docs together, tests passing. The project's own commit rules come first
- The message describes a complete, valuable change, not "WIP"
- Stage only the files of that change, never `git add .`

---

## When Stuck

### Two-strike rule
If an approach has failed twice, stop retrying it.

1. State what failed and why
2. Consider the real alternatives and their tradeoffs
3. Pick one, say why, and continue
4. Stop and ask only when the alternatives change scope, cost, or something the owner decides

### Challenge your own assumptions
- Is there a simpler way to do this?
- Am I adding complexity because it is needed, or because it is interesting?
- Would a new person understand this without explanation?
