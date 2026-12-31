const {chromium} = require("playwright");
const {HealGuard, compare, healAndVerify} = require("healguard");
const policies = require("./policies.cjs");

async function test() {
  const browser = await chromium.launch({executablePath:process.argv[2]});
  try {
    const page = await browser.newPage();
    const capture = async text => {
      await page.setContent("<button>" + text + "</button>");
      return HealGuard.fingerprint(page.locator("button"));
    };
    const original = await capture("Cancel order");
    const now = await capture("Cancel this order");
    const decision = await healAndVerify(page, {key:"step", original}, {ledgerFile:null});
    process.stdout.write(JSON.stringify({
      original, now, decision, comparison:compare(original, now),
      policies:await policies(original, now)
    }));
  } finally {
    await browser.close();
  }
}
test();
