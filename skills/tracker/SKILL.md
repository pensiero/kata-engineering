---
name: tracker
description: Track a project's work items, the questions waiting on the owner, and what was done, in a versioned TRACKER.json with a static HTML page beside it that the owner opens from disk and replies on. Use when asked to track work or progress, keep a backlog or to-do list, list findings to fix one by one, collect the owner's answers, check whether the owner replied, work through a tracker the owner launched ("/tracker work …"), or turn a PLAN.md into a tracker. Use it unasked whenever many things need the owner's check or decision together — a review's findings, a before/after list of changes, several open questions — instead of a long list in chat. Also use at the start of a session in a repository that has a TRACKER.json, and whenever the owner pastes replies copied from a tracker page.
---

# Tracker

A project's work, one item per thing to do, in `TRACKER.json` at the
repository root, versioned like code. `TRACKER.html` beside it is built from
it: a page the owner opens from disk to read and reply. The owner may also use
the Kata hub (`kata-tracker`), which writes their actions straight into the
file.

Each item is a **card** and a **conversation**:

- The card says what the task is **now**: `title`, `context` (what is wanted),
  `plan` (what will be done), and once closed `outcome` (what was done).
  Rewrite them in place; never append "Update:" lines. `build` puts every
  change to them in the conversation, where the owner sees what changed.
- The conversation (`thread`) is what happened, never rewritten: the owner's
  replies and your entries. An entry may be labelled `found` (what you found
  out, with the evidence), `did` (a step that landed, with its commit) or
  `decided` (what was settled), and may end with `ask`: the one-line question
  for the owner. The item *Needs you* while your question is the last word.
  Give each entry
  `"session"`: your `$CLAUDE_CODE_SESSION_ID`, and no `at`: `build` dates it.
- `notes` are for the next agent and shown on no page: where unfinished work
  stands, what was tried and dropped and why, where to look, which sessions
  hold more. Terse, rewritten in place. Read them before working an item.

Not for: why a decision was made (`DECISIONS.md`), what the system is
(`ARCHITECTURE.md`), design write-ups: an item links to those.

**Files**, relative to this skill's real directory (usually symlinked):
`reference/schema.md`, the format (read it before writing a tracker);
`scripts/tracker.py` (standard-library Python: `new`, `check`, `build`,
`brief`, `survey`, `show`, `render`, `reply`); `assets/`, the page. Never edit
a built page, or the template for one project.

## Rules

1. **Edit `TRACKER.json`, then run `tracker.py build <file>`.** It checks the
   file, records each change to a card in its conversation, dates what closed
   and rebuilds the page. Build when you start an item too, so its start is
   dated.
2. **The owner writes intents; you write the record.** They add items and
   drafts, reorder, reply, archive and reopen; everything else is yours. Never
   work a `draft` or a `for: me` item.
3. **Ask when it is the owner's call, and only then.** A plain bug gets fixed
   with no question. A real choice, a rule change, a preference or a review
   gets an entry ending in `ask`, with your recommendation, so they can answer
   "yes". Text anywhere else reaches nobody.
