'use strict';
const sticker39=r=>'<img draggable="false" src="十二月来信-r06/marks/'+cast[r][4]+'.png" alt="'+esc(cast[r][0])+'">';
const castArt38=i=>i&&i!==8?'<span class="avatar38 portrait"><img src="../Godot界面开发实例/标题界面试玩/flowchart/art/routes/'+cast[i][4]+'.png" alt=""></span>':'<span class="avatar38">'+icon(i?'book':'feather')+'</span>';
const routeArt39=i=>i&&i!==8?'<span class="avatar38 decal39">'+sticker39(i)+'</span>':'<span class="avatar38">'+icon(i?'book':'feather')+'</span>';
const source38=id=>({OT:'本篇',OTV:'PSV',OTR:'R 版',OTA:'后日谈',NP:'NavelPlus',Prelude:'前奏诗',OTP:'前奏诗'})[id.split(':')[0]]||'前奏诗';
const mark38=id=>chapterMarks[id]||'common', cardImage38=n=>({'OT:s01_02c.sob':'bg67','OT:s01_02e.sob':'bg66','OT:s04_05i.sob':'bg28b','OT:s04_06j1.sob':'bg70','OT:s03_16a.sob':'bg50','OT:s03_17a.sob':'bg47c','OT:s03_18a.sob':'bg54b','OT:s03_19a.sob':'bg12b','OTV:M06_03':'bg72','OTV:M07_01':'bg19c','OTV:M07_02':'bg70','OTV:M08_01':'bg44a','OTV:M09_01':'bg54b'}[n[0]]||['ef10','bg41','bg41b','bg41a','bg63','bg63','bg63','bg63','bg14b','bg13a','bg05','bg13b','bg47','bg14a','bg72a','bg45'][(n[3]-1)%16]);
const entry38=r=>pages[r].sections[0].nodes.findIndex(n=>n[0]===entryIds[pages[r].id]);
const allChapters38=pages.flatMap((p,r)=>p.sections.flatMap((s,j)=>s.nodes.map((n,i)=>({n,r,s:j,i,title:chapters[n[0]],page:p.label,book:s.label}))));

