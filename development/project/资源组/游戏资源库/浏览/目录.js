"use strict";

const element = id => document.getElementById(id);
const controls = ["query", "source", "category", "layer", "availability"];
const PAGE_SIZE = 36;
const layerNames = {
  master: "超分母版", result: "超分成果", fallback: "当前回退",
  original: "原件", derivative: "其他变体",
};
const availabilityNames = { available: "已有文件", missing: "待补", review: "待核", index: "仅索引" };
const sourceNames = {
  OT: "OT 本篇", OTA: "OTA After Story", OTV: "OTV PSV", OTR: "OTR R 版", NP: "NP NavelPlus",
};
const statusNames = {
  selected: "已收录", candidate: "候选", historical: "历史", available: "可用原件",
  unavailable: "待补", completed: "已完成", pending: "待处理", archived: "已归档",
};
const relationNames = { art: "已核同原画", exact: "精确内容一致", source: "原件", shared_video: "共用影片文件" };
const normalize = value => String(value ?? "").normalize("NFKC").toLowerCase().replaceAll("\\", "/");
const num = value => value.toLocaleString("zh-CN");

function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text != null) result.textContent = text;
  if (className) result.className = className;
  return result;
}

function link(label, href) {
  const result = node("a", label);
  result.href = href;
  result.target = "_blank";
  result.rel = "noopener";
  return result;
}

function optionList(id, pairs) {
  for (const [key, label] of pairs) {
    const option = node("option", label);
    option.value = key;
    element(id).append(option);
  }
}

function scopeLabel(binding, source) {
  if (binding.status === "verified") return "运行验证已通过";
  if (binding.scope) {
    return source && source !== binding.scope.source
      ? `${source} 未有此文件的用点运行验证`
      : `${binding.scope.source} 局部几何绑定已核`;
  }
  if (binding.status === "pending") return "运行验证待做";
  if (binding.status === "unverified") return "运行未验证";
  return binding.status ? "运行状态 " + binding.status : "";
}

function appendBindingDetails(result, binding, displayedSource, origins) {
  if (binding.detail) result.append(node("p", binding.detail, "muted"));
  const scope = binding.scope;
  if (!scope) return;
  const dimensions = scope.nativeSize?.join("×");
  const details = [scope.source, scope.key, dimensions && `原生逻辑画布 ${dimensions}`,
    scope.origin && `原点 (${scope.origin.join(", ")})`,
    [scope.scene, scope.site == null ? "" : `@${scope.site}`].filter(Boolean).join(""),
    scope.useIds.length && `用点 ID ${scope.useIds.join(" / ")}`];
  const evidence = node("p", details.filter(Boolean).join(" · "), "technical muted");
  if (!displayedSource || displayedSource === scope.source) {
    result.append(evidence);
    return;
  }
  for (const original of origins.filter(item => item.source === displayedSource)) {
    const nativeSize = original.size?.join("×");
    result.append(node("p", [`${displayedSource} 图录原件`, original.key,
      nativeSize && `原件尺寸 ${nativeSize}`].filter(Boolean).join(" · "), "technical muted"));
  }
  const otherSource = node("details");
  otherSource.append(node("summary", `仅适用于 ${scope.source} 的局部几何绑定`, "muted"), evidence);
  result.append(otherSource);
}

function searchable(group, labels) {
  const values = [group.name, ...group.categories.map(key => labels[key]), ...group.sources];
  for (const member of group.origins) values.push(member.name, member.key, member.locator);
  for (const asset of group.files) {
    values.push(asset.label, asset.path, asset.representation, statusNames[asset.status],
                availabilityNames[asset.availability], ...asset.jobs, ...asset.aliases, ...asset.owners);
    if (asset.visualReview) values.push("目视通过", "已采用补块");
    for (const layer of asset.layers) values.push(layerNames[layer]);
    for (const purpose of asset.purposes) values.push(purpose);
  }
  return normalize(values.join("\n"));
}

function mediaLabel(asset) {
  const size = asset.size?.join("×");
  const [numerator, denominator = 1] = String(asset.fps ?? 0).split("/").map(Number);
  const fps = numerator / denominator;
  const timed = [Number.isFinite(fps) && fps > 0 ? `${Number(fps.toFixed(2))} fps` : "",
                 Number.isFinite(asset.duration) ? `${asset.duration.toFixed(2)} 秒` : ""];
  return [size, ...timed].filter(Boolean).join(" · ");
}

