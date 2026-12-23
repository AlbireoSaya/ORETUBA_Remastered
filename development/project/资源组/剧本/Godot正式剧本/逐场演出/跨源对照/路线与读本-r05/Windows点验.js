async page => {
  page.setDefaultTimeout(8000);
  const root = new URL(page.url()).origin + "/readbook";
  const passed = [];
  const check = (value, where) => {
    if (!value) throw new Error(where + " [" + decodeURIComponent(page.url()) + "]");
  };
  const link = (caption, scope = page) => scope.getByRole("link", {name: caption, exact: true});
  const scene = key => page.locator('tr[id="' + key + '"]');
  const expectUrl = (pattern, label) => {
    check(pattern.test(decodeURIComponent(page.url())), label);
    passed.push(label);
  };
  const book = async () => { await page.goto(root); };

  await book();
  await link("正式流程图").click();
  expectUrl(/流程图\/索引\.html$/, "总目录到正式流程图");
  const npKey = "NP:np-v101-bgi1539:data01100.arc:a03_b0";
  const node = page.locator('details[id="' + npKey + '"]');
  if ((await node.getAttribute("open")) === null) await node.locator("summary").click();
  await link("打开演出读本", node).click();
  expectUrl(/NP\/np-r02\/各场\/a03_b0\.md$/, "NP 流图节点到当前原场");
  await link("NP r07 本场实录勘误").click();
  expectUrl(/NP\/np-r07-封口实录与勘误\/README\.md#a03_b0$/, "NP 场页继续到该场最新实录");
  await link("开场导演稿").click();
  expectUrl(/NP\/np-r02\/各场\/a03_b0\.md#code-648$/, "封口实录回当前原场具体锚");
  await link("返回本源目录").click();
  expectUrl(/NP\/np-r02\/索引\.md$/, "原场回本源");
  await link("本源逐场目录").click();
  expectUrl(/\/readbook\?source=NP$/, "本源回当前筛选目录");

  await book();
  await link("跨源接缝与原入口").click();
  await link("打开 722 场").click();
  expectUrl(/\/readbook$/, "路由页打开 722 场回现行整作");
  await link("跨源接缝与原入口").click();
  await link("OTA 现行主控导演稿").click();
  expectUrl(/OTA\/ota-reading-r07\/各场\/main\.md$/, "路由到 OTA 现行主控");
  await link("本场原稿机读").click();
  expectUrl(/OTA\/ota-reading-r07\/各场\/main\.json$/, "OTA 主控到对应机稿");
  await page.goBack();
  await link("返回本源目录").click();
  expectUrl(/OTA\/ota-reading-r07\/索引\.md$/, "OTA 主控回本源索引");
  await link("五源总目录").click();
  await link("跨源接缝与原入口").click();
  await link("历史 OTA r05 主控").click();
  expectUrl(/OTA\/ota-source-r05\/各场\/main\.md\?historical=1$/, "旧 OTA 主控展示历史");
  await link("打开当前场稿").click();
  expectUrl(/OTA\/ota-reading-r07\/各场\/main\.md$/, "历史 OTA 回现行");
  await link("跨源接缝").click();
  await link("R01D 现行导演页（r04沿用场页）").click();
  expectUrl(/OTR\/r03\/导演稿\/s03c_01d\.tob\.md#tob-14534$/, "路由到 R01D 同原位");
  await link("r04 选择窗与原依赖").click();
  expectUrl(/OTR\/r04\/01D选择窗原图\.json$/, "R01D 再到 r04 选择窗原证");
  await page.goBack();
  await link("跨源接缝").click();
  await link("历史 R01D r03 原页").click();
  expectUrl(/OTR\/r03.*\?historical=1#tob-14534$/, "R01D 历史原页保持原锚");
  await link("打开当前场稿").click();
  expectUrl(/OTR\/r03\/导演稿\/s03c_01d\.tob\.md$/, "R01D 历史页回现行入口");

  await book();
  await link("存档、日志与流程图返场").click();
  expectUrl(/返场状态-r03\/README\.md$/, "主目录进入现行返场 r03");
  await link("返场 r03 独立差审").click();
  expectUrl(/原位存档日志和流程图返场差分r03的独立差审\.md$/, "现行返场到独立原证");
  await page.goBack();
  await link("历史返场 r02").click();
  expectUrl(/返场状态-r02\/README\.md$/, "现行返场仍可查旧证");
  check((await page.locator("main strong").first().innerText()).includes("已撤回"), "旧判据标历史");
  await link("打开现行返场 r03").click();
  await link("OT 本场原等待入口").click();
  expectUrl(/OT\/全篇-r05\/各场\/s01_02a\.html#h462-36500$/, "返场回现行原锚");
  await page.goBack();
  await link("原 SE815 素材位").click();
  expectUrl(/_r05_assets\?scene=OT:s01_02a\.sob#call-g850:s01_02a\.sob:36468:OT:SE\.LPK\/se815\.ogg$/, "返场到同 CallID 的 r05 用点");

  for (const [key, id] of [["OT:logo.sob", "2646"], ["OT:main.sob", "2668"]]) {
    await book();
    await link("原稿机读", scene(key)).click();
    expectUrl(new RegExp("/" + (id === "2646" ? "logo" : "main") + "\\.json$"), key + " 源机稿");
    check((await page.locator("body").innerText()).includes("format_or_final_undecided"), key + " 源稿历史字段在位");
    await page.goBack();
    await link("素材 r05", scene(key)).click();
    const lag = page.locator('[id="call-index:' + id + '"]');
    const current = await lag.innerText();
    check(current.includes("selected_native_animation_payload") && current.includes("502,336"), key + " 现行原几何");
    expectUrl(new RegExp("#call-index:" + id + "$"), key + " 现行素材");
    await link("返回本场导演页").click();
    await link("本场正式流程图").click();
    expectUrl(new RegExp("索引\\.html#" + key.replace(".", "\\.") + "$"), key + " 现行场页回同场流程图");
  }

  for (const caption of ["跨源原位机读", "统一素材 r05 差量", "五源机器索引"]) {
    await book();
    await link(caption).click();
    check(/\.jsonl?$/.test(decodeURIComponent(page.url())), caption);
    await page.goBack();
    expectUrl(/\/readbook$/, caption + " 浏览器回整作");
  }
  return passed;
}
