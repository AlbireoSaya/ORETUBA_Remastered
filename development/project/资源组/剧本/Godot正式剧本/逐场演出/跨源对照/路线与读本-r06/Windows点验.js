async page => {
  page.setDefaultTimeout(9000);
  const origin = new URL(page.url()).origin;
  const root = origin + "/readbook";
  const found = [];
  const link = (caption, scope = page) => scope.getByRole("link", {name: caption, exact: true});
  const check = (success, label) => {
    if (!success) throw new Error(label + " [" + decodeURIComponent(page.url()) + "]");
    found.push(label);
  };
  const expect = (pattern, label) => check(pattern.test(decodeURIComponent(page.url())), label);

  await page.goto(root);
  await link("跨源接缝与原入口").click();
  await link("历史 R01D r03 原页").click();
  const historical = page.url();
  expect(/historical=1#tob-14534$/, "从实际路由打开 R01D 历史原锚");
  const current = page.locator('a[data-nav="current"]');
  await page.waitForFunction(() => document.querySelector('a[data-nav="current"]').hash === "#tob-14534");
  await current.click();
  expect(/s03c_01d\.tob\.md#tob-14534$/, "历史回现行保留 TOB 原锚");
  check((await page.locator('[id="tob-14534"]').locator("xpath=ancestor::tr").innerText()).includes("14534"),
    "当前原锚所在指令行实际保留");
  await link("五源总目录").click();
  expect(/readbook\?scene=OTR:s03c_01d\.tob&at=tob-14534#OTR:s03c_01d\.tob$/, "现行回总目录保留场键和原位");
  await link("继续本场原位 tob-14534").click();
  expect(/s03c_01d\.tob\.md#tob-14534$/, "总目录回读同一原位");
  await link("历史原稿").click();
  expect(/historical=1#tob-14534$/, "现行回历史保留原位");

  await page.goto(historical.replace(/#.*$/, "#tob-999999"));
  const status = page.locator("#reader-anchor-status");
  await page.waitForFunction(() => document.getElementById("reader-anchor-status").textContent
    === "历史原位 tob-999999 无法对位。可从当前 tob-14534 继续。");
  check(await status.isVisible(), "无法对位的旧锚显示当前可定位段");
  await current.click();
  expect(/s03c_01d\.tob\.md#tob-14534$/, "旧锚缺失回退明确的当前选择点");

  await page.goto(root);
  await link("跨源接缝与原入口").click();
  await link("OTA 现行主控导演稿").click();
  const ota = await page.locator('[id^="sob-code-"]').first().getAttribute("id");
  await page.goto(page.url() + "#" + ota);
  await page.waitForFunction(id => document.querySelector('a[data-nav="scene-history"]').href.includes("from=" + id), ota);
  await link("历史原稿").click();
  await page.waitForFunction(id => document.getElementById("reader-anchor-status").textContent.includes("历史页没有原位 " + id), ota);
  await current.click();
  expect(new RegExp("ota-reading-r07/各场/main\\.md#" + ota + "$"), "OTA 旧页无对应仍能返回刚才的当前原位");

  await page.goto(root);
  await link("固定原位证据").click();
  const ot = page.locator("#ot-prefix");
  await link("开场控制段，OP1 原 +756", ot).click();
  expect(/s00_00\.html#entry-control$/, "OT OP1 到真实控制段");
  await page.goto(origin + "/_reader_evidence#ot-picture");
  await link("图面差审报告", page.locator("#ot-picture")).click();
  check((await page.locator("main h1").innerText()).includes("图面"), "按批准路径打开固定章卡图面报告");
  await link("章卡逐帧对照").click();
  expect(/visual-review-r02\/card-stage\.png$/, "图面报告实际打开固定对照图");
  await page.goBack();
  await link("章卡 +964 后黑底首句 H462 +1012").click();
  expect(/s01_02a\.html#h462-1012$/, "图面报告回章卡后首句");

  await page.goto(origin + "/_reader_evidence#otv-build16");
  await link("build16 消费勘误", page.locator("#otv-build16")).click();
  await link("J2 Task990 BgmStop @18093").click();
  expect(/S01_14J2\.html#task-18093$/, "OTV 消费勘误回 J2 原旧轨调用");
  await page.goto(origin + "/_reader_evidence#otv-build16");
  await link("片尾 Task6360 @147019", page.locator("#otv-build16")).click();
  expect(/M09_01\.html#task-147019$/, "OTV 片尾勘误回原起播点");

  await page.goto(origin + "/_reader_evidence#np-a03");
  await link("A03_B0 CODE +7704，背景卷动", page.locator("#np-a03")).click();
  expect(/a03_b0\.md#code-7704$/, "NP 画面阶段勘误回原卷动调用");
  await page.goto(origin + "/_reader_evidence#otr-build16");
  await link("19A TOB +24735，原片尾", page.locator("#otr-build16")).click();
  expect(/s03c_19a\.tob\.md#tob-24735$/, "OTR 原片尾消费边界回原调用");
  return found;
}
