// Exercise the actual character registration code with synthetic settings.
const {JSDOM} = require("jsdom");
const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(require("node:path").join(__dirname, "../avatar/index.html"), "utf8");
const code = html.slice(html.indexOf("function addLook("), html.indexOf('addEventListener("dragover"'));
async function render(hidden) {
  const {window: w} = new JSDOM(html, {runScripts:"outside-only"});
  const $ = id => w.document.getElementById(id);
  Object.assign(w, {$, HIDDEN_LOOKS:new Set(hidden), LOOK_NAMES:{"rocketbox:male-adult-01":"Eli"},
    LOOKS:{stanley:{label:"Stanley"}}, VRM_VOICES:{"Seed-san.vrm":{}}, FEMALE_DEFAULT:{},
    fetch:async()=>({json:async()=>["Seed-san.vrm","My Model.vrm"]}),
    ac:()=>{}, post:async()=>{}, setLook:id=>{w.selected=id;}, vrmAvatar:url=>url});
  await w.eval("(async()=>{" + code + "})()");
  return {w,$};
}
(async()=>{
  const {w,$} = await render([]);
  assert.equal($("classicLooks").textContent, "Stanley");
  assert.equal($("animeLooks").textContent, "Seed san");
  assert.equal($("customLooks").textContent, "My Model");
  assert.equal($("realisticLooks").children.length, 2);
  assert.equal($("looks").querySelectorAll("button").length, 5);
  for (const sex of ["male","female"]) {
    const look = w.LOOKS["rocketbox:"+sex+"-adult-01"];
    assert.equal(look.make(), "models/rocketbox/"+sex+"-adult-01.vrm");
  }
  assert.equal(w.LOOKS["rocketbox:male-adult-01"].label, "Eli");
  assert.notEqual(w.LOOKS["rocketbox:male-adult-01"].voice.en, w.LOOKS["rocketbox:female-adult-01"].voice.en);
  for (const button of $("looks").querySelectorAll("button")) {
    button.click();
    assert.equal(w.selected, button.dataset.id);
  }
  const filtered = await render(["rocketbox:male-adult-01","rocketbox:female-adult-01"]);
  assert.equal(filtered.$("realisticLooks").parentElement.hidden, true);
  assert.equal(filtered.$("animeLooks").parentElement.hidden, false);
  console.log("PASS character groups, overrides, voices and hidden models");
})().catch(e=>{console.error(e); process.exitCode=1;});
