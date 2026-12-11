# TRACKER.json — the format

One JSON object, the record: versioned in git, readable by any agent, editable
by hand. `scripts/tracker.py build` checks it, keeps the plan's history, dates
what closed and writes its page, `TRACKER.html`, beside it.

## Where it lives

A project has one tracker, `TRACKER.json` at the repository root. An effort (a
review, a migration) is items in it, with a plan document when it needs one.
When any item must stay out of git, the whole tracker does: the project
gitignores `TRACKER.json` and `TRACKER.html` (the project's privacy rules
decide). The Kata inbox, `~/.kata/INBOX.json`, is the only other tracker.

## Top level

```json
{
  "schema": 5,
  "title": "Compass",
  "summary": "A decision-support tool for a core–satellite portfolio: it watches a few mechanical rules and says when to act.",
  "principles": ["Fix what is wrong before what is untidy."],
  "items": [ … ]
}
```

| Field | Meaning |
|---|---|
| `schema` | `5`. Older files are read as schema 5 (below) and written as it. |
| `title` | The project's name, as Kata Apps shows it ("Compass Charts", not `compass-charts`). `new` takes it from the folder. |
| `summary` | What the project is, in a sentence or two (at most 240 characters), never what the tracker holds. `new` takes it from the README's opening. |
| `links` | Optional pages beside the tracker, shown under the summary: `[{"href": "IDEAS.html", "text": "Every test, ranked"}]`, a web address or a file inside the project. |
| `principles` | Optional rules an agent works by when nobody is there to ask. No page shows them. |
| `items` | The work, in the order of work. |

## An item: the card

```json
{
  "id": "A2",
  "title": "A short, large round trip dominates a holding's yearly rate",
  "kind": "decision",
  "status": "todo",
  "context": "What is wanted, with the evidence.",
  "plan": "What will be done, and any assumption made.",
  "doc": "plans/holding-rates.md",
  "thread": [ … ],
  "outcome": "",
  "refs": [],
  "blocked_by": [],
  "created": "2026-10-05",
  "updated": "2026-10-05"
}
```

The card is what the task is now; its parts are rewritten in place to stay true.

| Field | Required | Meaning |
|---|:-:|---|
| `id` | ✓ | Unique, short, stable, never reused: letters, digits and `_ - . ~ : @ +`. `new` is reserved; the owner's new items get `new-<n>`. |
| `title` | ✓ | What the item is, in the owner's words. Plain text. |
| `kind` | | `task` (default), `decision` (needs the owner's view) or `check` (something only the owner can look at). |
| `status` | ✓ | `draft`, `todo`, `doing`, `done` or `dropped` (shown as "Not doing"). |
| `for` | | `me`: a to-do of the owner's own, which no agent works. |
| `fresh` | | Set on an item the owner added, until an agent first works it; while set, the owner may rewrite or delete it. |
| `unread` | | Set when the owner wrote something no agent has processed: a new item, a promoted draft, a reply, a reopening. The agent clears it. |
| `context` | | What is wanted. On the owner's items, their own words (their first line is the title until the agent gives a better one, then it opens the context). |
| `plan` | | What will be done. For a decision, the recommendation and its reasons. |
| `doc` | | A plan document this item is part of (below). |
| `outcome` | when closed | What was done and where, or why not. On an open item, progress on a long-running one. |
| `refs` | | Where the outcome lives: commits, files, PRs. Plain text. |
| `table` | | A small table, first row the header. |
| `notes` | | For the next agent only, shown on no page and never news for the owner: where unfinished work stands, what was tried and dropped and why, where to look, the sessions whose transcripts hold more. Terse Markdown, rewritten in place. |
| `blocked_by` | | Items that must close first: an id here, or `<project>/<id>`. |
| `created`, `updated`, `closed` | | ISO dates; `build` writes `closed`, the archive's order. |

## The conversation

`thread` is what happened, oldest first, appended to and never rewritten:

```json
[
  { "by": "owner", "at": "2026-10-05T09:00:00Z", "text": "Is the yearly rate wrong for short holdings?" },
  { "by": "agent", "at": "2026-10-05T15:04:42Z", "session": "76e0…", "label": "found", "text": "Yes: a 3-day round trip of 2% reads as 280% a year…", "ask": "Cap the rate for holdings under a month, or hide it? I'd hide it." },
  { "by": "owner", "at": "2026-10-05T18:10:03Z", "text": "Hide it." },
  { "by": "agent", "at": "2026-10-05T18:12:00Z", "status": "doing" },
  { "by": "agent", "at": "2026-10-05T18:30:00Z", "session": "76e0…", "label": "did", "text": "Hidden under 30 days: `a1b2c3d`." },
  { "by": "agent", "at": "2026-10-05T18:30:05Z", "plan": "Hide the yearly rate for holdings under 30 days." },
  { "by": "agent", "at": "2026-10-05T18:30:05Z", "status": "done" }
]
```

| Field | Meaning |
|---|---|
| `by`, `at` | `owner` or `agent`; a full ISO timestamp. |
| `text` | What was said, in Markdown. The owner's entries are added by `tracker.py reply` or the hub. A secret in an owner's reply is replaced by `[redacted: where it went]`, with `"redacted": true`, and the secret goes where the project keeps secrets. |
| `label` | On an agent's entry: `found` (what it found out, with the evidence), `did` (a step that landed, with its commit) or `decided` (what was settled, when the owner's words alone do not say it). |
| `session` | On an agent's entry: the id of the session that wrote it (`$CLAUDE_CODE_SESSION_ID`), whose transcript a later agent may read. Shown nowhere. Transcripts stay on the machine that ran them, for 30 days. |
| `ask` | On an agent's entry: the question for the owner, one line, its reasons in the entry or the plan. While it is the last thing said, the item **needs the owner**; their reply answers it. |
| `plan`, `status`, `context_sha` | A mark, added by `build` whenever the item's plan, status or context changes: the plan as it became, the status it moved to, or a short hash of the context (the context is on the card). The first of each kind records the card as it was and is drawn as nothing, except the plan's, drawn as "Agent wrote the plan" with the plan in full (folded while it is still the plan on the card); each later one is an event: "Agent changed the plan" (only what changed, words marked, the whole plan a click away), "Started", "Done", "Not doing", "Reopened", "Back to to-do", "Back to draft", "Promoted to to-do", "Context changed". The owner's own item is not marked for its context while it is `fresh`. Never written by hand. |