function fileEntry(asset, categoryNames, displayedSource, origins) {
  const titles = node("div", null, "chips");
  titles.append(node("strong", asset.label));
  for (const layer of asset.layers) {
    const planned = !asset.href && ["master", "result"].includes(layer);
    titles.append(node("span", (planned ? "计划" : "") + layerNames[layer], "token"));
  }
  const availability = availabilityNames[asset.availability];
  titles.append(node("span", availability, asset.availability === "available" ? "token" : "token wait"));
  if (asset.visualReview) {
    titles.append(node("span", `目视通过 · ${asset.visualReview.number} · ${asset.visualReview.source}`, "token"));
    titles.append(node("span", "已采用补块", "token"));
  }
  if (asset.adult) titles.append(node("span", "成人画面", "token wait"));
  const result = node("li", null, "file");
  result.append(titles);

  const format = mediaLabel(asset);
  const runtimeLabel = asset.visualReview && asset.binding.status === "pending"
    ? "Godot 运行未验证" : scopeLabel(asset.binding, displayedSource);
  const facts = [
    asset.sources.join(" / "), asset.categories.map(key => categoryNames[key]).join(" / "), format,
    statusNames[asset.status], statusNames[asset.completion], runtimeLabel,
  ].filter(Boolean);
  if (facts.length) result.append(node("p", [...new Set(facts)].join(" · "), "muted"));
  appendBindingDetails(result, asset.binding, displayedSource, origins);
  if (asset.jobs.length) result.append(node("p", `工单 ${asset.jobs.join(" / ")}`, "technical"));
  if (asset.purposes.length) result.append(node("p", asset.purposes.join(" · "), "muted"));
  const aliases = asset.aliases.filter(alias => !asset.jobs.includes(alias));
  if (aliases.length) result.append(node("p", `检索别名 ${aliases.join(" / ")}`, "technical muted"));
  if (asset.owners.length) {
    const keys = node("details");
    keys.append(node("summary", "选用原件与关联素材键", "muted"));
    const list = node("ul", null, "origin technical");
    for (const owner of asset.owners) list.append(node("li", owner));
    keys.append(list);
    result.append(keys);
  }
  if (asset.reason) result.append(node("p", asset.reason, "muted"));
  if (asset.path) result.append(node("p", asset.path, "path"));
  if (asset.href) result.append(link(asset.adult ? "打开成人画面文件 ↗" : "打开文件 ↗", asset.href));
  return result;
}

function groupDetails(group, selectedFiles, categoryNames, displayedSource) {
  const body = node("div", null, "entry-body");
  const list = node("ul", null, "assets");
  for (const file of selectedFiles.filter(item => item.status !== "historical")) {
    list.append(fileEntry(file, categoryNames, displayedSource, group.origins));
  }
  body.append(list);
  const otherFiles = group.files.filter(file => !selectedFiles.includes(file));
  for (const [label, files] of [
    ["历史文件", selectedFiles.filter(item => item.status === "historical")],
    ["同条目其他文件", otherFiles],
  ]) {
    if (!files.length) continue;
    const others = node("details");
    const otherList = node("ul", null, "assets");
    for (const file of files) otherList.append(fileEntry(file, categoryNames, displayedSource, group.origins));
    others.append(node("summary", `${label}（${num(files.length)}）`), otherList);
    body.append(others);
  }
  if (group.origins.length) {
    const origins = node("details");
    const relation = relationNames[group.relation];
    origins.append(node("summary", `${relation ? relation + " · " : ""}原名、别名和来源（${num(group.origins.length)}）`));
    const originalList = node("ul", null, "origin");
    for (const original of group.origins) {
      const line = node("li", null, "technical");
      const headings = [original.source, original.name, original.size?.join("×"), ...original.categories.map(key => categoryNames[key])];
      line.append(node("strong", headings.filter(Boolean).join(" · ")));
      line.append(node("p", original.key, "muted"));
      if (original.locator) line.append(node("p", `原档定位 ${original.locator}`, "path"));
      originalList.append(line);
    }
    origins.append(originalList);
    body.append(origins);
  }
  if (group.gallery) body.append(link("在五源原画图录中查此条目 ↗", group.gallery));
  return body;
}

function groupEntry(group, files, categoryNames, displayedSource) {
  const entry = node("details", null, "entry");
  const summary = node("summary");
  const name = node("div", null, "resource-name");
  name.append(node("strong", group.name));
  const aliases = [...new Set(group.origins.map(origin => origin.name))].filter(value => value !== group.name);
  if (aliases.length) name.append(node("p", aliases.slice(0, 3).join(" / ") + (aliases.length > 3 ? " …" : ""), "muted"));
  const categories = node("div", null, "muted");
  categories.append(node("p", group.categories.map(key => categoryNames[key]).join(" · ")));
  categories.append(node("p", group.sources.join(" / ")));
  const badges = node("div", null, "chips");
  for (const [key, label] of Object.entries(layerNames)) {
    const count = files.filter(file => file.layers.includes(key) && file.availability === "available").length;
    if (count) badges.append(node("span", `${label} ${count}`, "token"));
  }
  const missing = files.filter(file => file.availability === "missing").length;
  const review = files.filter(file => file.availability === "review").length;
  const reviewed = files.filter(file => file.visualReview).length;
  if (reviewed) badges.append(node("span", `目视通过 ${reviewed}`, "token"));
  if (missing) badges.append(node("span", `待补 ${missing}`, "token wait"));
  if (review) badges.append(node("span", `待核 ${review}`, "token wait"));
  if (!badges.children.length) badges.append(node("span", "仅索引", "token"));
  summary.append(name, categories, badges);
  entry.append(summary);
  entry.addEventListener("toggle", () => {
    if (entry.open && entry.children.length === 1) entry.append(groupDetails(group, files, categoryNames, displayedSource));
  });
  return entry;
}

