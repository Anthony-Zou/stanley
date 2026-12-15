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
    case "list": result = {items:saved.slice(-1)}; break;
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
  await click("Preview");
  assert.equal(dialog.querySelector("h3").textContent,"<b>Launch</b>");
  assert.equal(dialog.querySelector("b"),null);
  assert.equal(saved.length,0);
  await click("Edit");
  await click("Preview");
  await click("Confirm & save");
  assert.equal(saved.length,1);
  await click("All decisions");
  await click("Review");
  dialog.querySelector("select").value = "chosen";
  dialog.querySelectorAll("input")[1].value = "Proceed";
  await click("Preview");
  await click("Confirm & save");
  assert.deepEqual(saved.map(c => c.version),[1,2]);
  assert.equal(dialog.querySelectorAll("article").length,2);
  assert.equal(dialog.querySelector("article p").textContent,"Proceed");
  await click("All decisions");
  await click("New decision");
  await click("Cancel");
  assert.equal(saved.length,2);
  console.log("PASS: user-only draft, preview, safe text, confirmation, review, history, cancel");
  w.close();
})().catch(error=>{console.error(error);process.exitCode=1;});
