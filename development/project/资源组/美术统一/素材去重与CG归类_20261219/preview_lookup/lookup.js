(() => {
  "use strict";
  const data = REPORT_DATA;
  const {cards,people,reasons,counts}=data;
  const labels=["来源受限","待逐图复核","旧分级存疑","选用版缺分级","复核仍有疑问"];
  const $=id=>document.getElementById(id);
  const el=(tag,text,klass)=>{
    const item=document.createElement(tag);
    if (text !== undefined) item.textContent=text;
    if (klass) item.className=klass;
    return item;
  };
  const btn=(text,klass)=>{
    const b=el("button",text,klass);
    b.type="button";
    return b;
  };
  const norm=s=>s.normalize("NFKC").toLowerCase().trim().replace(/[\s　]/g,"");
  function matches(r,state){
    if(state.reason!==null && r.c!==state.reason) return false;
    if(state.person && !r.p.split("、").includes(state.person)) return false;
    if(state.version==="same" && r.v>1) return false;
    if(state.version==="other" && r.v<=1) return false;
    if(/^[0-4]$/.test(state.version) && Number(state.version)!==r.v) return false;
    const q=norm(state.q);
    if(!q) return true;
    if(q.startsWith("#")) return r.f.some(([ref])=>ref===q);
    return norm(r.n).includes(q) || norm(r.p).includes(q) || norm(r.i).includes(q);
  }
  // END_PURE_FILTER
  let reason=null, selected=0, results=cards;
  const size=7;
  const narrow=()=>window.matchMedia("(max-width:800px)").matches;
  const announce=text=>{$("status").textContent=text;};
  let generation=0;
  function refButton(ref,description=""){
    const b=btn(undefined,"rowcopy");
    b.append(el("strong",ref),el("span","复制"));
    b.setAttribute("aria-label","复制行号 "+ref+(description?"，"+description:""));
    b.addEventListener("click",async()=>{
      const stamp=generation;
      try{
        await navigator.clipboard.writeText(ref);
        if(stamp===generation) announce("已复制 "+ref+"，请到素材总览搜索。");
      }catch{
        if(stamp!==generation) return;
        const choice=window.getSelection();
        if(choice){choice.removeAllRanges();choice.selectAllChildren(b.firstElementChild);}
        announce("请手动复制 "+ref+"，然后到素材总览搜索。");
      }
    });
    return b;
  }
  function section(heading){
    const s=el("div",undefined,"sub");
    s.append(el("h3",heading));
    return s;
  }
  function groupRefs(box,refs,description){
    if(!refs.length)return;
    const group=el("div",undefined,"copygroup");
    if(description)group.append(el("span",description,"fine"));
    for(const ref of refs) group.append(refButton(ref,description));
    box.append(group);
  }
  function detail(){
    generation++;
    announce("");
    const r=results[selected],box=$("content");
    box.replaceChildren();
    $("detail").hidden=!r;
    if(!r)return;
    const top=el("div",undefined,"head");
    top.append(el("h2",r.n),el("span",r.i+" · 原件在库","fine"));
    const why=el("div",undefined,"callout c"+r.c);
    why.append(el("b",reasons[r.c]),el("p",r.d));
    const here=section("本卡来源");
    for(const [ref,text] of r.f){
      const g=el("div",undefined,"copygroup");
      g.append(refButton(ref,text),el("span",text));
      here.append(g);
    }
    here.append(el("p","原画 "+r.z+"　·　"+r.b));
    const alt=section(r.v<2?"同一原画的可查版本":"没有确认可查的同原画版本");
    if(r.v===0){
      alt.append(el("p","原画尺寸与像素指纹一致。各版本的查图许可单独核对。"));
    }else if(r.v===1){
      alt.append(el("p","只找到已改成 1920×1080 的可查版本，画幅与原画有别。"));
    }else if(r.v===2){
      alt.append(el("p","同工单另有可查记录，但原画尺寸和像素指纹不同，不能确认为同一画面。"));
    }else if(r.v===3){
      alt.append(el("p","只有图号相同，版本来源不同。不能据此确认画面相同。"));
    }else{
      alt.append(el("p","当前核准清单中未找到可对照的版本。"));
    }
    groupRefs(alt,r.a,"等比版");
    groupRefs(alt,r.x,"改画幅版");
    groupRefs(alt,r.l,r.v===2?"仅同工单":"仅同号");
    box.append(top,el("p",r.p,"who"),why,here,alt);
  }
  function current(){
    return $("results").querySelector('[aria-selected="true"]');
  }
  function openDetail(){
    if(!results.length)return;
    $("detail").focus({preventScroll:true});
    $("detail").scrollIntoView({block:"nearest"});
  }
  function render(focus=false){
    const page=Math.floor(selected/size),pages=Math.ceil(results.length/size);
    $("count").textContent="找到 "+results.length+" 张";
    $("page").textContent=(pages?page+1:0)+" / "+pages+" 页";
    $("prev").disabled=page===0;
    $("next").disabled=page+1>=pages;
    const rows=$("results");
    rows.replaceChildren();
    if(!results.length)rows.append(el("p","没有符合条件的卡片。请更换条件，或清空筛选。","empty"));
    for(let i=page*size;i<Math.min((page+1)*size,results.length);i++){
      const r=results[i],item=btn(undefined,"item"),left=el("span");
      item.setAttribute("role","option");
      item.setAttribute("aria-selected",String(i===selected));
      item.setAttribute("aria-posinset",String(i+1));
      item.setAttribute("aria-setsize",String(results.length));
      item.tabIndex=i===selected?0:-1;
      left.append(el("strong",r.n),el("span",r.f[0][0],"rownum"),el("small",r.p));
      item.append(left,el("span",labels[r.c],"tag c"+r.c));
      item.addEventListener("click",()=>{
        selected=i;
        render(true);
        if(narrow())openDetail();
      });
      rows.append(item);
    }
    detail();
    if(focus)current()?.focus({preventScroll:true});
  }
  function refresh(){
    const state={reason,person:$("person").value,version:$("version").value,q:$("search").value};
    results=cards.filter(row=>matches(row,state));
    selected=0;
    Array.from($("reasons").children).forEach((b,i)=>b.setAttribute("aria-pressed",String(i===reason)));
    render();
  }
  labels.forEach((label,i)=>{
    const b=btn(undefined,"reason c"+i);
    b.append(el("span",label),el("b",String(counts[i])));
    b.title=reasons[i];
    b.addEventListener("click",()=>{reason=reason===i?null:i;refresh();});
    $("reasons").append(b);
  });
  for(const name of people){
    const option=el("option",name);
    option.value=name;
    $("person").append(option);
  }
  $("search").addEventListener("input",refresh);
  $("search").addEventListener("keydown",e=>{
    if(e.isComposing)return;
    if(e.key==="Enter"){e.preventDefault();openDetail();}
    if(e.key==="ArrowDown"){e.preventDefault();current()?.focus();}
  });
  for(const control of ["person","version"])$(control).addEventListener("change",refresh);
  $("reset").addEventListener("click",()=>{
    for(const input of ["search","person","version"])$(input).value="";
    reason=null;
    refresh();
  });
  function turn(amount){
    if(!results.length)return;
    selected=Math.max(0,Math.min(Math.ceil(results.length/size)-1,Math.floor(selected/size)+amount))*size;
    render();
  }
  $("prev").addEventListener("click",()=>turn(-1));
  $("next").addEventListener("click",()=>turn(1));
  $("results").addEventListener("keydown",event=>{
    if(!results.length)return;
    if(event.key==="Enter"){event.preventDefault();openDetail();return;}
    const step={ArrowDown:1,ArrowUp:-1,PageDown:size,PageUp:-size,Home:-results.length,End:results.length};
    if(!Object.hasOwn(step,event.key))return;
    event.preventDefault();
    selected=Math.min(results.length-1,Math.max(0,selected+step[event.key]));
    render(true);
    current()?.scrollIntoView({block:"nearest"});
  });
  const back=()=>{current()?.focus();current()?.scrollIntoView({block:"center"});};
  $("return").addEventListener("click",back);
  $("detail").addEventListener("keydown",e=>{if(e.key==="Escape")back();});
  document.addEventListener("keydown",event=>{
    if(event.key==="/"&&!event.ctrlKey&&!event.metaKey&&!event.altKey&&!event.isComposing&&event.target!==$("search")){
      event.preventDefault();$("search").focus();
    }
  });
  refresh();
})();
