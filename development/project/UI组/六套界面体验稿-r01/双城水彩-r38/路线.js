'use strict';
const castArt38=i=>i&&i!==8?'<span class="avatar38 portrait"><img src="../Godot界面开发实例/标题界面试玩/flowchart/art/routes/'+cast[i][4]+'.png" alt=""></span>':'<span class="avatar38">'+icon(i?'book':'feather')+'</span>';
const source38=id=>({OT:'本篇',OTV:'PSV',OTR:'R 版',OTA:'后日谈',NP:'NavelPlus',Prelude:'前奏诗',OTP:'前奏诗'})[id.split(':')[0]]||'前奏诗';
const mark38=id=>chapterMarks[id]||'common', cardImage38=n=>({'OT:s01_02c.sob':'bg67','OT:s01_02e.sob':'bg66','OT:s04_05i.sob':'bg28b','OT:s04_06j1.sob':'bg70','OT:s03_16a.sob':'bg50','OT:s03_17a.sob':'bg47c','OT:s03_18a.sob':'bg54b'}[n[0]]||['bg41','bg41a','bg63','bg14b','bg13a','bg05','bg13b','bg47','bg14a','bg72a','bg45'][n[3]%11]);
const entry38=r=>pages[r].sections[0].nodes.findIndex(n=>n[0]===entryIds[pages[r].id]);
const allChapters38=pages.flatMap((p,r)=>p.sections.flatMap((s,j)=>s.nodes.map((n,i)=>({n,r,s:j,i,title:chapters[n[0]],page:p.label,book:s.label}))));
const canSee38=(r,s,i)=>choice!=='我的进度'||(!s&&r!==8&&(i<=(r?Math.max(10,entry38(r)+(r===1?3:0)):10)))||(s&&r===1&&i<7)||(r===8&&s<3&&i<3)||user38().unlocked?.has(r+'/'+s);
function mapPoint38(r,s=0,i=0){Object.assign(user38(),{r:+r,s:+s,at:+i});if(view38==='map')drawMap38();else goto38('map')}
function block38(t){return '<div class="pale38">'+t+'</div>'}
function drawMap38(){
 const u=user38(),{r,s,at,zoom}=u,p=pages[r],book=p.sections[s],ns=book.nodes;
 const secName=(r===8?'附篇':cast[r][0])+'　·　'+(book.kind==='main'?'本篇':book.label);
 const rail=[0,...people,8].map(j=>B('route38:'+j,castArt38(j)+cast[j][0],r===j?'chosen':'' )).join('');
 const top=`<div class="sub38"><div class="subtools">${btn('sections38','book',esc(secName),'which38')}${I('sections38','down','切换篇章')}</div><div class="subtools">${btn('fast38','fly','快速跳转','skybtn38')}${btn('catalog38','find','章节目录')}${btn('catalog38:1','list','完整目录')}</div></div>`;
 const foot=foot38(I('zoom38:-1','minus','缩小')+B('zoom38:0',Math.round(zoom*100)+'%','','恢复原比例')+I('zoom38:1','plus','放大')+btn('locateChoice:-1','up','上一选项')+btn('locateChoice:1','down','下一选项'),btn('latest38','clock','最新进度')+btn('current38','focus','定位当前章')+action38('guide','map',u.goal?'攻略　'+shortName[u.goal]:'攻略模式'));
 paint38(head38('流程图','Flowchart')+top+'<div id="field38" tabindex="0" aria-label="章节图，可拖动或按 Ctrl 加滚轮缩放"><div id="canvas38"><div id="tree38"></div></div></div><div class="key38"><b>◇ 当前章</b><span>✓ 已选择</span><span>× 未选择</span><span>… 待探索</span><b>◆ 攻略推荐</b><b class="gold38">◆ 新 CG</b></div><nav class="route38"><h2>路线</h2>'+rail+'</nav>'+foot,'map38');
 const rows={},incoming={},xyz=[],field=$('#field38'),canvas=$('#canvas38'),tree=$('#tree38');
 ns.forEach((n,i)=>(rows[n[1]]??=[]).push(i));
 for(const row of Object.values(rows))row.sort((a,b)=>ns[a][2]-ns[b][2]);
 book.edges.forEach(([a,b,k])=>{if(k!=null)incoming[b]=[a,k]});
 const w=Math.max(2060,Math.max(...Object.values(rows).map(a=>a.length))*455+1050),h=(Math.max(...ns.map(n=>n[1]))+1)*148+690;
 const cards=ns.map((n,i)=>{
  const id=n[0],arr=rows[n[1]],x=w/2+(arr.indexOf(i)-(arr.length-1)/2)*455,y=345+n[1]*148;
  xyz.push({x,y});const open=canSee38(r,s,i),title=open?chapters[id]:'尚未解锁',earlier=incoming[i],active=u.stage.join('/')===[r,s,i].join('/');
  let tag=active?'当前章':!open?'待探索':entryIds[p.id]===id?'个人线起点':endings[[p.id,s,i].join('/')]||'';
  if(!tag&&earlier){const sel=u.decisions[ns[earlier[0]][0]+'#0']??(earlier[0]===4?0:null);tag=sel==null?'待探索':sel===earlier[1]?'已选择':'未选择'}
  const pic=open?'<img loading="lazy" class="nodePic" alt="" src="'+bg(cardImage38(n))+'">':'<span class="nodePic">'+icon('lock')+'</span>';
  return `<div class="node38 ${active?'currentNode':''} ${at===i?'located':''} ${open?'':'fog38'}" style="left:${x-209}px;top:${y-54}px" data-node="${i}">
 ${B('node38:'+i,pic+'<span><small>№ '+pad38(n[3])+'　'+source38(id)+'　'+tag+'</small><strong>'+esc(title)+'</strong></span>'+(open?'<img loading="lazy" alt="" class="sticker38" src="十二月来信-r06/marks/'+mark38(id)+'.png">':''),'openNode',title)}
 ${open&&menus[id]?I('branch38:'+i,'map','查看章节选项','fork38'):''}</div>`
 }).join('');
 const edges=book.edges.map(([a,b])=>{const l=xyz[a],q=xyz[b],m=(l.y+q.y)/2;return '<path d="M'+l.x+' '+(l.y+50)+' V'+m+' H'+q.x+' V'+(q.y-50)+'"/>'}).join('');
 tree.innerHTML='<svg class="links38" width="'+w+'" height="'+h+'">'+edges+'</svg>'+cards;tree.style.width=w+'px';tree.style.height=h+'px';
 const size=()=>{tree.style.transform='scale('+u.zoom+')';canvas.style.width=w*u.zoom+'px';canvas.style.height=h*u.zoom+'px'};
 function locate(i){u.at=i;const {x,y}=xyz[i];field.scrollTo(x*u.zoom-field.clientWidth/2,y*u.zoom-(i===0&&ns.length>3?108:field.clientHeight/2));$('.located',tree)?.classList.remove('located');$('[data-node="'+i+'"]',tree).classList.add('located')}
 size();locate(at);
 calls.zoom38=(n,x=field.clientWidth/2,y=field.clientHeight/2)=>{
  const z=u.zoom;u.zoom=+n?clamp(Math.round((u.zoom+n*.1)*10)/10,.5,1.5):1;size();
  field.scrollTo((field.scrollLeft+x)*u.zoom/z-x,(field.scrollTop+y)*u.zoom/z-y);$('[data-a="zoom38:0"]').textContent=Math.round(u.zoom*100)+'%'
 };
 calls.locateChoice=dir=>{const a=ns.map((n,i)=>i).filter(i=>menus[ns[i][0]]&&canSee38(r,s,i));if(+dir<0)a.reverse();const j=a.find(i=>(i-u.at)*dir>0)??a[0];if(j==null)return say('本篇章没有可查看的选项');locate(j);calls.branch38(j)};
 let drag,swallow=false;
 field.onwheel=e=>{if(e.ctrlKey){e.preventDefault();const box=field.getBoundingClientRect();calls.zoom38(-Math.sign(e.deltaY),(e.clientX-box.left)/scale(),(e.clientY-box.top)/scale())}};
 field.onpointerdown=e=>{swallow=false;if(!e.button)drag={x:e.clientX,y:e.clientY,l:field.scrollLeft,t:field.scrollTop}};
 field.onpointermove=e=>{if(!drag||!e.buttons)return;const x=(drag.x-e.clientX)/scale(),y=(drag.y-e.clientY)/scale();if(Math.abs(x)+Math.abs(y)>6){swallow=true;field.setPointerCapture(e.pointerId);field.scrollTo(drag.l+x,drag.t+y)}};
 field.onpointercancel=field.onpointerup=()=>drag=null;
 field.addEventListener('click',e=>{if(swallow){e.stopPropagation();swallow=false}},true)
}
handlers.map=drawMap38;
function catalog38(all=false){
 const u=user38();pop('directory',all?'完整目录':'章节目录','<label class="search38">'+icon('find')+'<input id="searchCh" placeholder="搜索章节、角色或来源" aria-label="搜索章节"></label><div id="found38"></div>',btn('close','','取消')+btn('catalog38:'+(all?0:1),'swap',all?'按路线':'完整目录','primary'),'wide38');
 const input=$('#searchCh');input.focus();input.oninput=()=>{
  const q=input.value.trim().toLowerCase(),seen=new Set();
  const ls=allChapters38.filter(({n,r,s,i,title,page,book})=>{
   if(!all&&(r!==u.r||s!==u.s)||!canSee38(r,s,i)||seen.has(n[0]))return false;
   if(!(title+page+book+source38(n[0])+pad38(n[3])).toLowerCase().includes(q))return false;
   seen.add(n[0]);return true
  });
  $('#found38').innerHTML=ls.map(({n,r,s,i,title,page})=>B('link38:'+r+':'+s+':'+i,'<small>'+pad38(n[3])+'　'+source38(n[0])+'</small><span>'+esc(title)+'</span><small>'+esc(page)+'</small>')).join('')||'<p>没有匹配的已开放章节</p>'
 };input.oninput()
}
function guide38(){
 const u=user38(),list=people.map((r,j)=>{const a=2*Math.PI*j/7;
 return B('target38:'+r,castArt38(r)+'<span>'+shortName[r]+'</span>',r===u.goal?'chosen':'',cast[r][0],'style="left:'+(247+186*Math.sin(a))+'px;top:'+(247-184*Math.cos(a))+'px"')}).join('');
 pop('guide','攻略模式','<div class="wheel38"><div>'+list+'<strong>'+(u.goal?castArt38(u.goal):winglet)+'</strong></div><div><h2>'+(u.goal?cast[u.goal][0]:'未选择目标')+'</h2><p><b>◆　攻略推荐</b><br>标出靠近目标结局的选项。</p><p><b class="gold38">◆　新 CG</b><br>提示可能出现新画面的分支。两种提示可同时显示。</p><p>试选只改变图中的标记。</p></div></div>',btn('target38:0','close','关闭攻略提示')+btn('close','check','完成','primary'),'wide38')
}
function branch38(i,forceGold=false){
 const u=user38(),n=pages[u.r].sections[u.s].nodes[i],id=n[0],groups=menus[id];if(!groups)return;
 const list=groups.map((ls,j)=>'<div class="options38">'+ls.map((t,k)=>{
  const key=id+'#'+j,sel=u.decisions[key],rec=u.goal&&(u.goal===1?1:0)%ls.length===k,gold=k===1&&(forceGold||id==='OT:s01_02c.sob'&&sample38!=='branch'),hint=id.startsWith('OTA:24')?'好结局提示':'攻略推荐';
  return B('test38:'+i+':'+j+':'+k,'<i>'+num(k+1)+'</i><span>'+esc(t)+'</span>'+(rec?'<b>◆ '+hint+'</b>':'')+(gold?'<b class="gold38">◆ 新 CG</b>':'')+(sel===k?icon('check'):''),sel===k?'chosen':'')
 }).join('')+'</div>').join('');
 pop('branch','章节选项','<h2>'+esc(chapters[id])+'</h2><div class="branchList">'+list+'</div><small>试选只改变图中标记，不改变阅读进度。</small>',btn('guide','map','攻略目标')+btn('close','check','完成','primary'),'wide38')
}
Object.assign(calls,{
 route38:r=>mapPoint38(+r,0,0),link38:(...p)=>{dismiss();mapPoint38(...p)},
 latest38:()=>mapPoint38(...user38().latest),current38:()=>mapPoint38(...user38().stage),
 catalog38:n=>catalog38(!!+n),sections38:()=>{const {r}=user38();pop('sections','选择篇章','<div class="sectionList">'+pages[r].sections.map((s,i)=>B('link38:'+r+':'+i+':0','<small>'+source38(s.nodes[0][0])+'</small><span>'+esc(s.label)+'</span><small>'+s.nodes.length+' 章</small>')).join('')+'</div>',btn('close','','取消'),'wide38')},
 fast38:()=>pop('fast','快速跳转','<p>只定位个人线起点，保留阅读位置、已读记录与攻略目标。</p><div class="hops38">'+people.map(r=>B('link38:'+r+':0:'+entry38(r),castArt38(r)+cast[r][0]+icon('right'))).join('')+'</div>',btn('close','','取消'),'wide38'),
 guide:guide38,target38:r=>{user38().goal=+r;drawMap38();guide38()},
 branch38:i=>branch38(+i),test38:(i,j,k)=>{const u=user38(),id=pages[u.r].sections[u.s].nodes[i][0];u.decisions[id+'#'+j]=+k;u.at=+i;drawMap38();branch38(+i)},
 node38:i=>{
  const u=user38(),{r,s}=u,n=pages[r].sections[s].nodes[i],id=n[0];
  if(!canSee38(r,s,+i))return say('尚未解锁，请先推进剧情');
  u.at=+i;
  pop('node',chapters[id],'<p>'+cast[r][0]+'　·　'+source38(id)+'　 /　'+pad38(n[3])+'</p><p>跳转将替换当前未保存的阅读进度。</p>',btn('close','','取消')+(menus[id]?btn('branch38:'+i,'map','章节选项'):'')+action38('mapRead','arrow','跳转到本章'),'wide38')
 },
 mapRead:()=>{const u=user38(),{r,s,at}=u,n=pages[r].sections[s].nodes[at];u.stage=[r,s,at];u.latest=[...u.stage];
 const d={...dialog38(),title:chapters[n[0]],image:cardImage38(n),actor:'',role:0,text:'—— '+chapters[n[0]]+' ——',notes:[]};
 if(menus[n[0]])d.options=menus[n[0]][0].slice(0,7);
 goto38('reader',d,'clear');auto38(d.options?3:1)}
});
routes38.map='拖动画布平移，按住 Ctrl 并滚动滚轮缩放。点章卡确认跳转，点分支图标试选。快速跳转仅定位七条个人路线。完整目录可跨路线检索已开放章节。攻略和新 CG 标记为界面示例。';
