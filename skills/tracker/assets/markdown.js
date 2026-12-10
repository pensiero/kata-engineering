/* Markdown in a tracker's text: an item's context, what was found, the
   question, the plan, what was decided and done, and every reply. Shared by
   every tracker's page (inlined by `tracker.py build`) and by the Kata hub
   (served as-is). It builds DOM nodes and never parses HTML, so nothing written
   in a tracker can add markup or script to a page.

   The subset people and agents write in a note: paragraphs, where a single
   line break stays a line break in a field and joins the lines in a plan
   document, as a Markdown file wraps them; lists, bulleted or numbered, nested by
   indenting; headings (drawn at text size in a field, whose label is its
   heading, and by level in a plan document, class "doc");
   quotes; fenced code; pipe tables; a rule; and inline **bold**, *italic*,
   ~~struck~~, `code`, [links](…) and bare web addresses. A link goes to a web
   page or an email address only, in a new tab; any other keeps its words. A
   backslash keeps a marker literal. */
(function () {
  const el = (tag, attrs) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    return n;
  };

  // ------------------------------------------------------------ inline
  const INLINE = new RegExp([
    /\\([\\`*_{}\[\]()#+\-.!|~>])/,                              // 1 an escaped marker
    /(`+)([^`]|[^`][\s\S]*?[^`])\2(?!`)/,                         // 2, 3 code
    /\*\*(?=\S)([\s\S]*?\S)\*\*/,                                 // 4 bold
    /(?<![\w])__(?=\S)([\s\S]*?\S)__(?![\w])/,                    // 5 bold
    /\*(?=[^\s*])([\s\S]*?[^\s*])\*(?!\*)/,                       // 6 italic
    /(?<![\w])_(?=\S)([\s\S]*?\S)_(?![\w])/,                      // 7 italic
    /~~(?=\S)([\s\S]*?\S)~~/,                                     // 8 struck
    /\[((?:[^\[\]\\]|\\.)+)\]\(\s*<?([^\s<>()]+)>?(?:\s+"[^"]*")?\s*\)/, // 9, 10 a link
    /<((?:https?:\/\/|mailto:)[^\s<>]+)>/,                        // 11 an address in brackets
    /(https?:\/\/[^\s<>]*[^\s<>.,;:!?)\]'"*_~`])/,                // 12 a bare address
  ].map((r) => r.source).join("|"));
  const SAFE = /^(https?:\/\/|mailto:)/i;

  function link(href, kids) {
    if (!SAFE.test(href)) return kids;
    const a = el("a", { href, target: "_blank", rel: "noopener noreferrer" });
    a.append(...kids);
    return [a];
  }

  function inline(text) {
    const out = [];
    let rest = text;
    while (rest) {
      const m = INLINE.exec(rest);
      if (!m) { out.push(document.createTextNode(rest)); break; }
      if (m.index) out.push(document.createTextNode(rest.slice(0, m.index)));
      rest = rest.slice(m.index + m[0].length);
      const wrap = (tag, inner) => { const n = el(tag); n.append(...inline(inner)); return n; };
      if (m[1] !== undefined) out.push(document.createTextNode(m[1]));
      else if (m[3] !== undefined) { const c = el("code"); c.textContent = m[3].replace(/^ (.*) $/, "$1"); out.push(c); }
      else if (m[4] !== undefined || m[5] !== undefined) out.push(wrap("strong", m[4] !== undefined ? m[4] : m[5]));
      else if (m[6] !== undefined || m[7] !== undefined) out.push(wrap("em", m[6] !== undefined ? m[6] : m[7]));
      else if (m[8] !== undefined) out.push(wrap("s", m[8]));
      else if (m[9] !== undefined) out.push(...link(m[10], inline(m[9])));
      else { const href = m[11] !== undefined ? m[11] : m[12]; out.push(...link(href, [document.createTextNode(href)])); }
    }
    return out;
  }

  /* Lines of a paragraph: a line break kept in a field, a space in a document. */
  const soft = () => leveled ? document.createTextNode(" ") : el("br");
  function lines(into, list) {
    list.forEach((line, n) => {
      if (n) into.append(soft());
      into.append(...inline(line.trim()));
    });
    return into;
  }

  // ------------------------------------------------------------ blocks
  const ITEM = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
  const FENCE = /^\s{0,3}(`{3,}|~{3,})\s*([\w+-]*)\s*$/;
  const HEADING = /^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$/;
  let leveled = false;      // headings by level: in a plan document, not in a field
  const QUOTE = /^\s{0,3}>\s?(.*)$/;
  const RULE = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;
  const DIVIDER = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
  const width = (s) => s.replace(/\t/g, "    ").length;
  const isTable = (src, i) => src[i].includes("|") && i + 1 < src.length && src[i + 1].includes("-") && DIVIDER.test(src[i + 1]);
  const starts = (src, i) => FENCE.test(src[i]) || HEADING.test(src[i]) || QUOTE.test(src[i]) || RULE.test(src[i]) || ITEM.test(src[i]) || isTable(src, i);

  function cells(line) {
    const s = line.trim().replace(/^\|/, "").replace(/(^|[^\\])\|$/, "$1");
    return s.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
  }

  function table(src, i, into) {
    const align = cells(src[i + 1]).map((c) => c.startsWith(":") && c.endsWith(":") ? "center" : c.endsWith(":") ? "right" : c.startsWith(":") ? "left" : "");
    const t = el("table"), row = (line, tag) => {
      const tr = el("tr");
      cells(line).forEach((c, n) => { const td = el(tag, align[n] ? { style: "text-align:" + align[n] } : {}); td.append(...inline(c)); tr.append(td); });
      return tr;
    };
    t.append(row(src[i], "th"));
    for (i += 2; i < src.length && src[i].trim() && src[i].includes("|"); i++) t.append(row(src[i], "td"));
    const wrap = el("div", { class: "tw" });
    wrap.append(t);
    into.append(wrap);
    return i;
  }

  /* A list from line `i`, and the items indented under each of its items. */
  function list(src, i, into) {
    const first = ITEM.exec(src[i]), base = width(first[1]), ordered = /\d/.test(first[2]);
    const ol = el(ordered ? "ol" : "ul");
    if (ordered && parseInt(first[2], 10) !== 1) ol.setAttribute("start", String(parseInt(first[2], 10)));
    let li = null;
    while (i < src.length) {
      if (!src[i].trim()) {                        // a blank line inside a list, when the list goes on
        let j = i; while (j < src.length && !src[j].trim()) j++;
        const m = j < src.length && ITEM.exec(src[j]);
        if (m && width(m[1]) >= base - 1) { i = j; continue; }
        if (li && j < src.length && width(src[j].match(/^\s*/)[0]) > base) { i = j; li.append(el("br")); continue; }
        break;
      }
      // An item one space off the list's indent is still its own; two or more in is nested.
      const m = ITEM.exec(src[i]), w = m ? width(m[1]) : 0;
      if (m && w > base + 1 && li) { i = list(src, i, li); continue; }
      if (m && w >= base - 1 && w <= base + 1) {
        if (/\d/.test(m[2]) !== ordered) break;    // the other kind of list starts a list of its own
        li = el("li");
        li.append(...inline(m[3].trim()));
        ol.append(li);
        i++;
        continue;
      }
      if (m) break;                                // a less indented item belongs to an outer list
      if (li && width(src[i].match(/^\s*/)[0]) > base && !starts(src, i)) {   // a line carried on under its item
        li.append(soft(), ...inline(src[i].trim()));
        i++;
        continue;
      }
      break;
    }
    into.append(ol);
    return i;
  }

  function blocks(src, into) {
    let i = 0;
    while (i < src.length) {
      const line = src[i];
      if (!line.trim()) { i++; continue; }
      let m;
      if ((m = FENCE.exec(line))) {
        const close = new RegExp("^\\s{0,3}" + m[1][0] + "{" + m[1].length + ",}\\s*$"), body = [];
        for (i++; i < src.length && !close.test(src[i]); i++) body.push(src[i]);
        i++;
        const pre = el("pre"), code = el("code");
        code.textContent = body.join("\n");
        pre.append(code);
        into.append(pre);
      } else if ((m = HEADING.exec(line))) {
        const h = el(leveled ? "h" + Math.min(m[1].length + 1, 4) : "h4");
        h.append(...inline(m[2]));
        into.append(h);
        i++;
      } else if (RULE.test(line)) {
        into.append(el("hr"));
        i++;
      } else if (QUOTE.test(line)) {
        const inner = [];
        for (; i < src.length && (m = QUOTE.exec(src[i])); i++) inner.push(m[1]);
        const q = el("blockquote");
        blocks(inner, q);
        into.append(q);
      } else if (ITEM.test(line)) {
        i = list(src, i, into);
      } else if (isTable(src, i)) {
        i = table(src, i, into);
      } else {
        const para = [line];
        for (i++; i < src.length && src[i].trim() && !starts(src, i); i++) para.push(src[i]);
        into.append(lines(el("p"), para));
      }
    }
    return into;
  }

  /* The text as Markdown, in a block of class "md" (plus `cls`). With class
     "doc", a plan document: its headings keep their levels, # as an h2. */
  window.markdown = function (text, cls) {
    leveled = /(^|\s)doc(\s|$)/.test(cls || "");
    try {
      return blocks(String(text == null ? "" : text).replace(/\r\n?/g, "\n").split("\n"), el("div", { class: "md" + (cls ? " " + cls : "") }));
    } finally { leveled = false; }
  };

  /* A plan document, Markdown or HTML by its path: { title, html, href, draw() }.
     `root` is where the project's files are reached from this page ("" when
     the page sits at the project's root, the hub's own route in the hub), and
     `href` the document's own address there, to open it in a tab of its own.
     Markdown is drawn as a document. An HTML file is the page itself, in a
     frame sandboxed without an origin of its own: its scripts run, but it
     cannot reach the page around it, the hub, or anything the browser keeps
     for them. Its links to files beside it (the app's stylesheets, an image)
     are read from its own folder, as when it is opened from disk, and a link
     to a place in it scrolls there. The frame takes the height of its page,
     which it reports, so the reading view scrolls as one; the last height is
     kept per document so a redraw does not jump. */
  const heights = {};
  const REPORT = "<script>(function(){var s=function(){parent.postMessage({kataDocHeight:Math.ceil(document.documentElement.getBoundingClientRect().height)},'*')};"
    + "addEventListener('load',s);new ResizeObserver(s).observe(document.documentElement);s();"
    + "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^=\"#\"]');if(!a)return;"
    + "var t=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));if(t){e.preventDefault();t.scrollIntoView({block:'start'})}})})()<\/script>";
  const attr = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  /* The document with a <base> at the head of it: first in <head>, else after the doctype. */
  const based = (src, href) => {
    const tag = `<base href="${attr(href)}">`;
    if (/<head(\s[^>]*)?>/i.test(src)) return src.replace(/<head(\s[^>]*)?>/i, (m) => m + tag);
    if (/^\s*<!doctype[^>]*>/i.test(src)) return src.replace(/^\s*<!doctype[^>]*>/i, (m) => m + tag);
    return tag + src;
  };
  window.addEventListener("message", (e) => {
    const h = e.data && e.data.kataDocHeight;
    if (typeof h !== "number") return;
    for (const f of document.querySelectorAll("iframe.docframe")) if (f.contentWindow === e.source) {
      heights[f.dataset.doc] = Math.min(Math.max(h, 160), 20000);   // a page sized by the frame could grow forever
      f.style.height = heights[f.dataset.doc] + 2 + "px";   // and its border
    }
  });
  window.planDoc = function (text, path, root) {
    const src = String(text == null ? "" : text);
    const href = (root || "") + String(path || "").split("/").map(encodeURIComponent).join("/");
    if (/\.html$/i.test(path || "")) {
      const d = new DOMParser().parseFromString(src, "text/html");   // parsed, never run, for its title
      const head = d.querySelector("title") || d.querySelector("h1");
      const title = head ? head.textContent.replace(/\s+/g, " ").trim() : "";
      return { title, html: true, href, draw: () => {
        const f = el("iframe", { class: "docframe", sandbox: "allow-scripts allow-popups allow-popups-to-escape-sandbox",
          referrerpolicy: "no-referrer", title: title || path, "data-doc": path });
        f.style.height = (heights[path] || 600) + 2 + "px";
        // A <base> resolved against this page's own address: the frame has none of its own.
        f.srcdoc = based(src, new URL(href.replace(/[^/]*$/, ""), document.baseURI).href) + REPORT;
        return f;
      } };
    }
    const m = window.markdownTitle(src);
    return { title: m.title, html: false, href, draw: () => window.markdown(m.body, "doc") };
  };

  /* A plan document's title, its first "# " heading if it opens with one,
     and the text below it: the reading view draws the title itself. */
  window.markdownTitle = function (text) {
    const src = String(text == null ? "" : text).replace(/\r\n?/g, "\n");
    const m = /^\s*#\s+(.*?)(?:\s+#+)?\s*(?:\n|$)/.exec(src);
    return m ? { title: m[1].replace(/[*_`~]/g, ""), body: src.slice(m[0].length) } : { title: "", body: src };
  };
})();
