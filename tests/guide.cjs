// Test the real inline guide without loading the avatar, server or personal data.
const {JSDOM} = require("jsdom");
const assert = require("node:assert/strict");
const read = name => require("node:fs").readFileSync(require("node:path").join(__dirname, "../avatar", name), "utf8");
function visit(url = "http://localhost:7788/", seen = false) {
  const {window:w} = new JSDOM(read("index.html"), {url,runScripts:"outside-only"});
  const $ = id => w.document.getElementById(id);
  const dialog = $("guide");
  assert.ok(dialog, "First visit should offer a guide");
  dialog.showModal = () => dialog.open = true;
  dialog.close = () => { dialog.open = false; dialog.dispatchEvent(new w.Event("close")); };
  if (seen) w.localStorage.setItem("stanley.guideSeen", "1");
  $("decisionBtn").hidden = false;
  w.eval($("guideScript").textContent);
  Object.assign(w, {$, HIDDEN_MODES:[]});
  w.eval(read("index.html").split("// Home actions start")[1].split("// Home actions end")[0]);
  return {w, $, dialog};
}
const {w,$,dialog} = visit();
assert.ok(dialog.open);
assert.ok($("guideSteps").hidden);
$("guideLearn").click();
assert.equal($("guideSteps").hidden,false);
assert.equal($("guideSteps").querySelectorAll("li").length,3);
assert.equal($("guideLaunch").getAttribute("href"),"/teachback.html#sample");
$("guideBack").click();
assert.ok($("guideSteps").hidden);
$("guideSkip").click();
assert.ok(!dialog.open);
assert.equal(w.localStorage.getItem("stanley.guideSeen"),"1");
$("guideOpen").click();
assert.ok(dialog.open && $("guideSteps").hidden);
dialog.close();
for (const [choice, target] of [["guideRead","homeRead"], ["guidePanel","homePanel"], ["guideDecide","decisionBtn"]]) {
  let clicks = 0;
  $(target).onclick = () => clicks++;
  $("guideOpen").click();
  $(choice).click();
  assert.equal(clicks, 0);
  assert.ok($("guideLaunch").hidden && !$("guideStart").hidden);
  $("guideStart").click();
  assert.equal(clicks, 1);
  assert.ok(!dialog.open);
}
assert.ok(!visit(undefined,true).dialog.open);
for (const url of ["http://localhost:7789/","https://example.org/"]) {
  const other = visit(url);
  assert.ok(!other.dialog.open && other.$("guideOpen").hidden);
}
const lesson = new JSDOM(read("teachback.html"), {url:"http://localhost:7788/teachback.html#sample",runScripts:"outside-only"});
lesson.window.eval(lesson.window.document.querySelector("script").textContent);
assert.match(lesson.window.document.querySelector("textarea").value,/20%/);
console.log("PASS: first visit, navigation, dismissal, replay, local scope and sample");
