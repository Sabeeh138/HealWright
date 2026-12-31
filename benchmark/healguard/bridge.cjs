"use strict";
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.join(__dirname, "node_modules", "healguard");
const pkg = require(path.join(root, "package.json"));
assert.equal(pkg.name, "healguard");
assert.equal(pkg.version, "1.1.0");
const { captureInPage, compare, healAndVerify } = require(root);

function validate(fp) {
  for (const field of "tag role name text type nameAttr hrefPath label heading container icon nearLabel".split(" "))
    assert.equal(typeof fp[field], "string");
  assert(fp.tag && Array.isArray(fp.peerNames) && Array.isArray(fp.altNames));
  assert(Number.isInteger(fp.dupCount) && Number.isInteger(fp.dupIndex));
  assert(fp.slot && fp.box && fp.dom);
}

async function run({ op, original, snapshot, now }) {
  if (op === "capture") return { source: captureInPage.toString() };
  validate(original);
  if (op === "compare") {
    validate(now);
    return compare(original, now);
  }
  // Obtain the package's exact page expression without running any proposers.
  // On the second call return the single evaluation of that expression.
  const pause = new Error("snapshot required");
  let source;
  const page = { evaluate(expr) {
    assert.equal(typeof expr, "string");
    assert.equal(source, undefined);
    source = expr;
    if (op === "source") throw pause;
    assert.equal(op, "decide");
    assert.equal(snapshot.source, expr);
    assert(Number.isInteger(snapshot.data.omitted) && snapshot.data.omitted >= 0);
    snapshot.data.cands.forEach(({fp, idx}, i) => {
      assert.equal(i, idx);
      validate(fp);
    });
    return snapshot.data;
  }};
  try {
    const decision = await healAndVerify(page, {key: "step", original}, {ledgerFile: null});
    return { decision };
  } catch (error) {
    if (error !== pause) throw error;
    return { source };
  }
}

run(JSON.parse(fs.readFileSync(0, "utf8"))).then(result => {
  process.stdout.write(JSON.stringify({version: pkg.version, result}));
});
