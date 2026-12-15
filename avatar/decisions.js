// Local-only, user-initiated previews. Never send these fields to a model.
(() => {
  if (!["localhost", "127.0.0.1"].includes(location.hostname)) return;
  const $ = id => document.getElementById(id);
  const dialog = $("decisions"), body = $("decisionBody"), error = $("decisionError");
  const button = $("decisionBtn");
  const labels = {topic:"Topic", state:"Status", choice:"Decision", reason:"Why", revisit:"Revisit when", quote:"Excerpt"};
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
    for (const key of ["choice", "reason", "revisit", "quote"]) {
      if (!card[key]) continue;
      element(article, "small", labels[key]);
      element(article, "p", card[key]);
    }
    return article;
  }
  function list() {
    screen("Decisions");
    action(body, "New decision", () => edit(), true);
    const content = element(body, "div", "Loading…");
    request("list", {}, ({items}) => {
      content.replaceChildren();
      if (!items.length) element(content, "p", "Record a choice and why you made it. Return here when something changes.");
      for (const card of items) {
        const row = showCard(content, card);
        const bar = element(row, "div", undefined, "btns");
        action(bar, "Review", () => edit(card), true);
        action(bar, "History", () => historyView(card));
      }
    });
  }
  function historyView(card) {
    screen("Decision history");
    action(body, "All decisions", list);
    request("history", {id:card.id}, ({items}) => items.reverse().forEach(item => showCard(body, item)));
  }
  function edit(card={}) {
    screen(card.id ? "Review decision" : "New decision");
    const form = element(body, "form");
    const fields = {};
    for (const [name, label] of Object.entries(labels)) {
      const row = element(form, "label", label + (["revisit","quote"].includes(name) ? " (optional)" : ""));
      const input = element(row, name === "state" ? "select" : "input", undefined, "field");
      fields[name] = input;
      if (name === "state") {
        for (const [value, text] of Object.entries(states)) input.add(new Option(text, value));
        input.value = card.state || "deferred";
      } else {
        input.maxLength = sizes[name];
        input.required = ["topic","choice","reason"].includes(name);
        input.value = card[name] || "";
      }
    }
    const bar = element(form, "div", undefined, "btns");
    action(bar, "Cancel", list);
    action(bar, "Preview", null, true).type = "submit";
    form.onsubmit = e => {
      e.preventDefault();
      const payload = Object.fromEntries(Object.entries(fields).map(([k,v]) => [k,v.value]));
      if (card.id) Object.assign(payload, {id:card.id, version:card.version});
      request("draft", payload, preview => {
        screen("Confirm your decision");
        showCard(body, preview.card);
        element(body, "p", "Confirm to save this version in your Obsidian Decisions folder.");
        const actions = element(body, "div", undefined, "btns");
        action(actions, "Edit", () => edit(payload));
        action(actions, "Discard", list);
        action(actions, "Confirm & save", () => request("confirm", {...preview, confirmed:true}, historyView), true);
      });
    };
    fields.topic.focus();
  }
  button.hidden = false;
  button.onclick = list;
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
