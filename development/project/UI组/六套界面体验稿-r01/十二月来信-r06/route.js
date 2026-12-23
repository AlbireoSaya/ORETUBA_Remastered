let route=0,part=0,guide=1,storyHint=true,expanded=false,chosenNode=4,graphData,cam={},mapKey='',selection={},guideHover=1,tipClock,miniOpen=false,grab=null,dragEnd=0,miniTimer;
// r06 · 章卡对照。归属随章节固定，攻略对象及浏览中的路线均不影响标签。
let cardEdition=['sticker','post','classic'].includes(qs.get('style'))?qs.get('style'):'sticker';
const classicCard=()=>cardEdition==='classic';
const metric=()=>classicCard()?{step:118,top:67,bottom:73,pitch:357}:{step:144,top:72,bottom:75,pitch:450};
const emblems=['common','asuka','kyo','hiyoko','naru','ai','kobato','misaki'];
const sourceNames={np:'NavelPlus',ota:'后日谈',prelude:'前奏诗',otr:'R 版'};
const sampleScenes={'OT:s01_02c.sob':'bg67','OT:s01_02e.sob':'bg66','OT:s04_05i.sob':'bg28b','OT:s04_06j1.sob':'bg70','OT:s03_16a.sob':'bg50','OT:s03_17a.sob':'bg47c','OT:s03_18a.sob':'bg54b','OT:s03_19a.sob':'bg12b','OTV:M06_03':'bg72','OTV:M07_01':'bg19c','OTV:M07_02':'bg70','OTV:M08_01':'bg44a','OTV:M09_01':'bg54b'};
const markDir='十二月来信-r06/marks/';
function signFor(id){
 const key=chapterMarks[id]||'common',p=emblems.indexOf(key);
 return {key,p,caption:sourceNames[key]||cast[p][0],short:sourceNames[key]||shortName[p]}
}
const franking='<svg class="frank" viewBox="0 0 116 54" aria-hidden="true">'+[0,9,18,27].map(y=>'<path d="M0 '+(y+14)+' c19 -11 38 -11 58 0s39 11 58 0"/>').join('')+'</svg>';
function brandFor(info){
 const {key,p,caption,short}=info;
 const original='<img decoding="async" src="'+markDir+key+'.png" alt="'+esc(caption)+'">';
 if(cardEdition==='sticker'||p<0)return '<div class="insignia '+(p===0?'featherLogo':p<0?'sourceLogo':'chibi')+'" data-mark="'+key+'">'+franking+original+'</div>';
 const portrait=p===0?quill:'<img src="../Godot界面开发实例/标题界面试玩/flowchart/art/routes/'+key+'.png" alt="">';
 return '<div class="insignia portraitStamp" data-mark="'+key+'">'+franking+'<div class="postPaper"><div class="postPic">'+portrait+'</div><b>'+esc(p===0?'共通':short)+'</b></div></div>';
}
function letterCard(a,heading,tag){
 const {id,n,state,i}=a,info=signFor(id),pair=a.pair,personal=info.p>0;
 const isEntry=id===entryIds[byPage().id]&&byPart().kind==='main';
 const end=endings[[byPage().id,part,i].join('/')];
 const stateTitle=tag==='结局'?'':tag;
 let status=end||stateTitle||(isEntry?'个人线起点':'');
 const statusHTML=status?'<em class="'+(end?'isEnd':isEntry&&!stateTitle?'isFirst':'')+'">'+esc(status)+'</em>':'';
 const visibleName=personal&&cardEdition==='sticker'&&(!status||!pair&&status.length<6);
 const top='<div class="miniText'+(pair&&status.length>=7?' extended':'')+'"><i><span>№</span> '+pad(n[3])+'</i>'+(visibleName?'<span class="ownerName">'+esc(info.short)+'</span>':'')+'<span class="spine"></span>'+statusHTML+'</div>';
 const mark=brandFor(info);
 const annot=state==='yes'||state==='test'||state==='no'?icon(state==='no'?'close':'check'):'';
 const photoId=sampleScenes[id]||chapterPic(n);
 const cover='<div class="mapStamp" style="background-image:url(\''+artURL(photoId)+'\')"></div>';
 const len=[...heading].length;
 return cover+'<div class="mapText">'+top+'<strong class="'+(len>17?'lengthy':len>13?'long':'')+'">'+esc(heading)+'</strong></div>'+mark+annot;
}
function styleChange(value){
 if(cardEdition===value)return;
 const sc=$('#scrollMap'),world=$('#world'),rate=SRate()/.74;
 const before=metric(),midX=(sc.scrollLeft+sc.clientWidth/2-world.offsetLeft)/rate,midY=(sc.scrollTop+sc.clientHeight/2-world.offsetTop)/rate;
 const row=(midY-before.top)/before.step,col=(midX-graphData.origin)/before.pitch;
 saveCam();cardEdition=value;graphData=dataForMap();mapPaint();
 const after=metric();
 sc.scrollTo({left:world.offsetLeft+(graphData.origin+col*after.pitch)*rate-sc.clientWidth/2,top:world.offsetTop+(after.top+row*after.step)*rate-sc.clientHeight/2,behavior:'instant'});
 saveCam();dock();dismissTip();
}
const cardPresets={
 naru:{r:4,num:184,align:-.5,all:true},misaki:{r:7,num:237,align:0,all:true},branch:{r:0,num:5,align:.5,all:false},start:{r:0,num:3,align:0,all:false},extra:{r:8,num:2,align:0,all:true}
};
function cardScene(name,keepZoom=true){
 const p=cardPresets[name]||cardPresets.naru;
 const scale=keepZoom?SRate():qs.get('zoom')==='64'?.64:.74;
 if(page==='flow')saveCam();
 route=p.r;part=0;cleared=p.all;expanded=false;
 const k=[+cleared,route,part].join('/');
 cam[k]={scale};
 const target=Math.max(0,byPart().nodes.findIndex(n=>n[3]===p.num));
 showPage(false,target);
 const s=$('#scrollMap');s.scrollTop+=(scale===.64?0:p.align)*metric().step*(scale/.74);
 saveCam()
}
function cardPreviewBar(){
 const btn=(a,t,active=false)=>B(a,t,active?'current':'','','aria-pressed="'+active+'"');
 const styles=[['sticker','1　原版贴纸'],['post','2　肖像邮票'],['classic','3　原大小']];
 return B('index',icon('grid')+'全页索引','key')+'<i></i><div class="g">'+styles.map(([k,label])=>btn('layout:'+k,label,cardEdition===k)).join('')+'</div><i></i><div class="g">'+[['naru','凤鸣 · 转线'],['misaki','美咲 · 尾声'],['branch','共通 · 分支'],['extra','附篇']].map(([a,t])=>B('scene:'+a,t)).join('')+'</div><i></i>'+B('guide','攻略轮盘')+B('peek','章节选项')+'<i></i>'+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F')
}

