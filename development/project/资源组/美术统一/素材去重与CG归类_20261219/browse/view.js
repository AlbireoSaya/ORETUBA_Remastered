(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const root = window.WINGS_CARDS;
  const plural = value => value.toLocaleString("zh-CN");
  const order = new Intl.Collator("zh-CN", {numeric:true, sensitivity:"base"}).compare;
  const display = value => Array.isArray(value) ? value.map(display).join("、") :
    value && typeof value === "object" ? JSON.stringify(value) : String(value ?? "");
  const unique = values => [...new Set(values)];
  const normalize = value => String(value).normalize("NFKC").toLowerCase().replaceAll("\\","/")
    .replace(/[ァ-ヶ]/g, char => String.fromCharCode(char.charCodeAt(0) - 96));
  const tokens = value => normalize(value).trim().split(/\s+/).filter(Boolean);
  const sizes = value => value >= 1073741824 ? (value / 1073741824).toFixed(2) + " GiB" :
    value >= 1048576 ? (value / 1048576).toFixed(2) + " MiB" :
    value >= 1024 ? (value / 1024).toFixed(1) + " KiB" : value + " B";
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }
  const span = (text, cls="") => el("span", cls, text);
  const tip = text => el("p", "note", text);
  function button(text, cls, handler, title) {
    const node = el("button", cls, text);
    node.type = "button";
    if (title) node.title = title;
    node.addEventListener("click", handler);
    return node;
  }
  function groupAdd(map, key, row) {
    if (key == null || key === "") return;
    if (!map.has(key)) map.set(key, []);
    map.get(key).push(row);
  }
  function warn(message) {
    $("notice").hidden = false;
    $("notice").textContent = message;
  }
  if (location.protocol !== "file:" || location.hostname || !root || root.schema !== "wingless-browser/1" ||
      !Array.isArray(root.index) || !Array.isArray(root.editions) || !root.allow || !root.version || root.levels !== 5) {
    warn("请在本机双击「素材总览.html」，保留旁边的 browse 文件夹和同版数据。索引未通过检查，已停止预览。");
    return;
  }
  const pools = {g:"正式鉴赏", h:"高清图库", a:"现行美术"};
  const kinds = {cg:"事件 CG", background:"纯背景", cutin:"插片", other:"其他", uncertain:"类别未定"};
  const names = {asuka:"渡来明日香", kyo:"山科京", hiyoko:"玉泉日和子", naru:"凤鸣",
    ai:"香田亚衣", kobato:"羽田小鸠", misaki:"林田美咲", other:"其他"};
  const relatedNames = {
    "渡来明日香":"わたらいあすか asuka", "山科京":"やましなみやこ miyako",
    "玉泉日和子":"たまずみひよこ hiyoko", "凤鸣":"鳳鳴 おおとりなる naru",
    "香田亚衣":"香田亜衣 香田亞衣 こうだあい ai", "羽田小鸠":"羽田小鳩 はねだこばと kobato",
    "林田美咲":"はやしだみさき misaki", "凤凰寺翔":"鳳凰寺カケル 鳳翔 凤翔 カケル",
    "羽田鹰志":"羽田鷹志", "千岁鹫介":"千歳鷲介", "成田隼人":"なりたはやと",
    "爱丽丝":"アリス 愛麗絲", "针生藏人":"針生蔵人", "泽井冴子":"沢井冴子 澤井冴子",
    "望月纪奈子":"望月紀奈子", "森里和马":"森里和馬 もりさとかずま",
    "春日春惠":"春日春恵", "奇肯多":"チケドン", "约瑟夫（大主教）":"帽子男",
    "米田优":"米田優", "轻部狩男":"軽部狩男"
  };
  const workNames = {OT:"本篇", OTR:"R 版", OTV:"PSV 版", OTA:"After Story", NP:"NavelPlus", PRELUDE:"前奏诗"};
  const personalReasons = {
    primary:"画面主角已确认", primary_non_hero:"已确认的主角在七人之外",
    original_selected:"实际选用原件的个人鉴赏页", original_same_native:"原始尺寸与像素相同的其他版本个人页",
    reviewed_np:"NP 明日香篇已逐图复核", reviewed_np_other:"NP 明日香篇已复核为其他",
    conflicting:"归属证据有冲突，暂不计个人图", unconfirmed:"归属线索待核"
  };
  const labels = {all:"全部", cg:"事件 CG", personal:"个人 CG", background:"纯背景",
    multi:"多人", cutin:"插片", other:"其他", uncertain:"类别未定", pending:"需确认"};
  const pool = r => pools[r.key[0]];
  const routeLabel = values => values.map(v => names[v] || v).join("、");
  const descriptor = (kind, routes) => [kinds[kind] || kind, routeLabel(routes)].filter(Boolean).join(" · ");
  const previous = r => descriptor(r.old_kind,r.old_routes);
  const current = r => descriptor(r.kind,r.personal_routes.length ? r.personal_routes :
    (r.kind==="cg" && r.changed && r.compat_kind==="cg" ? r.compat_routes : []));
  const dimensions = r => r.width + " × " + r.height;
  const review = r => r.review || r.kind === "uncertain";
  const personal = r => r.kind === "cg" && r.personal_routes.some(code => names[code] && code !== "other");
  const category = (r, type) => type === "all" || (type === "personal" ? personal(r) :
    type === "multi" ? r.multi : type === "pending" ? review(r) : r.kind === type);
  const categoryTerms = {
    cg:"事件cg 事件 事件图", background:"背景 背景图 风景 bg", cutin:"插片 切入 切入图",
    other:"其他", uncertain:"类别未定 待定"
  };
  function safe(row) {
    const p = root.allow[row.key];
    return row.preview_ok === true && row.review === false && row.kind !== "uncertain" &&
      Array.isArray(p) && p.length === 4 && p[0] === row.path && p[1] === row.sha256 &&
      p[2] === row.width && p[3] === row.height && /^[a-f0-9]{64}$/.test(row.sha256) &&
      /^(工程|成品)\/[^:?#%\\]+\.png$/i.test(row.path) &&
      row.path.split("/").every(part => part && part !== "." && part !== "..");
  }
  const members = new Map(), byKey = new Map(), exactKey = new Set(), series = new Map();
  const availableSources = new Set();
  const sortName = (a,b) => order(a.label,b.label) || a.pos-b.pos;
  let mode = "cards", grouping = "art", kind = "all", lead = "", picks = new Set(), page = 1, rows = [], currentPage = 1;
  let showing = null, resultIndex = -1, detailToken = 0, navToken = 0, currentGroup = null;
  const loading = new Map();
  const perPage = () => Number($("perPage").value);
  const pageCount = () => Math.max(1, Math.ceil(rows.length / perPage()));
  const byCategory = {art:new Map(), file:new Map()};
  for (const group of Object.values(byCategory))
    for (const key of Object.keys(labels)) group.set(key,new Set());
  const editions = new Map();
  for (const ed of root.editions) {
    const group = ed.slots.map(i => root.index[i]);
    editions.set(ed.id,group);
    group.forEach((r,n) => {
      if (!r || r.edition) throw new Error("画面分组版本不匹配");
      r.edition = ed;
      r.rank = n;
    });
  }
  root.index.forEach((r, pos) => {
    r.pos = pos;
    r.canShow = safe(r);
    r.sources.forEach(s => availableSources.add(s));
    groupAdd(members, r.sha256, r);
    byKey.set(r.key, r);
    r.matchKey = normalize(r.key);
    exactKey.add(r.matchKey);
    groupAdd(series, r.gallery_group, r);
    for (const [c, set] of byCategory.file) if (category(r,c)) {
      set.add(r.sha256);
      byCategory.art.get(c).add(r.edition.id);
    }
    const people = r.people.map(p => p + " " + (relatedNames[p] || ""));
    r.personalText = normalize(r.personal_routes.map(code => names[code] + " " +
      (relatedNames[names[code]] || "")).join("\n"));
    const sources = r.sources.map(s => {
      const name = workNames[s.toUpperCase()] || "";
      return s + " " + name + " " + name.replaceAll(" ","");
    });
    r.text = normalize([r.key, r.label, r.sha256, r.path.split("/").pop(), pool(r), r.kind,
      categoryTerms[r.kind], kinds[r.kind], ...people, ...sources, ...r.source_keys, ...r.source_names, r.selected_source_key,
      ...r.visits, personal(r) ? "个人cg 个人" : "", r.multi ? "多人 合照 同框" : "",
      r.changed ? "调整 改判 纠错" : "", review(r) ? "需确认 待核" : ""].join("\n"));
    r.address = normalize(r.path);
  });
  if (editions.size !== root.editions.length || byKey.size !== root.index.length ||
      root.index.some(r => r.canShow !== r.preview_ok || !r.edition)) {
    warn("画面索引与授权清单不一致，已停止预览。请按 browse 中的说明重新校验。");
    return;
  }
  const sourceNames = new Set([...availableSources].map(normalize));
  function siblings(r) {
    if (r.gallery_group) return series.get(r.gallery_group) || [];
    if (grouping !== "art" || r.edition.files === 1 || r.edition.partitions !== 1) return [];
    // Only an audited edition group can refer to its one original gallery series.
    // No inherited fields or preview access, and no reconstruction from a name suffix.
    const groups = unique(editions.get(r.edition.id).map(m => m.gallery_group).filter(Boolean));
    return groups.length === 1 ? series.get(groups[0]) || [] : [];
  }
  const hasSeries = r => new Set(siblings(r).map(alt=>alt.sha256)).size > 1;
  const title = r => r.label || r.source_names[0] || r.path.split("/").pop();
  const scriptNames = {detail:"WINGS_DETAIL", images:"WINGS_IMAGES", media:"WINGS_MEDIA"};
  function fetchIndex(name) {
    if (!loading.has(name)) {
      loading.set(name, new Promise((resolve,reject) => {
        const tag = el("script");
        const fail = () => {
          tag.remove();
          loading.delete(name);
          reject(new Error("无法读取同版 browse/" + name + ".js，请检查目录和冻结版本。"));
        };
        tag.src = "./browse/" + name + ".js";
        tag.onload = () => {
          const data = window[scriptNames[name]];
          if (!data || data.version !== root.version) return fail();
          if (name === "detail") {
            if (data.details.length !== root.index.length) return fail();
            data.correspondence = new Map();
            for (const [shas, basis, reuse] of data.variants)
              for (const sha of shas) groupAdd(data.correspondence,sha,{shas,basis,reuse});
          } else {
            data.lookup = new Map(data.groups.map(g => [g[0], g]));
          }
          resolve(data);
        };
        tag.onerror = fail;
        document.head.append(tag);
      }));
    }
    return loading.get(name);
  }
  for (const [code, label] of Object.entries(labels)) {
    const b = button(label, "pill", () => {
      if (code !== "personal") lead = "";
      kind = code;
      render();
    });
    b.value = code;
    b.append(el("small"));
    $("categories").append(b);
  }
  for (const [code,label] of Object.entries({"":"全部",...names})) {
    if (code==="other") continue;
    const b = button(label,"pill",() => {
      lead = code;
      render();
    });
    b.value = code;
    $("leads").append(b);
  }
  function actor(name, extra=false) {
    const b = button(name + (extra ? " ×" : ""), "pill", () => {
      if (picks.has(name)) picks.delete(name);
      else picks.add(name);
      if (extra) {
        b.remove();
        $("extras").focus();
      }
      render();
    });
    b.value = name;
    if (extra) b.dataset.extra = "yes";
    $("actors").append(b);
  }
  const mainNames = Object.values(names).filter(name => name!=="其他");
  mainNames.forEach(name => actor(name));
  const others = unique(root.index.flatMap(r => r.people)).filter(name => !mainNames.includes(name)).sort(order);
  others.forEach(name => $("extras").add(new Option(name,name)));
  $("extras").hidden = !others.length;
  $("extras").addEventListener("change",() => {
    const name = $("extras").value;
    if (name && !picks.has(name)) {
      picks.add(name);
      actor(name,true);
    }
    $("extras").selectedIndex = 0;
  });
  for (const origin of unique(root.index.map(r => r.old_kind)))
    $("origin").add(new Option("原为" + (origin === "background" ? "背景" : kinds[origin] || origin),origin));
  for (const [key,name] of Object.entries(names)) {
    if (key !== "other") $("native").add(new Option("原作鉴赏 · "+name,key));
  }
  [...availableSources].sort(order).forEach(s => {
    const work = workNames[s.toUpperCase()];
    $("source").add(new Option(work ? s + " · " + work : s,s));
  });
  function setPressed(id, test) {
    for (const b of $(id).querySelectorAll("button"))
      b.setAttribute("aria-pressed",String(test(b.value)));
  }
  function acceptWord(r, word) {
    if (sourceNames.has(word)) return r.sources.some(s => normalize(s) === word);
    if (kind==="personal" && r.personalText.includes(word)) return true;
    // The raw art family 'kyo' means 狂夜. 山科京's gallery tag has the same spelling.
    // Leave this ambiguous token to actual source metadata; use her name for cast searches.
    if (Object.hasOwn(names,word) && word !== "other" && word !== "kyo") return r.people.includes(names[word]);
    if (word === "cg" || word === "事件cg") return r.kind === "cg";
    if (word === "个人cg") return personal(r);
    if (["背景","纯背景","background","bg"].includes(word)) return r.kind === "background";
    if (["插片","切入图","cutin"].includes(word)) return r.kind === "cutin";
    if (["其他","other"].includes(word)) return r.kind === "other";
    if (word === "多人") return r.multi;
    if (word === "需确认") return review(r);
    return r.text.includes(word) || (word.includes("/") && r.address.includes(word));
  }
  function openingOrder(list) {
    // Adjust only the initial order, using already selected and approved records.
    // No membership, access, or original gallery grouping is inferred here.
    const slots = ["asuka","background","kyo","ensemble","hiyoko","naru","misaki","ai","kobato"];
    const candidates = new Map(slots.map(slot => [slot,[]]));
    for (const r of list) {
      if (!r.canShow) continue;
      if (r.kind === "background") candidates.get("background").push(r);
      if (r.kind !== "cg") continue;
      if (r.multi && r.people.length >= 3) candidates.get("ensemble").push(r);
      if (!r.multi && r.people.length === 1 && r.primary.length === 1) {
        const lead = r.personal_routes.find(code => names[code] === r.primary[0]);
        if (lead) candidates.get(lead)?.push(r);
      }
    }
    // Among verified members, lead with the wintry bridge, the daytime crossing
    // and the three-person street scene when those specific illustrations are available.
    const preferred = {asuka:"asu20", background:"bg06_0", ensemble:"cg_nar06"};
    const first = new Set(), shown = new Set();
    for (const slot of slots) {
      const pool = candidates.get(slot).filter(r => !shown.has(r.edition.id));
      const front = pool.find(r => normalize(r.label)===preferred[slot]) || pool[0];
      if (front) {
        first.add(front);
        shown.add(front.edition.id);
      }
    }
    return [...first, ...list.filter(r => !first.has(r))];
  }
  function filterPictures() {
    const poolCode = $("pool").value, source = $("source").value, origin = $("origin").value;
    const query = normalize($("query").value.trim());
    const words = tokens(query), native = $("native").value, matchKey = exactKey.has(query);
    const line = /^#(\d+)$/.exec(query);
    const nativeField = $("nativeScope").value==="selected" ? "personal_gallery_selected" : "archival_gallery";
    $("nativeScope").hidden = !native;
    const main = $("mainOnly").checked, requireAll = $("match").value === "all";
    const checks = ["ready","changed","review","grouped"].map(s => $(s).checked);
    const [onlyReady, onlyChanged, needsReview, grouped] = checks;
    const persons = [...picks], selected = new Map(), matchedFiles = new Set();
    const sorting = $("sort").value;
    let matches = 0, previews = 0;
    // Every constraint applies to one specific source row, before any SHA grouping.
    for (const r of root.index) {
      if (!category(r,kind) || (poolCode && poolCode !== r.key[0]) || (source && !r.sources.includes(source))) continue;
      if (kind==="personal" && lead && !r.personal_routes.includes(lead)) continue;
      if (origin && r.old_kind !== origin) continue;
      if (native && !(native==="known" ? r[nativeField].length : r[nativeField].includes(native))) continue;
      if ((onlyReady && !r.canShow) || (onlyChanged && !r.changed) || (needsReview && !review(r)) ||
          (grouped && !hasSeries(r))) continue;
      const actors = main ? r.primary : r.people;
      if (main && !actors.length) continue;
      if (persons.length && !(requireAll ? persons.every(name => actors.includes(name)) :
          persons.some(name => actors.includes(name)))) continue;
      if (line ? r.pos+2 !== Number(line[1]) : matchKey ? r.matchKey !== query : !words.every(word => acceptWord(r,word))) continue;
      const key = grouping === "art" ? r.edition.id : r.sha256;
      const previous = selected.get(key);
      matchedFiles.add(r.sha256);
      matches++;
      // Only rows matching every condition participate. Priority cannot unlock a sibling.
      if (!previous || (r.canShow && !previous.canShow) ||
          (r.canShow === previous.canShow && r.rank < previous.rank)) selected.set(key,r);
    }
    let list = [...selected.values()];
    if (sorting === "ready") list.sort((a,b) => b.canShow-a.canShow || sortName(a,b));
    else if (sorting === "changed") list.sort((a,b) => b.changed-a.changed || sortName(a,b));
    else if (sorting === "labels") list.sort(sortName);
    if (sorting==="ready" && kind==="all" && !query && !persons.length && !main && !source &&
        !poolCode && !origin && !native && !onlyChanged && !needsReview && !grouped) list = openingOrder(list);
    for (const row of list) if (row.canShow) previews++;
    $("count").textContent = plural(list.length) + (grouping === "art" ? " 幅画面" : " 个画面文件");
    $("summary").textContent = plural(matches) + " 条来源记录　·　" +
      (grouping === "art" ? plural(matchedFiles.size) + " 个文件　·　" : "") + plural(previews) + " 项可预览";
    return list;
  }
  // Direct links are never generated for catalogue entries. Only an allowed, visible
  // picture may receive an img.src, using that exact key's own relative original path.
  const lazy = new WeakMap();
  function loadOriginal(box, r) {
    if (!box.isConnected || !safe(r) || box.querySelector("img")) return;
    const img = el("img");
    img.alt = title(r) + " · " + [kinds[r.kind],r.people.join("、")].filter(Boolean).join(" · ");
    img.decoding = "async";
    img.hidden = true;
    img.draggable = false;
    const bad = () => {
      if (!box.contains(img)) return;
      if (observer) observer.unobserve(box);
      box.classList.add("gap");
      box.replaceChildren(span("原件缺失或尺寸变化，已停止预览"));
    };
    img.addEventListener("error", bad, {once:true});
    img.addEventListener("load", () => {
      if (!box.contains(img)) return;
      if (img.naturalWidth !== r.width || img.naturalHeight !== r.height) return bad();
      box.replaceChildren(img);
      img.hidden = false;
    }, {once:true});
    box.append(img);
    img.src = "../".repeat(root.levels) + r.path.split("/").map(encodeURIComponent).join("/");
  }
  const observer = "IntersectionObserver" in window ? new IntersectionObserver(entries => {
    for (const entry of entries) {
      const box = entry.target, r = lazy.get(box);
      if (entry.isIntersecting && r) loadOriginal(box,r);
      else if (box.querySelector("img")) box.replaceChildren(span("原图按需载入","note"));
    }
  }, {rootMargin:"110px 0px 110px 0px"}) : null;
  function preview(r, inside=false) {
    if (!safe(r)) {
      const box = span("","locked");
      box.append(el("strong","",review(r) ? "需确认" : "仅文字"),span("此来源未开放预览"));
      return box;
    }
    const box = span("","preview");
    box.append(span("原图按需载入","note"));
    if (observer && !inside) {
      lazy.set(box,r);
      observer.observe(box);
    } else requestAnimationFrame(() => loadOriginal(box,r));
    return box;
  }
  function pictureCard(row, idx) {
    const frame = el("article","card");
    const show = button("", "cardOpen", () => openOne(row,idx));
    const info = span("","info");
    const top = span("","entryTop");
    top.append(el("strong","",title(row)), span(kinds[row.kind],row.kind === "background" ? "tag bg" : "tag"));
    const meta = span("","entryMeta");
    meta.append(span(pool(row)),span(dimensions(row)));
    if (row.sources.length) meta.append(span(row.sources.join(" / ")));
    info.append(top,meta);
    if (kind==="personal") info.append(span("个人 CG · " + routeLabel(row.personal_routes),"part"));
    if (row.people.length || row.multi || review(row)) {
      const roles = span("","labels");
      if (row.people.length) roles.append(span((kind==="personal"?"出镜 · ":"")+row.people.join("、"),"identity"));
      if (row.multi) roles.append(span("多人","tag"));
      if (review(row) && row.kind !== "uncertain") roles.append(span("需确认","tag warm"));
      info.append(roles);
    }
    if (row.person_count===0 && row.kind==="cutin") info.append(span("无人物出镜","note"));
    if (row.archival_gallery.length && ($("native").value || !row.people.length || row.kind!=="cg"))
      info.append(span("原作鉴赏 · " + routeLabel(row.archival_gallery),"part"));
    if (row.changed) info.append(span(previous(row) + " → " + current(row),"delta"));
    show.append(preview(row),info);
    const tail = el("div","tail");
    tail.append(button("查看依据","textBtn",() => openOne(row,idx,"evidence")));
    if (row.edition.files>1) tail.append(button(row.edition.files+" 个版本","textBtn variant",() => openOne(row,idx,"versions")));
    if (hasSeries(row)) {
      const count = new Set(siblings(row).map(r => r.sha256)).size;
      tail.append(button("差分 " + count + " 幅","textBtn",() => openOne(row,idx,"series")));
    }
    tail.append(button("来源 " + root.pathCount[row.sha256] + " 处","textBtn",() => openOne(row,idx,"paths")));
    frame.append(show,tail);
    return frame;
  }

  const roleName = {
    approved_base:"审定底图", approved_composite:"审定合成", approved_texture:"审定材质",
    art_current:"现行美术", current_origin:"现行原件", delivery:"交付图", delivery_wide:"宽屏交付",
    dev_r05:"开发库", gallery:"正式鉴赏", hd:"高清图库", native_fallback:"原始回退",
    pair_r25:"配对图", patch_inputs:"补块输入", product:"成品", product_plan:"成品计划",
    screen_patch:"画面补块", unified_original:"统一原图", audio:"音频", video:"视频"
  };
  const fullPath = (data, path) => data.dirs[path[0]] + "/" + path[1];
  const role = (data, p) => roleName[data.roles[p[2]]] || data.roles[p[2]];
  const isRepeat = (g,scope) => scope === "all" || (scope === "shared" ?
    g[3].length > 1 && g[2] === 1 : scope === "copies" ? g[2] > 1 : g[3].length > 1);
  function filterObjects(data) {
    const words = tokens($("query").value).map(q => q.replace(/^res:\/\//,"")), scope = $("duplicate").value;
    const sorting = $("resourceOrder").value;
    const list = data.groups.filter(g => {
      if (!isRepeat(g,scope)) return false;
      if (!words.length) return true;
      if (!g.query) {
        const text = [g[0], ...g[4].map(r => r.join(" "))];
        for (const p of g[3]) text.push(fullPath(data,p),role(data,p),data.roles[p[2]]);
        g.query = normalize(text.join("\n"));
      }
      return words.every(word => g.query.includes(word));
    });
    if (sorting === "size") list.sort((a,b) => b[1]-a[1]);
    else if (sorting === "name") list.sort((a,b) => order(a[3][0][1],b[3][0][1]));
    else list.sort((a,b) => b[3].length-a[3].length || b[2]-a[2] || b[1]-a[1]);
    const s = data.stats;
    $("count").textContent = plural(list.length) + " 项匹配内容";
    $("summary").textContent = "全库 " + plural(s.path_count) + " 个地址　·　" + plural(s.physical_count) +
      " 份实体　·　" + plural(s.object_count) + " 种内容　·　去重后 " + sizes(s.unique_bytes) +
      "　·　实际回收 " + sizes(s.reclaimed_bytes);
    return list;
  }
  function appendPaths(box, data, g) {
    if (!g) return box.append(tip("未找到对应的来源记录。"));
    const list = el("div","paths");
    g[3].forEach((path, i) => {
      const part = el("div");
      part.append(span((i===0 ? "首选 · " : "") + role(data,path) + " · 实体 " + path[3],"role"),
        el("code","address",fullPath(data,path)));
      list.append(part);
    });
    box.append(tip("同组内实体编号相同的地址指向同一文件。首选地址仅供查找。"),list);
    if (g[4].length) {
      const refs = el("ul");
      for (const [source,key] of g[4]) refs.append(el("li","",source + " · " + key));
      box.append(tip("原始来源标识与等字节旧引用"),refs);
    }
  }
  function boxWithSummary(title) {
    const d = el("details");
    d.append(el("summary","",title));
    return d;
  }
  function resourceItem(data,g) {
    const [sha,bytes,count,aliases,identifiers] = g;
    const card = el("article","resource");
    const name = el("div","entryTop");
    name.append(span(role(data,aliases[0]),"tag"),el("strong","",aliases[0][1]));
    const meta = el("div","labels");
    meta.append(span(sizes(bytes)),span(aliases.length + " 个地址"),span(count+" 份实体"));
    if (aliases.length > 1) meta.append(span(count === 1 ? "同一文件多地址" : "多份文件内容相同",count===1?"tag bg":"tag warm"));
    if (identifiers.length) meta.append(span(identifiers.length + " 条来源标识","part"));
    const fold = boxWithSummary("原始地址和引用");
    fold.addEventListener("toggle",() => {
      if (fold.open && !fold.dataset.loaded) {
        fold.dataset.loaded = "yes";
        appendPaths(fold,data,g);
      }
    });
    card.append(name,el("code","address","SHA-256　" + sha),meta,fold);
    return card;
  }
  function field(title,text,code=false) {
    const line = el("div","kv");
    line.append(span(title,"key"),el(code ? "code" : "span",code ? "address" : "",display(text) || "—"));
    return line;
  }
  function detailsFor(r, data, expand) {
    const d = data.details[r.pos];
    const pane = el("div","pane");
    pane.append(el("h3","","归类与人物"));
    if (r.changed) pane.append(el("p","delta",previous(r) + "　→　" + current(r)));
    else pane.append(field("当前归属",current(r)),field("原始标签",previous(r)));
    if (r.people.length || r.multi || r.person_count > 0 || r.kind === "cg") {
      pane.append(field("出镜", r.people.length ? r.people : "未确认"),
        field("主角",r.primary), field("陪同",r.companions));
      const minimum = d.person_count_is_lower_bound ? "至少 " : "";
      if (r.person_count != null) pane.append(field("画中人数",minimum + r.person_count + " 人"));
      if (d.unidentified_count > 0) pane.append(field("身份未定",minimum + d.unidentified_count+" 人"));
    }
    if (r.kind==="cg") {
      pane.append(field("个人 CG",routeLabel(r.personal_routes) || (d.personal_pending ? "归属待核" : "未归入个人图")));
      if (d.personal_basis) pane.append(field("归属依据",personalReasons[d.personal_basis] || d.personal_basis));
    }
    if (r.person_count===0 && r.kind==="cutin") pane.append(field("出镜","无人物出镜"));
    if (r.archival_gallery.length) pane.append(field("原作鉴赏",routeLabel(r.archival_gallery)));
    if (d.reviewed_gallery.length) pane.append(field("旧成品归属",routeLabel(d.reviewed_gallery) + "（已复核）"));
    if (d.story_routes.length) pane.append(field("剧情线路",routeLabel(d.story_routes)));
    if (d.pending.length || d.conflicts.length)
      pane.append(el("p","delta","需确认 · " + [...d.pending,...d.conflicts].join("、")));
    pane.append(field("预览",d.preview_reason),field("兼容处理",d.compat_status));
    if (r.compat_kind) pane.append(field("鉴赏候选",descriptor(r.compat_kind,r.compat_routes)));
    pane.append(field("纠错明细","library/纠错明细.tsv　#" + (r.pos+2)));
    if (d.reason) pane.append(el("p","",d.reason));
    const evidence = boxWithSummary("判定依据 · " + d.evidence.length + " 条");
    evidence.open = expand === "evidence";
    const list = el("ul");
    for (const item of d.evidence) list.append(el("li","",display(item)));
    evidence.append(list);
    const rating = {all_ages:"全年龄",restricted:"受限",unknown:"无明确分级"};
    const age = value => rating[value] || value;
    evidence.append(field("来源分级",age(d.age_gate)));
    if (d.gallery_gate) evidence.append(field("鉴赏分级",age(d.gallery_gate)));
    if (d.selected_gate) evidence.append(field("选用件分级",age(d.selected_gate)));
    if (d.visual_age_gate) evidence.append(field("目视核准",age(d.visual_age_gate)));
    if (d.age_evidence && Object.keys(d.age_evidence).length) {
      const proof = d.age_evidence;
      if (proof.picture) evidence.append(field("依据条目",proof.picture,true));
      if (proof.scene) evidence.append(field("依据场次",proof.scene));
      if (proof.art_id) evidence.append(field("素材编号",proof.art_id,true));
      if (proof.source_key) evidence.append(field("依据原档",proof.source_key,true));
      if (proof.call_row != null) evidence.append(field("调用记录",proof.call_row));
    }
    if (d.native_gallery.length || d.gallery_evidence.length || d.gallery_candidates.length) {
      const native = boxWithSummary("原作个人鉴赏与归属依据");
      native.append(field("所在个人页",routeLabel(r.archival_gallery)));
      if (r.kind==="cg") native.append(field("原作个人 CG",routeLabel(r.personal_gallery)),
        field("仅选用原版",routeLabel(r.personal_gallery_selected)));
      if (d.gallery_candidates.length) native.append(field("待核候选",routeLabel(d.gallery_candidates)));
      for (const nativeItem of d.native_gallery) {
        const label = names[nativeItem.route] || nativeItem.route || "未标人物";
        native.append(field(nativeItem.source + " · 页 " + nativeItem.page,
          label + "　·　记录 " + nativeItem.use_id + "　·　" + nativeItem.asset_key));
      }
      const list = el("ul");
      for (const item of d.gallery_evidence) {
        if (!item || typeof item!=="object") {
          list.append(el("li","",display(item)));
          continue;
        }
        const scope = {selected:"选用原件",same_native_picture:"同画原件",other_port:"其他版本"};
        const summary = [item.source, scope[item.scope] || item.scope, names[item.route] || item.route,
          item.page == null ? "" : "第 " + item.page + " 页", item.confirmed ? "有据归属" : "仅供核对"];
        const li = el("li","",summary.filter(Boolean).join(" · "));
        if (item.asset_key) li.append(tip(item.asset_key));
        if (item.reference) li.append(tip(display(item.reference)));
        list.append(li);
      }
      if (d.gallery_evidence.length) native.append(list);
      pane.append(native);
    }
    const refs = boxWithSummary("原图键与访问场次");
    if (r.selected_source_key)
      refs.append(field("实际选源",r.selected_source),field("选用原档",r.selected_source_key,true));
    if (d.selected_gallery_keys.length) refs.append(field("对应鉴赏",d.selected_gallery_keys,true));
    refs.append(field("作品",r.sources),field("原名",r.source_names),field("原图键",r.source_keys),
      field("访问场次",r.visits),field("原解锁条件",d.gates.map(g => "[" + g.join(", ") + "]")));
    if (r.gallery_group) refs.append(field("原分组",r.gallery_group,true));
    refs.append(tip("保留各自的访问和收藏依据，未读取存档。"));
    pane.append(evidence,refs);
    return pane;
  }
  function rowDescription(row) {
    return [title(row),pool(row),dimensions(row),row.canShow?"可预览":"仅文字"].join(" · ");
  }
  function relatedBlock(r, caption, related, desc, open) {
    const list = el("div","links");
    for (const other of related) {
      const b = button(rowDescription(other),"subtle",() => openOne(other,resultIndex,open ? "series" : ""));
      if (other.key === r.key) b.setAttribute("aria-current","true");
      list.append(b);
    }
    const box = boxWithSummary(caption+" · "+related.length+" 条");
    box.open = open;
    box.append(tip(desc),list);
    return box;
  }
  function fillDetail(r, data, expand, ticket) {
    const layout = el("div","focusLayout");
    const left = el("div","visual");
    const aliases = members.get(r.sha256);
    const edition = editions.get(r.edition.id);
    if (edition.length>1) {
      const control = el("label","selector");
      const chooser = el("select");
      const label = r.edition.files > 1 ? "同画版本" : "同文件来源";
      chooser.setAttribute("aria-label",label);
      edition.forEach(alt => chooser.add(new Option(rowDescription(alt),alt.key,false,r.key===alt.key)));
      chooser.addEventListener("change",() => {
        openOne(byKey.get(chooser.value),resultIndex,"switch");
      });
      control.append(span(label),chooser);
      left.append(control);
      if (r.edition.files>1) {
        const proof = boxWithSummary("同一画面 · " + r.edition.files + " 个文件 · " + edition.length + " 条来源");
        proof.className = "provenance";
        proof.open = expand === "versions";
        proof.append(tip("保留各版原图与许可。每次切换只核对新选中的来源。"));
        const options = el("div","links");
        for (const alt of edition) {
          const b = button(rowDescription(alt),"subtle",() => openOne(alt,resultIndex,"versions"));
          if (alt.key === r.key) b.setAttribute("aria-current","true");
          options.append(b);
        }
        proof.append(options,tip(display(r.edition.basis)));
        left.append(proof);
      } else {
        left.append(tip(r.edition.partitions>1 ? "同一文件，来源权限分列。请分别查阅各条记录。" : "同一文件，保留各条来源记录。"));
      }
      if (expand==="switch") requestAnimationFrame(() => {
        if (ticket === detailToken) chooser.focus({preventScroll:true});
      });
    }
    const meta = el("div","entryMeta");
    meta.append(span(pool(r)),span(dimensions(r)),span(sizes(r.bytes)));
    if (aliases.length>1) meta.append(span(aliases.length + " 个归类来源","tag"));
    left.append(preview(r,true),meta,field("原始地址",r.path,true),field("来源键",r.key,true),field("SHA-256",r.sha256,true));
    const scroller = $("inside");
    let target = null;
    if (hasSeries(r)) {
      const block = relatedBlock(r,"原鉴赏差分",siblings(r),
        (r.gallery_group ? "原收藏组内的条目。" : "依据同画版本中的正式鉴赏条目定位原收藏组。") +
        "选择编号逐项查看，各版本独立核准。",expand==="series");
      if (expand==="series") target = block;
      left.append(block);
    }
    const versions = data.details[r.pos].related_keys.map(k => byKey.get(k)).filter(alt => alt && alt.sha256 !== r.sha256);
    if (versions.length) left.append(relatedBlock(r,"相关版本",versions,
      "来自同源联接。不同画幅、颜色和差分均保留，关联不改变预览权限。",false));
    const variantLabels = {same_rgba8:"同 RGBA 像素异编码",declared_versions:"有据异版",native_identity:"同源版本线索"};
    for (const entry of data.correspondence.get(r.sha256) || []) {
      const others = entry.shas.filter(hash => hash !== r.sha256).flatMap(hash => members.get(hash) || []);
      if (others.length) left.append(relatedBlock(r,variantLabels[entry.basis] || "异版线索",others,
        "仅供核对，未合并或重定向。",false));
    }
    const addresses = boxWithSummary("同内容的全部地址 · " + root.pathCount[r.sha256] + " 处");
    addresses.addEventListener("toggle",async () => {
      if (!addresses.open || addresses.dataset.busy) return;
      addresses.dataset.busy = "true";
      const loading = tip("正在读取图像来源…");
      addresses.append(loading);
      try {
        const info = await fetchIndex("images");
        if (ticket !== detailToken) return;
        loading.remove();
        appendPaths(addresses,info,info.lookup.get(r.sha256));
      } catch (err) {
        loading.textContent = err.message;
        delete addresses.dataset.busy;
      }
    });
    left.append(addresses);
    if (expand === "paths") {
      addresses.open = true;
      target = addresses;
    }
    const pane = detailsFor(r,data,expand);
    if (expand === "evidence") target = pane.querySelector("details");
    layout.append(left,pane);
    scroller.replaceChildren(layout);
    scroller.scrollTop = 0;
    if (target) requestAnimationFrame(() => {
      if (ticket === detailToken && target.getBoundingClientRect().bottom > scroller.getBoundingClientRect().bottom)
        target.scrollIntoView({block:"start"});
    });
  }
  async function openOne(r,index,expand="") {
    if (!r || mode !== "cards") return;
    const ticket = ++detailToken;
    showing = r;
    resultIndex = index;
    $("detailTitle").textContent = title(r) + "　·　" + kinds[r.kind];
    $("prior").disabled = index <= 0;
    $("next").disabled = index >= rows.length-1;
    $("inside").replaceChildren(tip("正在读取画面依据…"));
    if (!$("detail").open) $("detail").showModal();
    try {
      const data = await fetchIndex("detail");
      if (ticket === detailToken && $("detail").open) fillDetail(r,data,expand,ticket);
    } catch (err) {
      if (ticket === detailToken) $("inside").replaceChildren(tip(err.message));
    }
  }
  function shiftDetail(offset) {
    const idx = resultIndex + offset;
    if (idx < 0 || idx >= rows.length) return;
    openOne(rows[idx],idx);
  }
  function go(target) {
    if (!Number.isFinite(target)) return;
    const next = Math.max(1,Math.min(Math.trunc(target),pageCount()));
    if (page !== next) {
      page = next;
      redraw();
      $("results").focus({preventScroll:true});
      $("results").scrollIntoView({block:"start"});
    }
  }
  function redraw() {
    if (observer) observer.disconnect();
    const container = $("items"), items = document.createDocumentFragment();
    const start = (page-1)*perPage();
    const subset = rows.slice(start,start+perPage());
    container.className = rows.length ? mode==="cards" ? "grid" : "list" : "";
    currentPage = page;
    if (!rows.length) {
      const none = el("div","empty");
      none.append(el("h3","","没有符合条件的素材"),
        tip(mode==="cards" ? "可减少人物条件、切换到任意一人，或取消图集与来源限定。" : "可选择「全部内容」，或只输入文件名的一部分。"),
        button("清除条件","subtle",reset));
      items.append(none);
    } else {
      subset.forEach((row,i) => items.append(mode==="cards" ? pictureCard(row,start+i) : resourceItem(currentGroup,row)));
    }
    container.replaceChildren(items);
    for (const nav of document.querySelectorAll(".pager")) {
      const prev = button("‹","subtle",() => go(page-1));
      const next = button("›","subtle",() => go(page+1));
      prev.setAttribute("aria-label","上一页");
      next.setAttribute("aria-label","下一页");
      prev.disabled = page<=1;
      next.disabled = page>=pageCount();
      const number = el("input");
      number.inputMode = "numeric";
      number.setAttribute("aria-label","页码，回车跳转");
      number.value = page;
      number.addEventListener("focus",() => number.select());
      number.addEventListener("keydown",event => {
        if (event.key === "Enter") {
          const n = Number(normalize(number.value));
          if (Number.isInteger(n) && n>=1) go(n);
          number.value = page;
        }
      });
      number.addEventListener("blur",() => number.value = page);
      nav.replaceChildren(prev,number,span("/ "+plural(pageCount())),next);
    }
  }
  async function render() {
    const ticket = ++navToken;
    $("notice").hidden = true;
    setPressed("sections",v=>v===mode);
    setPressed("groupMode",v=>v===grouping);
    setPressed("categories",v=>v===kind);
    $("personalTools").hidden = kind!=="personal";
    setPressed("leads",v=>v===lead);
    setPressed("actors",v=>picks.has(v));
    for (const b of $("categories").querySelectorAll("button")) {
      const count = plural(byCategory[grouping].get(b.value).size);
      b.hidden = b.value==="uncertain" && !byCategory[grouping].get(b.value).size;
      b.querySelector("small").textContent = count;
      b.title = "全库含 " + count + (grouping==="art" ? " 幅画面" : " 个不同文件");
    }
    const art = mode==="cards";
    $("review").parentElement.hidden = kind==="pending";
    $("pictureFilters").hidden = !art;
    $("groupMode").hidden = !art;
    mobileFilters();
    $("pathFilters").hidden = art;
    $("query").placeholder = art ? "人物、图号、源名或分类，空格组合" : "原文件名、路径、来源标识或 SHA-256";
    page = 1;
    if (art) rows = filterPictures();
    else {
      if (observer) observer.disconnect();
      $("items").replaceChildren();
      $("count").textContent = "正在整理来源…";
      $("summary").textContent = "";
      rows = [];
      try {
        const data = await fetchIndex(mode);
        if (ticket !== navToken) return;
        currentGroup = data;
        rows = filterObjects(data);
      } catch (err) {
        if (ticket === navToken) {
          $("count").textContent = "本页数据暂不可用";
          warn(err.message);
        }
        return;
      }
    }
    redraw();
  }
  let timer;
  function mobileFilters() {
    const open = $("pictureFilters").classList.contains("expanded");
    const active = picks.size + ["pool","source","origin","native"].filter(id => $(id).value).length +
      ["ready","changed","review","grouped","mainOnly"].filter(id => $(id).checked).length;
    $("more").textContent = (open ? "收起人物与来源" : "展开人物与来源") +
      (active ? " · 已选 " + active + " 项" : "") + (open ? "　⌃" : "　⌄");
    $("more").setAttribute("aria-expanded",String(open));
  }
  function reset() {
    clearTimeout(timer);
    kind = "all";
    lead = "";
    picks.clear();
    for (const tag of $("actors").querySelectorAll("[data-extra]")) tag.remove();
    $("query").value = "";
    for (const id of ["mainOnly","ready","changed","review","grouped"]) $(id).checked = false;
    for (const id of ["match","pool","source","origin","native","nativeScope","sort","duplicate","resourceOrder"]) $(id).selectedIndex = 0;
    render();
  }
  for (const nav of $("sections").querySelectorAll("button")) nav.addEventListener("click",() => {
    if (nav.value !== mode) {
      mode = nav.value;
      reset();
    }
  });
  for (const b of $("groupMode").querySelectorAll("button")) b.addEventListener("click",() => {
    grouping = b.value;
    render();
  });
  $("more").addEventListener("click",() => {
    $("pictureFilters").classList.toggle("expanded");
    mobileFilters();
  });
  for (const id of ["pictureFilters","pathFilters","perPage"]) $(id).addEventListener("change",render);
  function enqueue(e) {
    clearTimeout(timer);
    if (e.isComposing) return;
    timer = setTimeout(render,mode==="cards"?85:140);
  }
  $("query").addEventListener("input",enqueue);
  $("query").addEventListener("compositionend",enqueue);
  $("query").addEventListener("keydown",e => {
    if (e.key==="Enter" && !e.isComposing) { clearTimeout(timer); render(); }
  });
  $("reset").addEventListener("click",reset);
  $("help").addEventListener("click",() => $("guide").showModal());
  $("dismiss").addEventListener("click",() => $("guide").close());
  $("exit").addEventListener("click",() => $("detail").close());
  $("prior").addEventListener("click",() => shiftDetail(-1));
  $("next").addEventListener("click",() => shiftDetail(1));
  $("detail").addEventListener("close",() => {
    detailToken++;
    $("inside").replaceChildren();
    if (showing && resultIndex >= 0) {
      const n = Math.floor(resultIndex/perPage()) + 1;
      if (n !== currentPage) {
        page = n;
        redraw();
        $("items").querySelectorAll(".cardOpen")[resultIndex%perPage()]?.focus();
      }
    }
    showing = null;
  });
  for (const dialog of document.querySelectorAll("dialog")) dialog.addEventListener("click",e => {
    if (e.target !== dialog) return;
    const b = dialog.getBoundingClientRect();
    if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) dialog.close();
  });
  window.addEventListener("keydown",e => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.isComposing ||
        $("guide").open || e.target.matches("input,select,textarea,[contenteditable]")) return;
    if (e.key==="/" && !$("detail").open) {
      e.preventDefault();
      $("query").focus();
      $("query").select();
    } else if (e.key==="ArrowLeft" || e.key==="ArrowRight") {
      e.preventDefault();
      const dir = e.key==="ArrowLeft" ? -1 : 1;
      if ($("detail").open) shiftDetail(dir);
      else go(page+dir);
    }
  });
  $("edition").textContent = "美术统一　·　索引 " + root.version;
  $("desk").hidden = false;
  render();
})();
