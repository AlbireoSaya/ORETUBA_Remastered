async page => {
  const origin = new URL(page.url()).origin;
  const link = (text, scope = page) => scope.getByRole("link", {name: text, exact: true});
  const assert = (ok, text) => { if (!ok) throw new Error(text + " @ " + decodeURIComponent(page.url())); };
  const get = (href, options) => page.request.get(new URL(href, origin).href, options);
  const lane = path => "/_original" + path;
  const query = (path, fields) => lane(path) + "?" + new URLSearchParams(fields).toString();
  page.setDefaultTimeout(12000);
  await page.goto(origin + "/readbook");
  await link("OT 原片逐句").click();
  assert(new URL(page.url()).pathname === lane(""), "readbook reaches the seek directory");
  const data = await (await get(lane("/lookup"))).json();
  const current = new URL(data.scenes["OT:s01_01a.sob"].director, origin);
  const sampleFile = new URL("../../../跨源对照/路线与读本-r09/原帧样本.json", current);
  const source = await (await get(sampleFile.href)).json();
  const samples = source.filter(item => data.rows[item.scene + "@" + item.h462]);
  const total = Object.keys(data.rows).length;
  const proof = {lookup: 0, paths: {}, samples: [], sourceLinks: 0, playbackStart: null};
  assert(total === 727, "all three approved original timelines must be present");
  for (const [key, scene] of Object.entries(data.scenes)) {
    const rows = Object.values(data.rows).filter(item => item.scene === key);
    const counts = await page.evaluate(async ({key, rows}) => {
      const route = "/_original/lookup";
      const requests = rows.flatMap(row => [["h462", row.h462, row], ["operand", row.operand, row]]);
      let checked = 0;
      const connections = 4;
      for (let start = 0; start < requests.length; start += connections) {
        checked += (await Promise.all(requests.slice(start, start + connections).map(async ([name, value, row]) => {
          const response = await fetch(route + "?" + new URLSearchParams({scene: key, [name]: value}));
          if (!response.ok) throw new Error(key + " " + name + " " + value);
          const actual = await response.json();
          if (actual.scene !== row.scene || actual.h462 !== row.h462 || actual.operand !== row.operand ||
              actual.line !== row.line || JSON.stringify(actual.points) !== JSON.stringify(row.points))
            throw new Error("lookup does not respect source offsets: " + key + " " + value);
          return 1;
        }))).length;
      }
      return checked;
    }, {key, rows});
    await page.goto(new URL(scene.director, origin).href);
    const director = page.locator('tr[id^="h462-"] a[data-nav="original-clip"]');
    await director.last().waitFor({state: "attached"});
    const links = await director.evaluateAll(anchors => anchors.map(a => [a.closest("tr").id, +new URL(a.href).searchParams.get("h462")]));
    assert(links.length === rows.length && links.every(([id, pc]) => id === "h462-" + pc), key + " director HTML anchors");
    const frameElement = page.locator("#scene-zh-reader");
    await frameElement.scrollIntoViewIfNeeded();
    const chinese = page.frameLocator("#scene-zh-reader");
    const read = chinese.locator('article[id^="line-"] a[data-nav="original-clip"]');
    await read.last().waitFor({state: "attached"});
    const found = await read.evaluateAll(anchors => anchors.map(a => [a.closest("article").id, +new URL(a.href).searchParams.get("h462")]));
    const byLine = Object.fromEntries(rows.map(row => [row.line, row.h462]));
    assert(found.length === rows.length && found.every(([id, pc]) => byLine[id] === pc), key + " Chinese reading HTML anchors");
    proof.lookup += counts;
    proof.sourceLinks += links.length + found.length;
    proof.paths[key] = {director: links.length, chinese: found.length};

    if (key === "OT:s01_01a.sob") {
      await link("看该句原片", chinese.locator("#line-13")).click();
      assert(new URL(page.url()).searchParams.get("h462") === "912", "real Chinese sentence opens its original image");
      await link("回导演稿同一原位").click();
      assert(new URL(page.url()).hash === "#h462-912", "original movie returns to exact source position");
    }
  }

  for (const sample of samples) {
    const path = data.scenes[sample.scene].director + "#h462-" + sample.h462;
    await page.goto(new URL(path, origin).href);
    await link("看该句原片", page.locator("#h462-" + sample.h462)).click();
    if (sample.at !== "caption") {
      await link(sample.at === "glyph" ? "实见首字" : "匹配到的声起").click();
    }
    assert(new URL(page.url()).searchParams.get("h462") === String(sample.h462), "same clip row after choice");
    assert(Number(await page.locator("#picked-second").innerText()) === sample.s, "clip position label agrees with source");
    const image = page.locator("#original-frame");
    const bytes = await image.evaluate(async img => {
      await img.decode();
      const request = await fetch(img.currentSrc);
      const bitmap = await createImageBitmap(await request.blob(), {colorSpaceConversion: "none"});
      const canvas = document.createElement("canvas");
      canvas.width = img.naturalWidth;
      canvas.height = img.naturalHeight;
      const context = canvas.getContext("2d");
      context.drawImage(bitmap, 0, 0);
      bitmap.close();
      const rgba = context.getImageData(0, 0, canvas.width, canvas.height).data;
      const rgb = new Uint8Array(canvas.width * canvas.height * 3);
      for (let id = 0, out = 0; id < rgba.length; id += 4) {
        rgb[out++] = rgba[id];
        rgb[out++] = rgba[id + 1];
        rgb[out++] = rgba[id + 2];
      }
      const hash = new Uint8Array(await window.crypto.subtle.digest("SHA-256", rgb));
      return {width: canvas.width, height: canvas.height,
        sha: Array.from(hash, value => value.toString(16).padStart(2, "0")).join("")};
    });
    assert(bytes.width === 800 && bytes.height === 600 && bytes.sha === sample.rgb24_sha256,
      "actual rendered pixels do not match raw original position " + JSON.stringify(bytes));
    const form = page.locator('form[action^="/_original/play"]');
    const play = form.getByRole("button", {name: "从该时刻播放原片（ffplay）"});
    await play.waitFor();
    assert((await form.getAttribute("action")).endsWith("at=" + sample.at), "native playback uses the selected original clock");
    if (sample.scene === "OT:s01_01a.sob" && sample.h462 === 912 && sample.at === "caption") {
      const [started] = await Promise.all([
        page.waitForResponse(response => new URL(response.url()).pathname === lane("/play") &&
          response.request().method() === "POST"),
        play.click()
      ]);
      assert(started.status() === 303, "reader opened the native player and returned to the source frame");
      proof.playbackStart = {h462: sample.h462, at: sample.at, redirect: started.status()};
    }
    const voice = data.rows[sample.scene + "@" + sample.h462].points.voice;
    if (!voice) {
      assert(await page.getByText("该原位无新语音请求。", {exact: true}).count() === 1, "no fabricated silent voice point");
    }
    await link("回导演稿同一原位").click();
    assert(new URL(page.url()).hash === "#h462-" + sample.h462, "point returns to exact frame's source line");
    proof.samples.push({scene: sample.scene, h462: sample.h462, at: sample.at, clip: sample.clip, s: sample.s,
      rgb24_sha256: bytes.sha, width: bytes.width, height: bytes.height});
  }
  const exactDuplicateA = data.rows["OT:s01_02c.sob@10184"];
  const exactDuplicateB = data.rows["OT:s01_02c.sob@13856"];
  assert(exactDuplicateA.voice_token === exactDuplicateB.voice_token &&
    exactDuplicateA.points.voice.s !== exactDuplicateB.points.voice.s, "repeated audio source retains separate original times");
  const repeatedCaption = [6684, 12716, 18472, 47496].map(h462 =>
    proof.samples.find(sample => sample.scene === "OT:s01_02a.sob" && sample.h462 === h462));
  assert(repeatedCaption.every(Boolean) &&
    new Set(repeatedCaption.map(sample => sample.s)).size === 4 &&
    new Set(repeatedCaption.map(sample => sample.rgb24_sha256)).size === 4,
    "repeated caption lines retain their four different original frames");
  for (const fields of [
    {scene: "OT:s01_01a.sob", h462: 4224, at: "voice"},
    {scene: "OT:s01_02d2.sob", h462: 972},
    {scene: "OT:s01_02e.sob", h462: 848},
    {scene: "OT:s01_01a.sob", h462: 912, operand: 1000}
  ]) assert((await get(query("/lookup", fields))).status() === 404, "unsupported point must remain absent " + JSON.stringify(fields));
  for (const clip of Object.values(data.clips)) {
    const range = await get(clip.url, {headers: {Range: "bytes=0-63"}});
    assert(range.status() === 206 && range.headers()["content-range"] === "bytes 0-63/" + clip.bytes,
      "original media remains streamable over fixed range");
  }
  return proof;
}
