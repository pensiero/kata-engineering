---
name: project-kickoff
description: Start something new from an idea — sharpen it, then set the project up in the owner's shape, whether an app, a knowledge base or case file, research, or infrastructure. Use when starting a project, when an idea is still vague, or when an inbox item becomes a project of its own.
---

# Project kickoff

## Sharpen

Say back, in plain words, the problem, for whom, and what success looks
like. Name what is vague, assumed, contradictory or too broad, and recommend
the smallest first version worth having. Find out what you can yourself; ask
the owner only what blocks you, few and open, the goal first when it is
unclear. Do not flatter a weak idea.

If the idea rests on unknowns that decide whether it is worth doing at all
(whether something is possible, what the evidence says), it is research
first: the `research` skill, before anything is built.

## Set up the minimum

Take the conventions of the closest sibling among the owner's projects
(`~/.kata/projects.json` lists them): the same stack, layout and look, unless
the idea needs otherwise. No templates.

- a git repository, on main;
- a README: what it is, for whom, how to run it. The brief lives here, not
  in a file of its own;
- one instruction file holding only what the code will not say (`AGENTS.md`,
  with a `CLAUDE.md` of one line, `@AGENTS.md`, when both agents are used);
- a `.gitignore` that keeps personal data and secrets out;
- a tracker (`tracker` skill): the first actions in order, later work as
  drafts, unknowns as questions;
- tests from the first feature;
- registered: `kata register <path>` when the `kata` command exists; an idea
  that came from the inbox (`~/.kata/INBOX.json`) leaves it, saying where it
  went.

## By kind

- **App**: the sibling's stack and way of starting; tell Kata Apps how it
  runs. Deploying is the `takamagahara` skill.
- **Knowledge base or case file**: `reference/knowledge-base.md`.
- **Research**: the `research` skill.

Commit the skeleton, and report in a few lines: where it is, what was set up,
what waits on the owner.
