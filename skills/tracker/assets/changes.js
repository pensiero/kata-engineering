/* What changed on a card since the owner last opened it, shared by every
   tracker's page (inlined by `tracker.py build`) and the Kata hub (served
   as-is). Both keep what each card showed when it was last opened (its
   snapshot, as `tracker.py snapshot` makes it) and draw the card against it:

   - a part that changed carries the bar an unread row has, its added words
     marked and its removed words struck through; a part that is new, or
     gone, says so;
   - a part that did not change folds to its first lines, so a changed card
     reads as its changes;
   - the agent's entries after the ones already read carry the bar too.

   With no snapshot (a card never opened, or nothing changed) the card is
   drawn as it is. Uses window.markdown (markdown.js). */
(function () {
  "use strict";

  /* The fields a card shows that an agent writes: tracker.py SHOWN. */
  const SHOWN = ["title", "kind", "status", "for", "context", "plan", "doc", "outcome", "refs", "table", "blocked_by"];
  const blank = (v) => v == null || v === "" || (Array.isArray(v) && !v.length) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length);

  /* The conversation, as tracker.py reads it: a plan mark is an entry `build`
     adds when the plan changes; the rest is what the owner and the agent said.
     The question waiting on the owner is the agent's last word, when it asks. */
  const isPlanMark = (m) => !!m && typeof m.plan === "string" && !m.text && !m.ask;
  const talk = (it) => (it.thread || []).filter((m) => m && !isPlanMark(m));
  const agentEntries = (it) => talk(it).filter((m) => m.by !== "owner");
  window.isPlanMark = isPlanMark;
  window.askOf = function (it) {
    const t = talk(it), last = t[t.length - 1];
    return last && last.by === "agent" && last.ask ? String(last.ask).trim() : "";
  };
  /* Waiting on the owner: an open item whose last word is the agent's question, or a to-do of theirs. */
  window.needsYou = (it) => (it.status === "todo" || it.status === "doing") && !it.unread && (it.for === "me" || !!window.askOf(it));

  window.SHOWN = SHOWN;
  window.snapshotOf = function (it) {
    const s = {};
    for (const k of SHOWN) if (!blank(it[k])) s[k] = it[k];
    s.thread = agentEntries(it).length;
    return s;
  };

  /* How the card of `it` differs from snapshot `was`: null when there is no
     snapshot or nothing differs. Else { was, of(key): "changed" | "new" |
     "removed" | "same", fresh(entry): whether an agent entry is new }. */
  window.cardChanges = function (was, it) {
    if (!was || typeof was !== "object") return null;
    const same = (k) => JSON.stringify(blank(was[k]) ? null : was[k]) === JSON.stringify(blank(it[k]) ? null : it[k]);
    const read = typeof was.thread === "number" ? was.thread : Infinity;
    const entries = agentEntries(it);
    const fresh = new Set(entries.slice(read));
    if (SHOWN.every(same) && !fresh.size) return null;
    return {
      was,
      of: (k) => same(k) ? "same" : blank(was[k]) ? "new" : blank(it[k]) ? "removed" : "changed",
      fresh: (m) => fresh.has(m),
    };
  };

  // ------------------------------------------------------------ words marked

  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  function textNodes(root) {
    const out = [], w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) if (n.nodeValue.trim()) out.push(n);
    return out;
  }
  const split = (s) => s.split(/(\s+)/).filter((p) => p !== "");
  const isSpace = (p) => /^\s+$/.test(p);
  const wordsOf = (root) => textNodes(root).flatMap((n) => split(n.nodeValue).filter((p) => !isSpace(p)));

  /* The longest common subsequence of two word lists: for each new word
     whether it was there, and the old words removed before each new one. */
  function diff(a, b) {
    let pre = 0;
    while (pre < a.length && pre < b.length && a[pre] === b[pre]) pre++;
    let suf = 0;
    while (suf < a.length - pre && suf < b.length - pre && a[a.length - 1 - suf] === b[b.length - 1 - suf]) suf++;
    const A = a.slice(pre, a.length - suf), B = b.slice(pre, b.length - suf);
    const n = A.length, m = B.length;
    if ((n + 1) * (m + 1) > 4e6) return null;
    const L = new Uint16Array((n + 1) * (m + 1)), at = (i, j) => i * (m + 1) + j;
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
      L[at(i, j)] = A[i] === B[j] ? L[at(i + 1, j + 1)] + 1 : Math.max(L[at(i + 1, j)], L[at(i, j + 1)]);
    const added = new Array(b.length).fill(false), removed = {};
    const drop = (j, w) => { (removed[pre + j] = removed[pre + j] || []).push(w); };
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && A[i] === B[j]) { i++; j++; }
      else if (j < m && (i === n || L[at(i, j + 1)] >= L[at(i + 1, j)])) { added[pre + j] = true; j++; }
      else { drop(j, A[i]); i++; }
    }
    return { added, removed, kept: pre + suf + L[0] };
  }

  /* Mark in `root` (the new text, drawn) the words added since `oldRoot`
     (the old text, drawn) and strike the words removed. False when the two
     are too far apart for marked words to help: the caller offers the old
     text instead. */
  function markWords(root, oldRoot) {
    const a = wordsOf(oldRoot), nodes = textNodes(root);
    const pieces = nodes.map((n) => split(n.nodeValue));
    const b = pieces.flat().filter((p) => !isSpace(p));
    const d = diff(a, b);
    if (!d || d.kept / Math.max(a.length, b.length, 1) < 0.4) return false;
    let k = 0;
    nodes.forEach((node, ni) => {
      const frag = document.createDocumentFragment();
      let run = null;   // the <ins> being filled
      for (const p of pieces[ni]) {
        if (isSpace(p)) { (run || frag).append(p); continue; }
        if (d.removed[k]) { if (run) { frag.append(run); run = null; } frag.append(el("del", "was", d.removed[k].join(" ")), " "); }
        if (d.added[k]) { if (!run) run = el("ins", "now"); run.append(p); }
        else { if (run) { const tail = run.lastChild && run.lastChild.nodeType === 3 && isSpace(run.lastChild.nodeValue) ? run.lastChild : null;
          frag.append(run); if (tail) frag.append(tail); run = null; } frag.append(p); }
        k++;
      }
      if (run) frag.append(run);
      // Words removed after a node's last word stay with it, not with the next line.
      if (d.removed[k]) { frag.append(" ", el("del", "was", d.removed[k].join(" "))); delete d.removed[k]; }
      node.replaceWith(frag);
    });
    if (!nodes.length && d.removed[0]) root.append(el("del", "was", d.removed[0].join(" ")));
    return true;
  }

  /* Plain text (a title) with its changes marked. */
  window.markedText = function (text, oldText) {
    const n = el("span", "", text);
    if (oldText != null && oldText !== text) markWords(n, el("span", "", oldText));
    return n;
  };

  // ------------------------------------------------------------ a card's parts

  const TAG = { changed: "Changed", new: "New", removed: "Removed" };
  const tag = (how) => el("span", "change-tag", TAG[how]);

  /* One part of a card: its label, then its text as Markdown, drawn against
     the card's changes `ch` (cardChanges) for field `key`; `oldText`, when
     given, is what the part showed then (a field shown trimmed). Null when
     the part has nothing to show. */
  window.cardPart = function (label, text, key, ch, cls, oldText) {
    let how = ch && key ? ch.of(key) : null;
    const was = !how ? null : oldText !== undefined ? oldText : ch.was[key];
    if (how && oldText !== undefined) how = blank(was) ? (blank(text) ? null : "new") : blank(text) ? "removed" : was === text ? "same" : "changed";
    if (blank(text) && how !== "removed") return null;
    const part = el("div", "part" + (cls ? " " + cls : ""));
    const lbl = el("div", "lbl", label);
    part.append(lbl);
    if (how === "removed") {
      part.classList.add("removed");
      lbl.append(tag(how));
      part.append(window.markdown(String(was), "text"));
      return part;
    }
    const body = window.markdown(text, "text");
    part.append(body);
    if (how === "changed" || how === "new") {
      part.classList.add("changed");
      lbl.append(tag(how));
      if (how === "changed" && typeof was === "string" && !markWords(body, window.markdown(was, "text"))) {
        const before = el("button", "btn link before", "Before");
        before.type = "button";
        before.title = "What it said when you last opened it";
        const old = window.markdown(was, "text"); old.classList.add("was-text"); old.hidden = true;
        before.addEventListener("click", () => { old.hidden = !old.hidden; before.textContent = old.hidden ? "Before" : "Hide before"; });
        lbl.append(before);
        part.append(old);
      }
    } else if (how === "same" && !/(^|\s)question(\s|$)/.test(cls || "")) fold(part, body);   // an open question is never greyed
    return part;
  };

  /* Something a card shows that is not text (a table, the refs, the plan
     document's link): the bar and a tag when it changed, folded when not. */
  window.cardMark = function (node, key, ch) {
    const how = node && ch ? ch.of(key) : null;
    if (!how || how === "same" || how === "removed") return node;
    node.classList.add("changed");
    const lbl = node.querySelector(".lbl");
    if (lbl) lbl.append(tag(how));
    return node;
  };

  /* What did not change on a changed card is grey and shows its first lines; a click reads it all. */
  function fold(part, body) {
    part.classList.add("same", "folded");
    part.title = "Not changed since you last opened it: click to read it all";
    part.addEventListener("click", (e) => {
      if (!part.classList.contains("folded") || e.target.closest("a, button")) return;
      part.classList.remove("folded"); part.removeAttribute("title");
    });
    requestAnimationFrame(() => {   // short enough to read whole: nothing to fold
      if (body.isConnected && body.scrollHeight <= body.clientHeight + 4) { part.classList.remove("folded"); part.removeAttribute("title"); }
    });
  }

  // ------------------------------------------------------------ the conversation

  const QUESTION = { decision: "Decide on this", check: "Check this" };   // else "Answer this"
  const LABEL = { found: "Found", decided: "Decided" };

  /* The question waiting on the owner is labelled by the item's kind; one already answered is "Asked". */
  window.questionLabel = (it, open) => open ? QUESTION[it.kind] || "Answer this" : "Asked";

  /* What one entry says, for a page to put in its own bubble: its label (Found,
     Decided), its text, and the question it ends with, set apart; the question
     still waiting on the owner stands out. A plan mark is a line saying the
     plan changed, with the plan before it on demand; the first mark (the plan
     as first written) draws nothing: the plan is on the card. */
  window.entryBody = function (it, m) {
    const thread = it.thread || [];
    if (isPlanMark(m)) {
      const marks = thread.filter(isPlanMark), at = marks.indexOf(m);
      if (at < 1) return null;
      const line = el("div", "event");
      line.append(el("span", "", "Plan changed"));
      const before = el("button", "btn link before", "Before");
      before.type = "button";
      const old = window.markdown(marks[at - 1].plan, "text"); old.classList.add("was-text"); old.hidden = true;
      before.addEventListener("click", () => { old.hidden = !old.hidden; before.textContent = old.hidden ? "Before" : "Hide before"; });
      line.append(before, old);
      return line;
    }
    const out = document.createDocumentFragment();
    if (m.label && LABEL[m.label]) out.append(el("span", "entry-label " + m.label, LABEL[m.label]));
    if (m.text) out.append(window.markdown(m.text, "text"));
    if (m.ask) {
      const t = talk(it), open = t[t.length - 1] === m && window.needsYou(it);
      const q = el("div", "ask-line" + (open ? " open" : ""));
      q.append(el("div", "lbl", window.questionLabel(it, open)), window.markdown(m.ask, "text"));
      out.append(q);
    }
    return out;
  };

  /* "Was To do", beside the status, when it moved. */
  window.statusWas = function (ch, labels) {
    return ch && ch.of("status") === "changed" ? el("span", "status-was", "was " + (labels[ch.was.status] || ch.was.status)) : null;
  };
})();
