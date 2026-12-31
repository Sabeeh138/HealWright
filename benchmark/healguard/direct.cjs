// Separate diagnostic only. Bound action labels never enter the official runner.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require("playwright");
const {HealGuard, compare, healAndVerify} = require("healguard");
const policies = require("./policies.cjs");

async function seed(page, action) {
  const post = async (suffix, data) => {
    const res = await page.request.post("/api/" + suffix, {data});
    assert(res.ok(), suffix);
    return res.json();
  };
  if (["add_to_cart","add_to_wishlist"].includes(action)) return "/product/1";
  if (!["remove_from_cart","save_for_later","apply_coupon","remove_coupon",
         "create_order","confirm_order","cancel_order"].includes(action)) return "/";
  for (const product_id of [1,2]) await post("cart",{product_id});
  if (action === "remove_coupon") await post("coupon",{code:"SAVE10"});
  if (action === "create_order") return "/checkout";
  if (action.endsWith("_order"))
    return "/order/" + (await post("orders",{name:"a",email:"a@b.co"})).id;
  return "/cart";
}

async function measure(ctx, {id, action, yaml}) {
  const page = await ctx.newPage();
  await page.route("**/static/store.js", async route => {
    const response = await route.fetch();
    const js = await response.text();
    const hook = "function bind(el, action, args) {";
    assert(js.includes(hook));
    await route.fulfill({response,body:js.replace(hook,
      hook + " (window.auditBindings ??= new Map()); if(!window.auditBindings.has(action)) window.auditBindings.set(action,el);")});
  });
  await page.goto("/");
  const url = await seed(page,action);
  const wanted = action === "create_order" ? "place_order" : action;
  const fingerprint = async name => {
    const el = await page.evaluateHandle(n=>window.auditBindings.get(n),name);
    try { return await HealGuard.fingerprint(el); }
    finally { await el.dispose(); }
  };
  await page.goto(url);
  const original = await fingerprint(wanted);
  const session = (await ctx.cookies()).find(c=>c.name==="cw_session").value;
  const response = await ctx.request.post("/__chaos/scenario",{params:{session},data:yaml});
  assert(response.ok());
  await page.goto(url);
  const names = await page.evaluate(()=>Array.from(window.auditBindings?.keys() ?? []));
  const controls = {};
  for (const name of names) {
    const fp = await fingerprint(name);
    controls[name] = {fp,comparison:compare(original,fp),policies:await policies(original,fp)};
  }
  const decision = await healAndVerify(page,{key:"step",original},{ledgerFile:null});
  const picked = decision.status === "accepted" ? await page.locator(decision.selector)
    .evaluate(el=>[...window.auditBindings].find(([,e])=>e===el)?.[0] ?? "unbound") : null;
  return {id, wanted, original, controls, decision, picked};
}

async function main() {
  const browser = await chromium.launch();
  try {
    for (const scenario of JSON.parse(fs.readFileSync(0,"utf8"))) {
      const ctx = await browser.newContext({baseURL:process.argv[2]});
      try {
        console.log(JSON.stringify(await measure(ctx,scenario)));
      } finally { await ctx.close(); }
    }
  } finally { await browser.close(); }
}
main();
