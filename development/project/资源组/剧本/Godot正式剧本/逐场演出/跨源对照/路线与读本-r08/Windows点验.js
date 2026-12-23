async page => {
  const origin = new URL(page.url()).origin;
  const assert = (ok, text) => { if (!ok) throw new Error(text + " @ " + decodeURIComponent(page.url())); };
  const get = (href, options) => page.request.get(new URL(href, origin).href, options);
  const link = (name, within = page) => within.getByRole("link", {name, exact: true});
  page.setDefaultTimeout(12000);

  await page.goto(origin + "/readbook");
  await link("固定原位证据").click();
  const evidenceUrl = page.url();
  const indexLinks = await page.locator('a[data-nav="evidence-file"]').evaluateAll(links => links.map(a => a.pathname));
  const inventoryResponse = await get("/_reader_evidence/attachments.json");
  assert(inventoryResponse.ok(), "fixed attachment manifest is reachable");
  const manifest = await inventoryResponse.json();
  const proof = {reports: [], linkModes: {}, files: {full: 0, range: 0, head: 0}, localReturns: 0,
    inlineImages: 0, actual45Clicks: []};
  const checked = new Set();
  for (const [href, report] of Object.entries(manifest.reports)) {
    await page.goto(evidenceUrl);
    const reportName = decodeURIComponent(href.split("/").pop());
    const group = page.locator("#" + report.group);
    const groupLinks = group.locator('a[data-nav="evidence-file"]');
    if (indexLinks.includes(href)) {
      const number = await groupLinks.evaluateAll((links, target) => links.findIndex(a => a.pathname === target), href);
      assert(number !== -1, "mounted report missing " + href);
      await groupLinks.nth(number).click();
    } else {
      assert(report.group === "otv-build16" && reportName.includes("对照-r01"), "unlinked report " + href);
      await link("build16 消费勘误", group).click();
      await link("原宿主对照").click();
    }
    assert(new URL(page.url()).pathname === href, "opened report is not its fixed original");
    const actual = await page.locator("[data-report-ref]").evaluateAll(elements => elements.map(e => ({
      index: +e.dataset.reportRef, tag: e.tagName.toLowerCase(), href: e.getAttribute(e.tagName === "IMG" ? "src" : "href"),
      mode: e.dataset.linkMode
    })));
    assert(actual.length === report.links.length, "report DOM link inventory size " + href);
    const inline = 'img[data-link-mode="attachment"]';
    await page.waitForFunction(selector => Array.from(document.querySelectorAll(selector)).every(
      image => image.complete && image.naturalWidth > 0 && image.naturalHeight > 0), inline);
    proof.inlineImages += await page.locator(inline).count();
    for (const [n, entry] of report.links.entries()) {
      const seen = actual[n];
      for (const field of ["index", "tag", "href", "mode"])
        assert(seen[field] === entry[field], "manifest and DOM disagree: " + field + " / " + entry.href);
      proof.linkModes[entry.mode] = (proof.linkModes[entry.mode] || 0) + 1;
      if (entry.mode === "external" || entry.mode === "same_report") continue;
      if (checked.has(entry.href)) continue;
      checked.add(entry.href);
      if (entry.mode === "attachment") {
        const path = new URL(entry.href, origin).pathname;
        const file = manifest.attachments[path];
        if (file.media) {
          const head = await page.request.head(new URL(entry.href, origin).href);
          assert(head.status() === 200 && head.headers()["accept-ranges"] === "bytes" &&
            +head.headers()["content-length"] === file.bytes && (await head.body()).length === 0, "media HEAD " + path);
          proof.files.head++;
          const range = await get(entry.href, {headers: {Range: "bytes=0-63"}});
          assert(range.status() === 206 && range.headers()["content-range"] === "bytes 0-63/" + file.bytes &&
            (await range.body()).toString("hex") === file.sample_hex, "media byte sample " + path);
          proof.files.range++;
          const tail = await get(entry.href, {headers: {Range: "bytes=-37"}});
          assert(tail.status() === 206 && tail.headers()["content-range"] ===
            "bytes " + (file.bytes - 37) + "-" + (file.bytes - 1) + "/" + file.bytes && (await tail.body()).length === 37,
            "media suffix sample " + path);
          proof.files.range++;
          const invalid = await get(entry.href, {headers: {Range: "bytes=" + file.bytes + "-"}});
          assert(invalid.status() === 416 && invalid.headers()["content-range"] === "bytes */" + file.bytes,
            "media out of bounds " + path);
          proof.files.range++;
        } else {
          const actual = await page.evaluate(async href => {
            const response = await fetch(href);
            const data = await response.arrayBuffer();
            const buffer = await window.crypto.subtle.digest("SHA-256", data);
            const sha = Array.from(new Uint8Array(buffer), n => n.toString(16).padStart(2, "0")).join("");
            return {status: response.status, size: data.byteLength, sha};
          }, entry.href);
          assert(actual.status === 200 && actual.size === file.bytes && actual.sha === file.sha256, "attachment GET digest " + path);
          proof.files.full++;
        }
      } else {
        const response = await get(entry.href);
        assert(response.status() === 200, entry.mode + " GET " + entry.href);
        const local = manifest.local_entries[entry.href];
        if (local) {
          const body = await response.text();
          if (local.path) assert(body.includes(local.path.replaceAll("&", "&amp;")), "explicit source path " + entry.href);
          if (entry.mode === "missing") assert(body.includes("原报告路径当前不可达"), "explicit missing state " + entry.href);
          assert(body.includes('href="' + href + '"') && body.includes("回原证据报告"), "local entry original return " + entry.href);
          proof.localReturns++;
        }
      }
    }
    proof.reports.push({href, links: report.links.length});
  }

  await page.goto(evidenceUrl);
  await link("45 点独立审查", page.locator("#ot-02a-review")).click();
  const reportUrl = page.url();
  for (const [expectedName, label] of [
    ["fresh-title-center-out.png", "成品中心展开"], ["fresh-machine-in.png", "成品第二次右退截图"],
    ["fresh-kazuma-later.png", "新开快照"], ["flow-kazuma-later.png", "流程快照"], ["old-kazuma-later.png", "旧档快照"],
    ["result.json", "构建回执"]
  ]) {
    const reportLink = link(label);
    assert((await reportLink.getAttribute("href")).endsWith("/" + expectedName), "original link " + label);
    await reportLink.click();
    if (expectedName.endsWith(".png")) {
      await page.waitForFunction(() => {
        const image = document.querySelector("img");
        return image?.complete && image.naturalWidth > 0 && image.naturalHeight > 0;
      });
      const dimensions = await page.locator("img").evaluate(image => [image.naturalWidth, image.naturalHeight]);
      proof.actual45Clicks.push({label, file: expectedName, dimensions});
    } else {
      const jsonText = await page.locator("body").innerText();
      const response = JSON.parse(jsonText);
      assert(response && Object.keys(response).length > 0, "build receipt is readable");
      proof.actual45Clicks.push({label, file: expectedName, jsonKeys: Object.keys(response).length});
    }
    await page.goBack();
    assert(page.url() === reportUrl, "attachment returns to the published report " + label);
  }
  await link("回固定证据").click();
  assert(new URL(page.url()).hash === "#ot-02a-review", "report returns to same evidence block");
  const denied = await get("/" + encodeURI("临时/Godot-r07-program-release-hotfix-r06/build-16-fast/flow-kazuma-first.png"));
  assert(denied.status() === 404, "unregistered neighboring PNG is still unavailable");
  proof.deniedNeighbor = denied.status();
  return proof;
}
