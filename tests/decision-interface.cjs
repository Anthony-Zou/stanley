// Optional DOM smoke test. Run with jsdom on NODE_PATH; no model or server required.
const {JSDOM} = require("jsdom");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const read = f => fs.readFileSync(path.join(__dirname,"../avatar",f),"utf8");
const {window:w} = new JSDOM(read("index.html"), {url:"http://localhost:7788/", runScripts:"outside-only"});
const doc = w.document;
const dialog = doc.getElementById("decisions");
dialog.showModal = () => dialog.open = true;
dialog.close = () => {dialog.open = false; dialog.onclose();};
const saved = [];
w.fetch = async (url, options) => {
  const form = JSON.parse(options.body);
  let result;
  switch (url.split("/").pop()) {
    case "recall":
      if (form.query === "unknown") result = {status:"missing"};
      else if (!form.id) result = {status:"choose",options:[saved.at(-1), {...saved.at(-1),id:"second"}]};
      else result = {status:"found", card:saved.at(-1),source:"Decisions/Decision-test.md"};
      break;
    case "list": result = {items:saved.slice(-1),changed:saved.length>1 ? ["test"] : []}; break;
    case "draft":
      result = {card:{...form,id:"test",version:(form.version||0)+1},token:"preview"};
      break;
    case "confirm":
      assert.equal(form.confirmed,true);
      assert.equal(form.token,"preview");
      saved.push({...form.card,confirmed_at:new Date().toISOString()});
      result = saved.at(-1);
      break;
    case "history": result = {items:[...saved]}; break;
    default: throw Error(url);
  }
  return {ok:true,json:async()=>result};
};
w.eval(read("decisions.js"));
const tick = () => new Promise(resolve => setImmediate(resolve));
const click = async name => {
  const node = [...doc.querySelectorAll("button")].find(el=>el.textContent === name);
  assert.ok(node,name);
  node.click();
  await tick();
  assert.equal(doc.getElementById("decisionError").textContent,"");
};
(async()=>{
  const log = doc.getElementById("logList");
  log.innerHTML = '<li class="bot"><span class="txt">Suggestion</span></li><li class="me"><span class="txt">Try next week.</span></li>';
  await tick();
  assert.equal(log.querySelectorAll("button").length,1);
  await click("Draft decision");
  const fields = [...dialog.querySelectorAll("input")];
  assert.equal(fields.at(-1).value,"Try next week.");
  fields[0].value = "<b>Launch</b>";
  fields[1].value = "Wait";
  fields[2].value = "No users";
  dialog.querySelector('input[type=date]').value = "2000-02-29";
  await click("Preview");
  assert.equal(dialog.querySelector("h3").textContent,"<b>Launch</b>");
  assert.equal(dialog.querySelector("b"),null);
  assert.equal(saved.length,0);
  await click("Edit");
  await click("Preview");
  await click("Confirm & save");
  assert.equal(saved.length,1);
  await click("All decisions");
  await click("Due 1");
  assert.match(dialog.textContent,/Overdue/);
  const originalDate = w.Date;
  w.Date = class extends originalDate {
    constructor(...args) { super(...(args.length ? args : [2000,1,29,0,1])); }
  };
  w.stanleyRecall("");
  await tick();
  await click("Due 1");
  assert.match(dialog.textContent,/Due today/);
  w.Date = originalDate;
  await click("Chosen 0");
  assert.equal(dialog.querySelectorAll("article").length,0);
  await click("Deferred 1");
  await click("Review");
  const state = dialog.querySelector("select");
  state.value = "closed";
  state.onchange();
  assert.equal(dialog.querySelector('input[type=date]').disabled,true);
  state.value = "chosen";
  state.onchange();
  dialog.querySelector('input[type=date]').value = "2099-12-01";
  dialog.querySelector("select").value = "chosen";
  dialog.querySelectorAll("input")[1].value = "Proceed";
  await click("Preview");
  await click("Confirm & save");
  assert.deepEqual(saved.map(c => c.version),[1,2]);
  assert.equal(dialog.querySelectorAll("article").length,2);
  assert.equal(dialog.querySelector("article p").textContent,"Proceed");
  assert.match(dialog.querySelector(".decisionDiff").textContent,/Wait → Proceed/);
  await click("All decisions");
  await click("Due 0");
  assert.equal(dialog.querySelectorAll("article").length,0);
  await click("Changed 1");
  assert.equal(dialog.querySelectorAll("article").length,1);
  await click("New decision");
  await click("Cancel");
  assert.equal(saved.length,2);
  w.stanleyRecall("unknown");
  await tick();
  assert.match(dialog.textContent, /No confirmed match/);
  dialog.querySelector('input[type=search]').value = "Launch";
  await click("Recall");
  assert.match(dialog.textContent,/Several decisions/);
  await click("Show decision");
  assert.match(dialog.textContent,/Decision-test.md · v2/);
  assert.match(dialog.textContent,/Proceed/);
  assert.doesNotMatch(dialog.textContent,/Wait/);
  assert.equal(saved.length,2);
  console.log("PASS: recall with no match, multiple choices and latest version");
  console.log("PASS: user-only draft, preview, safe text, confirmation, review, history, cancel");
  w.close();
})().catch(error=>{console.error(error);process.exitCode=1;});
