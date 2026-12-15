# TRACKER.json — the format

One JSON object, the record: versioned in git, readable by any agent, editable
by hand. `scripts/tracker.py build` checks it, puts each change to a card in
its conversation, dates what closed and writes its page, `TRACKER.html`,
beside it.

## Where it lives

A project has one tracker, `TRACKER.json` at the repository root. An effort (a
review, a migration) is items in it, with a plan document when it needs one.
When any item must stay out of git, the whole tracker does: the project
gitignores `TRACKER.json` and `TRACKER.html`. The Kata inbox,
`~/.kata/INBOX.json`, is the only other tracker.

## Top level

```json
{
  "schema": 6,
  "title": "Compass",
  "summary": "A decision-support tool for a core–satellite portfolio: it watches a few mechanical rules and says when to act.",
  "principles": ["Fix what is wrong before what is untidy."],
  "items": [ … ]
}
```

| Field | Meaning |
|---|---|
| `schema` | `6`. Older files are read as schema 6 and written as it. |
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

The card is what the task is now: its fields are rewritten in place to stay
true, and what they used to say is in the conversation.

| Field | Required | Meaning |
|---|:-:|---|
| `id` | ✓ | Unique, short, stable, never reused: letters, digits and `_ - . ~ : @ +`. `new` is reserved; the owner's new items get `new-<n>`. |
| `title` | ✓ | What the item is, in the owner's words. Plain text. |
| `kind` | | `task` (default), `decision` (needs the owner's view) or `check` (something only the owner can look at). |
| `status` | ✓ | `draft`, `todo`, `doing`, `done` or `dropped` (shown as "Not doing"). |
| `for` | | `me`: a to-do of the owner's own, which no agent works. |
| `fresh` | | On an item the owner added, until an agent first works it; while set, the owner may rewrite or delete it. |
| `unread` | | The owner wrote something no agent has processed: a new item, a promoted draft, a reply, a reopening. The agent clears it. |
| `context` | | What is wanted. On the owner's items, their own words (their first line is the title until the agent gives a better one, then it opens the context). |
| `plan` | | What will be done. Not rewritten as the item closes (`build` refuses): what went differently goes in `outcome`. For a decision, the recommendation and its reasons. |
| `doc` | | A plan document this item is part of (below). |
| `outcome` | when closed | What was done and where, or why not. On an open item, progress on a long-running one. |
| `refs` | | Where the outcome lives: commits, files, PRs. Plain text. |
| `table` | | A small table, first row the header. |
| `notes` | | For the next agent only, shown on no page: where unfinished work stands, what was tried and dropped and why, where to look, the sessions whose transcripts hold more. Terse Markdown, rewritten in place. |
| `blocked_by` | | Items that must close first: an id here, or `<project>/<id>`. Shown as "Waits for". |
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
  { "by": "agent", "at": "2026-10-05T18:30:05Z", "status": "done" },
  { "by": "agent", "at": "2026-10-05T18:30:05Z", "outcome": "The yearly rate is hidden for holdings under 30 days." }
]
```

| Field | Meaning |
|---|---|
| `by`, `at` | `owner` or `agent`; a full ISO timestamp. On an agent's entry leave `at` out: `build` writes it, from when the file was saved. |
| `text` | What was said, in Markdown. The owner's entries are added by `tracker.py reply` or the hub. A secret in an owner's reply is replaced by `[redacted: where it went]`, with `"redacted": true`, and the secret goes where the project keeps secrets. |
| `label` | On an agent's entry: `found` (what it found out, with the evidence), `did` (a step that landed, with its commit) or `decided` (what was settled, when the owner's words alone do not say it). |
| `session` | On an agent's entry: the id of the session that wrote it (`$CLAUDE_CODE_SESSION_ID`), whose transcript a later agent may read. Transcripts stay on the machine that ran them, for 30 days. |
| `ask` | On an agent's entry: the question for the owner, one line, its reasons in the entry or the plan. While it is the last thing said, the item **needs the owner**; their reply answers it. |
| a mark: `status`, `title`, `context`, `plan`, `doc`, `blocked_by`, `for` or `outcome` | Added by `build`, never by hand: one field of the card as it became, `by` the owner when their action changed it. The pages show it as an event in the conversation: a field written in full, a field changed as only what changed. When an item closes, its other changes come first, then its `status`, then its `outcome`, drawn as one event, *Done*. The pages tell the conversation in turns, each starting where the owner speaks; a field changed several times in a turn is drawn once, as it ended up. A mark with `base` records a card as it stood when its file became schema 6, and shows nothing; `context_sha` is schema 5's. |

Every reply the agent reads gets an agent entry after it, saying what came of
it. Nothing is said twice: an entry never restates the card or its changes,
and a "yes" to a question is the decision. Schema 4's `findings`, `question`
and `decision` on the card become entries when an older file is read.

## Schedules

Recurring work, and what is to be done once on a set date, at the top level
beside `items`: what falls due when, and what is done then. The Kata hub shows every project's schedules, says what is due,
and runs what may run by itself; what happened is kept outside the file.

```json
"schedules": [
  { "id": "l03-ledger", "title": "L03's weekly insider ledger", "every": "week", "on": "sat", "at": "10:00",
    "until": "2028-06-30", "command": "uv run python -I experiments/L03/ledger.py --fetch", "item": "L03",
    "what": "Records the week's European insider buying. A missed week is fine; never let three pass." }
]
```

| Field | Meaning |
|---|---|
| `id`, `title` | As an item's. |
| `every` | `hour`, `day`, `weekday`, `week`, `month` or `year`, or `<n> hours`, `<n> days`, `<n> weeks`… With `at` (HH:MM, local time, default 09:00), `on` (a weekday `mon`…`sun` for a week, a day 1–31 for a month) and `from`, `until` (dates). |
| `dates` | Instead of `every`: the set days, `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM`, for what follows no rule. With one day it is a one-off: the pages keep it apart from what repeats. |
| `what` | What it is for and what to do, in Markdown, as the owner reads it. |
| `command` | A shell command, run in the project's folder: no agent. |
| `prompt` | What an agent is asked, in the project's folder (`claude "<prompt>"`). It opens Terminal, where the owner watches and approves. |
| `allow` | With a `prompt`: it works without Terminal, with nobody watching, and may do only this. A list of Claude Code permission rules: `"Edit(./stories/**)"`, `"Bash(scripts/report.sh)"`. Everything else is refused, but for what every one may do: read the project, keep its tracker, `git add` and `git commit`. Name the files and the commands, never every command; never let it edit what it may run; leave out whatever pushes, deploys, deletes or sends. |
| neither | A reminder: the owner does it. |
| `auto` | When it falls due, its `command` or `prompt` runs by itself. Write `true` on a new schedule that can work without the owner (a `command`, or a `prompt` with `allow`): that only proposes it. The pages ask them, and nothing runs until they say yes. Off, it reminds them, with a button to run it. The hub keeps what they said yes to: a `command`, `prompt` or `allow` changed since asks again, so say it on a card when you change one. Once they switched it off, leave it off. |
| `paused` | The owner's switch: it does not fall due until they resume it. Not for a one-off. |
| `cancelled` | The owner's: the date they cancelled it. It is over; they can put it back. Leave it there, and never write the same thing again under another id. |
| `late` | Hours after it falls due that it may still run (default 24); past them it is missed. |
| `label` | Run by launchd under this label, not by Kata: the hub shows it and can start it now. |
| `record` | `{file, who}`: a JSON list of runs the project keeps itself (`who`, `ok`, `started`, `finished`, `note`), read for this schedule's last run. |
| `item` | The item it serves. |

The agent writes schedules; the owner switches `auto` and `paused`, and cancels.

## Text

`context`, `plan`, `outcome` and every entry's `text` and `ask` are Markdown:
paragraphs, lists, headings at text size, quotes, fenced code, pipe tables,
**bold**, *italic*, ~~struck~~, `code`, and links to web pages or email
addresses. Titles, `summary` and `refs` are plain text.

## Plan documents

A plan longer than a screen is `plans/<name>.md` in the project, named for its
topic; every item it covers points at it with `doc`, and the pages open it
beside the item's card. Markdown is the default. A plan that has to be seen (a
layout, a chart, a mock-up) is `plans/<name>.html`: nothing from the network,
its title in `<title>`, and it may link the project's own stylesheets, fonts
and images by relative path. A plan stays when its items are closed, and they
keep their `doc`: it is brought up to date to say what was built and what was
not, and deleted only when the owner asks. What lasts beyond it also goes to
`DECISIONS.md` or the architecture doc.

## Status, and who moves it

Stages, always in this order: **Draft**, **To do**, **In progress**, **Archive**
(`done`, `dropped`). **Needs you** is a filter over To do and In progress: an
item that is `for: me`, or whose last word is the agent's `ask`, and is not
`unread`.

| Move | Who |
|---|---|
| add an item (`todo` or `draft`) | owner, or agent |
| `draft` ↔ `todo` | owner |
| `todo` → `doing` | agent |
| → `done` with `outcome`, `refs` | agent, or the owner archiving it |
| → `dropped` with the reason | agent with the owner's agreement, or the owner |
| closed → `todo` | owner, by replying on it (the reply is the reason) |

The owner may also rewrite or delete their own item while it is `fresh`,
reorder items, rewrite the tracker's title and summary, and rewrite or delete a
reply no agent has read yet. Everything else is the agent's.

## Read and unread

An item is unread for the owner when an agent changed its card or wrote in its
conversation since they last opened it, or wrote it and they never opened it.
Their own replies and actions never make anything unread. What they have read
is kept outside the file: by the hub in `~/.kata/seen.json`, by a page in its
browser.

## Size

A tracker is read whole. When closed items grow too many to read past, move
what lasts of them to `DECISIONS.md` or git history and delete them.