// 166 是共通页编号。七个个人页均按同一场景 ID 找边界，不拿局部序号切数组。
const joint39='OT:s04_05i.sob';
const cut39=pages.map((p,r)=>r<8?p.sections[0].nodes.findIndex(n=>n[0]===joint39):-1);
const phase39=(u=user38())=>u.gate39??(u===sets38[1]?2:0);
const eligible39=(r,s)=>r>=0&&r<8&&!s&&cut39[r]>=0&&phase39()===2;
const folded39=(r,s)=>eligible39(r,s)&&!user38().expanded39?.[r];
const first39=r=>r?entry38(r):cut39[r]+1;
function changeGate39(n,demo=false){
 const u=user38(),old=phase39();
 if(!demo&&n<=old)return;
 u.gate39=n;
 if(n===2||demo){u.expanded39={};u.middle39={}}
 if(n===0)u.auto39=false
}
function canSee38(r,s,i){
 if(choice!=='我的进度'||user38().unlocked?.has(r+'/'+s))return true;
 if(r===8)return s<3&&i<3;
 if(s)return r===1&&i<7;
 if(r===0)return i<=(phase39()===2?173:phase39()===1?cut39[0]:10);
 return i<=entry38(r)+(phase39()===2?5:r===1?3:0)
}
function mapPoint38(r,s=0,i=0,explicit=true){
 const u=user38();r=+r;s=+s;i=+i;
 if(folded39(r,s)&&i<first39(r)){
  if(!explicit)i=-1;
  else if(i<=cut39[r])(u.expanded39??={})[r]=true;
  else (u.middle39??={})[r]=true
 }
 Object.assign(u,{r,s,at:i});if(view38==='map')drawMap38();else goto38('map')
}
function timing39(){
 if(document.body.dataset.start!=='fold')return '';
 return '<div class="timing39"><small>第 166 章</small>'+group38('模拟阅读进度',['到达前','已到达','已走完'].map((t,i)=>tab38('gate39:'+i,t,phase39()===i)))+'</div>'
}
function routeCard39(n,i,p,s,parallel,state,located,open){
 const id=n[0],mark=mark38(id),person=cast.findIndex(a=>a[4]===mark),start=entryIds[p.id]===id&&s===0,active=state==='current';
 const title=open?chapters[id]:'尚未解锁',end=endings[[p.id,s,i].join('/')],has=!!menus[id]&&open;
 const tag=active?'当前章':!open?'待探索':start?'个人线起点':id===joint39&&p.id!=='common'?'共通第 166 章':end||({yes:'已选择',no:'未选择',wait:'待探索'}[state]||'');
 const image=open?'<img class="scenery39" loading="lazy" alt="" src="'+bg(cardImage38(n))+'">':'<span class="scenery39">'+icon('lock')+'</span>';
 const label=open&&!(start&&source38(id)!=='本篇')&&person>0&&person<8&&(!parallel||!tag)?shortName[person]:'';
 const origin=open&&source38(id)!=='本篇'&&!parallel?source38(id):'';
 const medallion=open?'<img class="mark39 '+(person>=1&&person<=7?'hero':'symbol')+'" loading="lazy" alt="" src="十二月来信-r06/marks/'+mark+'.png">':'';
 const words='<span class="inscription"><small><i>№ '+pad38(n[3])+'</i>'+(label?'<span>'+label+'</span>':'')+(origin?'<span>'+origin+'</span>':'')+'<u></u>'+(tag?'<em class="'+(start?'begin':'')+'">'+esc(tag)+'</em>':'')+'</small><strong>'+esc(title)+'</strong></span>';
 const btnClass='chapter39 plain38'+(title.length>17?' lengthy':title.length>13?' long':'');
 const badge=['yes','no'].includes(state)?'<span class="tick39">'+icon(state==='yes'?'check':'close')+'</span>':'';
 const query=has?B('branch38:'+i,'?','query39 plain38'+(id==='OT:s01_02e.sob'?' gilt':''),'查看章节选项'):'';
 return '<div class="pin39 '+state+(located?' located':'')+(parallel?' parallel':'')+(has?' fork':'')+'" data-node="'+i+'">'+B('node38:'+i,image+words+medallion,btnClass,title+'　'+tag)+badge+query+'</div>'
}
function foldCard39(r){
 const less=first39(r)-cut39[r]-1,mid=user38().middle39?.[r];
 const active=user38().stage[0]===r&&user38().stage[1]===0&&user38().stage[2]<=cut39[r];
 const group=B('fold39','<span class="spread39">'+icon('book')+'</span><span class="foldname"><strong>共通线</strong><small>共通第 166 章已通过'+(active?'　·　当前章在此':'')+'</small></span><span class="unroll39">展开 '+icon('down')+'</span>','bundle39 plain38','展开共通线');
 return '<div class="pin39 group39" data-node="-1">'+group+(less>0?B('middle39','衔接章节　'+less+' 章 '+icon(mid?'up':'down'),'bridge39 plain38',mid?'收起衔接章节':'查看第 166 章至个人线起点之间的章节'):'')+'</div>'
}
function drawMap38(){
 const u=user38(),{r,s}=u,p=pages[r],book=p.sections[s],ns=book.nodes;
 const fold=folded39(r,s),can=eligible39(r,s),cut=cut39[r],bridge=fold&&first39(r)>cut+1;
 const start=fold?(u.middle39?.[r]?cut+1:first39(r)):0;
 if(u.at<start)u.at=fold?-1:0;
 const secName=(r===8?'附篇':cast[r][0]+(r?'线':''))+'　·　'+(book.kind==='main'?'本篇':book.label);
 const rail=[0,...people,8].map(j=>B('route38:'+j,routeArt39(j)+cast[j][0],r===j?'chosen':'')).join('');
 const top=`<div class="sub38"><div class="subtools">${btn('sections38','book',esc(secName),'which38'+(secName.length>=16?' bookTitle39':''))}${I('sections38','down','切换篇章')}</div><div class="subtools">${can?btn('fold39',fold?'down':'up',fold?'展开共通线':'折叠共通线','foldtoggle39'):''}${btn('fast38','fly','快速跳转','skybtn38')}${btn('catalog38','find','章节目录')}${btn('catalog38:1','list','完整目录')}</div></div>`;
 const headGuide=B('guide',(u.goal?routeArt39(u.goal):icon('map'))+'<span>攻略模式'+(u.goal?'<small>'+shortName[u.goal]+' · '+(u.auto39?'自动选择':'仅提示')+'</small>':'')+'</span>'+icon('right'),'aim39 primary','攻略模式');
 const foot=foot38(I('zoom38:-1','minus','缩小')+B('zoom38:0',Math.round(u.zoom*74)+'%','','恢复 74%')+I('zoom38:1','plus','放大')+btn('locateChoice:-1','up','上一选项')+btn('locateChoice:1','down','下一选项'),btn('latest38','clock','最新进度')+btn('current38','focus','定位当前章')+headGuide);
 paint38(head38('流程图','Flowchart',timing39())+top+'<div id="field38" tabindex="0" aria-label="章节图，拖动平移，Ctrl 加滚轮缩放"><div id="canvas38"><div id="tree38"></div></div></div><div class="key38"><b>◇ 当前章</b><span>✓ 已选择</span><span>× 未选择</span><span>┄ 待探索</span><b>◆ 攻略推荐</b><b class="gold38">◆ 新 CG</b><small>拖动平移　Ctrl ＋ 滚轮缩放</small></div><nav class="route38"><h2>路线</h2>'+rail+'</nav>'+foot,'map38');
 const rows={},incoming={},xy={},field=$('#field38'),canvas=$('#canvas38'),tree=$('#tree38');
 for(let i=start;i<ns.length;i++)(rows[ns[i][1]]??=[]).push(i);
 for(const row of Object.values(rows))row.sort((a,b)=>ns[a][2]-ns[b][2]);
 for(const [a,b,k] of book.edges)if(k!=null)incoming[b]=[a,k];
 const w=Math.max(2550,Math.max(...Object.values(rows).map(a=>a.length))*477+1000);
 const offset=fold?(bridge?200:154):0,origin=400;
 if(fold)xy[-1]={x:w/2,y:origin,html:foldCard39(r)};
 const rendered=Object.keys(rows).map(Number).sort((a,b)=>a-b);
 rendered.forEach((row,idx)=>rows[row].forEach((i,col)=>{
  const earlier=incoming[i],open=canSee38(r,s,i),active=u.stage.join('/')===[r,s,i].join('/');
  let state=open?'idle':'fog';
  if(open&&earlier){
   const selected=u.decisions[ns[earlier[0]][0]+'#0']??(earlier[0]===4?0:null);
   state=selected==null?'wait':selected===earlier[1]?'yes':'no'
  }
  if(active)state='current';
  const x=w/2+(col-(rows[row].length-1)/2)*469,y=origin+offset+idx*152;
  xy[i]={x,y,state,html:routeCard39(ns[i],i,p,s,rows[row].length>1,state,u.at===i,open)}
 }));
 const h=origin*2+offset+(rendered.length-1)*152;
 const paths=[],seen=new Set;
 for(let [a,b] of book.edges){
  if(b<start)continue;
  if(a<start)a=-1;
  const l=xy[a],q=xy[b],pair=a+'/'+b;if(!l||!q||seen.has(pair))continue;seen.add(pair);
  const m=(l.y+q.y)/2;
  paths.push('<path class="'+([l.state,q.state].some(s=>['no','fog','wait'].includes(s))?'pale':'')+'" d="M'+l.x+' '+(l.y+53)+' V'+m+' H'+q.x+' V'+(q.y-53)+'"/>')
 }
 const pins=[...(fold?[-1]:[]),...rendered.flatMap(k=>rows[k])].map(i=>'<div class="point39" style="left:'+xy[i].x+'px;top:'+xy[i].y+'px">'+xy[i].html+'</div>');
 tree.innerHTML='<svg class="links38" width="'+w+'" height="'+h+'">'+paths.join('')+'</svg>'+pins.join('');
 tree.style.width=w+'px';tree.style.height=h+'px';
 const size=()=>{tree.style.transform='scale('+u.zoom+')';canvas.style.width=w*u.zoom+'px';canvas.style.height=h*u.zoom+'px'};
 function locate(i){
  if(!xy[i])return;
  u.at=i;const {x,y}=xy[i],near=fold&&i<=start+1;
  field.scrollTo((near?w/2:x)*u.zoom-field.clientWidth/2,near?origin*u.zoom-(64*u.zoom+28):y*u.zoom-(i===0&&ns.length>3?108:field.clientHeight/2));
  $('.located',tree)?.classList.remove('located');$('[data-node="'+i+'"]',tree)?.classList.add('located')
 }
 size();locate(u.at);
 calls.zoom38=(n,x=field.clientWidth/2,y=field.clientHeight/2)=>{
  const z=u.zoom;u.zoom=+n?clamp(Math.round((u.zoom*74+n*5))/74,.5,1.6):1;size();
  field.scrollTo((field.scrollLeft+x)*u.zoom/z-x,(field.scrollTop+y)*u.zoom/z-y);$('[data-a="zoom38:0"]').textContent=Math.round(u.zoom*74)+'%'
 };
 calls.locateChoice=dir=>{
  const a=ns.map((n,i)=>i).filter(i=>i>=start&&menus[ns[i][0]]&&canSee38(r,s,i));if(+dir<0)a.reverse();
  const j=a.find(i=>(i-u.at)*dir>0)??a[0];if(j==null)return say('本页没有可查看的选项');locate(j);calls.branch38(j)
 };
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
function branch38(i,forceGold=false){
 const u=user38(),n=pages[u.r].sections[u.s].nodes[i],id=n[0],groups=menus[id];if(!groups)return;
 const list=groups.map((ls,j)=>'<div class="options38">'+ls.map((t,k)=>{
  const key=id+'#'+j,sel=u.decisions[key],rec=u.goal&&(u.goal===1?1:0)%ls.length===k,gold=k===1&&(forceGold||id==='OT:s01_02c.sob'&&sample38!=='branch'),hint=id.startsWith('OTA:24')?'好结局提示':'攻略推荐';
  return B('test38:'+i+':'+j+':'+k,'<i>'+num(k+1)+'</i><span>'+esc(t)+'</span>'+(rec?'<b>◆ '+hint+'</b>':'')+(gold?'<b class="gold38">◆ 新 CG</b>':'')+(sel===k?icon('check'):''),sel===k?'chosen':'')
 }).join('')+'</div>').join('');
 pop('branch','章节选项','<h2>'+esc(chapters[id])+'</h2><div class="branchList">'+list+'</div><small>试选只改变图中标记，不改变阅读进度。</small>',btn('guide','map','攻略目标')+btn('close','check','完成','primary'),'wide38')
}
Object.assign(calls,{
 route38:r=>mapPoint38(+r,0,0,false),link38:(...p)=>{dismiss();mapPoint38(...p)},
 latest38:()=>mapPoint38(...user38().latest),current38:()=>mapPoint38(...user38().stage),
 catalog38:n=>catalog38(!!+n),sections38:()=>{const {r}=user38();pop('sections','选择篇章','<div class="sectionList">'+pages[r].sections.map((s,i)=>B('toBook39:'+r+':'+i,'<small>'+source38(s.nodes[0][0])+'</small><span>'+esc(s.label)+'</span><small>'+s.nodes.length+' 章</small>')).join('')+'</div>',btn('close','','取消'),'wide38')},
 fast38:()=>pop('fast','快速跳转','<p>只定位个人线起点，保留阅读位置、已读记录与攻略目标。</p><div class="hops38">'+people.map(r=>B('link38:'+r+':0:'+entry38(r),routeArt39(r)+cast[r][0]+icon('right'))).join('')+'</div>',btn('close','','取消'),'wide38'),
 guide:guide38,
 branch38:i=>branch38(+i),test38:(i,j,k)=>{const u=user38(),id=pages[u.r].sections[u.s].nodes[i][0];u.decisions[id+'#'+j]=+k;u.at=+i;drawMap38();branch38(+i)},
 node38:i=>{
  const u=user38(),{r,s}=u,n=pages[r].sections[s].nodes[i],id=n[0];
  if(!canSee38(r,s,+i))return say('尚未解锁，请先推进剧情');
  u.at=+i;
  pop('node',chapters[id],'<p>'+cast[r][0]+'　·　'+source38(id)+'　 /　'+pad38(n[3])+'</p><p>跳转将替换当前未保存的阅读进度。</p>',btn('close','','取消')+(menus[id]?btn('branch38:'+i,'map','章节选项'):'')+action38('mapRead','arrow','跳转到本章'),'wide38')
 },
 mapRead:()=>{const u=user38(),{r,s,at}=u,n=pages[r].sections[s].nodes[at];u.stage=[r,s,at];u.latest=[...u.stage];
 const d={...dialog38(),title:chapters[n[0]],image:cardImage38(n),actor:'',role:0,text:'—— '+chapters[n[0]]+' ——',notes:[]};
 d.ordinal39=n[3];if(menus[n[0]])d.options=menus[n[0]][0].slice(0,7);
 if(n[0]===joint39){changeGate39(1);d.gateScene39=true;d.page39=r;d.ordinal39=166}
 goto38('reader',d,'clear');auto38(d.options?3:1)}
});

function guide38(){
 const u=user38(),locked=phase39()<1,auto=!!(u.auto39&&u.goal&&!locked);
 const ring=[1,2,3,4,5,6,7,0].map((r,j)=>{
  const a=2*Math.PI*j/8,who=r?cast[r][0]:'重置';
  return B('target38:'+r,(r?routeArt39(r):'<span class="reset39">'+icon('loop')+'</span>')+'<span class="tag39">'+(shortName[r]&&r?shortName[r]:'重置')+'</span>',(r===u.goal?'selected ':'')+'orbit39',who,'style="left:'+(265+212*Math.sin(a))+'px;top:'+(266-207*Math.cos(a))+'px" aria-pressed="'+(u.goal===r)+'"')
 }).join('');
 const mode=(isAuto,name,desc)=>B('mode39:'+Number(isAuto),'<span class="dot39"></span><span><strong>'+name+(isAuto&&locked?icon('lock'):'')+'</strong><small>'+desc+'</small></span>',(auto===isAuto?'on ':'')+'guideOption39',name,'aria-pressed="'+(auto===isAuto)+'" '+(isAuto&&(locked||!u.goal)?'disabled':''));
 const right='<section class="modes39"><h4>攻略目标</h4><h2>'+(u.goal?cast[u.goal][0]:'自由探索')+'</h2>'+
  mode(false,'仅提示','在选项旁标出推荐，选择由你决定。')+
  mode(true,'自动选择',locked?'到达共通线第 166 章后解锁。':!u.goal?'请先选择一位攻略目标。':'改写共通线的选项结果，直接进入'+shortName[u.goal]+'线。')+
  '<div class="hint39">'+(locked?'第 166 章　有大家的声援，我们身上就会发生奇迹哦':auto?'体验稿仅演示模式切换，未改写剧情。':u.goal?'<b>◆ 攻略推荐</b><b class="gold38">◆ 新 CG</b>两种提示可同时出现。':'已清除攻略目标。选择左侧角色可重新开启。')+'</div></section>';
 const body='<div class="guide39"><div class="dial39">'+ring+'<div class="hub39">'+(u.goal?routeArt39(u.goal):winglet)+'</div></div>'+right+'</div>';
 pop('guide','攻略模式',body,'<small>重置会清除攻略目标，保留阅读进度与选择记录。</small>'+btn('close','check','完成','primary'),'guideBox39')
}
function refreshGuide39(button){
 const box=$('#field38'),pos=[box.scrollLeft,box.scrollTop];drawMap38();$('#field38').scrollTo(...pos);guide38();focus38(button)
}
Object.assign(calls,{
 target38:r=>{const u=user38();u.goal=+r;if(!u.goal)u.auto39=false;refreshGuide39('target38:'+r)},
 mode39:n=>{const u=user38();if(+n&&(!phase39()||!u.goal))return;u.auto39=!!+n;refreshGuide39('mode39:'+n)},
 gate39:n=>{
  const u=user38(),r=u.r<8?u.r:4;changeGate39(+n,true);
  if(+n===0){u.stage=[0,0,4];u.latest=[0,0,7]}
  else {u.stage=[r,0,+n===2?first39(r):cut39[r]];u.latest=[...u.stage]}
  mapPoint38(r,0,+n===2?-1:+n===1?cut39[r]:4,false)
 },
 fold39:()=>{
  const u=user38(),r=u.r;if(!eligible39(r,u.s))return;
  const open=folded39(r,u.s);(u.expanded39??={})[r]=open;
  if(!open)(u.middle39??={})[r]=false;
  u.at=open?cut39[r]:-1;drawMap38()
 },
 middle39:()=>{
  const u=user38();if(!folded39(u.r,u.s))return;
  const a=u.middle39??={};a[u.r]=!a[u.r];u.at=-1;drawMap38();focus38('middle39')
 },
 toBook39:(r,s)=>{dismiss();mapPoint38(+r,+s,0,false)}
});
routes38.map='拖动画布平移，按住 Ctrl 滚动缩放。快速跳转只定位个人线。到达共通线第 166 章后解锁自动选择，走完后自动折叠。点「共通线」可展开，衔接章节可独立查看。'
