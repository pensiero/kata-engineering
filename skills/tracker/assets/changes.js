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

  /* The conversation, as tracker.py reads it: a mark is an entry `build` adds
     when the card changes (its plan, status or context: tracker.py MARKS); the
     rest is what the owner and the agent said. The question waiting on the
     owner is the agent's last word, when it asks. */
  const MARKS = ["plan", "status", "context_sha"];
  const isMark = (m) => !!m && !m.text && !m.ask && MARKS.some((k) => typeof m[k] === "string");
  const markOf = (m) => MARKS.find((k) => typeof m[k] === "string");
  const talk = (it) => (it.thread || []).filter((m) => m && !isMark(m));
  const agentEntries = (it) => talk(it).filter((m) => m.by !== "owner");
  window.isMark = isMark;
  window.isPlanMark = (m) => isMark(m) && typeof m.plan === "string";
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
    s.marks = (it.thread || []).filter(isMark).length;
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
    // Marks the card got since (a snapshot from before marks were counted has none new).
    if (typeof was.marks === "number") (it.thread || []).filter(isMark).slice(was.marks).forEach((m) => fresh.add(m));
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

  /* The conversation is a timeline: every event says one thing, and its
     heading says what kind of thing that is (You, Agent found, Agent asks,
     Agent did, Started, Plan changed…), so it is known before it is read. An
     agent's entry that ends with a question is two events: what it says, then
     what it asks. A mark is a one-line event; the first of each kind records
     the card as it was and draws nothing, except the plan's: "Agent wrote the
     plan", in full, then "Agent changed the plan", only what changed. */
  const SAYS = { found: "Agent found", decided: "Agent decided", did: "Agent did" };
  const ASKS = { decision: "Agent asks you to decide", check: "Agent asks you to check" };   // else "Agent asks"
  const MOVED_TO = { doing: "Started", done: "Done", dropped: "Not doing", draft: "Back to draft" };

  /* The question waiting on the owner is labelled by the item's kind; one already answered is "Asked". */
  const QUESTION = { decision: "Decide on this", check: "Check this" };   // else "Answer this"
  window.questionLabel = (it, open) => open ? QUESTION[it.kind] || "Answer this" : "Asked";

  function beforeButton(text) {
    const before = el("button", "btn link before", "Before");
    before.type = "button";
    const old = window.markdown(text, "text"); old.classList.add("was-text"); old.hidden = true;
    before.addEventListener("click", () => { old.hidden = !old.hidden; before.textContent = old.hidden ? "Before" : "Hide before"; });
    return [before, old];
  }

  /* The plan as an event. Written: in full, it is what the owner approves.
     Rewritten: only the lines that changed, their words marked, the whole
     plan one click away; when the two are too far apart for marks to help,
     the new plan whole and the old one under Before. A written plan that is
     still the card's is folded: the card says it already. */
  function planEvent(it, text, was) {
    const body = window.markdown(text, "text");
    if (was == null) {
      // While it is still the plan on the card, it is folded here: the card says it already.
      if (text !== String(it.plan || "").trim()) return { head: "Agent wrote the plan", cls: "agent said-plan", body: [body] };
      const fold = el("details", "plan-fold");
      fold.append(el("summary", "", "The plan on the card"), body);
      return { head: "Agent wrote the plan", cls: "agent said-plan", body: [fold] };
    }
    const ev = { head: "Agent changed the plan", cls: "agent said-plan" };
    if (!markWords(body, window.markdown(was, "text"))) { ev.body = [body, ...beforeButton(was)]; return ev; }
    const BLOCK = "p, li, h1, h2, h3, h4, h5, h6, pre, blockquote, table, hr";
    const leaves = [...body.querySelectorAll(BLOCK)].filter((b) => !b.querySelector(BLOCK));
    const quiet = leaves.filter((b) => !b.querySelector("ins, del"));
    ev.body = [body];
    if (!quiet.length || quiet.length === leaves.length) return ev;
    body.querySelectorAll("ol").forEach((ol) => [...ol.children].forEach((li, i) => { li.value = (ol.start || 1) + i; }));   // numbers kept when lines hide
    const wrappers = [...body.querySelectorAll("ol, ul, table, blockquote")].filter((w) => [...w.querySelectorAll(BLOCK)].every((b) => quiet.includes(b) || b.querySelector(BLOCK)));
    const hide = quiet.concat(wrappers);
    const all = el("button", "btn link before", "Whole plan");
    all.type = "button";
    all.addEventListener("click", () => { const show = hide[0].hidden; hide.forEach((b) => { b.hidden = !show; }); all.textContent = show ? "Only what changed" : "Whole plan"; });
    hide.forEach((b) => { b.hidden = true; });
    ev.body.push(all);
    return ev;
  }

  /* A first plan mark that records a plan written before marks existed, which
     build added when it first ran with them: an hour or more after the last
     thing said, or, with nothing said before it, on a later day than the item
     was created. Not something the agent did then, so not drawn: the plan is
     on the card. An agent's own plan is marked as it writes it. */
  function backfilled(it, m) {
    const thread = it.thread || [];
    const said = thread.slice(0, thread.indexOf(m)).filter((x) => x && !isMark(x));
    if (said.length) return Date.parse(m.at) - Date.parse(said[said.length - 1].at) > 3600e3;
    return !!it.created && String(m.at).slice(0, 10) > it.created;
  }

  /* The events one entry of `it` makes: [{ head, cls, body }], none for a first mark (but the plan's). */
  window.eventsOf = function (it, m) {
    const thread = it.thread || [];
    if (isMark(m)) {
      const k = markOf(m), same = thread.filter((x) => isMark(x) && markOf(x) === k), at = same.indexOf(m);
      if (at < 1 && (k !== "plan" || backfilled(it, m))) return [];
      if (k === "plan") return [planEvent(it, m.plan, at ? same[at - 1].plan : null)];
      if (k === "context_sha") return [{ head: "Context changed", cls: "mark" }];
      const was = same[at - 1].status, now = m.status;
      const head = now === "todo" ? (was === "done" || was === "dropped" ? "Reopened" : was === "draft" ? "Promoted to to-do" : "Back to to-do") : MOVED_TO[now] || now;
      return [{ head, cls: "mark moved " + now }];
    }
    if (m.by === "owner") return [{ head: "You", cls: "owner", body: m.text ? [window.markdown(m.text, "text")] : [] }];
    const out = [];
    if (m.text) out.push({ head: SAYS[m.label] || "Agent", cls: "agent" + (m.label ? " said-" + m.label : ""), body: [window.markdown(m.text, "text")] });
    if (m.ask) {
      const t = talk(it), open = t[t.length - 1] === m && window.needsYou(it);
      out.push({ head: open ? ASKS[it.kind] || "Agent asks" : "Agent asked", cls: "asks" + (open ? " open" : ""), body: [window.markdown(m.ask, "text")] });
    }
    return out;
  };

  /* One event: a dot on the rail, its heading and when, then what it says. */
  window.eventNode = function (ev, at, fresh) {
    const li = el("li", "ev " + ev.cls + (fresh ? " fresh" : ""));
    const head = el("div", "ev-head");
    head.append(el("span", "ev-what", ev.head), el("span", "ev-when", at));
    if (fresh) head.append(el("span", "change-tag", "New"));
    li.append(head, ...(ev.body || []));
    return li;
  };

  /* The whole conversation of `it`, drawn against the card's changes `ch`:
     a line "New since you last read" before the first event the owner has not
     seen. `opts.when` formats a time; `opts.replace(m, n)` may draw an entry
     another way (a reply being rewritten); `opts.decorate(m, n, li)` adds to
     an entry's first event (tools on a reply). */
  window.timeline = function (it, ch, opts) {
    const list = el("ol", "timeline"), thread = it.thread || [];
    let divided = false;
    const drawn = new Set();
    /* A plan recorded just after the question about it (before build put it
       first): drawn before the question, which asks to approve it. */
    const planAfter = (m, n) => {
      if (!m.ask || m.by === "owner") return -1;
      for (let j = n + 1; j < thread.length && isMark(thread[j]); j++)
        if (markOf(thread[j]) === "plan" && Math.abs(Date.parse(thread[j].at) - Date.parse(m.at)) <= 10 * 60e3) return j;
      return -1;
    };
    thread.forEach((m, n) => {
      if (!m || drawn.has(n)) return;
      const fresh = !!ch && ch.fresh(m);
      const swap = opts.replace && opts.replace(m, n);
      const draw = (x) => window.eventsOf(it, x).map((ev) => window.eventNode(ev, opts.when(x.at), !!ch && ch.fresh(x)));
      let nodes = swap ? [swap] : draw(m);
      const j = swap ? -1 : planAfter(m, n);
      if (j >= 0) { drawn.add(j); nodes = [...nodes.slice(0, -1), ...draw(thread[j]), nodes[nodes.length - 1]]; }
      if (!nodes.length) return;
      if (fresh && !divided) { divided = true; list.append(el("li", "ev-divider", "New since you last read")); }
      if (opts.decorate) opts.decorate(m, n, nodes[0]);
      list.append(...nodes);
    });
    return list.children.length ? list : null;
  };

  /* "Was To do", beside the status, when it moved. */
  window.statusWas = function (ch, labels) {
    return ch && ch.of("status") === "changed" ? el("span", "status-was", "was " + (labels[ch.was.status] || ch.was.status)) : null;
  };
})();
