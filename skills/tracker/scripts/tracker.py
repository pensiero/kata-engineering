#!/usr/bin/env python3
"""Keep a TRACKER.json honest, and build the page that shows it.

Standard library only, Python 3.9+. The file format is specified in
../reference/schema.md; this script is a convenience over it, not the only way
to read or write it — any agent can edit the JSON by hand and run `check`.

    tracker.py new     PATH [--title T] [--summary S]   # default: the folder's name, its README's opening
    tracker.py check   PATH
    tracker.py build   PATH                  # check, date what closed, then write PATH's page
    tracker.py brief   [PATH] [--hook]       # what needs the agent, in a few lines; refreshes a stale page
    tracker.py survey  PATH                  # every to-do and item in progress, a few lines each
    tracker.py show    PATH ID               # one item in full
    tracker.py render  PATH [--status todo]
    tracker.py reply   PATH ID TEXT          # one owner reply
    tracker.py reply   PATH --from FILE      # replies copied from the page ('-' = stdin)

A reply addressed to "new" ("[new] …") is a new item from the owner: it is
added as a `todo`, last, for the agent to title and place.
`brief` without a PATH reads TRACKER.json in the current directory; with
`--hook` it prints it as a session-start hook's JSON context, and nothing
where there is no tracker.

The owner's actions (add, edit, delete, promote, demote, archive, move, reply,
edit_reply, delete_reply, reopen, edit_tracker) are functions here too, for the
hub that writes them; `act` applies one to a file. Each refuses, with a reason,
when it no longer applies to the file.

The page is PATH with an .html suffix, written next to it: a static file with
the tracker embedded, opened from disk. `new`, `build` and `reply` rewrite it,
so it always matches the file it sits beside.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import calendar
import contextlib
import io
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

SCHEMA = 6
SCHEMAS = (1, 2, 3, 4, 5, 6)   # older files: `load` brings them up to date, and any write sets 6
STATUSES = ("draft", "todo", "doing", "done", "dropped")   # the order they are always shown in
CLOSED = ("done", "dropped")
KINDS = ("task", "decision", "check")
FOR = ("agent", "me")
AUTHORS = ("owner", "agent")
LABELS = ("found", "decided", "did")   # what an agent entry may say it is
FORMS = ("approve", "why", "open")      # how a question is put to the owner; approve is the default
FORM_NOTE = {"why": "their reason in a line", "open": "their view before yours"}
MOVED = ("findings", "question", "decision")   # schema 4's card parts, now entries in the conversation
MAX_TITLE = 60        # the project's name: "Compass Charts"
MAX_SUMMARY = 240     # what the project is, in a sentence or two

# Item ids are short and safe in a file name, a URL fragment and the page's
# "[id] reply" lines: letters, digits and _ - . ~ : @ + only.
ID_RE = re.compile(r"^[A-Za-z0-9_\-.~:@+]{1,64}$")
REPLY_RE = re.compile(r"^\[([A-Za-z0-9_\-.~:@+]{1,64})\]\s?(.*)$")
NEW = "new"           # the reply id the page uses for a new item; never an item's id
MAX_NEW_TITLE = 80
# A page the tracker links under its description: a web address, or a file
# inside the project by a relative path.
LINK_RE = re.compile(r"^(?:https?://\S+|(?!/)(?!.*(?:^|/)\.\.?(?:/|$))[^\\\0:]+)$")
# A plan document: Markdown, inside the project, named by a relative path.
DOC_RE = re.compile(r"^(?!/)(?!.*(?:^|/)\.\.?(?:/|$))[^\\\0]+\.(?:md|html)$")
SENTENCE = re.compile(r"(.+?[.!?])\s+(?=[A-Z0-9(\"'*`])")   # a first sentence, not "e.g. this"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
TEMPLATE = ASSETS / "page.html"
STYLE = ASSETS / "style.css"      # shared with the Kata hub
MARKDOWN = ASSETS / "markdown.js" # shared with the Kata hub
CHANGES = ASSETS / "changes.js"   # shared with the Kata hub: what changed on a card

STATUS_LABEL = {"draft": "Draft", "todo": "To do", "doing": "In progress", "done": "Done", "dropped": "Not doing"}
BRIEF_LIST = 5        # items per list in `brief`
BRIEF_TEXT = 90       # characters per line in `brief`
SURVEY_TEXT = 240     # characters of each field in `survey`


class Refused(Exception):
    """An owner action that no longer applies to the file, with the reason."""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load(path):
    with open(path, encoding="utf-8") as f:
        return up_to_date(date_entries(json.load(f), os.fstat(f.fileno()).st_mtime))


def date_entries(t, written):
    """The time of an agent's entry is when the file was last written
    (`written`), not a time the agent wrote, which is a guess: an entry with
    none gets it, and so does one later than that, which cannot be."""
    items = t.get("items") if isinstance(t, dict) else None
    at = datetime.fromtimestamp(written, timezone.utc).replace(microsecond=0)
    for it in items if isinstance(items, list) else []:
        for m in (it.get("thread") or []) if isinstance(it, dict) and isinstance(it.get("thread"), list) else []:
            if not isinstance(m, dict) or m.get("by") != "agent" or is_mark(m):
                continue
            try:
                late = datetime.fromisoformat(str(m.get("at") or "").replace("Z", "+00:00")) > at + timedelta(minutes=1)
            except (ValueError, TypeError):   # not a time, or one with no zone: left as it is
                late = False
            if late or not m.get("at"):
                m["at"] = at.isoformat()
    return t


def up_to_date(t):
    """Older trackers had sections, a status `waiting`, an empty `spawned` on
    items (when an item could grow into a tracker of its own), and, until
    schema 5, `findings`, `question` and `decision` on the card; an agent may
    still write any of them out of habit. Sections become the one list they add
    up to, keeping their order, `waiting` becomes `todo`, and the three card
    parts become entries in the item's conversation (`into_thread`). Nothing
    past this point knows about any of them."""
    if not isinstance(t, dict) or not isinstance(t.get("items"), list):
        return t
    groups = t.pop("groups", None)
    if isinstance(groups, list):
        order = {g.get("id"): n for n, g in enumerate(groups) if isinstance(g, dict)}
        t["items"].sort(key=lambda i: order.get(i.get("group"), len(order)) if isinstance(i, dict) else len(order))
    for i in t["items"]:
        if isinstance(i, dict):
            i.pop("group", None)
            if not i.get("spawned"):
                i.pop("spawned", None)
            if i.get("status") == "waiting":
                i["status"] = "todo"
            into_thread(i)
    if isinstance(t.get("schema"), int) and t["schema"] < 6:
        for i in t["items"]:
            if isinstance(i, dict):
                base_marks(i)
    return t


def base_marks(it):
    """Schema 6 marks every field the card shows, not only the plan, the status
    and the context's hash. An item from before records what its card says now
    as the baseline (`base`): never drawn, so nothing it said long ago turns up
    as news; the next change to any of them is."""
    thread = it.get("thread")
    if not isinstance(thread, list) or not any(is_mark(m) for m in thread):
        return   # an item new since the last build: its first marks are its own, made by this build
    at = max([m.get("at", "") for m in thread if isinstance(m, dict)] + [""]) or now_iso()
    now = card_values(it)
    for k in MARKS:
        if now[k] and not any(is_mark(m) and isinstance(m.get(k), str) for m in thread):
            thread.append({"by": "agent", "at": at, k: now[k], "base": True})


def into_thread(it):
    """Schema 4's `findings`, `question` and `decision` as agent entries, each
    saying which part it was (`from`), so `v4_view` can put the card back as it
    was. Where they go is a guess from the order things usually happen in:
    what was found and the question come before the owner's last replies when
    those answered them (the item is unread, or something was decided), else
    last; what was decided comes last."""
    moved = {k: str(it.pop(k)).strip() for k in MOVED if k in it}
    moved = {k: v for k, v in moved.items() if v}
    if not moved:
        return
    thread = it.setdefault("thread", [])
    if not isinstance(thread, list):
        return
    last_agent = max((n for n, m in enumerate(thread) if isinstance(m, dict) and m.get("by") != "owner" and not is_mark(m)), default=-1)
    tail = len(thread) - last_agent - 1    # the owner's entries after the agent's last
    at = (it.get("updated") or it.get("created") or date.today().isoformat()) + "T00:00:00+00:00"
    late = max([at] + [m.get("at", "") for m in thread if isinstance(m, dict)])
    asked = []
    if "findings" in moved:
        asked.append({"by": "agent", "at": "", "label": "found", "text": moved["findings"], "from": "findings"})
    if "question" in moved:
        asked.append({"by": "agent", "at": "", "ask": moved["question"], "from": "question"})
    if asked and tail and (it.get("unread") or "decision" in moved):
        where = len(thread) - tail
        for m in asked:
            m["at"] = thread[where]["at"]
        thread[where:where] = asked
    else:
        for m in asked:
            m["at"] = late
        thread += asked
    if "decision" in moved:
        thread.append({"by": "agent", "at": late, "label": "decided", "text": moved["decision"], "from": "decision"})


def v4_view(it):
    """The item as schema 4 drew its card: the entries `into_thread` made put
    back as card parts, the plan marks and what schema 5 added to entries left
    out. Its `mark_v4` is what an owner who read the card before the change
    has kept, so the change alone does not make the card unread."""
    view = {k: v for k, v in it.items() if k != "thread"}
    thread = []
    for m in it.get("thread") or []:
        if not isinstance(m, dict) or is_mark(m):
            continue
        if m.get("from") in MOVED:
            view[m["from"]] = m.get("text") or m.get("ask") or ""
            continue
        thread.append({k: v for k, v in m.items() if k not in ("label", "ask")})
    if thread:
        view["thread"] = thread
    return view


def save(path, tracker):
    """Write atomically: a reader (the hub, an agent) never sees half a file."""
    text = json.dumps(tracker, indent=2, ensure_ascii=False) + "\n"
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


# ---------------------------------------------------------------- check

def problems(t):
    """Every way `t` breaks the schema, as plain sentences. Empty = valid."""
    out = []
    if not isinstance(t, dict):
        return ["The tracker must be a JSON object."]
    if t.get("schema") not in SCHEMAS:
        out.append(f"'schema' must be {SCHEMA}.")
    title, summary = str(t.get("title") or "").strip(), str(t.get("summary") or "").strip()
    if not title:
        out.append("'title' is missing.")
    elif len(title) > MAX_TITLE:
        out.append(f"'title' is over {MAX_TITLE} characters: it is the project's name, nothing more.")
    if not summary:
        out.append("'summary' is missing: say what the project is.")
    elif len(summary) > MAX_SUMMARY:
        out.append(f"'summary' is over {MAX_SUMMARY} characters: say what the project is in a sentence or two.")
    links = t.get("links", [])
    if not (isinstance(links, list) and all(isinstance(l, dict) and str(l.get("text") or "").strip()
                                            and isinstance(l.get("href"), str) and LINK_RE.match(l["href"]) for l in links)):
        out.append("'links' must be a list of {href, text}: a web address, or a file inside the project.")
    out += schedule_problems(t)
    items = t.get("items")
    if not isinstance(items, list):
        return out + ["'items' must be a list."]
    seen = set()
    all_ids = {i.get("id") for i in items if isinstance(i, dict)}
    for n, it in enumerate(items):
        where = f"Item {it.get('id') or '#' + str(n + 1)}" if isinstance(it, dict) else f"Item #{n + 1}"
        if not isinstance(it, dict):
            out.append(f"{where} must be an object.")
            continue
        iid = it.get("id")
        if not isinstance(iid, str) or not iid.strip():
            out.append(f"{where} needs a string 'id'.")
        elif not ID_RE.match(iid) or iid in (".", ".."):
            out.append(f"{where}: ids may use letters, digits and _ - . ~ : @ + only.")
        elif iid == NEW:
            out.append(f"{where}: '{NEW}' is reserved for the owner's new items; pick another id.")
        elif iid in seen:
            out.append(f"{where}: the id is used twice.")
        seen.add(iid)
        if not str(it.get("title") or "").strip():
            out.append(f"{where} needs a 'title'.")
        status = it.get("status")
        if status not in STATUSES:
            out.append(f"{where}: status must be one of {', '.join(STATUSES)}.")
        if it.get("kind", "task") not in KINDS:
            out.append(f"{where}: kind must be one of {', '.join(KINDS)}.")
        if it.get("for", "agent") not in FOR:
            out.append(f"{where}: 'for' must be agent or me.")
        if not isinstance(it.get("notes", ""), str):
            out.append(f"{where}: 'notes' is Markdown text, for the next agent.")
        for flag in ("fresh", "unread"):
            if not isinstance(it.get(flag, False), bool):
                out.append(f"{where}: '{flag}' must be true or false.")
        doc = it.get("doc", "")
        if not isinstance(doc, str) or (doc and not DOC_RE.match(doc)):
            out.append(f"{where}: 'doc' must be the path of a Markdown or HTML file inside the project, "
                       "relative to its folder (plans/<name>.md, or .html).")
        if it.get("spawned"):
            out.append(f"{where}: an item no longer grows into a tracker of its own ('spawned'): "
                       "a project has one tracker. Bring that tracker's items into this one, then remove 'spawned'.")
        blocked = it.get("blocked_by", [])
        if not (isinstance(blocked, list) and all(isinstance(b, str) and b for b in blocked)):
            out.append(f"{where}: 'blocked_by' must be a list of item ids.")
        else:
            for b in blocked:
                if "/" not in b and b not in all_ids:
                    out.append(f"{where}: blocked by '{b}', which is not an item here "
                               "(an item in another project is '<project>/<id>').")
        if status in ("done", "dropped") and not str(it.get("outcome") or "").strip():
            out.append(f"{where} is {status} but has no 'outcome' saying what happened.")
        thread = it.get("thread", [])
        if not isinstance(thread, list):
            out.append(f"{where}: 'thread' must be a list.")
            thread = []
        for m in thread:
            problem = entry_problem(m)
            if problem:
                out.append(f"{where}: {problem}")
                break
        for k in MOVED:
            if k in it:
                out.append(f"{where}: '{k}' is not a card part any more: write it as an entry in the thread "
                           "(reference/schema.md, \"The conversation\"). `build` moves it there for you.")
        if not isinstance(it.get("refs", []), list):
            out.append(f"{where}: 'refs' must be a list.")
        table = it.get("table")
        if table is not None and not (isinstance(table, list) and all(isinstance(r, list) for r in table)):
            out.append(f"{where}: 'table' must be a list of rows, the first being the header.")
    return out


def entry_problem(m):
    """What is wrong with one thread entry, or ''."""
    if not (isinstance(m, dict) and m.get("by") in AUTHORS and m.get("at")):
        return "every thread entry needs 'by' (owner|agent) and 'at'."
    if is_mark(m):
        return ""   # written by build: the owner's when one of their actions made it
    if not (str(m.get("text") or "").strip() or str(m.get("ask") or "").strip()):
        return "every thread entry needs 'text' (an agent's may have only 'ask')."
    if m["by"] == "owner" and ("label" in m or "ask" in m):
        return "'label' and 'ask' are for the agent's entries."
    if m.get("label") not in (None, *LABELS):
        return f"an entry's 'label' is one of {', '.join(LABELS)}."
    if "ask" in m and (not isinstance(m["ask"], str) or "\n" in m["ask"].strip()):
        return "an entry's 'ask' is the question, on one line."
    if "form" in m and ("ask" not in m or m["form"] not in FORMS):
        return f"'form' is how an entry's 'ask' is put: one of {', '.join(FORMS)}."
    if "session" in m and (m["by"] == "owner" or not isinstance(m["session"], str)):
        return "'session' is the id of the agent's session that wrote the entry, on the agent's entries."
    return ""


# What a mark records, one field each, in the order one build adds them: every
# field the card shows that says what the task is. `context_sha`, a hash of the
# context, is schema 5's: still read, never written.
MARKS = ("status", "title", "context", "plan", "doc", "blocked_by", "for", "outcome")
OLD_MARKS = ("context_sha",)


def is_mark(m):
    """An entry `build` adds when the card changes (`mark_card`), not something
    anyone said: one field of the card as it became."""
    return (isinstance(m, dict) and not m.get("text") and not m.get("ask")
            and any(isinstance(m.get(k), str) for k in MARKS + OLD_MARKS))


def is_plan_mark(m):
    return is_mark(m) and isinstance(m.get("plan"), str)


def talk(it):
    """The conversation without the marks: what the owner and the agent said."""
    return [m for m in it.get("thread") or [] if isinstance(m, dict) and not is_mark(m)]


def ask(it):
    """The question waiting on the owner: the last thing said is the agent's,
    and it asks. Else ''."""
    said_ = talk(it)
    last = said_[-1] if said_ else {}
    return str(last.get("ask") or "").strip() if last.get("by") == "agent" else ""


def ask_form(it):
    """How the question waiting on the owner is put: approve (the default),
    why or open."""
    said_ = talk(it)
    last = said_[-1] if said_ else {}
    return last.get("form") or "approve" if ask(it) else ""


def decided(it):
    """Everything settled on the item, oldest first."""
    return [m["text"] for m in talk(it) if m.get("label") == "decided" and m.get("text")]


def card_values(it):
    """Each marked field of the card as one string ("" when empty). While the
    owner may still rewrite their own item (`fresh`), its title and context
    are theirs: not marked."""
    text = lambda k: str(it.get(k) or "").strip()
    mine = it.get("fresh")
    return {"status": it.get("status") or "", "title": "" if mine else text("title"),
            "context": "" if mine else text("context"), "plan": text("plan"), "doc": text("doc"),
            "blocked_by": ", ".join(str(b) for b in it.get("blocked_by") or []),
            "for": "me" if it.get("for") == "me" else "", "outcome": text("outcome")}


def plans_rewritten(t):
    """Plans an agent rewrote in the same build that closes their item. What
    was planned stays; what went differently is part of what was done."""
    out = []
    for it in t["items"]:
        last = lambda k: next((m[k] for m in reversed(it.get("thread") or []) if is_mark(m) and isinstance(m.get(k), str)), None)
        if it["status"] in CLOSED and last("status") not in (None, *CLOSED) and last("plan") and last("plan") != card_values(it)["plan"]:
            out.append(f"{it['id']} closes with its plan rewritten. Put the plan back as it was (its last 'plan' mark) "
                       "and say what went differently in 'outcome'.")
    return out


def mark_card(t, by="agent"):
    """Put every change to a card in its conversation, as it happens: when a
    field of an item's card is not what its last mark of that kind holds, add
    a mark with it as it is now (`by` the owner when one of their actions
    changed it). A field is first marked when it gets a value; after that,
    emptying it is a change too. Each field's text is kept whole, so the
    conversation can show what changed. A plan written with a question about
    it, the agent's last word, takes that question's time: the conversation
    draws it between what the entry says and what it asks, since it is what
    the owner is asked to approve."""
    for it in t["items"]:
        thread = it.get("thread") or []
        last = lambda k: next((m[k] for m in reversed(thread) if is_mark(m) and isinstance(m.get(k), str)), None)
        now = card_values(it)
        # Closing is the last thing that happens: whatever else changed comes before it, what was done with it.
        ending = ("status", "outcome") if now["status"] in CLOSED else ()
        for k in [k for k in MARKS if k not in ending] + list(ending):
            was = last(k)
            if (was is None and now[k]) or (was is not None and was != now[k] and not (k in ("title", "context") and it.get("fresh"))):
                q = next((m for m in reversed(thread) if isinstance(m, dict) and not is_mark(m)), None)
                with_question = (k == "plan" and q and q.get("by") == "agent" and q.get("ask") and q.get("at")
                                 and not any(is_plan_mark(m) for m in thread[thread.index(q):]))
                thread.append({"by": by, "at": q["at"] if with_question else now_iso(), k: now[k]})
                it["thread"] = thread


# ---------------------------------------------------------------- schedules
#
# A project's recurring work (reference/schema.md, "Schedules"): when it falls
# due, and what is done then. Times are the machine's local time. Whatever runs
# them (the Kata hub) keeps what happened outside the file.

EVERY_RE = re.compile(r"^(?:(\d+) )?(hour|day|weekday|week|month|year)s?$")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:T(?:[01]\d|2[0-3]):[0-5]\d)?$")
SCHEDULE_KEYS = {"id", "title", "what", "every", "at", "on", "from", "until", "dates", "command", "prompt", "allow",
                 "auto", "label", "record", "item", "paused", "cancelled", "late"}
EVERYTHING = {"*", "Bash", "Bash(*)", "Bash(:*)"}     # no `allow` list may hold these
LATE = 24                         # hours after it falls due that it may still run


def schedule_problems(t):
    """Every way the tracker's `schedules` break the format."""
    scheds = t.get("schedules", [])
    if not isinstance(scheds, list):
        return ["'schedules' must be a list."]
    out, seen = [], set()
    items = {i.get("id") for i in t.get("items") or [] if isinstance(i, dict)}
    for n, s in enumerate(scheds):
        where = f"Schedule {s.get('id') or '#' + str(n + 1)}" if isinstance(s, dict) else f"Schedule #{n + 1}"
        if not isinstance(s, dict):
            out.append(f"{where} must be an object.")
            continue
        sid = s.get("id")
        if not (isinstance(sid, str) and ID_RE.match(sid)) or sid in seen:
            out.append(f"{where}: needs an id of its own (letters, digits and _ - . ~ : @ +).")
        seen.add(sid)
        if not str(s.get("title") or "").strip():
            out.append(f"{where}: needs a 'title'.")
        extra = set(s) - SCHEDULE_KEYS
        if extra:
            out.append(f"{where}: unknown {', '.join(sorted(extra))} (reference/schema.md, \"Schedules\").")
        every, dates = s.get("every"), s.get("dates")
        if (every is None) == (dates is None):
            out.append(f"{where}: give 'every' or 'dates', one of them.")
        if every is not None and not (isinstance(every, str) and EVERY_RE.match(every)):
            out.append(f"{where}: 'every' is hour, day, weekday, week, month or year, or '<n> hours', '<n> days'….")
        if dates is not None and not (isinstance(dates, list) and dates and all(isinstance(d, str) and DATE_RE.match(d) for d in dates)):
            out.append(f"{where}: 'dates' is a list of YYYY-MM-DD, or YYYY-MM-DDTHH:MM.")
        if "at" in s and not (isinstance(s["at"], str) and TIME_RE.match(s["at"])):
            out.append(f"{where}: 'at' is a time, HH:MM.")
        on = s.get("on")
        if on is not None and not (on in WEEKDAYS or (isinstance(on, int) and 1 <= on <= 31)):
            out.append(f"{where}: 'on' is a weekday (mon … sun) or a day of the month (1-31).")
        for k in ("from", "until"):
            if k in s and not (isinstance(s[k], str) and DATE_RE.match(s[k])):
                out.append(f"{where}: '{k}' is a date, YYYY-MM-DD.")
        if s.get("command") and s.get("prompt"):
            out.append(f"{where}: a 'command' or a 'prompt', not both.")
        allow = s.get("allow")
        if allow is not None and not (s.get("prompt") and isinstance(allow, list) and allow
                                      and all(isinstance(a, str) and a.strip() for a in allow)):
            out.append(f"{where}: 'allow' is what its 'prompt' may do with nobody watching, a list of permission rules (\"Edit\", \"Bash(git commit *)\").")
        elif allow and EVERYTHING & {"".join(a.split()) for a in allow}:
            out.append(f"{where}: 'allow' names the commands the work needs, never every command.")
        if s.get("label") and (s.get("command") or s.get("prompt") or s.get("auto")):
            out.append(f"{where}: with 'label', launchd runs it: no 'command', 'prompt' or 'auto'.")
        if s.get("auto") and not (s.get("command") or s.get("prompt")):
            out.append(f"{where}: 'auto' runs its 'command' or 'prompt': it has neither.")
        rec = s.get("record")
        if rec is not None and not (isinstance(rec, dict) and isinstance(rec.get("file"), str) and isinstance(rec.get("who"), str)
                                    and not rec["file"].startswith("/") and ".." not in Path(rec["file"]).parts):
            out.append(f"{where}: 'record' is {{file, who}}: a JSON list of runs inside the project, and this schedule's name in it.")
        if s.get("item") and s["item"] not in items:
            out.append(f"{where}: 'item' {s['item']} is not an item of this tracker.")
        if "cancelled" in s and not (isinstance(s["cancelled"], str) and DATE_RE.match(s["cancelled"])):
            out.append(f"{where}: 'cancelled' is the date the owner cancelled it, YYYY-MM-DD.")
        if "late" in s and not (isinstance(s["late"], (int, float)) and s["late"] > 0):
            out.append(f"{where}: 'late' is a number of hours.")
    return out


