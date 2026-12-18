/* A card, shared by every tracker's page (inlined by `tracker.py build`) and
   the Kata hub (served as-is). It opens on the one thing that matters now: the
   owner's words on a to-do, the question when it needs them, the last step
   while it is worked on, what was done once it is over. The rest is one line
   each, opened when wanted; the last is the story, told in turns: something
   the owner said and all that came of it. Both pages keep what each card
   showed when it was last opened (its snapshot, as `tracker.py snapshot`
   makes it): the turns that hold anything after it are new, and open. Uses
   window.markdown (markdown.js). */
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
  /* How the question waiting on the owner is put (tracker.py FORMS): "approve"
     (the default, one click), "why" (their reason in a line, no Approve) or
     "open" (their view first: the agent's stays folded, no Approve). */
  window.askFormOf = function (it) {
    const t = talk(it), last = t[t.length - 1];
    return window.askOf(it) ? (last.form || "approve") : "";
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

  const PART_ICON = { Context: "context", "You asked": "context", "Yours to do": "you", Plan: "plan", "The agent's view": "agent", "Plan document": "doc", "What was done": "done",
    "Why not": "dropped", Progress: "progress", "Waits for": "waits" };
  /* A part's label, with its icon. */
  window.partLabel = function (label, tag) {
    const n = el(tag || "div", "lbl");
    if (PART_ICON[label]) n.append(window.partIcon(PART_ICON[label]));
    n.append(label);
    return n;
  };

  // ------------------------------------------------------------ the story

  /* Every event of the story says one thing, and its heading says what kind
     of thing that is, so it is known before it is read. An agent's entry that
     ends with a question is two events: what it says, then what it asks. A
     mark is the card changing, one field each, by one rule: a field written is
     shown in full, unless the card still says it; a field changed shows only
     what changed, the whole a click away. The status, the title and the
     context were there when the item began: their first mark draws nothing. A
     mark `base` records a card from before its fields were marked and draws
     nothing either. Done (or Not doing) ends the work: whatever else the card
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

  /* A text field of the card as an event. Written: in full, or only
     the heading while it is still what the card says. Changed: only the lines that changed, their
     words marked, the whole one click away; when the two are too far apart
     for marks to help, the new text whole and the old under Before. Emptied:
     the old text under Before. `card` is what the card says now. */
  function textEvent(heads, text, was, card) {
    const ico = heads.ico;
    if (!text) { const ev = { head: heads.removed, ico, cls: "agent card-change" }; ev.body = was ? beforeButton(was) : []; return ev; }
    const body = window.markdown(text, "text");
    if (!was) {
      return { head: heads.wrote, ico, cls: "agent card-change", body: text === card ? [] : [body] };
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

  /* The events one entry of `it` makes: [{ head, ico, cls, body }]; none for a
     mark that records the card as it began. `prior`, for a mark that stands
     for several in a row, is the field before the first of them. */
  function eventsOf(it, m, prior) {
    const thread = it.thread || [];
    if (isMark(m)) {
      const k = markOf(m), same = thread.filter((x) => isMark(x) && markOf(x) === k), at = same.indexOf(m);
      const now = m[k], was = prior !== undefined ? prior : at > 0 ? same[at - 1][k] : null;
      if (k !== "status" && was === now) return [];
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
  }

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

  const dated = (iso) => { const d = new Date(iso); return isNaN(d) ? null : d; };
  const dayOf = (d) => d.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) });
  const timeOf = (d) => d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  /* From the first to the last of some entries: "15 Dec, 12:45 – 12:48", or the two days. */
  function span(entries, days) {
    const ds = entries.map((m) => dated(m.at)).filter(Boolean).sort((a, b) => a - b);
    if (!ds.length) return "";
    const a = ds[0], b = ds[ds.length - 1];
    if (dayOf(a) !== dayOf(b)) return dayOf(a) + " – " + dayOf(b);
    return dayOf(a) + (days ? "" : ", " + timeOf(a) + (timeOf(a) === timeOf(b) ? "" : " – " + timeOf(b)));
  }
  /* In a turn, or at the top of a card, who it is goes without saying: "Agent found" is "Found". */
  const brief = (head) => head === "Agent" ? "Said" : head.replace(/^Agent (.)/, (_, c) => c.toUpperCase());
  /* The first line of a text, plain, for the line that stands for it. */
  function firstLine(text) {
    const b = window.markdown(text, "text").firstElementChild;
    return b ? (b.querySelector("li") || b).textContent.trim().split("\n")[0].slice(0, 200) : "";
  }

  /* One event: its icon on the rail, its heading, then what it says. */
  function eventNode(ev, at, fresh) {
    const li = el("li", "ev " + ev.cls + (fresh ? " fresh" : ""));
    const head = el("div", "ev-head"), what = el("span", "ev-what", brief(ev.head)), d = dated(at);
    if (d) what.title = dayOf(d) + ", " + timeOf(d);
    head.append(what);
    if (ev.note) head.append(el("span", "ev-when", ev.note));
    if (ev.ico) { const i = el("span", "ev-ico"); i.append(window.partIcon(ev.ico)); li.append(i); }
    li.append(head, ...(ev.body || []));
    return li;
  }

  /* The thread's indexes, a list per turn: one starts where the owner speaks after anything else. */
  function turnsOf(thread) {
    const turns = [];
    let spoke = "agent";
    thread.forEach((m, n) => {
      if (!m) return;
      const says = isMark(m) ? "" : m.by;
      if (!turns.length || (says === "owner" && spoke !== "owner")) turns.push([]);
      if (says) spoke = says;
      turns[turns.length - 1].push(n);
    });
    return turns;
  }

  /* One turn drawn: { nodes, heads, entries, quote, fresh, toRead }. `above`
     is the entry the top of the card already shows: here it is its heading
     only. `toRead` says there is something in it, new when the card was read
     before, that the top does not show. */
  function drawTurn(it, at, ch, above, opts) {
    const thread = it.thread, t = { nodes: [], heads: [], entries: [], quote: "", fresh: false, toRead: false };
    /* A field changed more than once in a turn is drawn once, as it ended up. */
    const prior = new Map(), skip = new Set(), last = {};
    for (const n of at) {
      const m = thread[n];
      if (!isMark(m) || m.base) continue;
      const k = markOf(m);
      if (k === "status" || k === "context_sha") continue;
      if (k in last) {
        const p = last[k], before = prior.has(p) ? prior.get(p) : undefined;
        const all = thread.filter((x) => isMark(x) && markOf(x) === k), first = all[0] === thread[p];
        prior.set(n, before !== undefined ? before
          : !first ? all[all.indexOf(thread[p]) - 1][k]
          : k === "title" || k === "context" || (k === "plan" && backfilled(it, thread[p])) ? thread[p][k] : null);
        skip.add(p);
      }
      last[k] = n;
    }
    const drawn = new Set(skip);
    const add = (n, evs) => {
      const m = thread[n], fresh = !!ch && ch.fresh(m), nodes = evs.map((ev) => eventNode(ev, m.at, fresh));
      if (!nodes.length) return nodes;
      t.entries.push(m); t.heads.push(...evs.filter((ev) => ev.cls !== "owner").map((ev) => brief(ev.head)));
      if (fresh) t.fresh = true;
      if (m.by !== "owner" && (ch ? fresh : true) && evs.some((ev) => (ev.body || []).length)) t.toRead = true;
      return nodes;
    };
    const events = (n) => {
      const m = thread[n], evs = eventsOf(it, m, prior.get(n));
      if (m !== above || !evs.length) return evs;
      return [{ ...evs[evs.length - 1], body: [], note: "at the top" }];
    };
    for (const n of at) {
      const m = thread[n];
      if (drawn.has(n)) continue;
      drawn.add(n);
      const swap = opts.replace && opts.replace(m, n);
      if (swap) { t.nodes.push(swap); continue; }
      const end = closing(thread, n);
      if (end) {
        for (const g of end.before) if (!drawn.has(g)) { drawn.add(g); t.nodes.push(...add(g, events(g))); }
        const evs = eventsOf(it, m), text = end.outcome < 0 ? "" : thread[end.outcome].outcome;
        if (end.outcome >= 0) drawn.add(end.outcome);
        if (evs[0] && text && text !== String(it.outcome || "").trim()) Object.assign(evs[0], { cls: "moved " + m.status, body: [window.markdown(text, "text")] });
        t.nodes.push(...add(n, evs));
        continue;
      }
      /* A plan written with a question is drawn before it: it is what the owner is asked to approve. */
      let plan = -1;
      if (m.ask && m.by !== "owner")
        for (let j = n + 1; j < thread.length && isMark(thread[j]); j++)
          if (markOf(thread[j]) === "plan" && !drawn.has(j) && Math.abs(Date.parse(thread[j].at) - Date.parse(m.at)) <= 10 * 60e3) { plan = j; break; }
      const evs = events(n);
      if (plan >= 0) {
        drawn.add(plan);
        t.nodes.push(...add(n, evs.slice(0, -1)), ...add(plan, events(plan)), ...add(n, evs.slice(-1)));
        continue;
      }
      const nodes = add(n, evs);
      if (m.by === "owner" && !isMark(m) && m.text && !t.quote) t.quote = firstLine(m.text);
      if (nodes.length && opts.decorate) opts.decorate(m, n, nodes[0]);
      t.nodes.push(...nodes);
    }
    return t;
  }

  // ------------------------------------------------------------ the card

  /* One line that opens: its label, then the first words of what it holds. */
  function fold(key, label, preview, body, open, opts) {
    const d = el("details", "fold"), s = el("summary"), rows = opts.rows || {};
    s.append(label, el("span", "pv", preview));
    d.open = key in rows ? rows[key] : open;
    s.addEventListener("click", () => { rows[key] = !d.open; });   // the owner's choice, kept while the card is drawn again
    d.append(s, ...body);
    return d;
  }

  /* The story of `it` as the card's last line, or null when nothing happened yet. */
  function story(it, ch, above, opts) {
    const turns = turnsOf(it.thread || []).map((at) => drawTurn(it, at, ch, above, opts)).filter((t) => t.nodes.length);
    if (!turns.length) return null;
    const said_ = talk(it), over = it.status === "done" || it.status === "dropped";
    const lastTurn = turns[turns.length - 1], anyFresh = turns.some((t) => t.fresh);
    /* Open by itself when it holds what the top does not say: something new,
       what came before a question, or the owner's own last word. */
    /* An open question keeps the agent's view out of sight until the owner opens it. */
    const open = window.needsYou(it) && window.askFormOf(it) === "open" ? false
      : ch ? turns.some((t) => t.fresh && t.toRead) : window.needsYou(it) && !!window.askOf(it) && lastTurn.toRead;
    const waiting = !over && said_.length > 0 && said_[said_.length - 1].by === "owner";
    const list = (t) => { const ol = el("ol", "timeline"); ol.append(...t.nodes); return ol; };
    const sum = (t) => [t.quote && "“" + (t.quote.length > 70 ? t.quote.slice(0, 69).trimEnd() + "…" : t.quote) + "”", ...new Set(t.heads)].filter(Boolean).join(" · ");
    const label = el("div", "lbl"); label.append(window.partIcon("agent"), "Story");
    const body = turns.length === 1 ? [el("div", "turn-when", span(lastTurn.entries)), list(lastTurn)]
      : turns.map((t, i) => {
        const when = el("span", "turn-when", span(t.entries));
        if (t.fresh) when.append(el("span", "new-tag", "New"));
        const f = fold("turn" + i, when, sum(t), [list(t)], anyFresh ? t.fresh : t === lastTurn, opts);
        f.classList.add("turn");
        return f;
      });
    const box = el("div", "story"); box.append(...body);
    const all = turns.flatMap((t) => t.entries);
    return fold("story", label, turns.length === 1 ? span(all, true) + " · " + sum(lastTurn) : turns.length + " turns, " + span(all, true), [box], open || waiting, opts);
  }

  /* An item's context without its title said again: items the owner added
     before the two were split carry the first line in both. */
  window.contextOf = (it) => { const t = (it.title || "").trim(), c = (it.context || "").trim(); return c === t ? "" : c.startsWith(t + "\n") ? c.slice(t.length).trim() : c; };
  /* Whether the owner wrote the item, so its context is their own words. */
  const ownersOwn = (it) => /^new-\d+$/.test(it.id) || ((it.thread || [])[0] || {}).by === "owner";

  /* The whole card of `it`, drawn against what changed since it was last read
     (`ch`, from cardChanges). `opts`: `doc`, the link to its plan document;
     `answer`, the reply box, set under the question that waits on it;
     `editing`, when the owner is rewriting the item, its text left out;
     `rows`, an object that keeps which lines the owner opened; `replace(m, n)`
     may draw an entry another way (a reply being rewritten); `decorate(m, n,
     li)` adds to an entry's first event (tools on a reply). */
  window.card = function (it, ch, opts) {
    opts = opts || {};
    const box = el("div", "card"), over = it.status === "done" || it.status === "dropped";
    const context = opts.editing ? "" : window.contextOf(it), mine = ownersOwn(it) ? "You asked" : "Context";
    const question = window.askOf(it) && window.needsYou(it) && it.for !== "me";
    const step = it.status === "doing" ? agentEntries(it).filter((m) => m.text).pop() : null;
    let above = null, used = "";
    const now = el("div", "lead");
    const top = (label, text, cls) => {
      now.append(typeof label === "string" ? window.partLabel(label) : label);
      if (cls) now.classList.add(cls);
      if (text) now.append(window.markdown(text, "text"));
    };
    const withIcon = (ico, text) => { const n = el("div", "lbl"); n.append(window.partIcon(ico), text); return n; };
    if (over && it.outcome) { used = "outcome"; top(it.status === "dropped" ? "Why not" : "What was done", it.outcome, it.status); }
    else if (question) {
      above = agentEntries(it).pop();
      top(withIcon("asks", ASKS[it.kind] || "Agent asks"), "", "asking");
      const q = window.markdown(above.ask, "text"); q.classList.add("q");
      now.append(q);
      /* An open question asks for the owner's view first: the agent's, and its plan, stay folded. */
      const openForm = window.askFormOf(it) === "open", plan = String(it.plan || "").trim();
      if (openForm && (above.text || plan)) {
        now.append(fold("view", window.partLabel("The agent's view"), "Read it after you have answered",
          [above.text && window.markdown(above.text, "text"), plan && window.partLabel("Plan"), plan && window.markdown(plan, "text")].filter(Boolean), false, opts));
        used = "plan";
      }
      else if (above.text) now.append(window.markdown(above.text, "text"));
      if (opts.answer) now.append(opts.answer);
    }
    else if (it.for === "me" && !over && context) { used = "context"; top("Yours to do", context, "asking"); }
    else if (step) {
      above = step;
      const d = dated(step.at);
      top(withIcon(SAYS[step.label] ? step.label : "agent", (SAYS[step.label] || "Agent") + (d ? ", " + dayOf(d) + " " + timeOf(d) : "")), step.text);
    }
    else if (context) { used = "context"; top(mine, context); }
    else if (it.plan) { used = "plan"; top("Plan", it.plan); }
    const refs = (it.refs || []).length ? el("p", "refs") : null;
    if (refs) refs.append(window.partIcon("refs"), it.refs.join(", "));
    if (refs && used === "outcome") now.append(refs);
    if (now.children.length) box.append(now);

    const line = (key, label, text, open) => text && used !== key ? fold(key, window.partLabel(label), firstLine(text), [window.markdown(text, "text")], open, opts) : null;
    const plan = line("plan", "Plan", String(it.plan || "").trim(), !over), asked = line("context", mine, context, false);
    let table = null;
    if (it.table && it.table.length) {
      table = el("div", "tw");
      const t = el("table", "mini");
      it.table.forEach((r, i) => { const tr = el("tr"); tr.append(...r.map((c) => el(i ? "td" : "th", "", String(c)))); t.append(tr); });
      table.append(t);
    }
    const waits = (it.blocked_by || []).length ? el("div", "fold flat") : null;
    if (waits) waits.append(window.partLabel("Waits for"), el("span", "", it.blocked_by.join(", ")));
    box.append(...[table, opts.doc, ...(over ? [asked, plan] : [plan, line("outcome", "Progress", it.outcome, true), asked]), waits,
      refs && used !== "outcome" ? refs : null, story(it, ch, above, opts)].filter(Boolean));
    return box;
  };

})();
