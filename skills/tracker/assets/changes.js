/* A card and its conversation, shared by every tracker's page (inlined by
   `tracker.py build`) and the Kata hub (served as-is). The card says what is
   true now and is never marked. The conversation says what happened, every
   change to the card included: a field written is shown in full (folded
   while the card still says it), a field changed shows only what changed.
   Both keep what each card showed when it was last opened (its snapshot, as
   `tracker.py snapshot` makes it): the events after it are new, under "New
   since you last read". Uses window.markdown (markdown.js). */
(function () {
  "use strict";

  /* The fields a card shows that an agent writes: tracker.py SHOWN. */
  const SHOWN = ["title", "kind", "status", "for", "context", "plan", "doc", "outcome", "refs", "table", "blocked_by"];
  const blank = (v) => v == null || v === "" || (Array.isArray(v) && !v.length) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length);

  /* The conversation, as tracker.py reads it: a mark is an entry `build` adds
     when a field of the card changes (tracker.py MARKS and OLD_MARKS); the
     rest is what the owner and the agent said. The question waiting on the
     owner is the agent's last word, when it asks. */
  const MARKS = ["status", "title", "context", "plan", "doc", "blocked_by", "for", "outcome", "context_sha"];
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

  /* What happened on `it` since snapshot `was`: null when there is no
     snapshot or nothing new. Else { fresh(entry): whether an entry is new }:
     the agent's entries and the marks after the ones counted then. */
  window.cardChanges = function (was, it) {
    if (!was || typeof was !== "object") return null;
    const read = typeof was.thread === "number" ? was.thread : Infinity;
    const fresh = new Set(agentEntries(it).slice(read));
    // Marks the card got since (a snapshot from before marks were counted has none new).
    if (typeof was.marks === "number") (it.thread || []).filter(isMark).slice(was.marks).forEach((m) => fresh.add(m));
    return fresh.size ? { fresh: (m) => fresh.has(m) } : null;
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
  const markedText = function (text, oldText) {
    const n = el("span", "", text);
    if (oldText != null && oldText !== text) markWords(n, el("span", "", oldText));
    return n;
  };

  // ------------------------------------------------------------ icons

  /* 24-unit strokes in currentColor. "o:x,y,r" is a circle, "c:x,y,r" a dot;
     "f:" starts a filled path. Shared with the hub, which has more of them. */
  window.drawIcon = function (paths) {
    const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    for (const d of paths) {
      const kind = d.slice(0, 2), circle = kind === "c:" || kind === "o:";
      const n = document.createElementNS(NS, circle ? "circle" : "path");
      if (circle) { const [cx, cy, r] = d.slice(2).split(","); n.setAttribute("cx", cx); n.setAttribute("cy", cy); n.setAttribute("r", r); }
      else n.setAttribute("d", kind === "f:" ? d.slice(2) : d);
      if (kind === "c:" || kind === "f:") n.setAttribute("class", "fill");
      svg.append(n);
    }
    return svg;
  };
  /* One icon per thing a card or its conversation holds: the plan has the
     same one on the card and where the conversation says it was written. */
  const ICONS = {
    context: ["M4 6h16", "M4 12h16", "M4 18h10"],
    plan: ["M11 6h10", "M11 12h10", "M11 18h10", "m3 6 1.5 1.5L7 5", "m3 12 1.5 1.5L7 11", "m3 18 1.5 1.5L7 17"],
    doc: ["M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z", "M14 3v5h5", "M9 13h6", "M9 17h4"],
    done: ["o:12,12,9", "m8 12 3 3 5-6"],
    dropped: ["o:12,12,9", "m9 9 6 6", "m15 9-6 6"],
    progress: ["o:12,12,9", "f:M12 3a9 9 0 0 1 0 18Z"],
    waits: ["M6 3h12", "M6 21h12", "M7 3v3.5l5 5.5 5-5.5V3", "M7 21v-3.5l5-5.5 5 5.5V21"],
    refs: ["o:12,12,3.5", "M2 12h6.5", "M15.5 12H22"],
    you: ["o:12,8,4", "M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"],
    agent: ["M21 12a8 8 0 0 1-8 8H4l2-3.2A8 8 0 1 1 21 12Z"],
    found: ["o:11,11,7", "m20 20-4.3-4.3"],
    decided: ["M5 21V4", "M5 4h13l-3 4 3 4H5"],
    did: ["M20 6 9 17l-5-5"],
    asks: ["o:12,12,9", "M9.5 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-.9.8-.9 1.7", "M12 17h.01"],
    started: ["M7 4v16l12-8Z"],
    reopened: ["M3 12a9 9 0 1 0 2.64-6.36L3 8", "M3 3v5h5"],
    title: ["M12 20h9", "M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"],
    moved: ["M5 12h14", "m13 6 6 6-6 6"],
  };
  window.partIcon = (name) => window.drawIcon(ICONS[name]);

  // ------------------------------------------------------------ a card's parts

  const PART_ICON = { Context: "context", Plan: "plan", "The plan": "plan", "Plan document": "doc", "What was done": "done",
    "Why not": "dropped", Progress: "progress", "Waits for": "waits" };
  /* A part's label, with its icon. */
  window.partLabel = function (label, tag) {
    const n = el(tag || "div", "lbl");
    if (PART_ICON[label]) n.append(window.partIcon(PART_ICON[label]));
    n.append(label);
    return n;
  };

  /* One part of a card: its label, then its text as Markdown. Null when it has nothing to show. */
  window.cardPart = function (label, text, cls) {
    if (blank(text)) return null;
    const part = el("div", "part" + (cls ? " " + cls : ""));
    part.append(window.partLabel(label), window.markdown(text, "text"));
    return part;
  };

  // ------------------------------------------------------------ the conversation

  /* The conversation is a timeline: every event says one thing, and its
     heading says what kind of thing that is (You, Agent found, Agent asks,
     Agent did, Started, Agent changed the plan…), so it is known before it is
     read. An agent's entry that ends with a question is two events: what it
     says, then what it asks. A mark is the card changing, one field each, by
     one rule: a field written is shown in full, folded while the card still
     says it; a field changed shows only what changed, the whole a click away.
     The status, the title and the context were there when the item began:
     their first mark draws nothing. A mark `base` records a card from before
     its fields were marked and draws nothing either. Done (or Not doing) ends
     the work and says what was done in the same event: whatever else the card
     changed as it closed is drawn before it (`closing`). */
  const SAYS = { found: "Agent found", decided: "Agent decided", did: "Agent did" };
  const ASKS = { decision: "Agent asks you to decide", check: "Agent asks you to check" };   // else "Agent asks"
  const MOVED_ICON = { doing: "started", done: "done", dropped: "dropped" };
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

  /* What the card still says, folded: it is not read twice. */
  function folded(body) {
    const fold = el("details", "plan-fold");
    fold.append(el("summary", "", "As on the card"), body);
    return fold;
  }

  /* A text field of the card as an event. Written: in full, folded while it
     is still what the card says. Changed: only the lines that changed, their
     words marked, the whole one click away; when the two are too far apart
     for marks to help, the new text whole and the old under Before. Emptied:
     the old text under Before. `card` is what the card says now. */
  function textEvent(heads, text, was, card) {
    const ico = heads.ico;
    if (!text) { const ev = { head: heads.removed, ico, cls: "agent card-change" }; ev.body = was ? beforeButton(was) : []; return ev; }
    const body = window.markdown(text, "text");
    if (!was) {
      return { head: heads.wrote, ico, cls: "agent card-change", body: [text === card ? folded(body) : body] };
    }
    const ev = { head: heads.changed, ico, cls: "agent card-change" };
    if (!markWords(body, window.markdown(was, "text"))) { ev.body = [body, ...beforeButton(was)]; return ev; }
    const BLOCK = "p, li, h1, h2, h3, h4, h5, h6, pre, blockquote, table, hr";
    const leaves = [...body.querySelectorAll(BLOCK)].filter((b) => !b.querySelector(BLOCK));
    const quiet = leaves.filter((b) => !b.querySelector("ins, del"));
    ev.body = [body];
    if (!quiet.length || quiet.length === leaves.length) return ev;
    body.querySelectorAll("ol").forEach((ol) => [...ol.children].forEach((li, i) => { li.value = (ol.start || 1) + i; }));   // numbers kept when lines hide
    const wrappers = [...body.querySelectorAll("ol, ul, table, blockquote")].filter((w) => [...w.querySelectorAll(BLOCK)].every((b) => quiet.includes(b) || b.querySelector(BLOCK)));
    const hide = quiet.concat(wrappers);
    const all = el("button", "btn link before", heads.whole);
    all.type = "button";
    all.addEventListener("click", () => { const show = hide[0].hidden; hide.forEach((b) => { b.hidden = !show; }); all.textContent = show ? "Only what changed" : heads.whole; });
    hide.forEach((b) => { b.hidden = true; });
    ev.body.push(all);
    return ev;
  }

  const said = (verb, what) => ({ wrote: verb + " wrote " + what, changed: verb + " changed " + what, removed: verb + " removed " + what });
  /* What was done, why not, or the progress, by the status the item had when it was written. */
  const OUTCOME = { done: "what was done", dropped: "why not" };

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

  /* The events one entry of `it` makes: [{ head, cls, body }]; none for a mark that records the card as it began. */
  window.eventsOf = function (it, m) {
    const thread = it.thread || [];
    if (isMark(m)) {
      const k = markOf(m), same = thread.filter((x) => isMark(x) && markOf(x) === k), at = same.indexOf(m);
      const now = m[k], was = at > 0 ? same[at - 1][k] : null;
      if (m.base || (at < 1 && ["status", "title", "context", "context_sha"].includes(k))) return [];
      const who = m.by === "owner" ? "You" : "Agent";
      const card = (f) => String(it[f] || "").trim();
      switch (k) {
        case "status": {
          const head = now === "todo" ? (was === "done" || was === "dropped" ? "Reopened" : was === "draft" ? "Promoted to to-do" : "Back to to-do") : MOVED_TO[now] || now;
          return [{ head, ico: MOVED_ICON[now] || (head === "Reopened" ? "reopened" : "moved"), cls: "mark moved " + now }];
        }
        case "context_sha": return [{ head: "Context changed", ico: "context", cls: "mark" }];
        case "title": return [{ head: who + " changed the title", ico: "title", cls: "mark", body: [markedText(now, was)] }];
        case "plan":
          if (at < 1 && backfilled(it, m)) return [];
          return [textEvent({ ...said(who, "the plan"), ico: "plan", whole: "Whole plan" }, now, was, card("plan"))];
        case "context": return [textEvent({ ...said(who, "the context"), ico: "context", whole: "Whole context" }, now, was, card("context"))];
        case "outcome": {
          const st = thread.slice(0, thread.indexOf(m) + 1).reverse().find((x) => isMark(x) && typeof x.status === "string");
          const what = OUTCOME[st ? st.status : it.status] || "the progress";
          return [textEvent({ ...said(who, what), ico: { "what was done": "done", "why not": "dropped" }[what] || "progress", whole: "All of it" }, now, was, card("outcome"))];
        }
        case "doc": return [{ head: now ? (was ? who + " changed the plan document" : who + " added a plan document") : who + " removed the plan document",
          ico: "doc", cls: "mark", body: [el("p", "", now || was)] }];
        case "blocked_by": return [{ head: now ? "Waits for " + now : "Waits for nothing now", ico: "waits", cls: "mark" }];
        case "for": return [{ head: now === "me" ? "Left for you to do" : "Back with the agent", ico: now === "me" ? "you" : "agent", cls: "mark" }];
      }
      return [];
    }
    if (m.by === "owner") return [{ head: "You", ico: "you", cls: "owner", body: m.text ? [window.markdown(m.text, "text")] : [] }];
    const out = [];
    if (m.text) out.push({ head: SAYS[m.label] || "Agent", ico: SAYS[m.label] ? m.label : "agent", cls: "agent" + (m.label ? " said-" + m.label : ""), body: [window.markdown(m.text, "text")] });
    if (m.ask) {
      const t = talk(it), open = t[t.length - 1] === m && window.needsYou(it);
      out.push({ head: open ? ASKS[it.kind] || "Agent asks" : "Agent asked", ico: "asks", cls: "asks" + (open ? " open" : ""), body: [window.markdown(m.ask, "text")] });
    }
    return out;
  };

  /* The marks one build added as it closed `it`, from the status mark at `n`:
     { before: the other fields', outcome: the one holding what was done }, as
     indexes in the thread. Null when `n` does not close the item. */
  function closing(thread, n) {
    const m = thread[n];
    if (!isMark(m) || m.base || !["done", "dropped"].includes(m.status)) return null;
    const g = { before: [], outcome: -1 };
    for (let j = n + 1; j < thread.length && isMark(thread[j]) && !thread[j].base && Date.parse(thread[j].at) - Date.parse(m.at) <= 60e3; j++) {
      const k = markOf(thread[j]);
      if (k === "status") break;
      if (k === "outcome") g.outcome = j; else g.before.push(j);
    }
    return g;
  }

  /* One event: its icon on the rail, its heading and when, then what it says. */
  window.eventNode = function (ev, at, fresh) {
    const li = el("li", "ev " + ev.cls + (fresh ? " fresh" : ""));
    const head = el("div", "ev-head");
    head.append(el("span", "ev-what", ev.head), el("span", "ev-when", at));
    if (fresh) head.append(el("span", "change-tag", "New"));
    if (ev.ico) { const i = el("span", "ev-ico"); i.append(window.partIcon(ev.ico)); li.append(i); }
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
      const end = closing(thread, n), group = end ? [n, ...end.before, ...(end.outcome < 0 ? [] : [end.outcome])] : [n];
      const fresh = !!ch && group.some((g) => ch.fresh(thread[g]));
      const swap = opts.replace && opts.replace(m, n);
      const draw = (x) => window.eventsOf(it, x).map((ev) => window.eventNode(ev, opts.when(x.at), !!ch && ch.fresh(x)));
      let nodes = swap ? [swap] : draw(m);
      const j = swap ? -1 : planAfter(m, n);
      if (end) {
        group.forEach((g) => drawn.add(g));
        const ev = window.eventsOf(it, m)[0], text = end.outcome < 0 ? "" : thread[end.outcome].outcome;
        if (ev && text) {
          const body = window.markdown(text, "text");
          Object.assign(ev, { cls: "moved " + m.status, body: [text === String(it.outcome || "").trim() ? folded(body) : body] });
        }
        nodes = [...end.before.flatMap((g) => draw(thread[g])), ...(ev ? [window.eventNode(ev, opts.when(m.at), fresh)] : [])];
      }
      if (j >= 0) { drawn.add(j); nodes = [...nodes.slice(0, -1), ...draw(thread[j]), nodes[nodes.length - 1]]; }
      if (!nodes.length) return;
      if (fresh && !divided) { divided = true; list.append(el("li", "ev-divider", "New since you last read")); }
      if (opts.decorate) opts.decorate(m, n, nodes[0]);
      list.append(...nodes);
    });
    return list.children.length ? list : null;
  };

})();