async function readCatalog() {
  const payload = element("catalog");
  const binary = Uint8Array.from(atob(payload.textContent.trim()), character => character.charCodeAt(0));
  payload.remove();
  const decoded = new Blob([binary]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(decoded).json();
}

function initialize(data) {
  let page = 0, matches = [], debounce, visualOnly = false;
  const categories = data.categories;
  for (const group of data.groups) group.search = searchable(group, categories);
  optionList("source", Object.entries(sourceNames));
  optionList("category", Object.entries(categories));
  optionList("layer", Object.entries(layerNames));
  optionList("availability", Object.entries(availabilityNames));
  const quick = [
    ["layer", "master", "超分母版"], ["layer", "result", "超分成果"],
    ["layer", "fallback", "当前回退"], ["availability", "missing", "待补"],
  ].map(([field, value, label]) => {
    const button = node("button", label);
    button.type = "button";
    button.addEventListener("click", () => {
      const fieldNode = element(field);
      fieldNode.value = fieldNode.value === value ? "" : value;
      filter();
    });
    element("quick").append(button);
    return { button, field, value };
  });
  const visualButton = data.reviewedJobs ? node("button", `目视通过 · ${num(data.reviewedJobs)} 项`) : null;
  if (visualButton) {
    visualButton.type = "button";
    visualButton.addEventListener("click", () => {
      visualOnly = !visualOnly;
      filter();
    });
    element("quick").append(visualButton);
  }

  function filter() {
    clearTimeout(debounce);
    const terms = normalize(element("query").value).trim().split(/\s+/).filter(Boolean);
    const source = element("source").value;
    const category = element("category").value;
    const layer = element("layer").value;
    const availability = element("availability").value;
    matches = [];
    for (const group of data.groups) {
      if ((source && !group.sources.includes(source)) || (category && !group.categories.includes(category))) continue;
      if (!terms.every(term => group.search.includes(term))) continue;
      const files = group.files.filter(file =>
        (!source || file.sources.includes(source)) && (!category || file.categories.includes(category)) &&
        (!layer || file.layers.includes(layer)) && (!availability || file.availability === availability) &&
        (!visualOnly || file.visualReview));
      if (files.length) matches.push([group, files]);
    }
    for (const {button, field, value} of quick) button.setAttribute("aria-pressed", String(element(field).value === value));
    if (visualButton) visualButton.setAttribute("aria-pressed", String(visualOnly));
    page = 0;
    paint();
  }

  function paint() {
    const pages = Math.ceil(matches.length / PAGE_SIZE);
    const listed = matches.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
    const state = element("state");
    state.replaceChildren(node("b", num(matches.length)), document.createTextNode(" 个资源条目"));
    element("pager").hidden = pages <= 1;
    element("page").textContent = `${num(page + 1)} / ${num(pages)}`;
    element("previous").disabled = page <= 0;
    element("next").disabled = page + 1 >= pages;
    const listing = element("listing");
    const displayedSource = element("source").value;
    listing.replaceChildren(...listed.map(([group, files]) => groupEntry(group, files, categories, displayedSource)));
    if (!listed.length) listing.append(node("p", "没有匹配项。可缩短原名或清除筛选。", "empty"));
  }

  element("query").addEventListener("input", () => {
    clearTimeout(debounce);
    debounce = setTimeout(filter, 70);
  });
  for (const id of controls.slice(1)) element(id).addEventListener("change", filter);
  element("reset").addEventListener("click", () => {
    for (const id of controls) element(id).value = "";
    visualOnly = false;
    element("query").focus();
    filter();
  });
  element("previous").addEventListener("click", () => { --page; paint(); });
  element("next").addEventListener("click", () => { ++page; paint(); });
  element("version").textContent = `${data.version} · 索引 ${data.catalog} · ${data.date} · 相对路径从游戏资源库起算`;
  filter();
}

readCatalog().then(initialize).catch(error => {
  console.error(error);
  element("state").textContent = "本地目录读取失败。请用当前版本的 Edge 或 Chrome 打开，或重新生成目录。";
});
