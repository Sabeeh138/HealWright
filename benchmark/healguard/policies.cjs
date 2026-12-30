// Replay immutable fingerprints through the real check API. No disk writes.
const {HealGuard, FalseHealError, captureInPage} = require("healguard");
const assert = require("node:assert/strict");
const locator = fp => ({ evaluate(fn) {
  assert.equal(fn, captureInPage);
  return structuredClone(fp);
}});

async function policies(base, now) {
  const result = {};
  for (const strict of [false, true]) {
    const guard = new HealGuard({mode:"auto", baselineFile:"", failOnUncertain:strict});
    assert((await guard.check("step", locator(base))).recorded);
    const key = strict ? "strict" : "default";
    try {
      const check = await guard.check("step", locator(now), true);
      result[key] = {continue:true, verdict:check.verdict};
    } catch (err) {
      if (!(err instanceof FalseHealError)) throw err;
      result[key] = {continue:false, verdict:err.result.verdict};
    }
  }
  return result;
}
module.exports = policies;