const byPage=()=>pages[route], byPart=()=>byPage().sections[part], fullMap=()=>cleared&&expanded;
const SRate=()=>cam[mapKey]?.scale||.74;
function routeNav(){
 return `<aside class="routes"><div class="ruler"><span>路线</span></div><nav class="railList">${[0,...people,8].map((i,k)=>B('route:'+i,avatar(i)+'<span>'+cast[i][0]+'</span>',(route===i?'on ':'')+([1,4,5,7,8].includes(k)?'begin':''),cast[i][0]+(i&&i!==8?'线':''))).join('')}</nav></aside>`
}
function mapView(){
 const a=byPage(),s=byPart(),hint=cleared?tabs('catalog',['按路线','完整目录'],+expanded,'compact'):'';
 const head=`<div class="flex">${B('domain',currentMode()+icon('swap'),'modeKey','切换进度')}${hint}</div>`;
 const current=cast[route][0]+(route&&route!==8?'线':''),sub=s.kind==='main'?'本篇':s.label;
 const foot=`<div class="flex scaleSet">${I('zoom:-1','minus','缩小')}${B('zoom:0','74%','scaleNum','恢复 74%')}${I('zoom:1','plus','放大')}${I('mini','map','章节小地图')}</div>
 <div class="flex nearChoice">跳转选项 ${I('near:-1','up','上一个选项章节')}${I('near:1','down','下一个选项章节')}</div>${action('latest','clock','最新进度')}${action('current','locate','定位当前章')}${B('guide',guide?avatar(guide)+'<span>攻略模式<small>'+shortName[guide]+'</small></span>'+icon('right'):icon('compass')+'攻略模式','btn compassBtn '+(guide?'engaged':''),'攻略模式')}`;
 return section('流程图','Flowchart',`<div class="mapLeft"><div class="mapTop">${B('sections','<b>'+current+'</b><span>'+esc(sub)+'</span>'+icon('down'),'secBtn','章节选择')}${s.nodes[0][0]==='OTA:24_1a'?action('good','star',storyHint?'好结局提示 · 开':'好结局提示 · 关','small soft'):''}${B('directory',icon('find')+'章节目录','finder')}</div><div id="port"><div id="scrollMap"><div id="spacer"><div id="world"></div></div></div><div id="minimap"></div></div>
 <div class="legend"><span class="dotnow">◇ 当前章</span><span class="dotdone">✓ 已选择</span><span class="dotmiss">× 未选择</span><span>┄ ${fullMap()?'目录连接':'待探索'}</span>${guide?'<span class="dotguide">◆ 攻略推荐</span><span class="dotcg">◆ 新 CG</span>':''}<small>拖动平移　Ctrl ＋ 滚轮缩放</small></div></div>${routeNav()}`,foot,head,'mapLeaf')
}
const demoSeen=n=>cleared||(part===0&&route!==8?n[1]<=(route?12:9):route===8?part<3&&n[1]<2:route===1&&part===1&&n[1]<7);
const demoExposed=n=>demoSeen(n)||n[1]===0&&(route===8&&part<6||route===1);
const demoEntry=()=>route===8&&part<6||route===1&&part!==0;
const titleFor=n=>demoExposed(n)?chapters[n[0]]:'尚未解锁';
const demoLatest=()=>Math.max(0,byPart().nodes.findLastIndex(demoSeen));
const recFor=(node,group=0)=>{
 const list=menus[node[0]]?.[group];
 if(!list)return -1;
 if(node[0].startsWith('OTA:24_'))return storyHint?0:-1;
 if(!guide)return -1;
 return (guide+node[1]+group)%list.length
};
const isGold=(node,group=0)=>!cleared&&guide&&node[0]==='OT:s01_02e.sob'&&group===0;
function dataForMap(){
 const s=byPart(),rows={},items=[],out={},inbound={};
 s.nodes.forEach((n,i)=>{(rows[n[1]]??=[]).push(i)});
 const high=Math.max(...Object.keys(rows).map(Number));
 for(let a of Object.values(rows))a.sort((i,j)=>s.nodes[i][2]-s.nodes[j][2]);
 for(const [from,to] of s.edges){(out[from]??=[]).push(to);(inbound[to]??=[]).push(from)}
 const {step,top,bottom,pitch}=metric(),cols=Math.max(...Object.values(rows).map(r=>r.length));
 const origin=classicCard()?Math.max(460,cols*177+34):Math.max(442,cols*pitch/2+1);
 const entry=cleared&&part===0?s.nodes.findIndex(n=>n[0]===entryIds[byPage().id]):-1;
 const focus=entry>=0?entry:Math.min((part||route===8)?0:4,s.nodes.length-1);
 let cut=fullMap()?high:Math.min(high,(cleared?high:Math.max(...s.nodes.filter(demoSeen).map(n=>n[1]),0)+1));
 s.nodes.forEach((n,i)=>{
  const row=rows[n[1]],at=row.indexOf(i),id=n[0],locked=!demoExposed(n);
  const x=origin+(at-(row.length-1)/2)*pitch, y=top+n[1]*step;
  const prev=(inbound[i]||[]).find(j=>menus[s.nodes[j][0]]&&(out[j]||[]).length>1);
  let state='',preview=false;
  if(prev!=null&&!locked){
   const old=s.nodes[prev],key=old[0]+'#0',pos=s.edges.find(e=>e[0]===prev&&e[1]===i)?.[2]??out[prev].indexOf(i);
   preview=selection[key]!=null;
   if(preview)state=selection[key]===pos?'test':'bypass';else if(!cleared&&old[1]<7)state=pos===0?'yes':'no'
  }
  items.push({i,n,id,x,y,locked,state,preview,pair:row.length>1,menu:!!menus[id],show:n[1]<=cut,active:!route&&!part&&i===focus})
 });
 return {rows,items,cut,focus,origin,out,width:origin*2,height:Math.max(200,cut*step+top+bottom)}
}
const chapterPics=['ef10','bg41','bg41b','bg41a','bg63','bg63','bg63','bg63','bg14b','bg13a','bg05','bg13b','bg47','bg14a','bg72a','bg45'];
function chapterPic(node){return chapterPics[(node[3]-1)%chapterPics.length]||'bg13a'}
function mapCard(a){
 let {i,n,id,x,y,locked,state,active,menu}=a;
 const heading=titleFor(n),routeSign=n[4]?.length;
 const at=`style="left:${x}px;top:${y}px"`;
 if(!a.show)return '';
 const guideState=menu&&!locked&&recFor(n)>=0;
 const tag=active?'当前章':state==='yes'?'已选择':state==='no'?'未选择':state==='test'?'试选':state==='bypass'?'未试选':menu&&selection[id+'#0']==null&&n[1]>6?'待选择':!demoSeen(n)?'入口':n[1]===graphData.cut&&cleared?'结局':'';
 const source=id.split(':')[0],chip=source==='OTA'?'后日谈':source==='NP'?'NP':source==='Prelude'?'前奏诗':route&&route!==8?shortName[route]:'共通';
 const contents=locked?icon('lock'):!classicCard()?letterCard(a,heading,tag):`<div class="mapStamp" style="background-image:url('${artURL(chapterPic(n))}')"></div><div class="mapText"><div class="miniText"><i>${pad(n[3])}</i> ${chip} ${tag?'<em>'+tag+'</em>':''}</div><strong class="${heading.length>14?'long':''}">${esc(heading)}</strong></div>${state==='yes'||state==='test'||state==='no'?icon(state==='no'?'close':'check'):''}`;
 return `<div class="stop ${a.pair?'parallel':'single'} ${menu&&!locked?'withChoices':''} ${active?'present':''} ${state} ${locked?'islock':''}" ${at}>${B('node:'+i,contents,'chapterPin',locked?'未解锁章节':pad(n[3])+' '+heading+(classicCard()?'':' · '+signFor(id).caption),'data-node="'+i+'"')}${menu&&!locked?B('branch:'+i,'?','query '+(guideState?isGold(n)?'cg':'gem':''),'章节选项 '+pad(n[3])):''}${routeSign&&!locked?B('handoff:'+i,icon('right'),'cross','切换个人路线'):''}</div>`
}
function mapPaint(){
 const s=byPart(),d=graphData,world=$('#world'),sc=$('#scrollMap'),scale=SRate()/.74;
 world.className=classicCard()?'classic':'bigCards '+cardEdition;
 const width=Math.max(sc.clientWidth,d.width*scale),height=Math.max(sc.clientHeight,d.height*scale);
 $('#spacer').style.cssText=`width:${width}px;height:${height}px`;
 world.style.cssText=`width:${d.width}px;height:${d.height}px;transform:scale(${scale});left:${(width-d.width*scale)/2}px;top:${(height-d.height*scale)/2}px`;
 const lines=s.edges.map(([u,v])=>{
  let a=d.items[u],b=d.items[v]; if(!a.show||!b.show)return '';
  let mid=(a.y+b.y)/2,back=b.y<=a.y;
  let path=back?`M${a.x} ${a.y}h${classicCard()?166:a.pair?214:283}V${b.y}H${b.x}`:`M${a.x} ${a.y}V${mid}H${b.x}V${b.y}`;
  const type=b.state==='test'||a.state==='test'?'test':b.state==='no'||a.state==='no'||b.state==='bypass'||a.state==='bypass'||b.locked||a.locked||fullMap()?'unread':'';
  return `<path class="${type}" d="${path}"/>`
 }).join('');
 world.innerHTML=`<svg viewBox="0 0 ${d.width} ${d.height}" class="tracks">${lines}</svg>${d.items.map(mapCard).join('')}`;
 $('.scaleNum').textContent=Math.round(SRate()*100)+'%';
 const mm=$('#minimap');mm.innerHTML=`<svg viewBox="0 0 ${d.width} ${d.height}" preserveAspectRatio="none">${lines}${d.items.filter(a=>a.show).map(a=>'<ellipse cx="'+a.x+'" cy="'+a.y+'" rx="23" ry="'+Math.min(32,d.height*.011)+'" fill="'+(a.active?'#da4650':a.locked?'#b3bfbd':'#406a90')+'"/>').join('')}</svg><i></i>`;
 mm.style.height=clamp(d.height/12,105,260)+'px';mm.classList.toggle('show',miniOpen);positionMM();
}
function positionMM(){
 const s=$('#scrollMap'),w=$('#minimap i');if(!s||!w)return;
 w.style.cssText=`left:${s.scrollLeft/s.scrollWidth*100}%;top:${s.scrollTop/s.scrollHeight*100}%;width:${s.clientWidth/s.scrollWidth*100}%;height:${s.clientHeight/s.scrollHeight*100}%`
}
function saveCam(){
 const m=$('#scrollMap');if(m&&mapKey&&graphData){
  const el=$('#world'),ratio=SRate()/.74,dim=metric();
  cam[mapKey]={scale:SRate(),x:m.scrollLeft,y:m.scrollTop,at:chosenNode,oldShape:classicCard(),
    col:((m.scrollLeft+m.clientWidth/2-el.offsetLeft)/ratio-graphData.origin)/dim.pitch,
    row:((m.scrollTop+m.clientHeight/2-el.offsetTop)/ratio-dim.top)/dim.step}
 }
}
function centerNode(i,smooth=false){
 const e=$('#scrollMap'),a=graphData.items[i];if(!a||!a.show)return;
 chosenNode=i;const rate=SRate()/.74;
 e.scrollTo({left:a.x*rate-e.clientWidth/2,top:a.y*rate-e.clientHeight/2,behavior:smooth?'smooth':'instant'});
 $$('.focusNode').forEach(e=>e.classList.remove('focusNode'));$('[data-node="'+i+'"]')?.classList.add('focusNode');
 updateArrows()
}
function updateArrows(){
 for(const n of [-1,1])$('[data-a="near:'+n+'"]').disabled=!nearNode(n)
}
function nearNode(dir){
 const start=graphData.items[chosenNode];
 const near=graphData.items.filter(a=>a.show&&a.menu&&!a.locked&&(a.y-start.y)*dir>0).sort((a,b)=>(a.y-b.y)*dir);
 return near[0]
}
function buildMap(target=null){
 mapKey=[+cleared,route,part].join('/');
 graphData=dataForMap();const old=cam[mapKey],el=$('#scrollMap');
 mapPaint();
 if(target!=null)centerNode(target);
 else if(old&&old.at!=null&&graphData.items[old.at]?.show){if(old.oldShape===classicCard())el.scrollTo(old.x,old.y);
  else{const w=$('#world'),z=SRate()/.74;el.scrollTo(w.offsetLeft+(graphData.origin+old.col*metric().pitch)*z-el.clientWidth/2,w.offsetTop+(metric().top+old.row*metric().step)*z-el.clientHeight/2)}
  chosenNode=old.at;updateArrows()}
 else{
  centerNode(graphData.focus);
  if(cleared&&part===0&&entryIds[byPage().id]&&!classicCard()&&SRate()===.74)el.scrollTop-=metric().step/2
 }
 el.addEventListener('scroll',()=>{positionMM();dismissTip()});
 el.addEventListener('wheel',e=>{if(modal)return;e.preventDefault();dismissTip();if(e.ctrlKey){rescale(e.deltaY<0?1:-1,e);return}
 el.scrollBy({top:(e.shiftKey?0:e.deltaY)/zoom,left:(e.shiftKey?e.deltaY:e.deltaX)/zoom})},{passive:false});
 el.addEventListener('pointerdown',e=>{if(e.button)return;grab={x:e.clientX,y:e.clientY,top:el.scrollTop,left:el.scrollLeft,move:false,el}}); 
 $$('#world')[0].onpointerover=e=>{const b=e.target.closest('[data-node]');if(b&&!b.contains(e.relatedTarget))showTip(b)};
 $('#world').onpointerout=e=>{const b=e.target.closest('[data-node]');if(b&&!b.contains(e.relatedTarget))dismissTip()};
}
function rescale(delta,e){
 const m=$('#scrollMap'),r=m.getBoundingClientRect(),pos=e?[(e.clientX-r.x)/zoom,(e.clientY-r.y)/zoom]:[m.clientWidth/2,m.clientHeight/2];
 const prev=SRate(),next=delta?clamp(Math.round((prev+delta*.1)*100)/100,.34,2.4):.74;
 let x=(m.scrollLeft+pos[0]-$('#world').offsetLeft)*next/prev,y=(m.scrollTop+pos[1]-$('#world').offsetTop)*next/prev;
 saveCam();cam[mapKey].scale=next;mapPaint();m.scrollTo(x+$('#world').offsetLeft-pos[0],y+$('#world').offsetTop-pos[1]);
 $('#minimap').classList.add('show');clearTimeout(miniTimer);miniTimer=setTimeout(()=>{if(!miniOpen)$('#minimap')?.classList.remove('show')},1500)
}
function dismissTip(){clearTimeout(tipClock);$('.hoverNote')?.remove()}
function showTip(b){
 dismissTip();if(modal||grab)return;
 tipClock=setTimeout(()=>{
 if(!b.isConnected||modal||grab)return;const n=graphData.items[+b.dataset.node].n;
 const r=b.getBoundingClientRect(),box=stage.getBoundingClientRect(),x=(r.x-box.x)/zoom,y=(r.y-box.y)/zoom;
 const xx=x+r.width/zoom+334<1250?x+r.width/zoom+31:x-320;
 home.insertAdjacentHTML('beforeend',`<div class="hoverNote" style="left:${clamp(xx,22,954)}px;top:${clamp(y-65,132,605)}px">${demoSeen(n)?'<img src="'+artURL((!classicCard()&&sampleScenes[n[0]])||chapterPic(n))+'"><b>'+esc(titleFor(n))+'</b><p>「'+['你也在看同一片天空吗？','那么，我们说好了。','明天，还在这里等你。'][n[3]%3]+'」</p>':icon('lock')+'暂无已读画面'}</div>`)
 },425)
}

