"""Tests for tracker.py. Standard library only:

    python3 -m unittest discover -s skills/tracker/scripts
"""
import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import tracker


def sample():
    t = tracker.new_tracker("Demo · Plan", "What is planned for the demo. Long-lived.")
    t["items"] = [
        {"id": "T1", "title": "Fix the thing", "status": "todo"},
        {"id": "T2", "title": "Pick a colour", "status": "todo",
         "kind": "decision", "thread": [{"by": "agent", "at": "2026-10-04T09:00:00+00:00", "ask": "Blue or green?"}]},
        {"id": "T3", "title": "Old idea", "status": "dropped",
         "outcome": "Not worth it: nobody asked."},
    ]
    return t


class Check(unittest.TestCase):
    def test_a_sound_tracker_has_no_problems(self):
        self.assertEqual(tracker.problems(sample()), [])

    def test_title_and_summary_are_required_and_short(self):
        t = sample()
        t["summary"] = ""
        self.assertTrue(any("'summary' is missing" in p for p in tracker.problems(t)))
        t["summary"] = "x" * (tracker.MAX_SUMMARY + 1)
        t["title"] = "x" * (tracker.MAX_TITLE + 1)
        self.assertEqual(len(tracker.problems(t)), 2)

    def test_links_are_web_addresses_or_files_inside_the_project(self):
        t = sample()
        t["links"] = [{"href": "IDEAS.html", "text": "Every test, ranked"}, {"href": "https://example.com/x", "text": "Site"}]
        self.assertEqual(tracker.problems(t), [])
        for bad in ({"href": "../x.html", "text": "Out"}, {"href": "/etc/x", "text": "Out"}, {"href": "a.html", "text": ""}):
            t["links"] = [bad]
            self.assertTrue(any("'links'" in p for p in tracker.problems(t)), bad)

    def test_a_project_is_named_after_its_folder_and_described_by_its_readme(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "compass-charts"
            folder.mkdir()
            self.assertEqual((tracker.name_of(folder), tracker.about_of(folder)), ("Compass Charts", ""))
            (folder / "README.md").write_text("---\ntier: light\n---\n# Compass Charts\n\n```sh\nrun\n```\n\n"
                                              "A free, **local** stand-in for [charts](https://x.y), in `my_app`. "
                                              + "More words here. " * 20 + "\n\nLater.\n")
            about = tracker.about_of(folder)
            self.assertTrue(about.startswith("A free, local stand-in for charts, in my_app. More words here."), about)
            self.assertLessEqual(len(about), tracker.MAX_SUMMARY)
            self.assertTrue(about.endswith("."))

    def test_a_question_may_say_how_it_is_put(self):
        t = sample()
        t["items"][1]["thread"][0]["form"] = "open"
        self.assertEqual(tracker.problems(t), [])
        self.assertEqual(tracker.ask_form(t["items"][1]), "open")
        self.assertIn("Blue or green? · their view before yours", tracker.brief(t, "TRACKER.json"))
        del t["items"][1]["thread"][0]["form"]
        self.assertEqual(tracker.ask_form(t["items"][1]), "approve")
        for bad in ({"by": "agent", "at": "2026-10-04T10:00:00+00:00", "text": "Done.", "form": "why"},
                    {"by": "agent", "at": "2026-10-04T10:00:00+00:00", "ask": "Which?", "form": "maybe"}):
            t["items"][0]["thread"] = [bad]
            self.assertTrue(any("'form'" in p for p in tracker.problems(t)), bad)

    def test_closed_needs_an_outcome(self):
        t = sample()
        t["items"][0]["status"] = "done"
        self.assertIn("T1 is done but has no 'outcome'", " ".join(tracker.problems(t)))

    def test_duplicate_id_and_bad_status_are_caught(self):
        t = sample()
        t["items"].append({"id": "T1", "title": "x", "status": "maybe"})
        msgs = " ".join(tracker.problems(t))
        self.assertIn("the id is used twice", msgs)
        self.assertIn("status must be one of", msgs)

    def test_ids_must_be_safe_in_reply_lines(self):
        t = sample()
        t["items"][0]["id"] = "fix/1"
        self.assertIn("ids may use letters", " ".join(tracker.problems(t)))


COPIED = """/tracker Replies to Demo · Plan (TRACKER.json):

[T2] Green.
The darker one, if there are two.

[T1] Go ahead.
"""


class Mark(unittest.TestCase):
    """What the owner has not read: `mark` moves when an agent changes what a card shows."""

    def test_an_agents_change_moves_the_mark_and_the_owners_reply_or_the_flags_do_not(self):
        it = sample()["items"][1]
        before = tracker.mark(it)
        tracker.reply({"items": [it]}, "T2", "Blue.")
        it["updated"], it["closed"] = "2030-01-01", ""
        self.assertEqual(tracker.mark(it), before)
        it["thread"].append({"by": "agent", "at": "2030-01-01T00:00:00+00:00", "text": "Blue it is."})
        after = tracker.mark(it)
        self.assertNotEqual(after, before)
        it["thread"].append({"by": "agent", "at": "2030-01-01T00:00:01+00:00", "label": "decided", "text": "Blue."})
        self.assertNotIn(tracker.mark(it), (before, after))
        it["plan"] = "Paint it blue."
        planned = tracker.mark(it)
        tracker.mark_card({"items": [it]})
        self.assertEqual(tracker.mark(it), planned, "a plan mark is not news of its own: the plan on the card is")

    def test_an_item_no_agent_has_touched_has_nothing_to_read(self):
        t = sample()
        new = tracker.add(t, "Mine")
        self.assertEqual(tracker.mark(new), "")
        new.pop("fresh")
        self.assertNotEqual(tracker.mark(new), "")

    def test_the_page_carries_each_items_mark(self):
        t = sample()
        page = tracker.build_page(t, "TRACKER.json")
        data = json.loads(page.split('id="tracker-data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["marks"], {i["id"]: tracker.mark(i) for i in t["items"]})


class Snapshot(unittest.TestCase):
    """What a card showed when the owner opened it, so the next change can be shown."""

    def test_it_keeps_what_the_card_shows_and_counts_the_agents_entries(self):
        it = sample()["items"][1]
        it["thread"] = [{"by": "agent", "at": "x", "text": "A"}, {"by": "owner", "at": "y", "text": "B"}]
        it["updated"], it["unread"], it["plan"] = "2030-01-01", True, ""
        s = tracker.snapshot(it)
        self.assertEqual(s["thread"], 1)
        self.assertEqual(s["title"], it["title"])
        self.assertFalse({"updated", "unread", "plan"} & set(s), "dates, flags and empty fields are not shown")

    def test_changes_js_reads_the_same_fields(self):
        js = tracker.CHANGES.read_text(encoding="utf-8")
        fields = re.search(r"const SHOWN = \[(.*?)\];", js, re.S).group(1)
        self.assertEqual(tuple(re.findall(r'"(\w+)"', fields)), tracker.SHOWN)

    def test_the_page_carries_changes_js(self):
        page = tracker.build_page(sample(), "TRACKER.json")
        self.assertIn("window.cardChanges", page)
        self.assertNotIn("__TRACKER_CHANGES__", page)


class Replies(unittest.TestCase):
    def test_parses_what_the_copy_button_produces(self):
        for header in (COPIED, COPIED.replace("/tracker", "Use the tracker skill.", 1)):
            self.assertEqual(tracker.parse_replies(header), [
                ("T2", "Green.\nThe darker one, if there are two."), ("T1", "Go ahead.")])

    def test_a_reply_answers_the_question_and_leaves_the_stage_alone(self):
        t = sample()
        t["items"][1]["status"] = "doing"
        self.assertTrue(tracker.needs_you(t["items"][1]))
        tracker.add_replies(t, [("T2", "Green.")])
        it = t["items"][1]
        self.assertEqual((it["status"], it["thread"][0]["ask"]), ("doing", "Blue or green?"))
        self.assertFalse(tracker.needs_you(it))
        self.assertTrue(tracker.pending(it))
        typed = sample()
        tracker.reply(typed, "T2", "Green.")
        self.assertFalse(tracker.needs_you(typed["items"][1]))

    def test_deleting_the_answer_asks_the_question_again(self):
        t = sample()
        tracker.reply(t, "T2", "Green.")
        tracker.delete_reply(t, "T2", 1, t["items"][1]["thread"][1]["at"])
        self.assertTrue(tracker.needs_you(t["items"][1]))
        self.assertFalse(tracker.pending(t["items"][1]))

    def test_a_follow_up_from_the_agent_needs_the_owner_again(self):
        t = sample()
        tracker.reply(t, "T2", "Which greens are there?")
        it = t["items"][1]
        del it["unread"]                                     # the agent read it, and asks again
        self.assertFalse(tracker.needs_you(it), "the last word is the owner's")
        it["thread"].append({"by": "agent", "at": "2030-01-01T00:00:00+00:00", "text": "Two.", "ask": "Dark or light green?"})
        self.assertTrue(tracker.needs_you(it))

    def test_a_reply_is_appended_once(self):
        t = sample()
        t["items"][1]["thread"] = []                        # nothing asked yet
        added, unknown = tracker.add_replies(t, [("T2", "Green.")], at="2026-10-05T10:00:00+00:00")
        self.assertEqual((added, unknown), ([("T2", "Green.")], []))
        self.assertEqual(t["items"][1]["thread"][-1],
                         {"by": "owner", "at": "2026-10-05T10:00:00+00:00", "text": "Green."})
        # Pasting the same text again changes nothing.
        self.assertEqual(tracker.add_replies(t, [("T2", "Green.")]), ([], []))
        self.assertEqual(len(t["items"][1]["thread"]), 1)

    def test_a_reply_to_new_becomes_a_todo_once(self):
        t = sample()
        text = "Add a dark mode.\nOnly for the settings page."
        added, _ = tracker.add_replies(t, [("new", text), ("new", "Ship it")], at="2026-10-05T10:00:00+00:00")
        self.assertEqual([i for i, _ in added], ["new-1", "new-2"])
        item = t["items"][3]
        self.assertEqual((item["status"], item["title"]), ("todo", "Add a dark mode."))
        # The owner's words are the item itself, flagged unseen, so they can still edit it.
        self.assertEqual((item["context"], item["fresh"]), ("Only for the settings page.", True))
        self.assertEqual(tracker.said(item), "Add a dark mode.\n\nOnly for the settings page.")
        self.assertEqual(tracker.problems(t), [])
        self.assertEqual(tracker.add_replies(t, [("new", text)]), ([], []))   # pasted twice
        self.assertEqual(len(t["items"]), 5)

    def test_new_is_not_an_item_id(self):
        t = sample()
        t["items"][0]["id"] = "new"
        self.assertIn("'new' is reserved", " ".join(tracker.problems(t)))

    def test_replies_for_unknown_items_are_reported(self):
        self.assertEqual(tracker.add_replies(sample(), [("GONE", "hi")]), ([], ["GONE"]))


class Schema2(unittest.TestCase):
    def test_a_schema_1_file_is_still_valid(self):
        t = sample()
        t["schema"] = 1
        self.assertEqual(tracker.problems(t), [])

    def test_new_fields_are_checked(self):
        t = sample()
        t["items"][0].update({"status": "draft", "for": "me", "fresh": True,
                              "blocked_by": ["T2", "takamagahara/php-shared"]})
        self.assertEqual(tracker.problems(t), [])
        t["items"][0].update({"for": "someone", "fresh": "yes", "blocked_by": ["T9"]})
        msgs = " ".join(tracker.problems(t))
        self.assertIn("'for' must be agent or me", msgs)
        self.assertIn("'fresh' must be true or false", msgs)
        self.assertIn("blocked by 'T9', which is not an item here", msgs)

    def test_an_item_no_longer_grows_into_a_tracker_of_its_own(self):
        t = sample()
        t["items"][0]["spawned"] = "trackers/x.json"
        self.assertTrue(any("a project has one tracker" in m for m in tracker.problems(t)))
        t["items"][0]["spawned"] = ""
        self.assertNotIn("spawned", tracker.up_to_date(t)["items"][0])
        self.assertEqual(tracker.problems(t), [])


class Order(unittest.TestCase):
    def test_a_file_with_sections_becomes_one_list_in_their_order(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            old = sample()
            old.update(schema=2, groups=[{"id": "now", "title": "Now"}, {"id": "later", "title": "Later"}])
            old["items"] = [dict(old["items"][2], group="later"), dict(old["items"][0], group="now"), dict(old["items"][1], group="now")]
            path.write_text(json.dumps(old))
            t = tracker.load(path)
            self.assertEqual([i["id"] for i in t["items"]], ["T1", "T2", "T3"])
            self.assertNotIn("groups", t)
            self.assertNotIn("group", t["items"][0])
            self.assertEqual(tracker.problems(t), [])
            tracker.act(path, tracker.reply, "T1", "Hi")
            self.assertNotIn("groups", json.loads(path.read_text()))

    def test_sections_left_in_a_new_file_are_flattened_not_kept(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            t = sample()
            t["items"][0]["group"] = "now"                     # an agent's habit, with no sections at all
            path.write_text(json.dumps(t))
            self.assertEqual(tracker.main(["build", str(path)]), 0)
            self.assertNotIn("group", path.read_text())

    def test_a_new_tracker_has_only_what_a_tracker_needs(self):
        self.assertEqual(sorted(tracker.new_tracker("Demo · Plan", "What. Long-lived.")), ["items", "schema", "summary", "title"])

    def test_needs_you_is_a_tag_on_to_dos_and_work_in_progress_only(self):
        ask = {"title": "x", "thread": [{"by": "agent", "at": "x", "ask": "Yes?"}]}
        for status, needs in [("draft", False), ("todo", True), ("doing", True), ("done", False), ("dropped", False)]:
            self.assertEqual(tracker.needs_you(dict(ask, status=status)), needs, status)
        self.assertTrue(tracker.needs_you({"title": "x", "status": "todo", "for": "me"}))
        self.assertFalse(tracker.needs_you({"title": "x", "status": "draft", "for": "me"}))
        self.assertFalse(tracker.needs_you({"title": "x", "status": "doing"}))   # progress notes ask nothing

    def test_a_status_waiting_becomes_a_to_do_that_needs_the_owner(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            t = sample()
            t["items"][1]["status"] = "waiting"                 # an older file, or an agent's habit
            path.write_text(json.dumps(t))
            it = tracker.load(path)["items"][1]
            self.assertEqual(it["status"], "todo")
            self.assertTrue(tracker.needs_you(it))

    def test_stages_always_read_draft_to_do_in_progress_then_the_archive(self):
        self.assertEqual([tracker.STATUS_LABEL[s] for s in tracker.STATUSES],
                         ["Draft", "To do", "In progress", "Done", "Not doing"])
        t = sample()
        t["items"] += [{"id": "D", "title": "An idea", "status": "doing"}, {"id": "A", "title": "A thought", "status": "draft"},
                       {"id": "O", "title": "Late", "status": "done", "outcome": "x", "closed": "2026-11-02"},
                       {"id": "N", "title": "Later", "status": "done", "outcome": "x", "closed": "2026-11-03"}]
        text = tracker.render(t)
        heads = [l[3:] for l in text.splitlines() if l.startswith("## ")]
        self.assertEqual(heads, ["Draft", "To do", "In progress", "Done", "Not doing"])
        self.assertIn("**T2** Pick a colour (needs you)", text)
        self.assertIn("Needs you: 1 · Draft: 1", text)
        self.assertLess(text.index("**N**"), text.index("**O**"))     # the archive: newest first

    def test_the_brief_keeps_that_order_too(self):
        t = sample()
        t["items"] += [{"id": "D", "title": "Started", "status": "doing"}, {"id": "A", "title": "A thought", "status": "draft"}]
        text = tracker.brief(t, "TRACKER.json")
        self.assertIn("drafts 1 (not yet for you), needs the owner 1, to do 2, in progress 1, archive 1", text)
        self.assertLess(text.index("Waiting on the owner"), text.index("Next to do"))
        self.assertLess(text.index("Next to do"), text.index("In progress:"))
        self.assertEqual(text.count("Pick a colour") + text.count("Blue or green?"), 1)   # not also next to do


class OwnerActions(unittest.TestCase):
    def test_add_makes_a_fresh_draft_or_todo_the_owner_can_still_edit(self):
        t = sample()
        d = tracker.add(t, "Try a sidebar\nMaybe on the left.", status="draft")
        m = tracker.add(t, "Renew the domain", for_me=True)
        self.assertEqual((d["id"], d["status"], d["title"], d["fresh"]), ("new-1", "draft", "Try a sidebar", True))
        self.assertEqual((m["id"], m["for"]), ("new-2", "me"))
        self.assertEqual(tracker.edit(t, "new-1", "Try a top bar"), "edited")
        self.assertEqual((d["title"], d["context"]), ("Try a top bar", ""))
        self.assertEqual(tracker.problems(t), [])
        with self.assertRaises(tracker.Refused):
            tracker.add(t, "x", status="doing")
        with self.assertRaises(tracker.Refused):
            tracker.add(t, "   ")

    def test_the_owner_s_text_is_split_into_title_and_context_with_nothing_said_twice(self):
        words = tracker.owner_words
        self.assertEqual(words("Renew the domain"), ("Renew the domain", ""))
        self.assertEqual(words("Try a sidebar\n\n- left\n- right"), ("Try a sidebar", "- left\n- right"))
        long = "The export breaks on large files, e.g. the yearly one. It stops at 10 MB and the page shows nothing at all, not even an error."
        self.assertEqual(words(long), ("The export breaks on large files, e.g. the yearly one.",
                                       "It stops at 10 MB and the page shows nothing at all, not even an error."))
        self.assertEqual(words(long + "\nSee the log."), ("The export breaks on large files, e.g. the yearly one.",
                                                         "It stops at 10 MB and the page shows nothing at all, not even an error.\nSee the log."))
        # No sentence short enough: the title is cut at a word, and the context keeps every word.
        run_on = "When I open the reports page on my phone the table runs off the screen and I cannot scroll it sideways"
        title, context = words(run_on)
        self.assertTrue(title.endswith("…") and len(title) <= tracker.MAX_NEW_TITLE and run_on.startswith(title[:-1]))
        self.assertEqual(context, run_on)
        for text in ("Renew the domain", "Try a sidebar\n\n- left\n- right", long, long + "\nSee the log.", run_on):
            t, c = words(text)
            self.assertEqual(tracker.even(tracker.said({"title": t, "context": c})), tracker.even(text))
        # Items added before the split hold the first line in their context too.
        self.assertEqual(tracker.said({"title": "Fix it", "context": "Fix it\nSoon"}), "Fix it\nSoon")

    def test_a_long_new_item_pasted_twice_is_added_once(self):
        t = sample()
        text = "The export breaks on large files. It stops at 10 MB and the page shows nothing at all, not even an error."
        self.assertEqual(len(tracker.add_replies(t, [("new", text)])[0]), 1)
        self.assertEqual(tracker.add_replies(t, [("new", text)]), ([], []))

    def test_once_an_agent_has_worked_on_it_an_edit_becomes_a_reply_and_delete_is_refused(self):
        t = sample()
        self.assertEqual(tracker.edit(t, "T1", "Fix it before Friday"), "replied")
        self.assertEqual(t["items"][0]["title"], "Fix the thing")
        self.assertEqual(t["items"][0]["thread"][-1]["text"], "Fix it before Friday")
        with self.assertRaises(tracker.Refused):
            tracker.delete(t, "T1")
        tracker.add(t, "Scratch that")
        tracker.delete(t, "new-1")
        self.assertNotIn("new-1", [i["id"] for i in t["items"]])

    def test_promote_turns_a_draft_into_a_todo_only(self):
        t = sample()
        tracker.add(t, "Idea", status="draft")
        tracker.promote(t, "new-1")
        self.assertEqual(t["items"][-1]["status"], "todo")
        with self.assertRaises(tracker.Refused):
            tracker.promote(t, "new-1")

    def test_demote_turns_a_todo_back_into_a_draft_only(self):
        t = sample()
        tracker.add(t, "Idea")
        tracker.demote(t, "new-1")
        self.assertEqual(t["items"][-1]["status"], "draft")
        self.assertFalse(tracker.pending(t["items"][-1]))
        with self.assertRaises(tracker.Refused):
            tracker.demote(t, "T3")

    def test_move_puts_an_item_before_another_or_last(self):
        t = sample()
        tracker.move(t, "T2", before="T1")
        self.assertEqual([i["id"] for i in t["items"]], ["T2", "T1", "T3"])
        tracker.move(t, "T2")
        self.assertEqual([i["id"] for i in t["items"]], ["T1", "T3", "T2"])

    def test_a_move_that_no_longer_applies_is_refused_and_changes_nothing(self):
        t = sample()
        before = json.dumps(t)
        for args in [("T1", "GONE"), ("GONE", None)]:
            with self.assertRaises(tracker.Refused):
                tracker.move(t, *args)
        self.assertEqual(json.dumps(t), before)

    def test_a_typed_reply_is_never_skipped_as_a_duplicate(self):
        t = sample()
        t["items"][1]["thread"] = []                        # nothing asked yet
        tracker.reply(t, "T2", "Yes.")
        tracker.reply(t, "T2", "Yes.")
        self.assertEqual([m["text"] for m in t["items"][1]["thread"]], ["Yes.", "Yes."])
        with self.assertRaises(tracker.Refused):
            tracker.reply(t, "GONE", "Hi")

    def test_a_reply_on_a_closed_item_reopens_it_typed_or_pasted(self):
        for how in ("typed", "pasted"):
            t = sample(); it = t["items"][0]; it["status"] = "done"; it["outcome"] = "Shipped."
            if how == "typed":
                tracker.reply(t, it["id"], "Still broken on Safari.")
            else:
                tracker.add_replies(t, [(it["id"], "Still broken on Safari.")])
            self.assertEqual(it["status"], "todo", how)
            self.assertTrue(it["unread"], how)
            self.assertEqual(it["thread"][-1]["text"], "Still broken on Safari.", how)

    def test_reopen_needs_a_reason_and_puts_it_in_the_thread(self):
        t = sample()
        with self.assertRaises(tracker.Refused):
            tracker.reopen(t, "T3")
        tracker.reopen(t, "T3", "Someone asked after all.")
        self.assertEqual(t["items"][2]["status"], "todo")
        self.assertEqual(t["items"][2]["thread"][-1]["text"], "Someone asked after all.")
        with self.assertRaises(tracker.Refused):
            tracker.reopen(t, "T1", "It is open.")

    def test_the_owner_archives_any_open_item_as_done_or_not_doing(self):
        t = sample()
        tracker.add(t, "Renew the domain", for_me=True)
        tracker.archive(t, "new-1")
        tracker.reply(t, "T2", "Forget it.")
        tracker.archive(t, "T2", "dropped", "Nobody will see the difference.")
        tracker.archive(t, "T1", "dropped")
        by_id = {i["id"]: i for i in t["items"]}
        self.assertEqual(by_id["new-1"]["status"], "done")
        self.assertEqual((by_id["T2"]["status"], by_id["T2"]["outcome"]), ("dropped", "Nobody will see the difference."))
        self.assertFalse(tracker.pending(by_id["T2"]))         # nothing is left for an agent to read
        self.assertEqual(tracker.problems(t), [])              # the outcome a closed item needs is there
        with self.assertRaises(tracker.Refused):
            tracker.archive(t, "T1")
        with self.assertRaises(tracker.Refused):
            tracker.archive(sample(), "T1", "maybe")

    def test_archiving_keeps_the_progress_an_item_already_records(self):
        t = sample()
        t["items"][0].update(status="doing", outcome="Half of it is in.")
        tracker.archive(t, "T1")
        self.assertEqual(t["items"][0]["outcome"], "Half of it is in.")

    def test_everything_that_closes_is_dated_and_a_reopened_item_forgets_it(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            t = sample()
            t["items"][2]["updated"] = "2026-10-05"           # closed by an agent, by hand, long ago
            tracker.save(path, t)
            tracker.act(path, tracker.archive, "T1")
            t = tracker.load(path)
            self.assertEqual(t["items"][2]["closed"], "2026-10-05")
            self.assertIn("T", t["items"][0]["closed"])        # today: to the second, so it sorts newest
            self.assertEqual(sorted(t["items"], key=tracker.closed_at, reverse=True)[0]["id"], "T1")
            tracker.act(path, tracker.reopen, "T1", "Not quite.")
            self.assertNotIn("closed", tracker.load(path)["items"][0])

    def test_a_reply_no_agent_has_read_can_be_edited_or_deleted(self):
        t = sample()
        t["items"][1]["thread"] = []                        # nothing asked yet
        tracker.reply(t, "T2", "Blue.")
        tracker.reply(t, "T2", "No, wait.")
        first, second = t["items"][1]["thread"]
        tracker.edit_reply(t, "T2", 0, first["at"], "Green.")
        tracker.delete_reply(t, "T2", 1, second["at"])
        self.assertEqual([m["text"] for m in t["items"][1]["thread"]], ["Green."])
        with self.assertRaises(tracker.Refused):          # the thread changed under it
            tracker.edit_reply(t, "T2", 1, second["at"], "x")
        tracker.delete_reply(t, "T2", 0, first["at"])
        self.assertFalse(tracker.pending(t["items"][1]))    # nothing unseen is left

    def test_a_reply_the_agent_has_read_or_answered_stays(self):
        t = sample()
        t["items"][1]["thread"] = []                        # nothing asked yet
        tracker.reply(t, "T2", "Blue.")
        at = t["items"][1]["thread"][0]["at"]
        t["items"][1]["thread"].append({"by": "agent", "at": at, "text": "Blue it is."})
        with self.assertRaises(tracker.Refused):
            tracker.delete_reply(t, "T2", 0, at)
        t["items"][1]["thread"].pop()
        del t["items"][1]["unread"]                         # read, not answered
        with self.assertRaises(tracker.Refused):
            tracker.edit_reply(t, "T2", 0, at, "Green.")

    def test_the_owner_rewrites_the_title_and_the_summary(self):
        t = sample()
        tracker.edit_tracker(t, title="Demo  · Launch", summary="What the demo needs.\nLong-lived.")
        self.assertEqual((t["title"], t["summary"]), ("Demo · Launch", "What the demo needs. Long-lived."))
        for bad in ({"title": " "}, {"summary": " "}):
            with self.assertRaises(tracker.Refused):
                tracker.edit_tracker(t, **bad)

    def test_a_title_past_the_limit_is_refused_and_the_file_keeps_its_own(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            tracker.save(path, sample())
            with self.assertRaises(tracker.Refused):
                tracker.act(path, tracker.edit_tracker, title="x" * (tracker.MAX_TITLE + 1))
            self.assertEqual(tracker.load(path)["title"], "Demo · Plan")

    def test_act_writes_the_file_and_its_page_atomically_and_upgrades_the_schema(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            t = sample()
            t["schema"] = 1
            tracker.save(path, t)
            item = tracker.act(path, tracker.add, "From the hub", status="draft")
            saved = tracker.load(path)
            self.assertEqual((saved["schema"], saved["items"][-1]["id"]), (tracker.SCHEMA, item["id"]))
            self.assertIn("From the hub", (Path(d) / "TRACKER.html").read_text())
            self.assertEqual(sorted(os.listdir(d)), ["TRACKER.html", "TRACKER.json"])   # no temp files left

    def test_act_never_writes_over_a_file_that_is_invalid_or_half_written(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            path.write_text('{"schema": 2, "items": [')
            with self.assertRaises(tracker.Refused):
                tracker.act(path, tracker.add, "x")
            bad = sample()
            bad["items"][1]["status"] = "maybe"
            tracker.save(path, bad)
            with self.assertRaises(tracker.Refused):
                tracker.act(path, tracker.add, "x")
            self.assertEqual(len(tracker.load(path)["items"]), 3)


def big():
    t = sample()
    for n in range(80):
        t["items"].append({"id": f"B{n}", "title": f"Bulk item {n} " + "words " * 30,
                           "status": ("todo", "doing", "done", "todo")[n % 4],
                           "thread": [{"by": "agent", "at": "x", "ask": "Ok?"}], "outcome": "Done."})
    return t


class Brief(unittest.TestCase):
    def test_pending_is_what_the_owner_added_or_said_unread_never_their_drafts_or_own_to_dos(self):
        t = sample()
        tracker.add(t, "New thing")
        tracker.add(t, "Half an idea", status="draft")
        tracker.add(t, "Call the bank", for_me=True)
        tracker.reply(t, "T2", "Green.")
        self.assertEqual([i["id"] for i in t["items"] if tracker.pending(i)], ["T2", "new-1"])
        del t["items"][1]["unread"]          # the agent, once it has processed the reply
        self.assertFalse(tracker.pending(t["items"][1]))
        tracker.promote(t, "new-2")
        self.assertTrue(tracker.pending(t["items"][4]))

    def test_a_reply_on_what_an_agent_left_the_owner_takes_it_off_needs_you_until_read(self):
        t = sample()
        t["items"].append({"id": "exports", "title": "Send one export per account", "status": "todo", "for": "me"})
        it = t["items"][-1]
        self.assertTrue(tracker.needs_you(it))
        tracker.reply(t, "exports", "They are in imports/.")
        self.assertFalse(tracker.needs_you(it))
        self.assertTrue(tracker.pending(it))
        self.assertIn("[exports] Send one export per account · owner: They are in imports/.", tracker.brief(t, "TRACKER.json"))
        self.assertNotIn("owner's own to-dos", tracker.brief(t, "TRACKER.json"))
        tracker.delete_reply(t, "exports", 0, it["thread"][0]["at"])
        self.assertTrue(tracker.needs_you(it))                # nothing said any more: theirs again
        tracker.reply(t, "exports", "Not yet, the bank is slow.")
        del it["unread"]                                      # the agent read it and left it theirs
        self.assertTrue(tracker.needs_you(it))

    def test_a_note_on_the_owners_own_untouched_to_do_is_not_for_an_agent(self):
        t = sample()
        m = tracker.add(t, "Call the bank", for_me=True)
        tracker.reply(t, m["id"], "Tuesday.")
        self.assertFalse(tracker.pending(m))
        self.assertTrue(tracker.needs_you(m))

    def test_replies_processed_before_unread_existed_are_not_pending(self):
        t = sample()
        t["items"][1]["thread"] = [{"by": "owner", "at": "2026-10-05T10:00:00+00:00", "text": "Green."}]
        self.assertFalse(tracker.pending(t["items"][1]))

    def test_brief_stays_short_whatever_the_size_and_leads_with_the_owners_news(self):
        t = big()
        tracker.add(t, "Add an export")
        tracker.add(t, "Not yet", status="draft")
        tracker.reply(t, "T2", "Green.")
        text = tracker.brief(t, "TRACKER.json")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 30)
        self.assertTrue(all(len(l) <= 140 for l in lines))
        self.assertIn("From the owner, not yet seen:", lines[1])
        self.assertIn("[new-1] new: Add an export", text)
        self.assertIn("[T2] Pick a colour · owner: Green.", text)
        self.assertIn("drafts 1 (not yet for you)", lines[0])
        self.assertNotIn("Not yet", text)
        self.assertIn("… and", text)

    def test_survey_shows_every_to_do_and_item_in_progress_in_order_and_never_a_draft_or_the_archive(self):
        t = sample()
        tracker.add(t, "Not yet", status="draft")
        t["items"][0].update(status="doing", context="It breaks " + "often " * 80, plan="Patch it.")
        text = tracker.survey(t, "TRACKER.json")
        self.assertIn("2 to do or in progress", text.splitlines()[0])
        self.assertLess(text.index("[T1] Fix the thing · in progress, task"), text.index("[T2] Pick a colour · to do, decision, needs the owner"))
        self.assertIn("  plan: Patch it.", text)
        self.assertIn("  last, agent (asks): Blue or green?", text)
        self.assertTrue(all(len(l) <= tracker.SURVEY_TEXT + 20 for l in text.splitlines()))
        self.assertNotIn("Not yet", text)
        self.assertNotIn("Old idea", text)

    def test_brief_without_a_path_reads_the_tracker_of_the_repository_only(self):
        with tempfile.TemporaryDirectory() as d:
            tracker.save(Path(d) / "TRACKER.json", sample())
            (Path(d) / "trackers").mkdir()
            effort = sample()
            effort["title"] = "Demo · Review"
            tracker.save(Path(d) / "trackers" / "review.json", effort)
            out, cwd = io.StringIO(), os.getcwd()
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(out):
                    self.assertEqual(tracker.main(["brief"]), 0)
            finally:
                os.chdir(cwd)
            self.assertIn("Demo · Plan (TRACKER.json)", out.getvalue())
            self.assertNotIn("Review", out.getvalue())

    def test_brief_as_a_hook_is_silent_without_a_tracker_and_json_with_one(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(tracker.main(["brief", "--hook"]), 0)
                self.assertEqual(out.getvalue(), "")
                tracker.save(Path(d) / "TRACKER.json", sample())
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(tracker.main(["brief", "--hook"]), 0)
                context = json.loads(out.getvalue())["hookSpecificOutput"]
                self.assertEqual(context["hookEventName"], "SessionStart")
                self.assertIn("Demo · Plan (TRACKER.json)", context["additionalContext"])
                (Path(d) / "TRACKER.json").write_text("{not json")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(tracker.main(["brief", "--hook"]), 0)
                self.assertIn("could not be read", json.loads(out.getvalue())["hookSpecificOutput"]["additionalContext"])
            finally:
                os.chdir(cwd)

    def test_brief_rebuilds_a_missing_or_stale_page_and_leaves_a_current_one(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "TRACKER.json"
            tracker.save(path, sample())
            (Path(d) / "TRACKER.html").write_text("<p>an older template</p>")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                tracker.main(["brief", str(path)])
            self.assertIn("Rebuilt", out.getvalue())
            self.assertEqual((Path(d) / "TRACKER.html").read_text(), tracker.build_page(sample(), "TRACKER.json"))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                tracker.main(["brief", str(path)])
            self.assertNotIn("Rebuilt", out.getvalue())

    def test_show_prints_one_item_in_full(self):
        self.assertEqual(json.loads(tracker.show(sample(), "T2"))["thread"][0]["ask"], "Blue or green?")
        with self.assertRaises(tracker.Refused):
            tracker.show(sample(), "GONE")


class RenderFields(unittest.TestCase):
    def test_a_field_of_several_lines_stays_under_its_item(self):
        t = sample()
        t["items"][2]["outcome"] = "Not worth it:\n\n- nobody asked\n- it costs a day"
        out = tracker.render(t)
        self.assertIn("  - Not doing: Not worth it:\n\n    - nobody asked\n    - it costs a day\n", out)


class Page(unittest.TestCase):
    def test_the_page_embeds_the_tracker_safely_and_deterministically(self):
        t = sample()
        t["items"][0]["context"] = "Ends with </script><!-- here"
        page = tracker.build_page(t, "TRACKER.json")
        self.assertIn("<title>Demo · Plan</title>", page)
        self.assertNotIn("</script><!--", page)
        data = page.split('id="tracker-data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(data)["tracker"], t)
        self.assertEqual(page, tracker.build_page(t, "TRACKER.json"))
        self.assertNotIn("https://", page)     # nothing loads from the network
        self.assertIn("window.markdown", page)  # its text is drawn as Markdown, with no file beside it
        self.assertNotIn("__TRACKER_", page)

    def test_the_page_knows_how_far_up_the_projects_root_is_for_an_html_plans_links(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".git").mkdir()
            self.assertEqual(tracker.page_root(Path(d) / "TRACKER.json"), "")
            (Path(d) / "sub").mkdir()
            self.assertEqual(tracker.page_root(Path(d) / "sub/TRACKER.json"), "../")
            data = lambda page: json.loads(page.split('id="tracker-data">', 1)[1].split("</script>", 1)[0])
            self.assertNotIn("root", data(tracker.build_page(sample(), "TRACKER.json")))
            self.assertEqual(data(tracker.build_page(sample(), "sub/TRACKER.json", root="../"))["root"], "../")

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "TRACKER.json")
            new = ["new", path, "--title", "Demo · Plan", "--summary", "What is planned. Long-lived."]
            self.assertEqual(tracker.main(new), 0)
            self.assertEqual(tracker.main(new), 1)   # never overwrites
            self.assertTrue((Path(d) / "TRACKER.html").exists())
            self.assertEqual(tracker.main(["build", path]), 0)
            t = tracker.load(path)
            t["items"].append({"id": "T1", "title": "x", "status": "todo", "question": "Ok?"})
            tracker.save(path, t)
            copied = Path(d) / "copied.txt"
            copied.write_text("Replies to Demo:\n\n[T1] Yes.\n")
            self.assertEqual(tracker.main(["reply", path, "--from", str(copied)]), 0)
            self.assertEqual(tracker.talk(tracker.load(path)["items"][0])[-1]["text"], "Yes.")
            self.assertIn("Yes.", (Path(d) / "TRACKER.html").read_text())


class PlanDocuments(unittest.TestCase):
    def test_a_doc_is_a_markdown_or_html_path_inside_the_project(self):
        for good in ("plans/rates.md", "personal/plans/a b.md", "plans/layout.html"):
            t = sample(); t["items"][0]["doc"] = good
            self.assertEqual(tracker.problems(t), [], good)
        for bad in ("../rates.md", "/etc/rates.md", "plans/../../x.md", "plans/rates.txt", "../x.html", "plans/x.htm", 3):
            t = sample(); t["items"][0]["doc"] = bad
            self.assertTrue(any("'doc'" in p for p in tracker.problems(t)), bad)

    def test_the_page_embeds_each_document_once_and_build_refuses_a_missing_one(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".git").mkdir()
            (Path(d) / "trackers").mkdir()
            path = Path(d) / "trackers" / "rates.json"
            t = sample()
            t["items"][0]["doc"] = t["items"][1]["doc"] = "plans/rates.md"
            tracker.save(path, t)
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(tracker.main(["build", str(path)]), 1)
            self.assertIn("plans/rates.md", err.getvalue())
            (Path(d) / "plans").mkdir()
            (Path(d) / "plans" / "rates.md").write_text("# Rates\n\nThe plan.\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(tracker.main(["build", str(path)]), 0)
            page = (Path(d) / "trackers" / "rates.html").read_text()
            data = json.loads(page.split('id="tracker-data">', 1)[1].split("</script>", 1)[0])
            self.assertEqual(data["docs"], {"plans/rates.md": "# Rates\n\nThe plan.\n"})
            # Editing the document alone makes the page stale, and brief rebuilds it.
            (Path(d) / "plans" / "rates.md").write_text("# Rates\n\nA better plan.\n")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                tracker.main(["brief", str(path)])
            self.assertIn("Rebuilt", out.getvalue())
            self.assertIn("A better plan.", (Path(d) / "trackers" / "rates.html").read_text())

    def test_a_document_is_never_read_from_outside_the_project(self):
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as d:
            (Path(d) / ".git").mkdir()
            (Path(outside) / "secret.md").write_text("secret")
            os.symlink(outside, Path(d) / "plans")
            t = sample(); t["items"][0]["doc"] = "plans/secret.md"
            self.assertEqual(tracker.read_docs(t, Path(d) / "TRACKER.json"), {"plans/secret.md": None})

    def test_render_names_the_document(self):
        t = sample(); t["items"][0]["doc"] = "plans/rates.md"
        self.assertIn("Plan document: plans/rates.md", tracker.render(t))


class Conversation(unittest.TestCase):
    """Schema 5: what was found, the question and what was decided are entries in the conversation."""

    def old_item(self, **kw):
        it = {"id": "Q", "title": "Pick", "status": "todo", "updated": "2026-10-05",
              "thread": [{"by": "owner", "at": "2026-10-01T10:00:00+00:00", "text": "Look into it."}]}
        it.update(kw)
        return it

    def test_an_open_question_moves_last_and_still_needs_the_owner(self):
        it = self.old_item(findings="Two ways.", question="A or B?")
        tracker.into_thread(it)
        self.assertEqual([m.get("label") or m.get("ask") or m["text"] for m in it["thread"]], ["Look into it.", "found", "A or B?"])
        self.assertNotIn("question", it)
        self.assertTrue(tracker.needs_you(it))

    def test_an_answered_question_sits_before_the_answer_and_the_decision_last(self):
        it = self.old_item(findings="Two ways.", question="A or B?", decision="A.", unread=True)
        it["thread"] = [{"by": "agent", "at": "2026-10-02T10:00:00+00:00", "text": "Looked."},
                        {"by": "owner", "at": "2026-10-03T10:00:00+00:00", "text": "A."}]
        tracker.into_thread(it)
        self.assertEqual([m.get("from") or m["text"] for m in it["thread"]], ["Looked.", "findings", "question", "A.", "decision"])
        self.assertEqual(tracker.decided(it), ["A."])
        self.assertFalse(tracker.needs_you(it))

    def test_a_card_read_before_schema_5_is_still_read_after_it(self):
        it = self.old_item(findings="Two ways.", question="A or B?", plan="Try A.")
        before = tracker.mark(dict(it), tracker.SHOWN_V4)
        t = tracker.up_to_date({"items": [it]})
        tracker.mark_card(t)
        self.assertEqual(tracker.mark_v4(it), before)
        self.assertNotEqual(tracker.mark(it), before)
        page = tracker.build_page(dict(sample(), items=[it]), "TRACKER.json")
        data = json.loads(page.split('id="tracker-data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["marks_v4"], {"Q": before})
        it["thread"].append({"by": "agent", "at": "2030-01-01T00:00:00+00:00", "text": "Tried A."})
        self.assertNotEqual(tracker.mark_v4(it), before, "a change after the move is news")

    def test_build_keeps_the_plans_history(self):
        t = sample()
        it = t["items"][0]
        it["plan"] = "First."
        tracker.mark_card(t)
        tracker.mark_card(t)
        it["plan"] = "Second."
        tracker.mark_card(t)
        self.assertEqual([m["plan"] for m in it["thread"] if "plan" in m], ["First.", "Second."])
        self.assertEqual(tracker.talk(it), [])
        self.assertEqual(tracker.problems(t), [])

    def test_a_plan_written_with_a_question_takes_its_time(self):
        t = sample()
        it = t["items"][0]
        it["thread"] = [{"by": "agent", "at": "2030-01-01T10:00:00+00:00", "label": "found", "text": "Two ways.", "ask": "Do A?"}]
        it["plan"] = "Do A."
        tracker.mark_card(t)
        self.assertEqual([("plan" in m, m.get("ask")) for m in it["thread"] if "plan" in m or "ask" in m], [(False, "Do A?"), (True, None)],
                         "the entry stays whole: the page draws the plan between what it found and what it asks")
        self.assertEqual(next(m for m in it["thread"] if "plan" in m)["at"], "2030-01-01T10:00:00+00:00")
        self.assertEqual(tracker.ask(it), "Do A?")
        it["plan"] = "Do A, then B."
        tracker.mark_card(t)
        self.assertTrue(tracker.is_plan_mark(it["thread"][-1]), "a later rewrite, with no new question, comes after")
        self.assertNotEqual(it["thread"][-1]["at"], "2030-01-01T10:00:00+00:00", "and at its own time")
        self.assertEqual(tracker.problems(t), [])

    def test_build_puts_every_change_to_the_card_in_the_conversation(self):
        t = sample()
        it = t["items"][0]
        it.pop("thread", None)
        it["context"] = "Said once."
        tracker.mark_card(t)
        tracker.mark_card(t)
        first = [m for m in it["thread"] if "status" in m or "context" in m]
        self.assertEqual([m.get("status") for m in first if "status" in m], [it["status"]], "the first mark records the card, once")
        it["status"] = "doing"
        it["blocked_by"] = ["T2"]
        tracker.mark_card(t)
        it["status"], it["outcome"] = "done", "Did it."
        it["context"] = "Said better."
        it["blocked_by"] = []
        tracker.mark_card(t)
        self.assertEqual([m["status"] for m in it["thread"] if "status" in m], [first[0]["status"], "doing", "done"])
        self.assertEqual([m["context"] for m in it["thread"] if "context" in m], ["Said once.", "Said better."], "kept whole, to show what changed")
        self.assertEqual([m["blocked_by"] for m in it["thread"] if "blocked_by" in m], ["T2", ""], "emptied is a change too")
        self.assertEqual([m["outcome"] for m in it["thread"] if "outcome" in m], ["Did it."])
        self.assertEqual([k for m in it["thread"][-4:] for k in tracker.MARKS if k in m], ["context", "blocked_by", "status", "outcome"],
                         "one build adds them in the card's order, closing last")
        self.assertEqual(tracker.talk(it), [])
        self.assertEqual(tracker.problems(t), [])
        before = tracker.mark(it)
        tracker.mark_card(t)
        self.assertEqual(tracker.mark(it), before, "marks are not news of their own: the card is")
        self.assertEqual(tracker.snapshot(it)["marks"], sum(1 for m in it["thread"] if tracker.is_mark(m)))

    def test_a_plan_is_not_rewritten_as_its_item_closes(self):
        t = sample()
        it = t["items"][0]
        it["status"], it["plan"] = "doing", "Do A."
        tracker.mark_card(t)
        it["plan"] = "Do A, then B."
        self.assertEqual(tracker.plans_rewritten(t), [], "while it is open, a plan may change")
        it["status"], it["outcome"] = "done", "Did B only."
        self.assertIn("T1 closes with its plan rewritten", " ".join(tracker.plans_rewritten(t)))
        it["plan"] = "Do A."
        self.assertEqual(tracker.plans_rewritten(t), [])
        tracker.mark_card(t)
        it["plan"] = "Do C."
        self.assertEqual(tracker.plans_rewritten(t), [], "only the build that closes it")

    def test_an_agents_entry_is_dated_by_the_file_not_by_the_agent(self):
        day = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
        entries = [{"by": "agent", "text": "No time."}, {"by": "agent", "at": "2026-12-15T13:10:00Z", "text": "A guess."},
                   {"by": "agent", "at": "2026-12-15T11:00:00Z", "text": "Before."}, {"by": "owner", "at": "2026-12-15T13:00:00Z", "text": "Theirs."}]
        t = tracker.date_entries({"items": [{"id": "A", "thread": entries}]}, day.timestamp())
        self.assertEqual([m["at"] for m in t["items"][0]["thread"]],
                         ["2026-12-15T12:00:00+00:00"] * 2 + ["2026-12-15T11:00:00Z", "2026-12-15T13:00:00Z"])

    def test_the_owners_own_words_are_not_marked_while_they_may_rewrite_them(self):
        t = sample()
        new = tracker.add(t, "Mine\n\nThe first words.")
        tracker.mark_card(t)
        tracker.edit(t, new["id"], "Mine\n\nBetter words.")
        tracker.mark_card(t)
        self.assertFalse(any("context" in m or "title" in m for m in new["thread"]))
        new.pop("fresh")
        tracker.mark_card(t)
        self.assertEqual(sum(1 for m in new["thread"] if "context" in m), 1)

    def test_a_change_the_owner_made_is_marked_as_theirs(self):
        t = sample()
        it = t["items"][0]
        tracker.mark_card(t)
        tracker.archive(t, it["id"], "dropped", "Not worth it.")
        tracker.mark_card(t, "owner")
        self.assertEqual([(m["by"], m.get("status") or m.get("outcome")) for m in it["thread"][-2:]], [("owner", "dropped"), ("owner", "Not worth it.")])
        self.assertEqual(tracker.problems(t), [])

    def test_a_card_from_before_schema_6_starts_from_what_it_says_now(self):
        t = sample()
        it = t["items"][0]
        it.update(context="Long ago.", outcome="Some progress.", blocked_by=["T2"])
        it["thread"] = [{"by": "agent", "at": "2030-01-01T00:00:00+00:00", "status": it["status"]},
                        {"by": "agent", "at": "2030-01-01T00:00:00+00:00", "context_sha": "abc"}]
        t["schema"] = 5
        tracker.up_to_date(t)
        base = [m for m in it["thread"] if m.get("base")]
        self.assertEqual({k for m in base for k in tracker.MARKS if k in m}, {"title", "context", "blocked_by", "outcome"})
        self.assertTrue(all(m["at"] == "2030-01-01T00:00:00+00:00" for m in base), "dated with the item's last entry, not today")
        n = len(it["thread"])
        tracker.mark_card(t)
        self.assertEqual(len(it["thread"]), n, "nothing changed since: nothing more to mark")
        tracker.up_to_date(dict(t, schema=6))
        self.assertEqual(len(it["thread"]), n, "a schema 6 file is left as it is")
        fresh = {"id": "N1", "title": "New", "status": "todo", "plan": "Do it."}
        tracker.up_to_date({"schema": 5, "items": [fresh]})
        self.assertNotIn("thread", fresh, "an item added since the last build gets its marks from the build")

    def test_a_reply_that_reopened_an_item_can_still_be_rewritten(self):
        t = sample()
        it = t["items"][2]
        tracker.mark_card(t)
        tracker.reply(t, "T3", "Worth it after all.")
        tracker.mark_card(t)
        self.assertEqual(it["thread"][-1].get("status"), "todo", "the reopening is marked after the reply")
        n = next(k for k, m in enumerate(it["thread"]) if m["by"] == "owner")
        tracker.edit_reply(t, "T3", n, it["thread"][n]["at"], "Worth it.")
        self.assertEqual(it["thread"][n]["text"], "Worth it.")

    def test_notes_and_sessions_are_for_agents(self):
        t = sample()
        it = t["items"][0]
        before = tracker.mark(it)
        it["notes"] = "Tried X: fails on Y. Next: Z."
        self.assertEqual(tracker.mark(it), before, "notes are for agents: never news for the owner")
        self.assertNotIn("notes", tracker.snapshot(it))
        it["thread"] = [{"by": "agent", "at": "x", "label": "did", "text": "Did a step.", "session": "abc"}]
        self.assertEqual(tracker.problems(t), [])
        it["notes"] = ["not text"]
        self.assertIn("'notes' is Markdown", " ".join(tracker.problems(t)))
        it["notes"] = ""
        it["thread"] = [{"by": "owner", "at": "x", "text": "Hi", "session": "abc"}]
        self.assertIn("'session'", " ".join(tracker.problems(t)))

    def test_entries_are_checked(self):
        t = sample()
        bad = [({"by": "owner", "at": "x", "text": "Hi", "ask": "Ok?"}, "'label' and 'ask' are for the agent"),
               ({"by": "agent", "at": "x", "text": "Hi", "label": "maybe"}, "'label' is one of"),
               ({"by": "agent", "at": "x", "ask": "One?\nTwo?"}, "on one line"),
               ({"by": "agent", "at": "x"}, "needs 'text'")]
        for entry, says in bad:
            t["items"][0]["thread"] = [entry]
            self.assertIn(says, " ".join(tracker.problems(t)), entry)
        t["items"][0]["thread"] = []
        t["items"][0]["question"] = "Habit?"
        self.assertIn("not a card part any more", " ".join(tracker.problems(t)))


class Render(unittest.TestCase):
    def test_render_shows_questions_and_outcomes(self):
        md = tracker.render(sample())
        self.assertIn("Question: Blue or green?", md)
        self.assertIn("Not doing: Not worth it: nobody asked.", md)
        self.assertNotIn("Old idea", tracker.render(sample(), status="waiting"))



class Schedules(unittest.TestCase):
    def tracker_with(self, *scheds):
        t = sample()
        t["schedules"] = list(scheds)
        return t

    def test_a_schedule_says_when_and_what(self):
        ok = {"id": "ledger", "title": "Weekly ledger", "every": "week", "on": "sat", "at": "10:00", "command": "uv run ledger.py"}
        self.assertEqual(tracker.problems(self.tracker_with(ok)), [])
        alone = {"id": "review", "title": "Review", "every": "month", "prompt": "/review", "allow": ["Read", "Bash(git commit *)"]}
        self.assertEqual(tracker.problems(self.tracker_with(alone)), [])
        bad = [({"id": "x", "title": "X"}, "'every' or 'dates'"),
               ({"id": "x", "title": "X", "every": "fortnight"}, "'every' is"),
               ({"id": "x", "title": "X", "dates": ["24 Dec"]}, "'dates' is"),
               ({"id": "x", "title": "X", "every": "day", "command": "a", "prompt": "b"}, "not both"),
               ({"id": "x", "title": "X", "every": "day", "auto": True}, "neither"),
               ({"id": "x", "title": "X", "every": "day", "label": "local.x", "command": "a"}, "launchd runs it"),
               ({"id": "x", "title": "X", "every": "day", "command": "a", "allow": ["Read"]}, "'allow' is what its 'prompt'"),
               ({"id": "x", "title": "X", "every": "day", "prompt": "a", "allow": []}, "'allow' is what its 'prompt'"),
               ({"id": "x", "title": "X", "every": "day", "prompt": "a", "allow": ["Read", "Bash(*)"]}, "never every command"),
               ({"id": "x", "title": "X", "every": "day", "item": "nope"}, "not an item"),
               ({"id": "x", "title": "X", "every": "day", "when": "soon"}, "unknown when")]
        for sched, says in bad:
            self.assertIn(says, " ".join(tracker.problems(self.tracker_with(sched))), sched)

    def test_when_it_falls_due(self):
        now = datetime(2026, 12, 13, 17, 0)   # a Sunday
        cases = [({"every": "week", "on": "sat", "at": "10:00", "from": "2026-10-31"}, (12, 12, 10), (12, 19, 10)),
                 ({"every": "weekday", "at": "07:30"}, (12, 11, 7), (12, 14, 7)),
                 ({"every": "month", "on": 20, "at": "18:30"}, (11, 20, 18), (12, 20, 18)),
                 ({"every": "3 hours"}, (12, 13, 15), (12, 13, 18)),
                 ({"dates": ["2026-12-24T22:45", "2027-01-22"]}, None, (12, 24, 22))]
        for s, last, nxt in cases:
            got = tracker.last_due(s, now)
            self.assertEqual(got and (got.month, got.day, got.hour), last, s)
            got = tracker.next_due(s, now)
            self.assertEqual((got.month, got.day, got.hour), nxt, s)
        self.assertIsNone(tracker.next_due({"every": "day", "until": "2026-12-01"}, now), "ended")
        self.assertEqual(tracker.next_due({"every": "month", "on": 31}, datetime(2027, 2, 1)).day, 28, "the 31st of February is its last day")

    def test_one_set_date_is_said_as_it_is(self):
        self.assertEqual(tracker.say_when({"dates": ["2026-12-16"]}), "once, on 16 December 2026 at 09:00")
        self.assertEqual(tracker.say_when({"dates": ["2026-12-16", "2027-01-16"], "at": "10:00"}), "on 2 set dates, at 10:00")

    def test_the_owner_switches_auto_and_pause_only(self):
        t = self.tracker_with({"id": "r", "title": "Remind me", "every": "day"},
                              {"id": "s", "title": "Script", "every": "day", "command": "true"})
        with self.assertRaises(tracker.Refused):
            tracker.set_schedule(t, "r", auto=True)
        tracker.set_schedule(t, "s", auto=True)
        tracker.set_schedule(t, "r", paused=True)
        self.assertEqual((t["schedules"][1].get("auto"), t["schedules"][0].get("paused")), (True, True))
        tracker.set_schedule(t, "s", auto=False)
        self.assertNotIn("auto", t["schedules"][1])
        with self.assertRaises(tracker.Refused):
            tracker.set_schedule(t, "gone", paused=True)

    def test_the_owner_cancels_a_schedule_and_puts_it_back(self):
        t = self.tracker_with({"id": "tax", "title": "Tax", "dates": ["2026-12-16"], "paused": True}, {"id": "s", "title": "S", "every": "day", "command": "true"},
                       {"id": "l", "title": "L", "every": "day", "label": "com.x"})
        self.assertEqual([tracker.once(s) for s in t["schedules"]], [True, False, False])
        tracker.set_schedule(t, "tax", cancelled=True)
        self.assertEqual(t["schedules"][0]["cancelled"], datetime.now().date().isoformat())
        self.assertEqual(tracker.schedule_problems(t), [])
        for sid, change in (("tax", {"auto": False}), ("l", {"cancelled": True})):
            with self.assertRaises(tracker.Refused):
                tracker.set_schedule(t, sid, **change)
        tracker.set_schedule(t, "tax", cancelled=False)
        self.assertEqual(t["schedules"][0], {"id": "tax", "title": "Tax", "dates": ["2026-12-16"]}, "back as it was, and not paused")
        with self.assertRaises(tracker.Refused, msg="a one-off is not paused"):
            tracker.set_schedule(t, "tax", paused=True)
        t["schedules"][0]["cancelled"] = True
        self.assertIn("'cancelled' is the date", tracker.schedule_problems(t)[0])


if __name__ == "__main__":
    unittest.main()
