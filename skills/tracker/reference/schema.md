# TRACKER.json — the format

One JSON object. It is the record: versioned in git, readable by any agent,
editable by hand. Its page (`TRACKER.html` beside it) is generated from it by
`scripts/tracker.py build`, which validates everything below first.

## Where the tracker lives

A project has one tracker, `TRACKER.json` at the repository root (what used
to be the tracking half of `PLAN.md`), and its page, `TRACKER.html`, beside
it. There is no second one: an effort (a review, a migration, an incident) is
items in that list, with a plan document when it needs one, and an item too
big for one card is split into items there.

When some of a project's items must stay out of git, the whole tracker does:
the project gitignores `TRACKER.json` and `TRACKER.html`. The project's own
privacy rules decide, never this skill.

The Kata inbox (`~/.kata/INBOX.json`) belongs to no project and is the only
other tracker.

## Top level

```json
{
  "schema": 4,
  "title": "Compass · Plan",
  "summary": "Every finding from the 5 October review and where it stands. Temporary: deleted once every item is closed.",
  "principles": ["Fix what is wrong before what is untidy."],
  "items": [ … ]
}
```

| Field | Meaning |
|---|---|
| `schema` | `4`. Older files had sections (`groups`, and a `group` on each item) and a status `waiting`: `tracker.py` reads them as one list, sections in order, with `waiting` as `todo`, and any write sets `4`. |
| `title` | `<Project> · Plan`, as in `Compass · Plan`. At most 60 characters. Also the page's title. |
| `summary` | Two sentences, at most 240 characters. First what it holds, then how its items end ("Long-lived: items close with an outcome."). Pointers to other docs belong in the project's `CLAUDE.md`, not here. |
| `principles` | Optional. Rules an agent works by when nobody is there to ask (a `PLAN.md`'s "Prioritization"). For agents: no page shows them. |
| `items` | The work, one list in the order of work: an agent takes the first `todo` nothing blocks. |

## Items

```json
{
  "id": "A2",
  "title": "A short, large round trip dominates a holding's yearly rate",
  "kind": "decision",
  "status": "todo",
  "for": "agent",
  "context": "What is true now and why it matters, with the evidence.",
  "findings": "",
  "plan": "What the agent will do, including any assumption it is making.",
  "doc": "plans/holding-rates.md",
  "question": "The one choice left to the owner, in one line.",
  "thread": [
    { "by": "agent", "at": "2026-10-05T15:04:42Z", "text": "…" },
    { "by": "owner", "at": "2026-10-05T18:10:03Z", "text": "…" }
  ],
  "decision": "",
  "outcome": "",
  "refs": [],
  "table": [["Bar", "Days shown"], ["1.5×", "206"]],
  "blocked_by": [],
  "created": "2026-10-05",
  "updated": "2026-10-05",
  "closed": ""
}
```

| Field | Required | Meaning |
|---|:-:|---|
| `id` | ✓ | Unique, short, stable. Letters, digits and `_ - . ~ : @ +` only (it heads the owner's copied replies as `[id]`). Never reused. `new` is reserved: the owner's new items arrive as `[new]` and get the id `new-<n>`. |
| `title` | ✓ | What the item is, in the owner's words, not the code's. |
| `kind` | | `task` (default): the agent can just do it. `decision`: needs the owner's view. `check`: needs something only the owner can look at. |
| `status` | ✓ | The item's stage, in the order they are always shown: `draft` (not ready for an agent), `todo`, `doing` (the work has started and is not finished, however long it runs), `done`, `dropped` (shown as "Not doing"). |
| `for` | | `agent` (default) or `me`: a to-do of the owner's own, which the agent never works and the owner archives when done. A reply on one the agent left them is `unread` like any other, and the agent decides from it whether the item comes back to it. |
| `fresh` | | `true` on an item the owner added, until an agent first works on it. While fresh, the owner may still rewrite or delete it. |
| `unread` | | `true` when the owner wrote something the agent has not processed: a new item, a promoted draft, a reply, a reopening. Never on a draft, nor on a `for: me` item still `fresh`. A reply on an item with a `question` answers it. The agent clears it once processed. For agents: no page shows it. |
| `context` | | What is wrong or what is wanted, with the evidence. On an item the owner added: what they wrote after its first line (or after its first sentence, when that line is too long for a title), so nothing is said in both. |
| `findings` | | What the agent found out, when finding out was the work: the answer to the owner's question, what an exploration turned up. Shown as "What was found". |
| `plan` | | How it will be done, and any assumption made. For a `decision`, the agent's recommendation and its reasons. |
| `doc` | | The plan document this item is part of: a Markdown file (or an HTML one, see "Plan documents") inside the project, its path relative to the repository's root, or to the tracker's folder outside a repository (`plans/<name>.md`). Several items may point at the same one. The page and the hub link it from the card and open it in a reading view; `check` and `build` refuse a path that is not there. |
| `question` | | The single open question for the owner, in one line naming the choice; the reasons are in `plan`, never repeated here. The only thing that reaches the owner: on a `todo` or `doing` item it means "Needs you". It stays on an answered item until the agent has read the answer and clears it. |
| `thread` | | The conversation, oldest first. `at` is a full ISO timestamp. The owner's entries are added by `tracker.py reply`, from text copied off the page or said in chat; the agent's are news (what it tried, what changed after a reply), never another field restated. Append only. |
| `decision` | | The settled answer, in one or two sentences. This is what stops a question being asked again. |
| `outcome` | when `done` or `dropped` | What was done and where, or why not. |
| `refs` | | Where the outcome lives: commits, files, PRs, docs. |
| `table` | | Optional small data table; first row is the header. |
| `blocked_by` | | Items that must close first: an id in this tracker, or `<project>/<id>` for another registered project. |
| `created`, `updated` | | ISO dates. |
| `closed` | | When it closed: the archive's order, newest first. Written by the hub and by `build`; an item that reopens loses it. |

### Text

`context`, `findings`, `plan`, `question`, `decision`, `outcome` and every
thread entry are Markdown, drawn as such on the page and in the hub
(`assets/markdown.js`): paragraphs (a single line break stays one), lists,
bulleted or numbered and nested by indenting, headings drawn at text size,
quotes, fenced code, pipe tables, **bold**, *italic*, ~~struck~~, `code` and
links to web pages or email addresses. Titles, the tracker's `title` and
`summary`, and `refs` are plain text. Use what helps the owner read: a list
for a list, bold for the one word that matters, `code` for a file or command.

### Plan documents

A plan too big for a card (sections, options compared, more than a screen)
is a Markdown file in the project, `plans/<name>.md`, named for its topic, not
for an item; when the tracker is kept out of git, so are its plans.
Every item the plan covers points at it with `doc`, so a plan that splits
into many items stays one document, listed with its items when read. Its
headings keep their levels (`#` is the document's title), and its lines may
wrap: a single line break joins them, as in any Markdown file. `build` embeds
each document in the page, so the page still opens from disk alone; the hub
reads them from the project.

When a plan has to be seen rather than read (a layout, a chart, a mock-up), it
is an HTML file instead, `plans/<name>.html`: nothing loaded from the network,
its title in `<title>`. It may link files of the project by relative path (the
app's own stylesheets, fonts and images), as it would when opened from disk.
The page and the hub draw it as the page itself, in a frame sandboxed without
an origin of its own, so its scripts run but cannot reach the page around it,
and read what it links from its own folder (the hub through its `/raw` route,
which serves only those kinds of file, from inside the project). Its reading
view also opens it in a tab of its own, the whole window wide.

Markdown stays the default: it reads in a diff, an agent edits it cheaply, and
the reader sets it at a book's measure in either theme. HTML is for what has
to be seen.

Every open item with a plan document carries **Plan** on its row, which opens
the document straight away.

## Status, and what moves it

An item is in one stage: **Draft** (`draft`), **To do** (`todo`), **In progress**
(`doing`) or **Archive** (`done`, `dropped`), in that order everywhere.

**Needs you** is a tag across stages, not a stage: a `todo` or `doing` item that
has a `question` or is `for: me`, and is not `unread`. Every view shows it as a
filter before the stages, and a draft or a closed item never has it. Empty tabs
are left out.

| From | To | When | Who |
|---|---|---|---|
| — | `draft` | The owner notes something not ready for the agent | owner |
| `draft` | `todo` | The owner promotes it | owner |
| `todo` | `draft` | Not ready for an agent after all | owner |
| — | `todo` | An item is added | agent, or the owner (`[new]`, or the hub) |
| `todo` | `doing` | Work starts | agent |
| any | `done` | Finished; `outcome` and `refs` written | agent |
| any | `dropped` | Not going to happen; `outcome` says why | agent, after the owner agrees |
| any open | `done` / `dropped` | The owner archives it, with their reason if they give one | owner |
| `done` / `dropped` | `todo` | The owner reopens it, saying why in the thread: a reply on a closed item is that | owner |

The tag moves without the stage:

| Tag | When | Who |
|---|---|---|
| on | The agent needs the owner's word or review; `question` is set | agent |
| on | The agent leaves the owner something only they can do; `for: me` is set | agent |
| off | The owner replies; the item is `unread` until an agent has read it | owner |
| on | The owner deletes that reply before an agent reads it | owner |
| off | The reply settles it; `decision` is written, `question` and `unread` cleared | agent |
| on | The reply raises a follow-up; `plan` rewritten, a new `question`, `unread` cleared | agent |
| off | The owner did what a `for: me` item asked; `for` removed, `unread` cleared | agent |
| on | A `for: me` item is still the owner's; `unread` cleared | agent |

## Read and unread

The page and the hub show the owner which items an agent changed since they
last opened them: each such row is bold with an indigo bar down its left
edge, wherever it is, the archive included, and **Unread**, a filter beside
Needs you, lists them all. **Mark all read**, at the end of a tracker's tabs,
reads every item in that tracker at once.
`mark` in `tracker.py` is the measure: a short token over what an agent writes and
the card shows (`title`, `kind`, `status`, `for`, `context`, `findings`,
`plan`, `doc`, `question`, `decision`, `outcome`, `refs`, `table`,
`blocked_by`, and the agent's thread entries), empty on a `fresh`
item. The owner's replies, the flags and the dates leave it alone, and what
the owner does to an item in the hub counts as read.

What the owner has opened is not in the file: the hub keeps it in
`~/.kata/seen.json`, a page in its browser (`build` embeds each item's mark).
The first time either sees a tracker, everything in it counts as read.

Each keeps, beside the mark, what the card showed when the owner opened it
(`snapshot` in `tracker.py`: the same fields, and the number of agent thread
entries), so a card an agent changed since shows what changed (`changes.js`):
a changed part carries the indigo bar, its added words marked and its
removed words struck through (or a **Before** toggle, when it was rewritten
too much for that); a part that is new or gone says so; new agent entries
carry the bar; a status that moved says what it was; what did not change is
grey, and folds to its first lines when longer. The marks stay while the card
stays open. Every card has one order: context, what was found, the plan,
what was decided and done, the conversation, and last the question, above
the reply box.

## Who writes what

The owner writes intents; the agent writes the record. The owner's writes
come through the hub (`kata-tracker`), or as replies copied off the page and
added by `tracker.py reply`. They are the functions in `tracker.py`, applied by
`tracker.py act`, which re-reads the file first and refuses, with the reason,
when the action no longer applies:

| The owner may | Limit |
|---|---|
| add an item (`todo` or `draft`, theirs or the agent's) | — |
| rewrite or delete an item they added | only while `fresh`; after that a rewrite becomes a reply |
| promote a draft, or send a to-do back to draft | — |
| move an item before another, or last | — |
| rewrite the tracker's `title` and `summary` | — |
| reply on any item | on a closed item, the reply reopens it, as its reason |
| rewrite or delete their reply | only while no agent has read it: the item is `unread` and no agent entry follows |
| reopen a closed item | with a reason, unless it is their own to-do |
| archive an open item as done or not doing | — |

Everything else (status, findings, plan, question, decision, outcome, refs, splitting)
is the agent's. The agent never acts on a `draft` or a
`for: me` item beyond reading a reply on it, and it clears `fresh` and `unread` when it works an item.

## Size

A tracker is read whole, by agents and by its page. When closed items grow
too many to read past, retire them: their `decision` and `outcome` go to
`DECISIONS.md` or git history, and the items are deleted.
