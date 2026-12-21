// Optional DOM smoke test with jsdom, no server or model.
const {JSDOM} = require("jsdom");
const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(require("node:path").join(__dirname, "../avatar/index.html"), "utf8");
async function check(url, hidden = []) {
  const {window:w} = new JSDOM(html, {url, runScripts:"outside-only"});
  const $ = id => w.document.getElementById(id);
  assert.ok($("homeActions"), "Missing home actions");
  const calls = [];
  $("readingGroup").scrollIntoView = () => {};
  $("decisionBtn").hidden = false;
  $("decisionBtn").onclick = () => calls.push("decisions");
  $("readingEdit").onclick = () => $("rTitle").focus();
  Object.assign(w, {$, HIDDEN_MODES:hidden, setAppMode:async (mode, opts) => calls.push([mode,opts?.restoring])});
  w.eval(html.split("// Home actions start")[1].split("// Home actions end")[0]);
  assert.deepEqual(calls, []);
  if (url !== "http://localhost:7788/") {
    assert.ok($("homeActions").hidden);
    return;
  }
  assert.equal($("homeActions").hidden, false);
  assert.equal($("homeTeach").pathname, "/teachback.html");
  assert.equal($("homeRead").hidden, hidden.includes("notes"));
  assert.equal($("homePanel").hidden, hidden.includes("panel"));
  $("homeDecide").click();
  assert.deepEqual(calls, ["decisions"]);
  if (!hidden.length) {
    $("homeRead").click();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(w.document.activeElement, $("rTitle"));
    $("homePanel").click();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(w.document.activeElement, $("txt"));
    assert.deepEqual(calls.slice(1), [["notes",true],["panel",true]]);
  }
  w.close();
}
(async () => {
  await check("http://localhost:7788/");
  await check("http://localhost:7788/", ["panel","notes"]);
  await check("http://localhost:7789/");
  await check("https://example.org/");
  console.log("PASS home actions, focus, hidden modes and local restriction");
})();
