"use strict";
document.addEventListener("DOMContentLoaded", () => {
 const data=window.BackgroundVariants;
 const $=id=>document.getElementById(id);
 const element=(tag,text,css)=>{
  const node=document.createElement(tag);
  if (text!=null) node.textContent=text;
  if (css) node.className=css;
  return node;
 };
 const root=new URL("../",location.href);
 const title=entry=>[entry?.source,entry?.name].filter(Boolean).join(" · ");
 const number=new Intl.NumberFormat("zh-CN");
 const sizes=entry=>entry?.size?.join("×") || "原尺寸见源档";
 const labels={base:"底图",patch:"差分状态",whole:"整图保留"};
 const imgUrl=entry=>{
  const path=typeof entry==="object" && entry ? entry.url : entry;
  if (!path) return;
  const resolved=new URL(path,root);
  if (resolved.href.startsWith(root.href) || root.protocol==="file:" && resolved.protocol==="file:") return resolved.href;
 };
 function fail(heading,reason) {
  $("selected").hidden=true;
  $("empty").hidden=false;
  $("empty-title").textContent=heading;
  $("empty-note").textContent=reason;
 }
 if (!data?.cards || !data?.families?.length) {
  $("found").textContent="背景差分索引缺失";
  fail("无法读取背景差分","请从完整图录目录开启。");
  return;
 }
 const rows=Object.entries(data.cards).map(([id,row])=>({...row,id}));
 const byId=new Map(rows.map(row=>[row.id,row]));
 const families=new Map(data.families.map(family=>[family.id,family]));
 const banks=family=>[...family.groups,...(family.whole_card_ids?.length ? [
  {id:family.id+"-whole",label:"独立整图",variant_ids:family.whole_card_ids}
 ] : [])];
 const groups=new Map(data.families.flatMap(family=>banks(family).map(group=>[group.id,group])));
 const params=new URLSearchParams(location.search);
 const requested=byId.get(params.get("state")) || rows.find(row=>
  originals(row).some(record=>record.source===params.get("source") && record.key===params.get("key")))
  || (params.has("card") ? rows.find(row=>row.target.card===params.get("card")) : null);
 let family=families.get(requested?.family) || families.get(params.get("family")?.toLowerCase()) || data.families[0];
 let row=requested, view="original", sourceName=params.get("source"), sourceKey=params.get("key"), revision=0;

 function originals(card) {
  const records=new Map((card.source_members || []).map(record=>[record.source+" "+record.key,record]));
  records.set(card.target.source+" "+card.target.key,card.target);
  return [...records.values()];
 }
 function link(href,label) {
  if (!href) return null;
  const node=element("a",label,"outline");
  node.href=href;
  node.target="_blank";
  node.rel="noopener";
  return node;
 }
 function sourceLink(record,card,label) {
  if (!record?.source || !record.key) return null;
  const originalCard=Object.hasOwn(record,"card") ? record.card : card;
  if (!originalCard) return null;
  const url=new URL("index.html",root);
  url.search=new URLSearchParams({card:originalCard,source:record.source,key:record.key});
  return link(url.href,label);
 }
 function add(container,...nodes) {
  container.append(...nodes.filter(Boolean));
 }
 function field(container,label,value) {
  if (value==null || value==="") return;
  const facts=element("div");
  facts.append(element("dt",label),element("dd",value));
  container.append(facts);
 }
 for (const card of rows) {
  card.search=[card.id,card.label,card.state_label,card.role,
   ...originals(card).flatMap(record=>[record.name,record.key,record.source])].filter(Boolean).join(" ").toLowerCase();
 }
 const count=status=>rows.filter(row=>row.status===status).length;
 for (const [caption,total] of [["时段底图",data.counts?.main_time_banks],["分版本底图",count("base")],
   ["组件 PNG",data.counts?.unique_component_pngs ?? data.counts?.patch_files],["独立整图",count("whole")]]) {
  if (Number.isInteger(total)) field($("facts"),caption,number.format(total));
 }
 for (const option of data.families) {
  const button=element("button",option.label || option.id);
  button.type="button";
  button.dataset.family=option.id;
  button.addEventListener("click",()=>{
   family=option;
   row=null;
   sourceName=sourceKey=null;
   $("find").value="";
   fillGroups();
   filter();
  });
  $("families").append(button);
 }
 function fillGroups(id) {
  const familyBanks=banks(family);
  const chosen=familyBanks.find(group=>group.id===id) || familyBanks[0];
  $("groups").replaceChildren(...familyBanks.map(group=>{
   const option=element("option",group.label || group.id);
   option.value=group.id;
   return option;
  }));
  if (chosen) $("groups").value=chosen.id;
  for (const button of $("families").children) button.setAttribute("aria-pressed",String(button.dataset.family===family.id));
 }
 function selectedOrigin(card) {
  return originals(card).find(record=>record.source===sourceName && record.key===sourceKey) || card.target;
 }
 function urlState() {
  if (!row) return;
  const query=new URLSearchParams({family:family.id,state:row.id});
  if (sourceName && sourceKey) {
   query.set("source",sourceName);
   query.set("key",sourceKey);
  }
  history.replaceState(null,"","?"+query.toString());
 }
 function select(card,origin=null) {
  row=card;
  sourceName=origin?.source || null;
  sourceKey=origin?.key || null;
  view="original";
  urlState();
  paintResults();
  paint();
 }
 const searchWords=()=>$("find").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
 function exactSearchOrigin(card) {
  const words=searchWords();
  if (!words.length) return null;
  const matching=originals(card).filter(record=>words.every(word=>
   [record.source,record.key,record.name].join(" ").toLowerCase().includes(word)));
  return matching.length===1 ? matching[0] : null;
 }
 function filtered() {
  const search=searchWords();
  const group=groups.get($("groups").value);
  const relevant=search.length ? rows.filter(card=>card.family===family.id) :
   [...new Set([group?.base_id,...(group?.variant_ids || [])])].map(id=>byId.get(id)).filter(Boolean);
  return relevant.filter(card=>search.every(word=>card.search.includes(word)));
 }
 function paintResults() {
  const shown=filtered();
  $("found").textContent=number.format(shown.length)+" 个背景状态";
  const fragment=document.createDocumentFragment();
  for (const item of shown) {
   const li=element("li");
   const button=element("button",null,"result-button");
   button.type="button";
   button.setAttribute("aria-pressed",String(item===row));
   const thumb=element("span",null,"thumb");
   const src=imgUrl(item.target.preview);
   if (src) {
    const img=element("img");
    img.src=src;
    img.alt="";
    img.loading="lazy";
    thumb.append(img);
   }
   const copy=element("span",null,"result-copy");
   copy.append(element("strong",item.label || item.state_label || item.target.name),
    element("small",title(item.target)+" · "+(labels[item.status] || "原图")));
   button.append(thumb,copy);
   button.addEventListener("click",()=>select(item,exactSearchOrigin(item)));
   li.append(button);
   fragment.append(li);
  }
  $("rows").replaceChildren(fragment);
 }
 function filter() {
  const visible=filtered();
  if (visible.length && !visible.includes(row)) {
   select(visible[0],exactSearchOrigin(visible[0]));
   return;
  }
  paintResults();
  if (visible.length) {
   const origin=exactSearchOrigin(row);
   if (origin && origin.key!==sourceKey) {
    sourceName=origin.source;
    sourceKey=origin.key;
    view="original";
    urlState();
   }
   paint();
  } else fail("没有匹配状态","可用原文件名、素材键或来源查找本家族的背景。");
 }
 $("find").addEventListener("input",filter);
 $("groups").addEventListener("change",()=>{
  $("find").value="";
  filter();
 });
 function panel(label,record,box,component=false) {
  const figure=element("figure");
  const frame=element("div",null,"stage");
  const overlay=element("div",null,"background-canvas");
  const source=imgUrl(record.full_url || record.preview);
  if (source) {
   const image=element("img");
   image.src=source;
   image.alt=label;
   if (component) image.className="component";
   image.onerror=()=>overlay.replaceChildren(element("p","图像文件未找到","image-missing"));
   overlay.append(image);
   if (box) {
    const [x,y,r,b]=box;
    const [w,h]=record.size;
    const rect=element("span",null,"rect");
    rect.setAttribute("aria-label","组件在原画布上的覆盖范围");
    Object.assign(rect.style,{left:(x/w*100)+"%",top:(y/h*100)+"%",
     width:((r-x)/w*100)+"%",height:((b-y)/h*100)+"%"});
    overlay.append(rect);
   }
  } else overlay.append(element("p","此源版本请从原图录打开原尺寸","image-missing"));
  frame.append(overlay);
  figure.append(frame,element("figcaption",label));
  return figure;
 }
 function load(url) {
  return new Promise((resolve,reject)=>{
   if (!url) { reject(new Error("缺少独立图像")); return; }
   const image=new Image();
   image.onload=()=>resolve(image);
   image.onerror=()=>reject(new Error("图像文件未找到"));
   image.src=url;
  });
 }
 function baseFor(card) {
  const base=card.base;
  if (typeof base==="string") return byId.get(base)?.target;
  if (base?.source && base.key) return base;
  if (base?.id) return byId.get(base.id)?.target;
  return byId.get(groups.get(card.group)?.base_id)?.target;
 }
 const patchUrl=card=>imgUrl(card.patch?.url || card.patch?.relative_path);
 function validPatch(card) {
  const rect=card.patch?.rect;
  const [w,h]=card.target.size || [];
  return patchUrl(card) && Array.isArray(rect) && rect.length===4 && rect.every(Number.isInteger)
   && rect[0]>=0 && rect[1]>=0 && rect[2]>rect[0] && rect[3]>rect[1] && rect[2]<=w && rect[3]<=h;
 }
 async function rebuild(card,base,revisionId) {
  const [w,h]=card.target.size;
  const figure=element("figure");
  const frame=element("div",null,"stage");
  const host=element("div",null,"background-canvas");
  host.append(element("p","正在按原画布还原","image-missing"));
  frame.append(host);
  figure.append(frame,element("figcaption","完整还原 · "+title(card.target)));
  $("comparison").dataset.count="1";
  $("comparison").replaceChildren(figure);
  try {
   const ready=card.reconstruction?.full_url;
   if (ready) {
    const original=await load(imgUrl(ready));
    if (original.naturalWidth!==w || original.naturalHeight!==h) throw new Error("还原图尺寸不匹配");
    if (revisionId===revision) host.replaceChildren(original);
    return;
   }
   const [bottom,patch]=await Promise.all([load(imgUrl(base?.full_url)),load(patchUrl(card))]);
   if (revisionId!==revision) return;
   const [x,y,r,b]=card.patch.rect;
   if (patch.naturalWidth!==r-x || patch.naturalHeight!==b-y) throw new Error("补块尺寸不匹配");
   const shift=card.patch.shift || card.patch.translation || [0,0];
   if (!Array.isArray(shift) || shift.length!==2 || !shift.every(Number.isInteger)) throw new Error("原版坐标未登记");
   const canvas=element("canvas");
   canvas.width=w;
   canvas.height=h;
   canvas.setAttribute("aria-label","使用底图和组件还原的原画");
   const context=canvas.getContext("2d");
   context.drawImage(bottom,...shift);
   context.clearRect(x,y,r-x,b-y);
   context.drawImage(patch,x,y);
   host.replaceChildren(canvas);
  } catch (error) {
   if (revisionId===revision) host.replaceChildren(element("p",error.message,"image-missing"));
  }
 }
 function paint() {
  if (!row) return;
  const stamp=++revision;
  const original=selectedOrigin(row);
  const originalMedia=original.rgba_sha256===row.target.rgba_sha256 ? {...row.target,...original} : original;
  const base=baseFor(row);
  const samePixels=original.source===row.target.source && original.key===row.target.key ||
   original.rgba_sha256 && original.rgba_sha256===row.target.rgba_sha256;
  const havePatch=samePixels && validPatch(row);
  const verified=row.reconstruction?.verified===true || row.reconstruction?.comparison==="full_rgba8_exact";
  $("empty").hidden=true;
  $("selected").hidden=false;
  $("case-name").textContent=row.label || row.state_label || row.target.name;
  $("case-meta").textContent=[groups.get(row.group)?.label,title(original),labels[row.status]].filter(Boolean).join(" · ");
  if ((!havePatch && (view==="patch" || view==="reconstruct")) || (!base && view==="base")) view="original";
  for (const button of $("views").children) {
   const kind=button.dataset.view;
   button.disabled=kind==="patch" && !havePatch || kind==="reconstruct" && !(havePatch && (base?.full_url || row.reconstruction?.full_url)) ||
    kind==="base" && !base;
   button.setAttribute("aria-pressed",String(kind===view));
  }
  const panels=[];
  if (view==="reconstruct") rebuild(row,base,stamp);
  if (view==="base") panels.push(panel("底图 · "+title(base),base));
  if (view==="patch") {
   panels.push(panel("原画布上的覆盖位置 · "+title(row.target),row.target,row.patch.rect));
   panels.push(panel("原尺寸组件 PNG",{full_url:row.patch.url || row.patch.relative_path},null,true));
  }
  if (view==="original") panels.push(panel("原图 · "+title(original),originalMedia));
  if (panels.length) {
   $("comparison").dataset.count=String(panels.length);
   $("comparison").replaceChildren(...panels);
  }
  const note=$("result-note");
  note.textContent=view==="patch" ? "红框是组件覆盖的原画布位置，坐标原点在左上角。" :
    view==="reconstruct" && verified ? "底图与组件的组合已用原件整帧 RGBA 复验。" : (row.note || (row.status==="whole" ? "" : "左侧按原文件编号排列。原场中的播放顺序见用点。"));
  note.hidden=!note.textContent;
  const facts=$("metrics");
  facts.replaceChildren();
  field(facts,"原画布",sizes(original));
  if (havePatch) {
   const [x,y,r,b]=row.patch.rect;
   field(facts,"覆盖位置","("+x+", "+y+") · "+(r-x)+"×"+(b-y));
   if (Number.isInteger(row.patch.bytes)) field(facts,"组件原文件",number.format(row.patch.bytes)+" 字节");
   if (verified) field(facts,"原像素核验","整帧 RGBA 一致");
  }
  if (Number.isInteger(row.state)) field(facts,"原版文件状态号",number.format(row.state));
  const actions=$("actions");
  actions.replaceChildren();
  add(actions,sourceLink(original,row.target.card,"此版原件与原场"),link(imgUrl(originalMedia.full_url),"打开此版原尺寸"),
      havePatch ? link(patchUrl(row),"打开组件 PNG") : null,
      base && view!=="original" ? sourceLink(base,base.card,"底图原件与原场") : null);
  if (!samePixels) {
   const originalButton=element("button","查看此状态的差分来源","outline");
   originalButton.type="button";
   originalButton.addEventListener("click",()=>select(row));
   actions.append(originalButton);
  }
  const exportActions=$("export-actions");
  exportActions.replaceChildren();
  for (const [label,command] of [["复制原图导出命令",originalMedia.export_command],
                               ["复制还原图导出命令",havePatch ? row.reconstruction?.export_command : null]]) {
   if (!command) continue;
   const button=element("button",label,"outline");
   button.type="button";
   button.addEventListener("click",async()=>{
    try { await navigator.clipboard.writeText(command); button.textContent="已复制"; }
    catch { window.prompt("选择并复制",command); }
   });
   exportActions.append(button);
  }
  $("original-export").hidden=!exportActions.childElementCount;
  const sourceRows=$("source-rows");
  sourceRows.replaceChildren();
  for (const record of originals(row)) {
   const li=element("li");
   const button=element("button","查看 "+title(record),"outline");
   button.type="button";
   button.addEventListener("click",()=>{
    sourceName=record.source;
    sourceKey=record.key;
    view="original";
    urlState();
    paint();
   });
   li.append(button,document.createTextNode(" "+record.key+" "));
   const provenance=sourceLink(record,row.target.card,"原件与原场");
   add(li,provenance);
   if (!provenance) li.append(document.createTextNode("原档可查，图录暂无绑定原场"));
   sourceRows.append(li);
  }
  const evidence=[...(family.evidence || []),...(groups.get(row.group)?.evidence || []),...(row.evidence || [])];
  const sourceLabels={raw_addresses:"两族原址与原用点数",original_occurrences:"逐原场脚本用点",independent_whole:"整图保留清单"};
  for (const [key,url] of Object.entries(data.source_tables || {})) {
   if (sourceLabels[key]) evidence.push({url,label:sourceLabels[key]});
  }
  $("evidence").hidden=!evidence.length;
  $("evidence-rows").replaceChildren(...evidence.map(entry=>{
   const li=element("li");
   add(li,link(imgUrl(entry.url),entry.label));
   if (!li.childNodes.length) li.textContent=entry.label;
   return li;
  }));
 }
 for (const button of $("views").children) {
  button.addEventListener("click",()=>{
   view=button.dataset.view;
   paint();
  });
 }
 fillGroups(row?.group || (row?.status==="whole" ? family.id+"-whole" : null));
 filter();
});