def _at(s):
    h, m = (s.get("at") or "09:00").split(":")
    return time(int(h), int(m))


def _when(d, s):
    """A date of `dates`, with its own time or the schedule's."""
    return datetime.fromisoformat(d) if "T" in d else datetime.combine(date.fromisoformat(d), _at(s))


def _add_months(d, n, day):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return d.replace(year=y, month=m + 1, day=min(day, calendar.monthrange(y, m + 1)[1]))


def _start(s):
    """The first time it can fall due."""
    first = date.fromisoformat(s["from"]) if s.get("from") else date(2000, 1, 1)
    every = s.get("every") or ""
    unit = EVERY_RE.match(every).group(2) if EVERY_RE.match(every) else ""
    start = datetime.combine(first, _at(s))
    if unit == "week" and s.get("on") in WEEKDAYS:
        start += timedelta(days=(WEEKDAYS.index(s["on"]) - first.weekday()) % 7)
    if unit == "month" and isinstance(s.get("on"), int):
        start = _add_months(start.replace(day=1), 0 if s["on"] >= first.day else 1, s["on"])
    return start


def times(s, lo, hi):
    """Every time schedule `s` falls due in [lo, hi], oldest first."""
    until = datetime.combine(date.fromisoformat(s["until"]), time(23, 59)) if s.get("until") else None
    hi = min(hi, until) if until else hi
    if s.get("dates"):
        return sorted(t for t in (_when(d, s) for d in s["dates"]) if lo <= t <= hi)
    n, unit = EVERY_RE.match(s["every"]).groups()
    n, start, out = int(n or 1), _start(s), []
    if unit in ("hour", "day", "week"):
        step = timedelta(hours=n) if unit == "hour" else timedelta(days=n * (7 if unit == "week" else 1))
        k = max(0, -(-(lo - start) // step)) if lo > start else 0
        t = start + k * step
        while t <= hi:
            out.append(t)
            t += step
    elif unit == "weekday":
        d = max(lo.date(), start.date())
        while (t := datetime.combine(d, _at(s))) <= hi:
            if t >= lo and t >= start and d.weekday() < 5:
                out.append(t)
            d += timedelta(days=1)
    else:   # month, year
        months, day = n * (12 if unit == "year" else 1), start.day if not isinstance(s.get("on"), int) else s["on"]
        k = max(0, ((lo.year - start.year) * 12 + lo.month - start.month) // months - 1) if lo > start else 0
        while (t := _add_months(start.replace(day=1), k * months, day)) <= hi:
            if t >= lo:
                out.append(t)
            k += 1
    return out


def last_due(s, now):
    """When `s` last fell due, at or before `now`; None if never yet."""
    span = {"hour": 2, "day": 3, "weekday": 5, "week": 15, "month": 64, "year": 740}
    unit = EVERY_RE.match(s["every"]).group(2) if s.get("every") else None
    lo = now - timedelta(days=span[unit] * int(EVERY_RE.match(s["every"]).group(1) or 1)) if unit else datetime(2000, 1, 1)
    got = times(s, lo, now)
    return got[-1] if got else None


def next_due(s, now):
    """When `s` next falls due, after `now`; None if never again."""
    for days in (3, 40, 800):
        got = [t for t in times(s, now, now + timedelta(days=days)) if t > now]
        if got:
            return got[0]
    return None


def once(s):
    """Whether it is a one-off: one set date, and then it is over."""
    return len(s.get("dates") or []) == 1


def say_when(s):
    """When a schedule falls due, in a few words: "every Saturday at 10:00"."""
    at = s.get("at") or "09:00"
    if once(s):
        d = _when(s["dates"][0], s)
        return f"once, on {d.day} {d:%B %Y} at {d:%H:%M}"
    if s.get("dates"):
        return f"on {len(s['dates'])} set dates" + (f", at {at}" if s.get("at") else "")
    n, unit = EVERY_RE.match(s["every"]).groups()
    names = dict(zip(WEEKDAYS, ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")))
    if unit == "hour":
        return f"every {n} hours" if n else f"every hour at :{at[3:]}"
    if unit == "week" and s.get("on") in WEEKDAYS and not n:
        return f"every {names[s['on']]} at {at}"
    if unit == "month" and isinstance(s.get("on"), int) and not n:
        return f"every month on the {s['on']}{'st' if s['on'] % 10 == 1 and s['on'] != 11 else 'nd' if s['on'] % 10 == 2 and s['on'] != 12 else 'rd' if s['on'] % 10 == 3 and s['on'] != 13 else 'th'}, at {at}"
    if unit == "weekday":
        return f"every weekday at {at}"
    return f"every {n + ' ' + unit + 's' if n else unit} at {at}"


def find_schedule(t, sid):
    s = next((x for x in t.get("schedules") or [] if x.get("id") == sid), None)
    if s is None:
        raise Refused(f"There is no schedule '{sid}' here any more.")
    return s


def set_schedule(t, sid, auto=None, paused=None, cancelled=None):
    """The owner switches a schedule: `auto` (whatever it does runs by itself
    when it falls due), `paused` (it does not fall due until resumed; not for a
    one-off) or `cancelled` (it is over, and kept so that no agent writes it again)."""
    s = find_schedule(t, sid)
    if cancelled is not None:
        if cancelled and s.get("label"):
            raise Refused("launchd runs it, not Kata: it is taken off in its project.")
        s.pop("paused", None)
        if cancelled:
            s["cancelled"] = date.today().isoformat()
        else:
            s.pop("cancelled", None)
    elif s.get("cancelled"):
        raise Refused("It is cancelled: put it back first.")
    if auto is not None:
        if auto and not (s.get("command") or s.get("prompt")):
            raise Refused("It has nothing to run by itself: it is a reminder.")
        if auto:
            s["auto"] = True
        else:
            s.pop("auto", None)
    if paused is not None:
        if paused and once(s):
            raise Refused("It happens once: cancel it instead.")
        if paused:
            s["paused"] = True
        else:
            s.pop("paused", None)


# ---------------------------------------------------------------- render

def closed_at(it):
    """When an item closed, for the archive's order: newest first."""
    return it.get("closed") or it.get("updated") or it.get("created") or ""


def under(label, text):
    """A field as a bullet under its item: its Markdown lines indented to stay
    inside the bullet, so a list in it stays a list."""
    first, *rest = str(text).strip().splitlines()
    return [f"  - {label}: {first}"] + [f"    {line}" if line.strip() else "" for line in rest]


def render(t, status=None):
    """Plain Markdown, for reading in a terminal or by an agent without a page."""
    items = t["items"]
    counts = {s: sum(1 for i in items if i["status"] == s) for s in STATUSES}
    lines = [f"# {t['title']}", ""]
    if t.get("summary"):
        lines += [t["summary"], ""]
    needs = sum(1 for i in items if needs_you(i))
    lines.append(" · ".join(([f"Needs you: {needs}"] if needs else []) + [f"{STATUS_LABEL[s]}: {counts[s]}" for s in STATUSES if counts[s]]))
    lines.append("")
    for s in STATUSES:
        rows = [i for i in items if i["status"] == s and (not status or s == status)]
        if not rows:
            continue
        if s in CLOSED:
            rows.sort(key=closed_at, reverse=True)
        lines += [f"## {STATUS_LABEL[s]}", ""]
        for i in rows:
            lines.append(f"- **{i['id']}** {i['title']}" + (" (needs you)" if needs_you(i) else ""))
            if needs_you(i) and ask(i):
                lines += under("Question", ask(i))
            for d in decided(i):
                lines += under("Decided", d)
            if i.get("doc"):
                lines += under("Plan document", i["doc"])
            if s in CLOSED:
                lines += under(STATUS_LABEL[s], i["outcome"])
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- page

def page_path(path):
    return Path(path).with_suffix(".html")


def project_root(path):
    """The folder a tracker's paths are relative to: its repository's root, or
    the tracker's own folder outside a repository."""
    p = Path(path).resolve()
    for root in p.parents:
        if (root / ".git").exists():
            return root
    return p.parent


def doc_paths(t):
    """The plan documents the items point at, each once, in order."""
    return sorted({i["doc"] for i in t.get("items", []) if isinstance(i, dict) and isinstance(i.get("doc"), str) and DOC_RE.match(i["doc"])})


def read_docs(t, path):
    """{doc: its text, or None when it is not there} for the tracker at `path`.
    A document is read only from inside the project, links followed included."""
    root = project_root(path)
    out = {}
    for doc in doc_paths(t):
        f = (root / doc).resolve()
        try:
            out[doc] = f.read_text(encoding="utf-8") if f.is_relative_to(root) and f.is_file() else None
        except (OSError, UnicodeDecodeError):
            out[doc] = None
    return out


def doc_problems(t, path):
    """The plan documents an item points at that are not there."""
    return [f"Plan document '{doc}' is not there; items pointing at it: "
            + ", ".join(i["id"] for i in t["items"] if i.get("doc") == doc) + "."
            for doc, text in read_docs(t, path).items() if text is None]


# What an agent writes on an item that its card shows: a change to any of them
# is news for the owner. Their own replies, the flags and the dates are not.
SHOWN = ("title", "kind", "status", "for", "context", "plan", "doc", "outcome", "refs", "table", "blocked_by")
SHOWN_V4 = SHOWN + MOVED


def agent_entries(it):
    """The agent's entries, plan marks left out: a changed plan is news on the card already."""
    return [m for m in talk(it) if m.get("by") != "owner"]


def mark(it, fields=SHOWN):
    """A short token that changes whenever an agent changes what an item's card
    shows; the page and the hub compare it with the one the owner last opened
    to tell what they have not read. Empty on an item the owner added that no
    agent has touched yet (`fresh`): there is nothing new on it to read."""
    if it.get("fresh"):
        return ""
    shown = {k: it[k] for k in fields if it.get(k) not in (None, "", [], {})}
    shown["thread"] = agent_entries(it)
    return hashlib.sha1(json.dumps(shown, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def mark_v4(it):
    """The mark schema 4 gave this item as it stood before schema 5: an owner
    who read it then has read it now, unless an agent changed it since."""
    return mark(v4_view(it), SHOWN_V4)


def snapshot(it):
    """What an item's card shows, as the owner read it: kept when they open it,
    so the next time an agent has changed it the card can show what changed
    (`changes.js`, which keeps the same fields). The conversation is kept as
    the number of agent entries and of marks: the ones after them are new."""
    shown = {k: it[k] for k in SHOWN if it.get(k) not in (None, "", [], {})}
    shown["thread"] = len(agent_entries(it))
    shown["marks"] = sum(1 for m in it.get("thread") or [] if is_mark(m))
    return shown


def build_page(t, source, docs=None, root=""):
    """The page for tracker `t`: the template with the tracker, its plan
    documents and each item's `mark` embedded. `root` is the project's root
    seen from the page's folder ("" beside it, "../" one folder down), where an
    HTML plan's own links are resolved from and where it is opened outside the
    page. Deterministic, so rebuilding an unchanged tracker leaves git clean."""
    marks = {i["id"]: mark(i) for i in t["items"]}
    data = {"source": source, "tracker": t, "docs": docs or {}, "marks": marks}
    old = {i["id"]: mark_v4(i) for i in t["items"] if any(m.get("from") for m in talk(i))}
    old = {k: v for k, v in old.items() if v and v != marks[k]}
    if old:
        data["marks_v4"] = old       # read before schema 5 counts as read
    if root:
        data["root"] = root
    data = json.dumps(data, ensure_ascii=False, indent=1)
    data = data.replace("<", "\\u003c")     # "<" only occurs inside strings; keeps </script> out
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("/*__TRACKER_STYLE__*/", STYLE.read_text(encoding="utf-8"))
            .replace("/*__TRACKER_MARKDOWN__*/", MARKDOWN.read_text(encoding="utf-8"))
            .replace("/*__TRACKER_CHANGES__*/", CHANGES.read_text(encoding="utf-8"))
            .replace("__TRACKER_TITLE__", html.escape(t["title"]))
            .replace("__TRACKER_DATA__", data))


def repo_relative(path):
    """The tracker's path inside its repository, as the page names it in the
    replies it copies. Never absolute: the page is committed."""
    p = Path(path).resolve()
    return p.relative_to(project_root(p)).as_posix()


def page_root(path):
    """The project's root seen from the page's folder: "" or "../", never absolute."""
    rel = os.path.relpath(project_root(path), page_path(path).resolve().parent)
    return "" if rel == "." else Path(rel).as_posix() + "/"


def page_for(path, t):
    return build_page(t, repo_relative(path), read_docs(t, path), page_root(path))


def write_page(path, t):
    out = page_path(path)
    out.write_text(page_for(path, t), encoding="utf-8")
    return out


def refresh_page(path, t):
    """Rebuild the page if it is missing or no longer what `build` would
    write (the tracker was edited by hand, or the template changed).
    Returns the page's path when it was rewritten."""
    out = page_path(path)
    try:
        if out.read_text(encoding="utf-8") == page_for(path, t):
            return None
    except OSError:
        pass
    return write_page(path, t)


# ---------------------------------------------------------------- replies

def parse_replies(text):
    """The text the page's "Copy for the agent" button produces: a header line
    ("Use the tracker skill. Replies to <title> (<path>):"), then one "[id] reply" block per item, continuation lines included.
    Returns [(item_id, text)]."""
    out = []
    for line in text.splitlines():
        m = REPLY_RE.match(line)
        if m:
            out.append([m.group(1), [m.group(2)]])
        elif out:
            out[-1][1].append(line)
    return [(iid, "\n".join(lines).strip()) for iid, lines in out if "\n".join(lines).strip()]


def free_id(t):
    taken = {i["id"] for i in t["items"]}
    n = 1
    while f"{NEW}-{n}" in taken:
        n += 1
    return f"{NEW}-{n}"


def owner_words(text):
    """The owner's text as (title, context), with nothing said in both: the
    first line is a provisional title and the lines after it the context. A
    first line too long for a title gives its first sentence, when that is
    short enough, and the rest of the line opens the context; failing that,
    the title is the line cut short and the context the whole text."""
    text = text.strip()
    first, _, rest = text.partition("\n")
    first, rest = first.strip(), rest.strip()
    if len(first) <= MAX_NEW_TITLE:
        return first, rest
    m = SENTENCE.match(first)
    if m and len(m.group(1)) <= MAX_NEW_TITLE:
        return m.group(1), (first[m.end():] + "\n" + rest).strip()
    cut = first[:MAX_NEW_TITLE - 1]
    cut = cut.rsplit(" ", 1)[0] if " " in cut[MAX_NEW_TITLE // 2:] else cut
    return cut.rstrip(" ,;:-") + "…", text


def said(it):
    """What the owner wrote for an item of theirs: the title, then the context.
    An item whose title was cut short, or one added before the two were
    split, holds the whole text in its context. Compare it with `even`: the
    title and context may have been split after a sentence."""
    title, context = it["title"].strip(), str(it.get("context") or "").strip()
    if not context:
        return title
    if context == title or context.startswith(title + "\n") or (title.endswith("…") and context.startswith(title[:-1])):
        return context
    return f"{title}\n\n{context}"


def even(text):
    """Text with its spaces and line breaks evened out, for comparing."""
    return " ".join(text.split())


def needs_you(it):
    """Whether an item is waiting for the owner: a to-do of theirs, or a question,
    they have not replied to since (`unread`). A tag on a to-do or an item in
    progress, whatever its stage; a draft is theirs anyway, and nothing is
    expected of a closed one."""
    if it["status"] not in ("todo", "doing") or it.get("unread"):
        return False
    return it.get("for") == "me" or bool(ask(it))


def pending(it):
    """Whether the item holds something from the owner the agent has not
    processed yet (`unread`). Drafts are never the agent's to act on."""
    return bool(it.get("unread")) and it["status"] != "draft"


def reopen_on_reply(it):
    """A reply on a closed item reopens it: replying is saying it is not over."""
    if it["status"] in CLOSED:
        it["status"] = "todo"


def mark_unread(it):
    """Flag what the owner wrote for the agent to read. Not on a draft, nor on
    a to-do the owner added for themselves that no agent has touched (`fresh`):
    no agent works either. A reply on a `for: me` item an agent left them is
    read, and takes it off Needs you until the agent has."""
    if it["status"] != "draft" and not (it.get("for") == "me" and it.get("fresh")):
        it["unread"] = True



# ---------------------------------------------------------------- owner actions
# What the owner may write (reference/schema.md, "Status, and who moves it"). An item
# the owner added stays theirs to edit or delete while it is `fresh`, that is
# until an agent first works on it and clears the flag. Every owner write the
# agent should look at sets `unread`; the agent clears it once processed.

def find(t, iid):
    for it in t["items"]:
        if it["id"] == iid:
            return it
    raise Refused(f"There is no item '{iid}' any more; it may have been removed or renamed.")


def touch(it):
    it["updated"] = date.today().isoformat()


def add(t, text, status="todo", for_me=False):
    """A new item from the owner, last: `todo` (the agent may take it) or
    `draft` (not yet), `fresh` until an agent works on it."""
    if not text.strip():
        raise Refused("An item needs some text.")
    if status not in ("todo", "draft"):
        raise Refused("A new item is either a draft or a to-do.")
    title, context = owner_words(text)
    today = date.today().isoformat()
    item = {"id": free_id(t), "title": title, "kind": "task",
            "status": status, "context": context, "fresh": True, "created": today, "updated": today}
    if for_me:
        item["for"] = "me"
    mark_unread(item)
    t["items"].append(item)
    return item


def edit(t, iid, text):
    """Rewrite an item of the owner's. Once an agent has worked on it the item
    is the agent's record, so the new text becomes a reply instead.
    Returns "edited" or "replied"."""
    it = find(t, iid)
    if not text.strip():
        raise Refused("An item needs some text; delete it instead.")
    if not it.get("fresh"):
        reply(t, iid, text)
        return "replied"
    it["title"], it["context"] = owner_words(text)
    touch(it)
    return "edited"


def delete(t, iid):
    it = find(t, iid)
    if not it.get("fresh"):
        raise Refused(f"An agent has already worked on '{iid}'. Reply to ask for it to be dropped.")
    t["items"].remove(it)
    return it


def promote(t, iid):
    it = find(t, iid)
    if it["status"] != "draft":
        raise Refused(f"'{iid}' is not a draft any more.")
    it["status"] = "todo"
    mark_unread(it)
    touch(it)


def demote(t, iid):
    """A to-do back to draft: not ready for an agent after all."""
    it = find(t, iid)
    if it["status"] != "todo":
        raise Refused(f"'{iid}' is not a to-do any more.")
    it["status"] = "draft"
    it.pop("unread", None)
    touch(it)


def archive(t, iid, how="done", reason=""):
    """Close an open item, whoever's it is: `done`, or `dropped` (not doing it).
    The outcome is the owner's reason, else what the item already says. Nothing
    is left for an agent to read on it."""
    it = find(t, iid)
    if how not in CLOSED:
        raise Refused(f"An item is archived as {' or '.join(CLOSED)}.")
    if it["status"] in CLOSED:
        raise Refused(f"'{iid}' is already in the archive.")
    it["status"] = how
    it["outcome"] = reason.strip() or it.get("outcome") or ("Done, the owner says." if how == "done" else "Not doing it, the owner's call.")
    it.pop("unread", None)
    touch(it)


def move(t, iid, before=None):
    """Put the item just before item `before`, or last."""
    it = find(t, iid)
    if before == iid:
        return
    items = [i for i in t["items"] if i is not it]
    at = len(items) if before is None else next((n for n, i in enumerate(items) if i["id"] == before), None)
    if at is None:
        raise Refused(f"'{before}' is not there any more; reload and try again.")
    items.insert(at, it)
    t["items"] = items


def reply(t, iid, text):
    """One reply typed in the hub. Unlike pasted replies it is never skipped as
    a duplicate: the owner may well say "yes" twice."""
    it = find(t, iid)
    if not text.strip():
        raise Refused("A reply needs some text.")
    it.setdefault("thread", []).append({"by": "owner", "at": now_iso(), "text": text.strip()})
    reopen_on_reply(it)
    mark_unread(it)
    touch(it)


def own_reply(t, iid, n, at):
    """Thread entry `n` of an item, if it is an owner reply no agent has read
    yet: the item is `unread` and no agent entry follows it. `at` must match,
    so a thread that changed meanwhile is never edited in the wrong place."""
    it = find(t, iid)
    thread = it.get("thread") or []
    if not (isinstance(n, int) and 0 <= n < len(thread)) or thread[n].get("at") != at or thread[n].get("by") != "owner":
        raise Refused("That reply is not there any more; reload and try again.")
    if not it.get("unread") or any(m.get("by") != "owner" and not is_mark(m) for m in thread[n + 1:]):
        raise Refused("An agent has already read that reply. Send a new one instead.")
    return it, thread


def edit_reply(t, iid, n, at, text):
    it, thread = own_reply(t, iid, n, at)
    if not text.strip():
        raise Refused("A reply needs some text; delete it instead.")
    thread[n]["text"] = text.strip()
    touch(it)


def delete_reply(t, iid, n, at):
    """Delete an unread reply. When nothing of the owner's is left unseen (an
    item of theirs still `fresh` always is), the item is no longer `unread`,
    so a question it had answered needs them again."""
    it, thread = own_reply(t, iid, n, at)
    del thread[n]
    last_agent = max((k for k, m in enumerate(thread) if m.get("by") != "owner" and not is_mark(m)), default=-1)
    if not it.get("fresh") and not any(m.get("by") == "owner" for m in thread[last_agent + 1:]):
        it.pop("unread", None)
    touch(it)


def reopen(t, iid, reason=""):
    """A closed item back to `todo`, the owner's reason in its thread."""
    it = find(t, iid)
    if it["status"] not in CLOSED:
        raise Refused(f"'{iid}' is not closed.")
    if not reason.strip() and it.get("for") != "me":
        raise Refused("Say why it is reopened, so the agent knows what is still wrong.")
    it["status"] = "todo"
    if reason.strip():
        reply(t, iid, reason)
    touch(it)


def edit_tracker(t, title=None, summary=None):
    """The project's name (`title`), and what the project is (`summary`)."""
    if title is not None:
        if not title.strip():
            raise Refused("A tracker needs a title.")
        t["title"] = " ".join(title.split())
    if summary is not None:
        if not summary.strip():
            raise Refused("A tracker needs a description: what the project is.")
        t["summary"] = " ".join(summary.split())


def stamp(t):
    """Date every item that closed, for the archive's order, and forget the
    date of one that reopened. An agent closing by hand leaves only `updated`:
    a past date is taken as it is, today's gets the time."""
    today = date.today().isoformat()
    for it in t["items"]:
        if it["status"] not in CLOSED:
            it.pop("closed", None)
        elif not it.get("closed"):
            it["closed"] = it["updated"] if it.get("updated") not in (None, "", today) else now_iso()


def finish(path, t, by="agent"):
    """Write a valid tracker and its page; the card's changes are `by` whoever made them."""
    stamp(t)
    mark_card(t, by)
    t["schema"] = SCHEMA
    save(path, t)
    return write_page(path, t)


def act(path, action, *args, **kwargs):
    """Apply one owner action to the tracker at `path`, reading it fresh, and
    write it and its page back. Refuses rather than write over a file that is
    unreadable or invalid (an agent may be halfway through an edit)."""
    try:
        t = load(path)
    except (OSError, ValueError) as e:
        raise Refused(f"{path} cannot be read right now ({e}).")
    if problems(t):
        raise Refused(f"{path} is not valid right now: {problems(t)[0]}")
    result = action(t, *args, **kwargs)
    issues = problems(t)
    if issues:
        raise Refused(issues[0])
    finish(path, t, "owner")
    return result


def add_replies(t, replies, at=None):
    """Append each reply to its item's thread as an owner entry; a reply to
    "new" becomes a new item. A reply already in the thread word for word (for
    a new item: among the owner's unseen items) is skipped, so pasting the
    same text twice is harmless. A reply answers the item's question, so it no
    longer needs the owner; its status does not move, except that a reply on a
    closed item reopens it, and deciding what the reply means is the agent's job. Returns (added [(id, text)], unknown ids)."""
    by_id = {i["id"]: i for i in t["items"]}
    added, unknown = [], []
    for iid, text in replies:
        if iid == NEW:
            if not any(even(said(i)) == even(text) for i in t["items"] if i.get("fresh")):
                added.append((add(t, text)["id"], text))
            continue
        item = by_id.get(iid)
        if item is None:
            unknown.append(iid)
            continue
        thread = item.setdefault("thread", [])
        if any(m.get("by") == "owner" and m.get("text", "").strip() == text for m in thread):
            continue
        thread.append({"by": "owner", "at": at or now_iso(), "text": text})
        reopen_on_reply(item)
        mark_unread(item)
        item["updated"] = date.today().isoformat()
        added.append((iid, text))
    return added, unknown


# ---------------------------------------------------------------- brief, show

def clip(text, n=BRIEF_TEXT):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def brief(t, source):
    """What an agent needs at the start of a session, in a few lines whatever
    the tracker's size: what the owner added or said, what waits on them,
    what is in progress and what comes next. `show` gives an item in full."""
    items = t["items"]
    mine = [i for i in items if i.get("for") == "me" and i["status"] not in CLOSED and not pending(i)]
    agents = [i for i in items if i.get("for") != "me"]
    new = [i for i in items if pending(i)]
    lists = [
        ("From the owner, not yet seen", new, 10,
         lambda i: "new: " + clip(said(i)) if i.get("fresh") or not talk(i)
         else clip(i["title"], 40) + f" · {talk(i)[-1]['by']}: " + clip(talk(i)[-1].get("text") or talk(i)[-1].get("ask") or "", 50)),
        ("Waiting on the owner", [i for i in agents if needs_you(i)], BRIEF_LIST,
         lambda i: clip(ask(i) or i["title"]) + (f" · {FORM_NOTE[ask_form(i)]}" if ask_form(i) in FORM_NOTE else "")),
        ("Next to do", [i for i in agents if i["status"] == "todo" and not pending(i) and not needs_you(i)], BRIEF_LIST,
         lambda i: clip(i["title"]) + (" · blocked by " + ", ".join(i["blocked_by"]) if i.get("blocked_by") else "")),
        ("In progress", [i for i in agents if i["status"] == "doing" and not pending(i) and not needs_you(i)], BRIEF_LIST,
         lambda i: clip(i["title"])),
    ]
    count = lambda s: sum(1 for i in agents if i["status"] == s)
    waiting = sum(1 for i in agents if needs_you(i))
    tally = [f"drafts {count('draft')} (not yet for you)"] if count("draft") else []
    tally += [f"needs the owner {waiting}"] if waiting else []
    tally += [f"{STATUS_LABEL[s].lower()} {count(s)}" for s in ("todo", "doing") if count(s)]
    tally += [f"archive {count('done') + count('dropped')}"] if count("done") + count("dropped") else []
    tally += [f"owner's own to-dos {len(mine)}"] if mine else []
    lines = [f"{t['title']} ({source}): " + (", ".join(tally) or "empty")]
    for head, rows, cap, fmt in lists:
        if not rows:
            continue
        lines.append(f"{head}:")
        lines += [f"  [{i['id']}] {fmt(i)}" for i in rows[:cap]]
        if len(rows) > cap:
            lines.append(f"  … and {len(rows) - cap} more")
    if new:
        lines.append(f"Read one in full: tracker.py show {source} <id>")
    return "\n".join(lines) + "\n"


def survey(t, source):
    """Every to-do and item in progress, in the list's order, with the first
    lines of what it says: what an agent reads before working any of them, so
    each item is worked knowing the others. Drafts are left out: they are not
    for an agent, and may never be done. `show` gives an item in full."""
    rows = [i for i in t["items"] if i["status"] in ("todo", "doing")]
    lines = [f"{t['title']} ({source}): {len(rows)} to do or in progress" + ("" if rows else ", nothing to survey")]
    for i in rows:
        tags = [STATUS_LABEL[i["status"]].lower(), i.get("kind", "task")]
        tags += ["owner's own to-do"] if i.get("for") == "me" else []
        tags += ["needs the owner"] if needs_you(i) else []
        tags += ["from the owner, not yet seen"] if pending(i) else []
        tags += ["blocked by " + ", ".join(i["blocked_by"])] if i.get("blocked_by") else []
        tags += ["plan doc " + i["doc"]] if i.get("doc") else []
        lines.append(f"[{i['id']}] {i['title']} · " + ", ".join(tags))
        for field in ("context", "plan", "notes"):
            if i.get(field):
                lines.append(f"  {field}: " + clip(i[field], SURVEY_TEXT))
        said_ = talk(i)
        if said_:
            last = said_[-1]
            what = (last.get("label") + ", " if last.get("label") else "") + ("asks" if last.get("ask") else "")
            lines.append(f"  last, {last['by']}{' (' + what.strip(', ') + ')' if what else ''}: "
                         + clip(last.get("ask") or last.get("text") or "", SURVEY_TEXT))
    return "\n".join(lines) + "\n"


def show(t, iid):
    return json.dumps(find(t, iid), indent=2, ensure_ascii=False) + "\n"


def found_trackers(root="."):
    """The tracker of the repository at `root`, as a list: a project has one,
    `TRACKER.json`, or none yet."""
    path = Path(root) / "TRACKER.json"
    return [path] if path.is_file() else []


# ---------------------------------------------------------------- new

def new_tracker(title, summary=""):
    return {"schema": SCHEMA, "title": title, "summary": summary, "items": []}


def name_of(folder):
    """A project's name from its folder: "compass-charts" is "Compass Charts"."""
    words = re.split(r"[\s_\-.]+", Path(folder).resolve().name.strip("_"))
    return " ".join(w[:1].upper() + w[1:] for w in words if w)[:MAX_TITLE] or "Project"


def about_of(folder):
    """What a project is, from the first paragraph of prose in its README,
    cut to a sentence or two; '' when there is none."""
    f = Path(folder) / "README.md"
    try:
        text = f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)       # front matter
    text = re.sub(r"^(```|~~~).*?^\1[^\n]*$", "", text, flags=re.S | re.M)   # code
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para or para[0] in "#|<![>-*+=" and not re.match(r"^\*\w", para) or re.match(r"^\d+\.\s", para):
            continue
        para = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", para)          # [text](link) is its text
        para = re.sub(r"(?<!\w)_(\S[^_]*?)_(?!\w)", r"\1", re.sub(r"\*+|`+", "", " ".join(para.split()))).strip()   # emphasis, code
        if len(para) <= MAX_SUMMARY:
            return para
        cut = [m.end() for m in re.finditer(r"[.!?](?=\s)", para) if m.end() <= MAX_SUMMARY]
        return para[:cut[-1]] if cut else para[:MAX_SUMMARY - 1].rsplit(" ", 1)[0] + "…"
    return ""


# ---------------------------------------------------------------- hook

def hook_brief(path=None):
    """The brief as a session-start hook gives it to Claude Code and Codex:
    JSON context, nothing at all where there is no tracker, and never a
    failure that would stop the session."""
    paths = [Path(path)] if path else found_trackers()
    if not paths:
        return 0
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            for p in paths:
                main(["brief", str(p)])
    except (Exception, SystemExit) as e:
        out.write(f"{paths[0]} could not be read: {e}\n")
    text = "The tracker's brief (from the session-start hook):\n" + out.getvalue()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


# ---------------------------------------------------------------- cli

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("new");    a.add_argument("path"); a.add_argument("--title"); a.add_argument("--summary")
    a = sub.add_parser("check");  a.add_argument("path")
    a = sub.add_parser("build");  a.add_argument("path")
    a = sub.add_parser("brief");  a.add_argument("path", nargs="?")
    a.add_argument("--hook", action="store_true", help="as a session-start hook: JSON context, silent with no tracker")
    a = sub.add_parser("survey"); a.add_argument("path")
    a = sub.add_parser("show");   a.add_argument("path"); a.add_argument("id")
    a = sub.add_parser("render"); a.add_argument("path"); a.add_argument("--status")
    a = sub.add_parser("reply");  a.add_argument("path"); a.add_argument("id", nargs="?"); a.add_argument("text", nargs="?")
    a.add_argument("--from", dest="source")
    args = p.parse_args(argv)

    if args.cmd == "new":
        if Path(args.path).exists():
            print(f"{args.path} already exists; not overwriting it.", file=sys.stderr)
            return 1
        folder = Path(args.path).resolve().parent
        t = new_tracker(args.title or name_of(folder), args.summary or about_of(folder))
        if not t["summary"]:
            print("No README to describe the project from: give --summary, what the project is.", file=sys.stderr)
            return 1
        save(args.path, t)
        print(f"Created {args.path} and {write_page(args.path, t)}.")
        return 0

    if args.cmd == "brief" and args.hook:
        return hook_brief(args.path)

    if args.cmd == "brief" and not args.path:
        paths = found_trackers()
        if not paths:
            print("No TRACKER.json here.")
            return 0
        return max(main(["brief", str(p)]) for p in paths)

    t = load(args.path)
    issues = problems(t)
    if args.cmd in ("check", "build") and not issues:
        issues = doc_problems(t, args.path) + plans_rewritten(t)
    if args.cmd == "check" or issues:
        for msg in issues:
            print(f"- {msg}", file=sys.stderr)
        if issues:
            print(f"{args.path}: {len(issues)} problem(s).", file=sys.stderr)
            return 1
        print(f"{args.path}: valid, {len(t['items'])} items.")
        return 0

    if args.cmd == "build":
        print(f"{args.path}: valid, {len(t['items'])} items. Wrote {finish(args.path, t)}.")
        return 0
    if args.cmd == "render":
        sys.stdout.write(render(t, args.status))
        return 0
    if args.cmd == "brief":
        sys.stdout.write(brief(t, args.path))
        rebuilt = refresh_page(args.path, t)
        if rebuilt:
            print(f"(Rebuilt {rebuilt}: it was out of date. Commit it with your work.)")
        return 0
    if args.cmd == "survey":
        sys.stdout.write(survey(t, args.path))
        return 0
    if args.cmd == "show":
        try:
            sys.stdout.write(show(t, args.id))
        except Refused as e:
            print(e, file=sys.stderr)
            return 1
        return 0
    if args.cmd == "reply":
        if args.source:
            text = sys.stdin.read() if args.source == "-" else Path(args.source).read_text(encoding="utf-8")
            replies = parse_replies(text)
        elif args.id and args.text and args.text.strip():
            replies = [(args.id, args.text.strip())]
        else:
            print("Give an item id and the reply, or --from a file of copied replies.", file=sys.stderr)
            return 2
        added, unknown = add_replies(t, replies)
        for iid in unknown:
            print(f"No item '{iid}': reply not added.", file=sys.stderr)
        if added:
            finish(args.path, t)
        for iid, text in added:
            print(f"{iid}: {text}")
        if not added:
            print("No new replies.")
        return 1 if unknown else 0
    return 2

if __name__ == "__main__":
    sys.exit(main())