function guidePanel(){
 guideHover=guide;
 const sectors=[1,2,3,4,5,6,7,0].map((i,k)=>{
 const a=k*Math.PI/4;return B('setGuide:'+i,(i?avatar(i):icon('loop'))+'<b>'+(i?shortName[i]:'重置')+'</b>','orbitItem '+(guide===i?'aim':''),i?cast[i][0]:'重置攻略','style="left:'+(281+219*Math.sin(a))+'px;top:'+(281-219*Math.cos(a))+'px" data-orbit="'+i+'"')
 }).join('');
 openModal('guide',paper('攻略模式','Route guide',`<div class="guideBody"><div class="orbit"><div class="circleRing"></div>${rose}${sectors}<div class="goal"></div></div><div class="guideCopy"><div class="ruler"><span>攻略目标</span></div><h2></h2><div class="guideLine"><b class="dotguide">◆　路线推荐</b><p>查看更接近目标结局的选项。</p></div><div class="guideLine"><b class="dotcg">◆　新 CG</b><p>在不偏离攻略目标的前提下，提示有新画面的分支。</p></div><div class="guideLine"><b>◇　试选分支</b><p>只改变图上的预览，已经读过的剧情和选择记录保持原样。</p></div>${action('setGuide:0','loop','关闭攻略提示')}</div></div>`,'','guidePage'));
 const paint=i=>{guideHover=i;$('.goal').innerHTML=i?'<img src="'+face(cast[i][2])+'" alt="">':icon('compass');$('.guideCopy h2').textContent=i?cast[i][0]:'自由探索'};
 paint(guide);$$('[data-orbit]').forEach(b=>{b.onpointerenter=b.onfocus=()=>paint(+b.dataset.orbit);b.onpointerleave=()=>paint(guide)})
}
function actionLabels(n,idx){
 const key=n[0]+'#'+idx,rec=recFor(n,idx),gold=isGold(n,idx);
 return menus[n[0]][idx].map((w,j)=>{
 const mark=rec===j,story=n[0].startsWith('OTA:24_'),chosen=selection[key]===j,read=!cleared&&n[1]<7&&j===0;
 const txt=story?(idx||n[1]%2?'得分建议':'唯一必选'):gold?'新 CG':'推荐';
 return B('trial:'+idx+':'+j,`<i>${num(j+1)}</i><span>${esc(w)}</span><small>${read?'✓ 已选':''}</small>${mark?'<em>◆ '+txt+'</em>':''}${icon(chosen?'check':'right')}`,'optionLine '+(mark?(gold?'gold':'blue'):'')+(chosen?' previewing':''),w)
 }).join('')
}
function branchPanel(i){
 const a=graphData.items[i];if(!a?.menu||a.locked)return;chosenNode=i;updateArrows();const all=menus[a.id];
 const side=guide?avatar(guide)+shortName[guide]+' · 攻略中':icon('compass')+' 攻略模式';
 const ota=a.id.startsWith('OTA:24_');
 openModal('branch',paper('章节选项','Choices',`<div class="branchHead"><i>${pad(a.n[3])}</i>${esc(titleFor(a.n))}</div><div class="choicesScroll">${all.map((list,idx)=>(all.length>1?capLine('第 '+(idx+1)+' 组选项'):'')+actionLabels(a.n,idx)).join('')}</div>`,`${ota?action('branchGood','star','好结局提示 · '+(storyHint?'开':'关'),'small'):B('branchGuide',side,'flex guideFace')}<span class="grow"></span>${action('resetBranch','loop','撤销试选')}${action('close','check','完成','red')}`,'branchPage'))
}
function directionPanel(type){
 const sect=type==='sections',items=sect?byPage().sections.map((s,i)=>B('section:'+i,'<i>'+num(i+1)+'</i><span>'+esc(s.label)+'</span><small>'+s.nodes.length+' 章</small>'+icon('right'),i===part?'active':'')):graphData.items.filter(a=>a.show).map(a=>B('center:'+a.i,'<i>'+pad(a.n[3])+'</i><span>'+esc(titleFor(a.n))+'</span>'+(a.menu&&!a.locked?'<small>有选项</small>':'')+icon(a.locked?'lock':'locate'),a.i===chosenNode?'active':'','',a.locked?'disabled':''));
 openModal('directory',paper(sect?'章节选择':'章节目录',cast[route][1],`<div class="searchbox">${icon('find')}<input id="find" placeholder="搜索标题或编号" maxlength="40" autocomplete="off"></div><div class="chapters">${items.join('')}<p hidden>没有找到匹配章节</p></div>`,sect?'':action('sections','book','切换篇章'),'dirPaper'));
 $('#find').oninput=e=>{let flag=false;$$('.chapters button').forEach(b=>{b.hidden=!b.textContent.includes(e.target.value.trim());flag||=!b.hidden});$('.chapters p').hidden=flag}
}
function switchPart(r,p=0,to=null){saveCam();route=r;part=p;closeModal();showPage(false,to)}
function mapAct(a,k,m){
 const i=+k;
 switch(a){
 case 'layout':styleChange(k);break;
 case 'scene':cardScene(k);break;
 case 'route':switchPart(i);break;
 case 'section':switchPart(route,i);break;
 case 'directory':case 'sections':directionPanel(a);break;
 case 'center':closeModal();centerNode(i);break;
 case 'catalog':saveCam();expanded=!!i;showPage();break;
 case 'zoom':rescale(i);break;
 case 'mini':miniOpen=!miniOpen;$('#minimap').classList.toggle('show',miniOpen);break;
 case 'current':switchPart(0,0,4);break;
 case 'latest':if(byPart().nodes.some(demoSeen))centerNode(demoLatest(),true);else toast('本篇章尚无阅读记录');break;
 case 'near':{const target=nearNode(i);if(target)centerNode(target.i,true);break}
 case 'node':{const n=graphData.items[i];if(n.locked){toast('阅读相应剧情后解锁');break}
 chosenNode=i;updateArrows();saveCam();
 ask('跳转到这一章？',esc(titleFor(n.n))+'<br><span class="smalltype">当前尚未保存的进度将丢失。</span>','跳转',()=>{go('story');toast('跳转画面预览')});break}
 case 'branch':branchPanel(i);break;
 case 'trial':{const n=graphData.items[chosenNode].n,key=n[0]+'#'+i;
 ask('试选这个分支？',esc(menus[n[0]][i][+m])+'<br><span class="smalltype">在流程图上查看走向。已读记录不会改变。</span>','试选',()=>{selection[key]=+m;graphData=dataForMap();mapPaint();if(menus[n[0]].length>1)branchPanel(chosenNode);else toast('试选已标出 · 仅供预览')},()=>branchPanel(chosenNode));break}
 case 'resetBranch':{const id=graphData.items[chosenNode].id;menus[id].forEach((_,j)=>delete selection[id+'#'+j]);graphData=dataForMap();mapPaint();branchPanel(chosenNode);break}
 case 'handoff':{const tg=graphData.items[i].n[4];openModal('targets',paper('转至个人路线','Routes','<div class="chapters">'+tg.map(([key,nd])=>{const idx=pages.findIndex(p=>p.id===key);const sec=pages[idx].sections.findIndex(s=>s.nodes.some(n=>n[0]===nd));const nr=pages[idx].sections[sec]?.nodes.findIndex(n=>n[0]===nd);return B('cross:'+idx+':'+Math.max(sec,0)+':'+Math.max(0,nr||0),avatar(idx)+cast[idx][0]+icon('right'))}).join('')+'</div>'));break}
 case 'guide':guidePanel();break;
 case 'branchGuide':undoModal=()=>branchPanel(chosenNode);guidePanel();break;
 case 'setGuide':guide=i;closeModal();if(page==='flow'){saveCam();showPage()}else if(isStory())showPage();break;
 case 'good':case 'branchGood':storyHint=!storyHint;saveCam();showPage();if(a==='branchGood')branchPanel(chosenNode);break;
 default:return false
 }return true
}


