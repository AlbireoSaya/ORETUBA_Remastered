"use strict";

document.addEventListener("DOMContentLoaded", () => {
 const data = window.PortraitExpressions;
 const $ = id => document.getElementById(id);
 const element = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
 };
 const showState = (title, message) => {
  $("selected").hidden = true;
  $("empty").hidden = false;
  $("empty-title").textContent = title;
  $("empty-note").textContent = message;
 };
 if (!data || !data.cards || !data.families || data.schema !== "five-source-portrait-expressions/1") {
  $("found").textContent = "差分索引未载入";
  $("filters").hidden = true;
  $("pages").hidden = true;
  $("reset").disabled = true;
  showState("没有载入立绘差分索引", "请从包含 portrait-expressions.js 和预览目录的完整图录打开。");
  return;
 }

 const status = {
  replace_original_rgba_rectangle: ["patch", "补块"],
  full_png_base: ["base", "基图"],
  full_png_unchanged: ["full", "整图保留"],
 };
 const knownCharacters = {asu:"明日香", hiy:"日和子"};
 const wholeReasons = {
  native_locality_or_pure_face_uncertain:"原画布上的差异尚不能确认为可独立替换的脸部，保留整图。",
  whole_original_retained:"储存完整原图。",
  exact_canvas_alias_without_distinct_face_patch:"原图画布对应，未发现可单列的脸部补块。",
  no_safe_pose_neighbour_observed:"未找到可安全共用基图的姿势。",
  original_independent_local_effect_retained:"原图有独立的局部效果，保留整图。",
  profitable_direct_alternative_without_selected_one_base:"已有可用的替代对照，当前储存方案仍保留整图。",
 };
 const format = n => Number(n).toLocaleString("zh-CN");
 const sizeLabel = size => Array.isArray(size) && size.length === 2 ? size.join("×") : "原尺寸未登记";
 const galleryRoot = new URL("../", location.href);
 const pageSize = 16;
 const localeSort = (a, b) => a.localeCompare(b, "zh-CN", {numeric:true});
 const targetCode = (record, label) => {
  const prefix = String(record.name || "").toLowerCase().replace(/^(?:st|np|ot|ota|otr|otv)[_\-]/, "").match(/^[a-z]{2,}/);
  return String(label || prefix?.[0] || "").toLowerCase();
 };
 const references = source => source && [source.source, source.key, source.name];
 const cardSources = row => new Set([row.target.source, ...(row.source_members || []).map(value => value.source)]);
 const labelOf = record => record ? [record.source, record.name].filter(Boolean).join(" · ") : "";
 function mediaUrl(value) {
  const path = typeof value === "object" && value ? value.url : value;
  if (!path || typeof path !== "string") return null;
  try {
   const resolved = new URL(path, galleryRoot);
   return ["file:", "http:", "https:"].includes(resolved.protocol) ? resolved.href : null;
  } catch {
   return null;
  }
 }
 function link(url, label) {
  const anchor = element("a", label, "outline");
  anchor.href = url;
  anchor.target = "_blank";
  anchor.rel = "noopener";
  return anchor;
 }
 function pair(container, name, value) {
  if (value == null || value === "") return;
  const row = element("div");
  row.append(element("dt", name), element("dd", value));
  container.append(row);
 }
 function option(select, key, label) {
  const entry = element("option", label);
  entry.value = key;
  select.append(entry);
 }
 function firstUsefulName(family, key) {
  if (family.label && family.label !== key) return family.label;
  const names = family.featured_names || family.names;
  return Array.isArray(names) && names.length ? names.slice(0,2).join(" / ") : null;
 }
 function familyCharacter(row, family) {
  const metadata = row.character || family.character || {};
  const rawKey = row.character_code || row.character_key || family.character_key || metadata.key || metadata.code;
  const code = targetCode(row.target, rawKey);
  const suppliedLabel = row.character_name || (typeof row.character === "string" ? row.character : "")
    || family.character_name || metadata.label || metadata.name;
  const named = suppliedLabel && suppliedLabel.toLowerCase() !== code ? suppliedLabel : knownCharacters[code];
  return {key: named ? `${code}:${named}` : code || "unknown",
          label: named ? `${named}${code ? " · "+ code.toUpperCase() : ""}` : code.toUpperCase() || "原角色未编号",
          search: [code, named, ...(row.character_aliases || [])].filter(Boolean).join(" ")};
 }
 const characters = new Map(), families = new Map(), sources = new Set();
 const worklist = data.art_worklist;
 const worklistRoles = {master:"立绘主图",exact_component:"表情组件",retained_component:"表情组件",
                        retained_full:"整图版本",non_portrait:"其它原画"};
 const retiredCards = new Map();
 for (const [alias,id] of Object.entries(data.card_aliases || {})) {
  if (!retiredCards.has(id)) retiredCards.set(id,[]);
  retiredCards.get(id).push(alias);
 }
 const rows = Object.entries(data.cards).filter(([,row]) => row?.target && status[row.status]).map(([id,row]) => {
  const details = data.families[row.pose_family] || {};
  const character = familyCharacter(row, details);
  const names = firstUsefulName(details, row.pose_family) || row.target.name;
  const familySize = Array.isArray(details.cards) ? details.cards.length : details.cards;
  const familyName = `${names}${familySize ? " · "+ format(familySize) +" 张" : ""}`;
  const knownSources = cardSources(row);
  characters.set(character.key, character.label);
  if (!families.has(row.pose_family)) families.set(row.pose_family, familyName);
  for (const name of knownSources) if (name) sources.add(name);
  const workGroup = worklist?.groups[row.art_worklist?.group_id];
  const query = [
   workGroup?.id, workGroup?.character,
   ...(row.original_effect_variants || []).flatMap(effect=>[effect.name,effect.title,...effect.aliases]),
   id, row.pose_family, names, character.key, character.label, character.search, ...(retiredCards.get(id) || []),
   ...references(row.target), ...(references(row.base) || []),
   ...(row.source_members || []).flatMap(member => references(member) || []),
  ].join(" ").toLowerCase();
  return {...row,id,character,familyName,knownSources,query,workGroup,kind:status[row.status][0], label:status[row.status][1]};
 });
 if (!rows.length) {
  $("found").textContent = "没有立绘条目";
  $("pages").hidden = true;
  showState("差分索引为空", "返回图录查看普通素材。");
  return;
 }
 const countByKind = Object.create(null);
 for (const row of rows) countByKind[row.kind] = (countByKind[row.kind] || 0) + 1;
 for (const [name, amount] of [["纳入差分研究的原画",rows.length],["补块",countByKind.patch || 0],
                                ["基图",countByKind.base || 0],["整图",countByKind.full || 0]]) {
  pair($("facts"), name, format(amount));
 }
 for (const [key,label] of [...characters].sort((a,b) => localeSort(a[1],b[1]))) option($("character"),key,label);
 for (const [key,label] of [...families].sort((a,b) => localeSort(a[1],b[1]))) option($("family"),key,label);
 for (const source of ["OT", "OTA", "OTV", "OTR", "NP"].filter(s => sources.has(s))) option($("source"),source,source);

 const byId = new Map(rows.map(row => [row.id,row]));
 const effects = rows.flatMap(row=>(row.original_effect_variants || []).map(effect=>({card:row.id,...effect})));
 const cardFromLocation = () => {
  const id = new URLSearchParams(location.hash.slice(1)).get("card");
  return byId.get(id) || byId.get(data.card_aliases?.[id]);
 };
 const initialCard = cardFromLocation();
 const scopes = worklist ? [
  ["main","立绘主图",worklist.counts.masters],
  ["all","原始版本索引",rows.length],
  ["component","表情组件",worklist.counts.component_cards],
 ] : [];
 let scope = worklist && (!initialCard || initialCard.art_worklist?.role==="master") ? "main" : "all";
 let selected = initialCard || rows.find(row=>scope==="main" ? row.art_worklist?.role==="master" : row.kind==="patch") || rows[0];
 const scopeControls=$("portrait-scope");
 for (const [key,label,count] of scopes) {
  const button=element("button",`${label} · ${format(count)}`);
  button.type="button";
  button.dataset.scope=key;
  button.addEventListener("click",()=>{ scope=key; page=0; filterRows(); });
  scopeControls.append(button);
 }
 scopeControls.hidden=!scopes.length;
 let hits = [], page = 0, view = "compare";
 const filters = ["find", "character", "family", "source", "kind"];
 $("filters").addEventListener("submit", event => event.preventDefault());
 for (const filter of filters) {
  $(filter).addEventListener("input", () => {page=0; filterRows();});
 }
 $("reset").addEventListener("click", () => {
  for (const filter of filters) $(filter).value="";
  page=0;
  filterRows();
  $("find").focus();
 });
 $("previous").addEventListener("click", () => { page--; selectPage(); });
 $("next").addEventListener("click", () => { page++; selectPage(); });
 $("use-family").addEventListener("click", () => {
  for (const name of filters) $(name).value="";
  $("family").value=selected.pose_family;
  scope="all";
  page=0;
  filterRows();
 });
 for (const button of $("views").querySelectorAll("button")) {
  button.addEventListener("click", () => { view=button.dataset.view; paintCase(); });
 }
 $("overlay").addEventListener("change", paintCase);
 window.addEventListener("hashchange",()=>{
  const requested=cardFromLocation();
  if (!requested || requested===selected) return;
  for (const filter of filters) $(filter).value="";
  scope=worklist && requested.art_worklist?.role==="master" ? "main" : "all";
  page=0;
  select(requested,false);
  filterRows();
 });

 function filterRows() {
  const words = $("find").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const character=$("character").value, family=$("family").value, source=$("source").value, kind=$("kind").value;
  const pool=rows.filter(row => words.every(word => row.query.includes(word))
                         && (!character || row.character.key === character)
                         && (!family || row.pose_family === family)
                         && (!source || row.knownSources.has(source))
                         && (!kind || row.kind === kind));
  const matchedEffects=words.length ? effects.filter(effect=>{
   const names=[effect.name,effect.title,...effect.aliases].join(" ").toLowerCase();
   return words.every(word=>names.includes(word));
  }) : [];
  $("effect-results").replaceChildren(...matchedEffects.map(effect=>galleryLink(effect.card,effect,`${effect.name} · ${effect.title}`)));
  if (scope==="main") {
   const matchingMains=new Set(pool.map(row=>row.workGroup?.main_card));
   hits=rows.filter(row=>matchingMains.has(row.id));
  } else if (scope==="component") {
   hits=pool.filter(row=>["exact_component","retained_component"].includes(row.art_worklist?.role));
  } else hits=pool;
  if (!selected || !hits.includes(selected)) {
   select(hits[0] || null, false);
  }
  page = selected ? Math.floor(hits.indexOf(selected)/pageSize) : 0;
  paintResults();
  paintCase();
 }
 function selectPage() {
  const row = hits.slice(page*pageSize, (page+1)*pageSize)[0];
  select(row || null, true);
 }
 function select(row, draw) {
  selected=row;
  view="compare";
  if (row) {
   const state=new URLSearchParams({card:row.id});
   history.replaceState(null,"",`#${state}`);
  }
  if (draw) { paintResults(); paintCase(); }
 }
 function paintResults() {
  const pages=Math.ceil(hits.length/pageSize);
  $("found").textContent=`${format(hits.length)} ${scope==="main" ? "张主图" : scope==="component" ? "个表情组件" : "张符合"}`;
  for (const button of scopeControls.children) button.setAttribute("aria-pressed",String(button.dataset.scope===scope));
  $("page-number").textContent=pages ? `${page+1} / ${pages}` : "0 / 0";
  $("previous").disabled=page===0;
  $("next").disabled=page+1>=pages;
  const buffer=document.createDocumentFragment();
  for (const row of hits.slice(page*pageSize,(page+1)*pageSize)) {
   const item=element("li");
   const button=element("button",null,"result-button");
   button.type="button";
   button.setAttribute("aria-pressed",String(selected?.id===row.id));
   const picture=element("span",null,"thumb");
   const imagePath=mediaUrl(row.target.preview);
   if (imagePath) {
    const img=element("img");
    img.src=imagePath;
    img.alt="";
    img.loading="lazy";
    img.decoding="async";
    img.addEventListener("error",() => img.remove());
    picture.append(img);
   }
   const text=element("span",null,"result-copy");
   text.append(element("strong",row.target.name), element("small",`${row.target.source} · ${row.label}`));
   button.append(picture,text);
   button.addEventListener("click",() => {
    select(row,false);
    for (const child of $("rows").querySelectorAll("button")) child.setAttribute("aria-pressed",String(child===button));
    paintCase();
   });
   item.append(button);
   buffer.append(item);
  }
  $("rows").replaceChildren(buffer);
 }

 function validBox(rect, size) {
  return Array.isArray(rect) && rect.length===4 && Array.isArray(size) && size.length===2
    && rect.every(Number.isFinite) && rect[0]>=0 && rect[1]>=0 && rect[2]>rect[0] && rect[3]>rect[1]
    && rect[2]<=size[0] && rect[3]<=size[1];
 }
 function outlineFor(rect, size) {
  const ns="http://www.w3.org/2000/svg";
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox",`0 0 ${size[0]} ${size[1]}`);
  svg.setAttribute("preserveAspectRatio","none");
  svg.setAttribute("aria-hidden","true");
  for (const kind of ["outside", "marked"]) {
   const box=document.createElementNS(ns,"rect");
   box.classList.add(kind);
   const values={x:rect[0], y:rect[1], width:rect[2]-rect[0], height:rect[3]-rect[1]};
   for (const [name,value] of Object.entries(values)) box.setAttribute(name,String(value));
   svg.append(box);
  }
  return svg;
 }
 function illustration(title, image, size, rect=null, patch=false) {
  const figure=element("figure");
  const frame=element("div",null,"stage");
  const label=element("figcaption",title);
  const src=mediaUrl(image);
  if (!src) {
   frame.append(element("p","这张预览未随索引发布。","image-missing"));
  } else {
   const canvas=element("div",null,"canvas");
   const dims = Array.isArray(size) && size[0]>0 && size[1]>0 ? size : [4,3];
   canvas.style.aspectRatio=`${dims[0]} / ${dims[1]}`;
   canvas.style.maxWidth=`${Math.round((patch ? 228 : 400)*dims[0]/dims[1])}px`;
   const img=element("img");
   img.alt=title;
   img.src=src;
   img.decoding="async";
   img.addEventListener("error",() => frame.replaceChildren(element("p","本地预览文件打不开，可从图录按原键导出。","image-missing")));
   canvas.append(img);
   if (validBox(rect,dims)) canvas.append(outlineFor(rect,dims));
   frame.append(canvas);
  }
  figure.append(frame,label);
  return figure;
 }
 function baseCrop(base, patch, rect) {
  const width=rect[2]-rect[0], height=rect[3]-rect[1];
  if (mediaUrl(patch.base_crop_preview)) {
   return illustration("基图实际局部 · 按贴图平移",patch.base_crop_preview,[width,height],null,true);
  }
  const full=mediaUrl(base.full_url);
  const title=full ? "基图原尺寸局部 · 按贴图平移" : "基图缩略放大 · 按贴图平移";
  const figure=illustration(title,full || base.preview,[width,height],null,true);
  const image=figure.querySelector("img");
  if (image && base.size?.length===2) {
   const [x,y]=patch.translation || [0,0];
   image.parentElement.classList.add("crop");
   image.style.width=`${base.size[0]*100/width}%`;
   image.style.height=`${base.size[1]*100/height}%`;
   image.style.left=`${(x-rect[0])*100/width}%`;
   image.style.top=`${(y-rect[1])*100/height}%`;
  }
  return figure;
 }
 function galleryLink(row, original, label) {
  const page=new URL("index.html",galleryRoot);
  page.search=new URLSearchParams({card:row,source:original.source,key:original.key});
  return link(page.href,label);
 }
 function showCommand(text, label) {
  const section=element("details",null,"identity");
  section.append(element("summary",label));
  const control=element("textarea");
  control.value=text;
  control.readOnly=true;
  control.rows=2;
  control.className="command";
  control.setAttribute("aria-label",label);
  const copy=element("button","复制命令","outline");
  copy.type="button";
  copy.addEventListener("click",async () => {
   try {
    await navigator.clipboard.writeText(text);
    copy.textContent="已复制";
   } catch {
    control.focus();
    control.select();
    copy.textContent="已选中，可按 Ctrl+C";
   }
  });
  section.append(control,copy);
  return section;
 }

 function paintCase() {
  if (!selected) {
   showState("没有符合条件的立绘","清空筛选，或输入原文件名、角色名和素材键。");
   return;
  }
  $("empty").hidden=true;
  $("selected").hidden=false;
  const row=selected, target=row.target, base=row.base, patch=row.patch, rebuilt=row.reconstruction;
  const rect=patch?.rect || row.overlay?.rect;
  const goodRect=validBox(rect,target.size);
  const verified=rebuilt?.verified===true && !!target.rgba_sha256 && rebuilt.rgba_sha256===target.rgba_sha256;
  const canPatch=!!mediaUrl(patch?.url) && goodRect;
  const canRebuild=!!mediaUrl(rebuilt?.preview);
  if ((view==="patch" && !canPatch) || (view==="reconstruction" && !canRebuild)) view="compare";
  $("case-name").textContent=target.name;
  $("case-meta").textContent=`${target.source} · ${row.label} · ${row.familyName}`;
  const familyCount=data.families[row.pose_family]?.cards;
  $("use-family").disabled=Array.isArray(familyCount) && familyCount.length<2;
  for (const button of $("views").querySelectorAll("button")) {
   button.disabled=(button.dataset.view==="patch" && !canPatch) || (button.dataset.view==="reconstruction" && !canRebuild);
   button.setAttribute("aria-pressed",String(button.dataset.view===view));
  }
  $("overlay-control").hidden=!goodRect;
  const shownRect=$("overlay").checked && goodRect ? rect : null;
  const panels=[];
  switch (view) {
   case "patch":
    panels.push(illustration(`目标原图 · ${labelOf(target)}`,target.preview,target.size,shownRect));
    if (base) panels.push(baseCrop(base,patch,rect));
    panels.push(illustration("实际保存的 RGBA 补块",patch.url,[patch.width || rect[2]-rect[0],patch.height || rect[3]-rect[1]],null,true));
    break;
   case "reconstruction":
    panels.push(illustration(`目标原图 · ${labelOf(target)}`,target.preview,target.size,shownRect));
    panels.push(illustration("拼回图 · 解码并覆盖 RGBA 后",rebuilt.preview,target.size,shownRect));
    break;
   default:
    if (base) panels.push(illustration(`基图 · ${labelOf(base)}`,base.preview,base.size));
    panels.push(illustration(`目标原图 · ${labelOf(target)}`,target.preview,target.size,shownRect));
    break;
  }
  $("comparison").dataset.count=String(panels.length);
  $("comparison").replaceChildren(...panels);
  $("legend").hidden=!shownRect;
  const note=$("comparison-note");
  note.textContent=view==="reconstruction" && rebuilt.preview_reused
   ? "拼回帧已独立解码并核验。拼回缩略与目标缩略的文件字节一致，因此共用该缩略。"
   : row.kind==="base" ? "这张原图作为本姿势的基图。可在同姿势族里选择补块条目对照。"
   : row.kind==="full" ? (wholeReasons[row.whole_retention_reason] || "本条储存完整原图，可在同姿势族中查看其它版本。")
   : "";
  note.hidden=!note.textContent;

  const metrics=$("metrics");
  metrics.replaceChildren();
  pair(metrics,"目标画布",sizeLabel(target.size));
  if (base) pair(metrics,"基图画布",sizeLabel(base.size));
  if (canPatch) {
   pair(metrics,"补块尺寸",sizeLabel([rect[2]-rect[0],rect[3]-rect[1]]));
   pair(metrics,"目标左上位置",`(${rect[0]}, ${rect[1]})`);
   const offset=patch.translation;
   if (Array.isArray(offset) && offset.length===2) pair(metrics,"贴图平移",`(${offset[0]}, ${offset[1]})`);
  }
  if (row.kind==="patch") pair(metrics,"整帧像素",verified ? "拼回与原图逐像素一致" : "尚无整帧一致记录");
  const fullBytes = row.full_png_bytes ?? row.original_full_png_bytes;
  const encodedBytes = row.experimental_bytes ?? row.experimental_encoded_bytes;
  if (Number.isFinite(fullBytes)) pair(metrics,"原图 PNG",`${format(fullBytes)} 字节`);
  if (Number.isFinite(encodedBytes)) pair(metrics,"实验储存",`${format(encodedBytes)} 字节`);

  const actions=$("actions");
  actions.replaceChildren(galleryLink(row.id,target,"目标原件与原场"));
  if (base?.card) actions.append(galleryLink(base.card,base,"基图原件与原场"));
  if (row.workGroup && row.id!==row.workGroup.main_card) {
   const button=element("button","查看立绘主图","outline");
   button.type="button";
   button.addEventListener("click",()=>{
    for (const filter of filters) $(filter).value="";
    $("find").value=row.workGroup.id;
    scope="main";
    select(byId.get(row.workGroup.main_card),false);
    page=0;
    filterRows();
   });
   actions.append(button);
  }
  if (mediaUrl(target.full_url)) actions.append(link(mediaUrl(target.full_url),"打开目标原尺寸"));
  if (base && mediaUrl(base.full_url)) actions.append(link(mediaUrl(base.full_url),"打开基图原尺寸"));
  if (canPatch) actions.append(link(mediaUrl(patch.url),"打开实际补块 PNG"));
  const effectPanel=$("effect-variants");
  effectPanel.replaceChildren();
  for (const effect of row.original_effect_variants || []) {
   const actions=element("div",null,"actions");
   actions.append(galleryLink(row.id,effect,"效果原件与原场"));
   actions.append(link(mediaUrl(effect.full_url),`打开 ${effect.name.toUpperCase()} 原尺寸`));
   actions.append(link(mediaUrl(effect.comparison_url),"查看等尺度汗滴对照"));
   effectPanel.append(element("h3",`${effect.name} · ${effect.title}`),element("p",effect.description),actions);
  }
  effectPanel.hidden=!effectPanel.childElementCount;
  const entries=$("identity-values");
  entries.replaceChildren();
  pair(entries,"目标目录卡",row.id);
  if (row.workGroup) pair(entries,"立绘工作组",`${row.workGroup.character} · ${row.workGroup.id}`);
  if (row.art_worklist?.role) pair(entries,"图录用途",worklistRoles[row.art_worklist.role]);
  pair(entries,"目标素材键",target.key);
  if (target.asset_id != null) pair(entries,"原件索引序号",target.asset_id);
  pair(entries,"目标像素 SHA-256",target.rgba_sha256);
  if (base) {
   pair(entries,"基图素材键",base.key);
   pair(entries,"基图像素 SHA-256",base.rgba_sha256);
  }
  if (rebuilt) pair(entries,"拼回像素 SHA-256",rebuilt.rgba_sha256);
  if (row.source_members?.length) pair(entries,"登记来源",row.source_members.map(labelOf).join(" / "));

  let commands=$("commands");
  if (!commands) {
   commands=element("div",null,"commands");
   commands.id="commands";
   $("identity").after(commands);
  }
  commands.replaceChildren();
  for (const [command,label] of [[target.export_command,"导出原尺寸目标"],[base?.export_command,"导出原尺寸基图"],
                                 [rebuilt?.export_command,"导出原尺寸拼回图"]]) {
   if (typeof command==="string" && command) commands.append(showCommand(command,label));
  }
 }

 select(selected,false);
 filterRows();
});
