// Local-only, user-initiated previews. Never send these fields to a model.
(() => {
  if (!["localhost", "127.0.0.1"].includes(location.hostname)) return;
  const $ = id => document.getElementById(id);
  const dialog = $("decisions"), body = $("decisionBody"), error = $("decisionError");
  const button = $("decisionBtn");
  const labels = {topic:"Topic", state:"Status", choice:"Decision", reason:"Why", revisit:"Revisit when", review_on:"Review date", quote:"Excerpt"};
  const states = {deferred:"Deferred", chosen:"Chosen", rejected:"Rejected", closed:"Closed"};
  const sizes = {topic:140, choice:600, reason:1200, revisit:600, quote:1500};
  let generation = 0;
  function element(parent, tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    parent.append(node);
    return node;
  }
  function action(parent, title, handler, primary=false) {
    const b = element(parent, "button", title, primary ? "btn primary" : "btn");
    b.type = "button";
    b.onclick = handler;
    return b;
  }
  function screen(title) {
    generation++;
    if (!dialog.open) dialog.showModal();
    $("decisionHeading").textContent = title;
    body.replaceChildren();
    error.textContent = "";
    dialog.scrollTop = 0;
    $("decisionClose").focus();
  }
  async function request(route, payload, done) {
    const current = ++generation;
    const buttons = [...body.querySelectorAll("button")];
    buttons.forEach(b => b.disabled = true);
    error.textContent = "";
    try {
      const response = await fetch("/api/decisions/" + route, {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Request failed");
      if (current === generation && dialog.open) done(data);
    } catch (e) {
      if (current === generation) error.textContent = e.message;
    } finally {
      buttons.forEach(b => b.disabled = false);
    }
  }
  function showCard(parent, card) {
    const article = element(parent, "article");
    const stamp = card.confirmed_at ? new Date(card.confirmed_at).toLocaleString() : "Preview only";
    element(article, "small", states[card.state] + " · v" + card.version + " · " + stamp);
    element(article, "h3", card.topic);
    for (const key of ["choice", "reason", "revisit", "review_on", "quote"]) {
      if (!card[key]) continue;
      element(article, "small", labels[key]);
      element(article, "p", card[key]);
    }
    return article;
  }
  function warning(parent, skipped) {
    if (skipped) element(parent, "p", skipped + " edited or unreadable file(s) skipped. Check the Decisions folder.");
  }
  function resultCard(parent, card) {
    const row = showCard(parent, card);
    const bar = element(row, "div", undefined, "btns");
    action(bar, "Review", () => edit(card), true);
    action(bar, "History", () => historyView(card));
    return row;
  }
  function today() {
    const now = new Date();
    return [now.getFullYear(),String(now.getMonth()+1).padStart(2,"0"),String(now.getDate()).padStart(2,"0")].join("-");
  }
  function due(card, date) {
    return Boolean(card.review_on && card.review_on <= date && card.state !== "closed");
  }
  function dashboard(content, data) {
    const items = data.items, changed = new Set(data.changed || []), date = today();
    const filters = element(content, "div", undefined, "decisionFilters");
    filters.setAttribute("role", "group");
    filters.setAttribute("aria-label", "Filter decisions");
    const results = element(content, "div");
    const groups = [
      ["All", items],
      ["Due", items.filter(c => due(c,date)).sort((a,b) => a.review_on.localeCompare(b.review_on))],
      ["Changed", items.filter(c => changed.has(c.id))],
      ...Object.entries(states).map(([value,label]) => [label, items.filter(c => c.state === value)])
    ];
    function select(label, rows, active) {
      for (const b of filters.children) b.setAttribute("aria-pressed",String(b === active));
      results.replaceChildren();
      if (label === "Changed") element(results, "p", "Status or decision text changed at least once. Open History to compare.");
      if (label === "Due") element(results, "p", "Review dates through " + date + ", oldest first.");
      if (!rows.length) element(results, "p", items.length ? "No decisions in this view." :
        "Start with a choice you expect to revisit. Add a date to see it here when it is due.");
      for (const card of rows) {
        const row = resultCard(results, card);
        if (due(card,date)) {
          const tag = element(row, "strong", card.review_on === date ? "Due today" : "Overdue", "decisionDue");
          row.prepend(tag);
        }
      }
    }
    for (const [label, rows] of groups) {
      const b = action(filters, label + " " + rows.length, () => select(label, rows, b));
      if (label === "All") select(label, rows, b);
      else b.setAttribute("aria-pressed","false");
    }
  }
  function list(query="", selected) {
    screen("Decision Center");
    const search = element(body, "form", undefined, "btns");
    const input = element(search, "input", undefined, "field");
    input.type = "search";
    input.placeholder = "Search current or previous topics";
    input.setAttribute("aria-label", "Recall a decision");
    input.style.flex = "1 1 180px";
    input.maxLength = 500;
    input.value = query;
    action(search, "Recall", null, true).type = "submit";
    search.onsubmit = e => { e.preventDefault(); list(input.value.trim()); };
    const bar = element(body, "div", undefined, "btns");
    bar.style.margin = "12px 0";
    if (query) action(bar, "All decisions", () => list());
    action(bar, "New decision", () => edit());
    const content = element(body, "div", "Loading…");
    content.setAttribute("aria-live", "polite");
    request(query ? "recall" : "list", query ? {query, id:selected} : {}, data => {
      content.replaceChildren();
      warning(content, data.skipped);
      if (!query) {
        dashboard(content, data);
      } else if (data.status === "missing") {
        element(content, "p", "No confirmed match. Try a shorter topic or open all decisions.");
      } else if (data.status === "choose") {
        element(content, "p", "Several decisions match. Which one did you mean?");
        for (const option of data.options) {
          const item = element(content, "article");
          element(item, "h3", option.topic);
          element(item, "p", new Date(option.confirmed_at).toLocaleString() + " · " + option.id.slice(0,8));
          action(item, "Show decision", () => list(query, option.id));
        }
      } else {
        element(content, "small", "Latest confirmed version");
        resultCard(content, data.card);
        element(content, "small", data.source + " · v" + data.card.version);
      }
    });
  }
  window.stanleyRecall = query => list(query.trim());
  function historyView(card) {
    screen("Decision history");
    action(body, "All decisions", () => list());
    request("history", {id:card.id}, ({items}) => {
      for (let i = items.length - 1; i >= 0; i--) {
        const current = items[i], previous = items[i-1];
        const article = showCard(body, current);
        if (!previous) continue;
        const diff = element(article, "div", undefined, "decisionDiff");
        element(diff, "small", "Changes since v" + previous.version);
        const show = (c, k) => k === "state" ? states[c[k]] : c[k] || "—";
        const keys = Object.keys(labels).filter(k => show(current,k) !== show(previous,k));
        if (!keys.length) element(diff, "p", "Reviewed without changes.");
        for (const key of keys) {
          const line = element(diff, "div");
          element(line, "b", labels[key] + " · ");
          element(line, "del", show(previous,key));
          element(line, "span", " → " + show(current,key));
        }
      }
    });
  }
  function edit(card={}) {
    screen(card.id ? "Review decision" : "New decision");
    const form = element(body, "form");
    const fields = {};
    for (const [name, label] of Object.entries(labels)) {
      const row = element(form, "label", label + (["revisit","review_on","quote"].includes(name) ? " (optional)" : ""));
      const input = element(row, name === "state" ? "select" : "input", undefined, "field");
      fields[name] = input;
      if (name === "state") {
        for (const [value, text] of Object.entries(states)) input.add(new Option(text, value));
        input.value = card.state || "deferred";
      } else {
        if (name === "review_on") input.type = "date";
        else input.maxLength = sizes[name];
        input.required = ["topic","choice","reason"].includes(name);
        input.value = card[name] || "";
      }
    }
    function updateSchedule() {
      fields.review_on.disabled = fields.state.value === "closed";
    }
    fields.state.onchange = updateSchedule;
    updateSchedule();
    if (due(card, today())) element(form, "p", "Set the next review date or clear it to leave the due list.");
    const bar = element(form, "div", undefined, "btns");
    action(bar, "Cancel", () => list());
    action(bar, "Preview", null, true).type = "submit";
    form.onsubmit = e => {
      e.preventDefault();
      const payload = Object.fromEntries(Object.entries(fields).map(([k,v]) => [k,v.disabled ? "" : v.value]));
      if (card.id) Object.assign(payload, {id:card.id, version:card.version});
      request("draft", payload, preview => {
        screen("Confirm your decision");
        showCard(body, preview.card);
        element(body, "p", "Confirm to save this version in your Obsidian Decisions folder.");
        const actions = element(body, "div", undefined, "btns");
        action(actions, "Edit", () => edit(payload));
        action(actions, "Discard", () => list());
        action(actions, "Confirm & save", () => request("confirm", {...preview, confirmed:true}, historyView), true);
      });
    };
    fields.topic.focus();
  }
  button.hidden = false;
  button.onclick = () => list();
  $("decisionClose").onclick = () => dialog.close();
  dialog.onclose = () => { generation++; body.replaceChildren(); };
  for (const name of ["keydown", "keyup"]) dialog.addEventListener(name, e => e.stopPropagation());
  // Only the user's chat bubbles qualify. The excerpt is optional and editable.
  new MutationObserver(records => {
    for (const record of records) for (const li of record.addedNodes) {
      if (!li.matches?.("li.me")) continue;
      action(li, "Draft decision", () => edit({quote:li.querySelector(".txt").textContent.slice(0,1500)}));
    }
  }).observe($("logList"), {childList:true});
})();
