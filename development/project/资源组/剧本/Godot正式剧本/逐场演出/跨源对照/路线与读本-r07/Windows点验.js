async page => {
  page.setDefaultTimeout(9000);
  const origin = new URL(page.url()).origin;
  const results = [];
  const link = (name, section = page) => section.getByRole("link", {name, exact: true});
  const assert = (ok, label) => {
    if (!ok) throw new Error(label + " [" + decodeURIComponent(page.url()) + "]");
    results.push(label);
  };
  const expectUrl = (pattern, label) => assert(pattern.test(decodeURIComponent(page.url())), label);
  const evidence = async id => {
    await page.goto(origin + "/_reader_evidence#" + id);
    return page.locator("#" + id);
  };

  await link("build16 消费勘误", await evidence("otv-build16")).click();
  await link("原宿主对照").click();
  expectUrl(/build16宿主与素材对照-r01\.md$/, "从 OTV 现行 r02 点到旧原页");
  const warning = await page.locator("main p").first().innerText();
  assert(warning.includes("历史 r01") && warning.includes("撤回") && warning.includes("Task990") &&
    warning.includes("没有产生 start_edge"), "历史页声明两处已撤回");
  await link("回现行 OTV 勘误 r02").click();
  expectUrl(/build16宿主消费勘误-r02\.md$/, "OTV 历史页按显式链接返回现行");

  await link("图面差审报告", await evidence("ot-picture")).click();
  const aviLink = await link("程序最终候选 r01").getAttribute("href");
  const avi = new URL(aviLink, page.url()).href;
  const head = await page.request.head(avi);
  assert(head.status() === 200 && head.headers()["content-length"] === "1058623910" &&
    head.headers()["accept-ranges"] === "bytes", "报告原 AVI 地址的 HEAD 有效");
  const range = await page.request.get(avi, {headers: {Range: "bytes=0-63"}});
  const prefix = await range.body();
  assert(range.status() === 206 && range.headers()["content-range"] === "bytes 0-63/1058623910" &&
    prefix.length === 64 && prefix.toString("ascii", 0, 4) === "RIFF" &&
    prefix.toString("ascii", 8, 12) === "AVI ", "原 AVI 实取 64 字节返回 206 和 AVI 头");
  const impossible = await page.request.get(avi, {headers: {Range: "bytes=1058623910-"}});
  assert(impossible.status() === 416, "越界读取返回 416");
  await link("最终回执").click();
  expectUrl(/candidate-final-r01\/capture-verification\.json$/, "图面原报告可开最终封口回执");
  assert((await page.locator("body").innerText()).includes("run_source_frozen"), "最终回执显示同版录制属性");
  await page.goBack();
  await link("控件回执").click();
  expectUrl(/visual-review-r02\/toolbar-input\.json$/, "图面原报告可开实际控件回执");
  assert((await page.locator("body").innerText()).includes("settings"), "控件回执实际读到内容");

  await link("NP r09 现行路线说明", await evidence("np-r09")).click();
  await link("A01_B0 第15句 CODE +1860").click();
  expectUrl(/a01_b0\.md#code-1860$/, "NP r09 原脸修订回到第15句");
  await link("NP r09 原脸与安装索引差审").click();
  await link("A01_B0 缺声请求 CODE +1788").click();
  expectUrl(/a01_b0\.md#code-1788$/, "NP r09 回到该句前的缺声请求");
  await link("A04 第19句原名牌 CODE +3064", await evidence("np-r09")).click();
  expectUrl(/a04_a0\.md#code-3064$/, "NP r09 回到 A04 实见名牌位置");

  await link("45 点独立审查", await evidence("ot-02a-review")).click();
  await link("02A 末句 +51612／H462 +51616").click();
  expectUrl(/s01_02a\.html#h462-51616$/, "OT 独审与末句勘误回到真末句");
  await link("OT 第二场 45 个原位现场对照与实录末尾").click();
  await link("02B 首句 +844／H462 +848").click();
  expectUrl(/s01_02b\.html#h462-848$/, "OT 原录音边界回后场真首句");

  await page.goto(origin + "/readbook");
  await link("跨源接缝与原入口").click();
  await link("历史 R01D r03 原页").click();
  await page.waitForFunction(() => document.querySelector('a[data-nav="current"]').hash === "#tob-14534");
  await link("打开当前场稿").click();
  expectUrl(/s03c_01d\.tob\.md#tob-14534$/, "r06 历史原位往返保持");
  return results;
}
