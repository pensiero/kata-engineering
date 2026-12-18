---
name: tracker
description: Track a project's work, the questions waiting on the owner and what was done, in a versioned TRACKER.json with a page beside it the owner opens from disk and replies on. Use to track work or keep a backlog, to process the owner's replies (pasted from a tracker page, or "I answered"), to work through a tracker, and unasked when several things need the owner's decision at once, or a repository has a TRACKER.json.
---

# Tracker

A project's work, one item per thing to do, in `TRACKER.json` at the
repository root, versioned like code. `TRACKER.html`, built from it, is the
page the owner opens from disk to read and reply; the Kata hub
(`kata-tracker`) writes their actions straight into the file.

Each item is a **card** and a **conversation**. The card says what the task
is **now** (`title`, `context`: what is wanted, `plan`: what will be done,
`outcome` once closed), rewritten in place: `build` records each change in
the conversation, where the owner sees it. The conversation (`thread`) is what
happened, never rewritten: the owner's replies and your entries, labelled
`found`, `did` or `decided`, ending with `ask` when there is a question; the
item *needs them* while that is the last word. `notes` are for the next agent
only: where unfinished work stands, what was tried and why it was dropped.
Read them before working an item.

**Files**, relative to this skill's real directory: `reference/schema.md`,
the format (read it before writing a tracker); `scripts/tracker.py` (`new`,
`check`, `build`, `brief`, `survey`, `show`, `render`, `reply`); `assets/`,
the page. Never edit a built page.

## Rules

1. **Edit `TRACKER.json`, then run `tracker.py build <file>`**: it checks the
   file, records card changes, dates what closed and rebuilds the page.
2. **The owner writes intents; you write the record.** They add items and
   drafts, reorder, reply, archive and reopen; the rest is yours. Never work a
   `draft` or a `for: me` item.
3. **Decide what is yours; ask only what is theirs** (`KATA.md`, "Decide").
   - A choice that can be undone and that you would bet they approve is not a
     question: make it, and record it as a `decided` entry, which they read as
     news and can reopen.
   - Theirs: what is hard to undo or leaves the machine, money, large or
     costly work, and what only they can answer (their facts, values, taste).
     When their goal is unclear, or at odds with what they said before, ask
     about the goal first.
   - Put a question as its stakes need, with `form` on the entry: `approve`
     (default) when your recommendation follows from the goal, saying how sure
     you are and the strongest case against it, from past work when it
     applies; `why` when it is costly or rests on their values, so they give
     their reason; `open` when your view would anchor theirs: the `ask` holds
     only the question, and your view (entry text, plan) stays folded.
   - Never ask what people answer badly: technical detail, exact past facts,
     many things at once.
4. **Say each thing once.** Your entry says what you found and the options;
   the `plan` what will be done; the `ask` only what is left. The card never
   restates the conversation; an outcome is not the plan again; a "yes" is
   the decision.
5. **Write for the owner**: their words for titles and context, evidence and
   numbers, Markdown. If any item is private, the whole tracker stays out of
   git.
6. **Close with what happened**: `done` with `outcome` and `refs`, the plan
   left as it was; `dropped` with the reason, only with the owner's agreement.
7. **Stays local**: never publish a tracker or its page. Commit both with the
   work they record.

## Start a tracker

`tracker.py new TRACKER.json`, then correct the `summary` if it does not say
what the project is. Add the items first-to-do first (`blocked_by` for what
must come first, a `draft` saying what it waits for), `build`, and tell the
owner in a line what needs them, with the page's `file://` path.

## The owner's replies

Pasted into the chat (`Replies to …` then `[id] text` blocks): save
them to a scratch file outside the repository and run
`tracker.py reply <file> --from <scratch>`. Said in chat:
`tracker.py reply <file> <id> "<their words>"` (`[new]` makes an item
`new-<n>`). From the hub they are already in the file.

Every reply you read gets **your entry right after it**, saying what came of
it, in a line if that is all: what it settled, done; a new `plan` and a new
question; a new item, named; `dropped` with the reason; a reopened item worked
again; on a `for: me` item they did, `for` removed. Clear `unread` (and
`fresh`) on what you processed, then `build`. If a reply goes against the
project's own rules, say so.

## Work an item

- **Start**: `doing`, clear `fresh` and `unread`, `build`. **Each step that
  lands**: a `did` entry with its commit. **Finish**: `done`, `outcome`,
  `refs`. **Before you stop** with it open, or after a dead end: `notes`.
- **An item the owner wrote**, by their words: *do it* ("Add…", "Fix…"):
  build it. *Find out* ("why does…"): a `found` entry with the evidence;
  close it if that settles it. *Plan it first* ("think about…", "should
  we…"): write the plan, then build it, unless it holds a choice that is
  theirs: ask that choice, never a bare "Build it?". Give it a real title;
  keep their first line at the top of `context`.
- **Size it**: do it, split it into items, or, for an inbox item that is a
  project of its own, `project-kickoff`.
- **A plan longer than a screen** is `plans/<name>.md`; each item it covers
  points at it with `doc`. It stays when the work is done, brought up to
  date: what was built, what was not, and why.
- **Found something else on the way**: fix it if small and within reach,
  saying so in a `did` entry; otherwise a new item. **Only the owner can do
  it**: a `for: me` item saying what they need to do.

## Work a tracker

`/tracker work <file>` in Claude, `$tracker work <file>` in Codex (or launch
from the hub): `tracker.py survey` first,
every to-do and item in progress; fix the order or `blocked_by` where plainly
needed, and reword, split or merge your own items (the owner's, propose). Then
everything `unread`, then each `todo` from the top that nothing blocks and
needs nobody, then what is in progress. When you need the owner, ask and go
on. With an id: `tracker.py show <file> <id>`, that item only.

## Report in chat

A receipt in a few lines: what moved (id and title), what now needs the
owner, what is left, the commit and the page. Never retell a card.

## At the start of a session

The session-start hook gives you the brief; without it, run `tracker.py
brief`, which also rebuilds a stale page: commit it.

## Turn a PLAN.md into a tracker

Show the owner the mapping first (work becomes items, questions items that
ask, gates `blocked_by`, deferred work drafts, ordering rules `principles`;
reasoning stays a document); on their yes, write the tracker and reduce
`PLAN.md`, in one commit.