The pages draw the conversation as a timeline, each event headed by what it
is: *You*, *Agent found*, *Agent did*, *Agent decided*, *Agent* for an entry
with no label, then *Agent asks* for its question as an event of its own, and
the marks. Every reply the agent reads gets an agent entry after it, saying what came of
it. Nothing is said twice: an entry never restates the card, and a "yes" to a
question is the decision.

**From schema 4.** Items used to carry `findings`, `question` and `decision`
on the card. Reading an older file turns them into agent entries (`found`, an
`ask`, `decided`) placed where they most likely happened, each with `from`
naming the part it was; an agent that still writes them out of habit gets the
same. A card the owner had read before the change stays read.

## Text

`context`, `plan`, `outcome` and every entry's `text` and `ask` are Markdown:
paragraphs, lists, headings at text size, quotes, fenced code, pipe tables,
**bold**, *italic*, ~~struck~~, `code`, and links to web pages or email
addresses. Titles, `summary` and `refs` are plain text.

## Plan documents

A plan longer than a screen is `plans/<name>.md` in the project, named for its
topic; every item it covers points at it with `doc`. `build` embeds it in the
page; the hub reads it from the project; both open it beside the item's card.
Markdown is the default (it reads in a diff and edits cheaply). A plan that has
to be seen (a layout, a chart, a mock-up) is `plans/<name>.html`: nothing from
the network, its title in `<title>`, and it may link the project's own
stylesheets, fonts and images by relative path. It is drawn in a sandboxed
frame with what it links read from its own folder, and opens in a tab of its
own. When no open item points at a plan any more, what lasts moves to
`DECISIONS.md` or the architecture doc and the plan is deleted.

## Status, and who moves it

Stages, always in this order: **Draft**, **To do**, **In progress**, **Archive**
(`done`, `dropped`). **Needs you** is a filter over To do and In progress, not
a stage: an item that is `for: me`, or whose last word is the agent's `ask`,
and is not `unread`. **Unread** is the other filter (below).

| Move | Who |
|---|---|
| add an item (`todo` or `draft`) | owner, or agent |
| `draft` ↔ `todo` | owner |
| `todo` → `doing` | agent |
| → `done` with `outcome`, `refs` | agent, or the owner archiving it |
| → `dropped` with the reason | agent with the owner's agreement, or the owner |
| closed → `todo` | owner, by replying on it (the reply is the reason) |

The owner may also rewrite or delete their own item while it is `fresh`,
reorder items, rewrite the tracker's title and summary, and rewrite or delete
a reply no agent has read yet. Everything else is the agent's. These are the
functions in `tracker.py` the hub calls; each refuses, with the reason, when it
no longer applies to the file.

## Read and unread

The page and the hub show as unread every item an agent changed since the
owner last opened it, or wrote and they never opened, wherever it is; the owner
can also mark one unread. Opening it shows what changed since: changed parts
marked word by word, new entries marked. The owner's own replies and actions
never make anything unread.

`mark` in `tracker.py` is the measure: a short token over what the card shows
and the agent's entries (`SHOWN`, kept the same in `assets/changes.js`; marks and `notes` left out), empty
on an item still `fresh`. A snapshot of what the card showed (`snapshot`)
counts the agent's entries and the marks read: the events after them are new,
and an item read before opens at the line "New since you last read". What the
owner has read is not in the file: the hub
keeps it in `~/.kata/seen.json`, a page in its browser.

## Size

A tracker is read whole. When closed items grow too many to read past, move
what lasts of them to `DECISIONS.md` or git history and delete them.