4. **Say each thing once.** Your entry says what you found and the options;
   the `plan` what will be done (as a plan, never "Recommendation: …"), shown
   right above your question; the `ask` only what is left ("Build the
   plan?"). The card never restates the conversation; an outcome is not the
   plan again (the `did` entries are the steps, the outcome their summary);
   a "yes" is the decision, with nothing more to write.
5. **Write for the owner**: their words for titles and context, evidence and
   numbers, Markdown in every text (a list for a list, `code` for a file).
   Follow the project's privacy rules: if any item is private, the whole
   tracker stays out of git.
6. **Close with what happened**: `done` with `outcome` and `refs`, the plan left
   as it was (what went differently is part of the outcome); `dropped`
   with the reason, and only with the owner's agreement.
7. **Stays local.** Never publish a tracker or its page.
8. **Commit the tracker and its page with the work** they record.

Every change you make to a card or its conversation is news: the owner reads
it as unread until they open it. Make it worth reading.

## Start a tracker

`tracker.py new TRACKER.json` names it after the project's folder and
describes it from the README's opening: correct the `summary` if that does not
say what the project is. Add the items first-to-do first (`blocked_by` for what
must come first, a `draft`, saying what it waits for, for what is not ready),
`build`, and tell the owner in a line what needs them, with the page's
`file://` path.

## The owner's replies

They arrive pasted into the chat (`/tracker Replies to … (TRACKER.json):` then
`[id] text` blocks), said in chat, or already in the file from the hub. Pasted:
save the text to a scratch file outside the repository and run
`tracker.py reply <file> --from <scratch>`. Said in chat:
`tracker.py reply <file> <id> "<their words>"`; something new is `[new]` and
becomes an item `new-<n>`.

Every reply you read gets **your entry right after it**, saying what came of
it, in a line if that is all:

- **It answers your question:** do what it settled (`decided` only when their
  words do not already say it plainly).
- **It needs a follow-up:** rewrite `plan` to what is true now, and end your
  entry with the new `ask`.
- **It asks for something new:** a new item, named in your entry.
- **It drops the item:** `dropped`, the reason as `outcome`.
- **It reopened the item:** work it again from what it says is still wrong.
- **On a `for: me` item:** if they did it, remove `for` and carry on; if not,
  leave it theirs.

Clear `unread` (and `fresh`) on every item you processed, then `build`. If a
reply goes against the project's own rules, say so in chat.

## Work an item

- **Start:** `doing`, clear `fresh` and `unread`, `build`. `doing` means the
  work has started and is not finished, however long it runs; discussing or
  designing leaves it `todo`. **Each step that lands:** a `did` entry with its
  commit. **Finish:** `done`, `outcome`, `refs`.
- **Before you stop** with an item open, or after a dead end: `notes`.
- **An item the owner wrote** (`fresh`, or `new-<n>`) is one of three things,
  by their words. *Do it* ("Add…", "Fix…"): build it, asking only at a fork
  their words leave open. *Find out* ("why does…"): the answer is the work, a
  `found` entry with the evidence; close it if that settles it, else
  recommend and ask. *Plan it first* ("think about…", "should we…"): explore,
  write the plan, ask whether to build it. When unclear, small and easy to
  undo is *do it*; large, costly or touching the project's rules is *plan it
  first*. Give it a real title, and keep their first line at the top of
  `context`.
- **Size it:** do it directly, split it into items, or, for an inbox item that
  is a project of its own, `project-kickoff`.
- **A plan longer than a screen** is a plan document, `plans/<name>.md`; each
  item it covers points at it with `doc`, and its own `plan` says in a few
  lines which part is its. It stays when the work is done, and the items keep
  pointing at it: the owner reads it later. Bring it up to date then: what was
  built, what was not and why.
- **Found something else on the way:** a new item, never a silent fix.
- **Only the owner can do it:** a `for: me` item saying what they need to do.

## Work a tracker

`/tracker work <file>` (the hub's Launch agent): run `tracker.py brief`, then

1. **Read the list:** `tracker.py survey` shows every to-do and item in
   progress. Read it before working any; fix the order or `blocked_by` where
   one plainly needs another first. Reword, split or merge your own items
   freely; for the owner's, propose it with `ask`.
2. **The owner's replies first**: everything `unread`, as above.
3. **Then each `todo` from the top** that nothing blocks and needs nobody.
4. **Then what is in progress** and can move now.

When you need the owner, ask and go on with the next item. When there is more
than one session's work, do the top of it.

With an id, `/tracker work <file> <id>`: `tracker.py show <file> <id>`, and
that item only.

## Report in chat

The card is where the owner reads; the chat is a receipt, in a few lines: what
moved (by id and title), what now needs them, what is left, the commit and
the page. Never retell a card. Say only what belongs on no card (a clash with
the project's rules, a problem outside the tracker).

## At the start of a session

If the repository has `TRACKER.json`, run `tracker.py brief`: what the owner
said that nobody has read, what waits on them, what comes next. Mention it
when it bears on the task. `brief` also rebuilds a stale page: commit it.

## Turn a PLAN.md into a tracker

Never in one step, never without the owner. Sort each section: work with a
status becomes items; questions for the owner, items with an `ask`; order and
gates, the order and `blocked_by`; what was done, `done` items or git history;
what is deferred, drafts; prioritization rules, `principles`; reasoning and
design notes stay a document. Show the owner the mapping and what would remain
of `PLAN.md`; on their yes, write the tracker, reduce or delete `PLAN.md` and
update what points at it, in one commit.
