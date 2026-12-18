# Kata Engineering (型)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

*A minimal practice for building software with AI agents.*

One short file every agent loads, a private file of what only you can tell
it, five skills it loads when they apply, a session-start hook, and tests that
keep all of it small. No install, no dependencies, no service: markdown, plus
one standard-library Python script for the tracker.

![Claude Code](https://img.shields.io/badge/Claude_Code-D97757?style=flat&logo=claude&logoColor=white)
![Codex](https://img.shields.io/badge/Codex-2563EB?style=flat&logo=openai&logoColor=white)
![Any agent that reads text](https://img.shields.io/badge/✨_any_agent_that_reads_text-FFBD16?style=flat)

## Why this exists

Agents start well, then drift: complexity creeps in, the shape of the project
blurs, instructions given once are quietly forgotten. The usual answer is to
add more: more agents, more rules, more orchestration. That ages badly. Every
rule written for an agent encodes an assumption about what the model cannot
do, and each new model makes some of those assumptions false.

The first version of Kata answered drift with structure: project tiers,
templates, a five-phase build skill, review modes. A year of real projects
measured it:

- the always-apply rules lived in a skill, and Claude loaded it in 6 of 57
  coding sessions;
- tiers and templates were set up once and never touched again;
- the owner's corrections were almost all about results (a page that broke
  in use, numbers that disagreed), not structure;
- 66 of 387 replies to an agent's questions were a bare "ok": it asked
  permission it did not need.

So v2 keeps only what an agent cannot know or check by itself, and leaves the
rest to the model:

- **what the owner wants**, which no model can guess;
- **checks that run**: tests and budgets, which hold whatever the model;
- **memory that gets pruned**.

## How it works

| Layer | What | Loaded |
|---|---|---|
| **The practice** | [`KATA.md`](KATA.md), at most 650 words: decide, keep it simple, done means it works, learn, commit | always |
| **The owner** | `~/.kata/OWNER.md`, private, at most 250 words: how you write, your languages, your taste, your privacy rules | always |
| **Awareness** | a session-start hook: the tracker's brief where a project has one | always, by the harness |
| **Skills** | `tracker`, `review`, `project-kickoff`, `research`, `kata-init` | when they apply |
| **Each project** | an instruction file, tests, a README, a tracker, `DECISIONS.md`, each only when needed | as needed |

**Agents decide more and ask better.** Work that can be undone is the
agent's: it decides, records the decision where you will read it, and you
can reverse it. It asks only what is yours: what is hard to undo or leaves
the machine, money, your facts, values and taste. The goal comes first when
it is unclear. Questions are put as their stakes need:
- **one-click approval**, with how sure the agent is and the strongest case
  against;
- **your reason in a line**;
- **your view before the agent's**, so it does not anchor you.

**Done means it works as you will use it**: the app restarted and looked at,
the numbers reconciled with their source. What must stay true is a test, not
a sentence.

## Learning that subtracts

Most self-improving setups add a rule per mistake, so they grow, cost more
and are followed less. Here every lesson takes the cheapest form that works:

1. **remove the cause** (the second way of doing something, the misleading
   name);
2. else **a check** that fails loudly;
3. else **a script or project skill**;
4. only last **a one-line rule**, with its reason and date, so a later agent
   can tell when it no longer holds.

Each is committed as `Learned: <the guard> (<what happened>)`.

Three loops keep it moving:

- **In the moment**, any agent: a correction gets a fix and a guard. The
  same correction in a second project is proposed for the owner's file or
  for Kata.
- **The practice review** (`review`, by hand, then on a schedule) reads
  trackers, git, transcripts and memory across projects. It proposes
  removals first, turns rules into checks, promotes what recurs, and records
  the vitals in `~/.kata/vitals.json`: words loaded, bare "ok"s, corrections
  and reopenings.
- **On a new model**, rules that exist because of a model's limits are
  retired on trial: removed, and restored if the mistake comes back.

Inside a project agents apply what they learn; changes to `KATA.md` or the
owner's file are proposals the owner approves.

## Skills

- **`tracker`**: a project's work in a versioned `TRACKER.json`, one item per
  thing to do, each a card (what it is now) and a conversation (what
  happened). A page beside it is opened from disk and replied on, with no
  server. The script validates the file, builds the page, takes the replies,
  and gives each new session a short brief. The Kata hub
  ([kata-tracker](https://github.com/pensiero/kata-tracker)) shows every
  project's tracker in one place.
- **`review`**: a fresh-eyes review at any scope, from a change, a project or
  several projects to the practice itself. It forms its own view before
  reading anyone's reasoning, uses the product as the owner will, and backs
  every finding with evidence and a fix. Harmonizing names, layout and wording
  is part of it.
- **`project-kickoff`**: sharpens a rough idea, then sets up the minimum by
  copying the closest sibling project, not a template. Knowledge bases and
  case files have a [reference example](skills/project-kickoff/reference/knowledge-base.md).
- **`research`**: for projects whose definition is itself research:
  - no structure ahead of evidence;
  - a map of open questions, stop rules written before starting, and a share
    of effort for unknown unknowns;
  - kill notes, fresh-eyes verification, and owner checkpoints at the end of
    each round.
- **`kata-init`**: sets up a computer: the links, the always-on files, the
  hook.

## Structure

```
kata-engineering/
├── KATA.md              # the practice, loaded by every agent
├── README.md            # this file
├── INITIAL_PROMPT.md    # the prompt that started the project
├── tests/
│   └── test_budget.py   # a word ceiling for every file an agent loads
└── skills/
    ├── kata-init/
    ├── project-kickoff/ # + reference/knowledge-base.md
    ├── research/
    ├── review/
    └── tracker/         # SKILL.md, reference/schema.md, scripts/tracker.py, assets/
```

## Install

Clone the repository, then run the **`kata-init`** skill from its root, or
ask your agent to follow [`skills/kata-init/SKILL.md`](skills/kata-init/SKILL.md).
It links the skills into `~/.claude/skills`. The entries in
`~/.agents/skills` link to those same Claude entries. The global instruction
file is `~/.claude/CLAUDE.md`; `~/.codex/AGENTS.md` is a symlink to it.
The initializer refreshes a marked block containing `KATA.md` and the
private `~/.kata/OWNER.md` (if present), since Codex does not reliably
resolve `@` imports. In projects, keep `CLAUDE.md` with an `AGENTS.md`
symlink, and expose `.claude/skills` to Codex through `.agents/skills`.

It also installs the session-start hook.

That global line is deliberate. Rules that must always apply cannot live in a
skill, because skills load only when the agent judges them relevant. Edits to
the skills reach every project at once; after editing `KATA.md` or the
owner's file, run `kata-init` again to refresh the shared instructions.

## Maintaining it

```sh
python3 -m unittest discover -s tests                  # budgets
python3 -m unittest discover -s skills/tracker/scripts # the tracker
```

**Budgets are tests.** Adding means removing: raise a ceiling only by
lowering another or by deleting something. When writing for agents:
- say what only you know, not what any model already does;
- give a rule its reason, so it can be retired;
- prefer a check to a sentence.

## Older than software

In martial arts, a kata (型) is a sequence of movements practised until it
becomes instinct: correct form reached through internalised principle, not
supervision. [Dave Thomas](https://en.wikipedia.org/wiki/Dave_Thomas_%28programmer%29)
brought the [idea of code kata](https://en.wikipedia.org/wiki/The_Pragmatic_Programmer)
to programming. Kata Engineering extends it to agents. Each version should
need fewer words than the last.
