// H 07 · 在既有流程图上定位个人线入口，不写入剧情、攻略或阅读状态。
(() => {
  cardEdition='sticker';
  const entries=people.map(index=>{
    const pageData=pages[index], id=entryIds[pageData.id];
    const section=pageData.sections.findIndex(s=>s.kind==='main');
    const nodes=pageData.sections[section]?.nodes||[];
    const at=nodes.findIndex(n=>n[0]===id);
    return {index,section,at,id,node:nodes[at],label:cast[index][0],key:pageData.id};
  });
  const entryFor=i=>entries.find(p=>p.index===i);
  // 取目标的本篇节点判断，不能以当前浏览页或选中的攻略人物代替章节归属。
  function available(p){
    if(!p?.node||chapterMarks[p.id]!==p.key)return false;
    if(cleared)return true;
    // 本地样稿「我的进度」中，各个人线本篇仅展示到第 12 行。
    return p.node[1]<=12;
  }

  const flight='<svg class="ico plane" aria-hidden="true" viewBox="0 0 24 24"><path d="M2 10 22 3l-7 18-4-7-9-4Z M11 14 22 3 M11 14l-3 6 1-7"/></svg>';
  function toolbar(){
    const p=entryFor(route);
    const label=available(p)?'定位到'+p.label+'线起点':'选择个人线起点';
    const split=p?'<button class="jumpMore" data-quick="list" aria-haspopup="dialog" aria-label="选择其他个人线" title="选择其他个人线">'+icon('down')+'</button>':'';
    $('.finder').insertAdjacentHTML('beforebegin','<div class="jumpTicket"><button class="jumpMain" data-quick="main" aria-label="快速跳转" title="'+label+'">'+flight+'快速跳转'+(p?'':icon('down'))+'</button>'+split+'</div>');
  }

  function choose(){
    $('#notice').classList.remove('visible');
    const current=entryFor(route);
    const options=entries.map(p=>{
      const open=available(p);
      const desc=open?'<i>№ '+pad(p.node[3])+'</i><span class="entryTitle">'+esc(chapters[p.id])+'</span>':'<span class="entryLock">'+icon('lock')+'尚未解锁</span>';
      const state=current===p?' active':'';
      return '<button data-quick="'+p.index+'" class="entryRow'+state+'"'+(open?'':' disabled')+' aria-label="'+p.label+(open?'线起点':'线尚未解锁')+'"><img alt="" src="'+markDir+p.key+'.png"><b>'+p.label+'</b><span class="entryInfo">'+desc+'</span>'+(open?icon('right'):'')+'</button>'
    }).join('');
    const canJump=entries.some(available);
    const info=canJump?'选择角色，定位到个人线的第一章。':'当前进度尚未解锁个人线。';
    const foot=note(canJump?'仅定位章卡，阅读进度和攻略目标保持不变。':'可切换至全通关进度查看全部入口。','info')+(canJump?action('close','back','返回'):action('domain','swap','切换进度','red'));
    openModal('quickEntry',paper('快速跳转','Personal routes','<div class="entryLead">'+flight+info+'</div><div class="entryBook">'+options+'</div>',foot,'entrySheet'));
    $('.entrySheet').setAttribute('role','dialog');
    $('.entrySheet').setAttribute('aria-label','快速跳转');
    $('.entrySheet').setAttribute('aria-modal','true');
    const focus=$('.entryRow.active:enabled')||$('.entryRow:enabled')||$('.entrySheet [data-a="domain"]');
    focus?.focus({preventScroll:true});
    undoModal=()=>$('.jumpMain')?.focus({preventScroll:true})
  }

  function jumpTo(p){
    if(!available(p)){choose();return}
    const scale=SRate();
    const key=[+cleared,p.index,p.section].join('/');
    if(key!==mapKey)cam[key]={...cam[key],scale};
    switchPart(p.index,p.section,p.at);
    const card=$('[data-node="'+p.at+'"]');
    if(!card)return;
    // 74% 下留出完整的上一章，便于辨认共通线与个人线的交界。
    if(Math.abs(scale-.74)<.001)$('#scrollMap').scrollTop-=metric().step/2;
    saveCam();
    card.focus({preventScroll:true});
    card.closest('.stop').classList.add('landed');
    card.setAttribute('aria-description',p.label+'线起点，第 '+pad(p.node[3])+' 章');
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-quick]');
    if(!b||b.disabled||page!=='flow'||(modal&&modal!=='quickEntry'))return;
    const value=b.dataset.quick;
    if(value==='list')choose();
    else jumpTo(entryFor(value==='main'?route:+value))
  });
  document.addEventListener('keydown',e=>{
    if(modal!=='quickEntry')return;
    const keys=['ArrowUp','ArrowDown','Home','End','Tab'];
    if(!keys.includes(e.key))return;
    const focusable=$$(e.key==='Tab'?'.entrySheet button:enabled':'.entryRow:enabled');
    if(!focusable.length)return;
    e.preventDefault();
    const n=focusable.indexOf(document.activeElement);
    const next=e.key==='Home'?0:e.key==='End'?focusable.length-1:n+(e.key==='ArrowUp'||e.shiftKey?-1:1);
    focusable[(next+focusable.length)%focusable.length].focus({preventScroll:true})
  });

  helpData.flow.splice(1,0,'「快速跳转」定位到本条个人线的起点。使用旁边的箭头可以选择其他角色。在共通线与额外剧情中，点击按钮直接选择角色。');
  // 直接打开时展示美咲线尾声，便于试点按钮。全页索引和既有状态入口照旧。
  let first=!qs.has('view')&&!qs.has('sample');
  if(first){route=7;part=0;cleared=true;guide=2}
  const renderShared=afterPage;
  afterPage=function(){
    renderShared();
    if(page!=='flow')return;
    toolbar();
    if(first){
      first=false;
      centerNode(byPart().nodes.length-1);
      saveCam()
    }
  }
})();
