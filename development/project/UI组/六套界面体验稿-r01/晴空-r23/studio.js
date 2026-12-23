const doors=[['title','标题'],['story','正文'],['choice','选项'],['flow','流程图'],['config','设置'],['save','存档'],['load','读档'],['gallery','鉴赏'],['log','日志'],['capture','截图']];
const reviewMore=[["个人线与结局","Finale",[["明日香","ed1"],["京","ed2"],["日和子","ed3"],["鸣","ed4"],["亚衣","ed5"],["小鸠","ed6"],["美咲","ed7"],["普通结局","normal"],["坏结局","bad"],["后日谈好结局","side"]]],["通关与解锁","Completion",[["普通结局操作","normalNav"],["坏结局操作","badNav"],["明日香线通关","benefit"],["结局鉴赏","albumFew"],["全部结局","albumAll"],["七线全通","all"],["全通奖励","complete"],["新路线","routeNew"],["后日谈","afterNew"],["特别短篇","npNew"]]],["日常反馈","Notices",[["前奏诗","preNew"],["附加篇目","appendix"],["自动存档","autosaved"],["快速保存","quicksaved"],["快速读取","quickread"],["载入过渡","loading"],["新 CG","newcg"],["快速跳转","fast"],["界面音效","foley"],["动效与指针","motion"]]],["操作提示","Recovery",[["存档损坏","broken"],["存档失败","saveFail"],["读档失败","loadFail"],["不可存档","nowhere"],["恢复失败","restoreFail"],["设置保存失败","configFail"],["截图失败","captureFail"],["进度切换失败","modeFail"],["鉴赏资源缺失","galleryFail"],["按键冲突","conflict"]]],["更多状态","Details",[["收藏失败","favFail"],["语音不可用","voiceFail"],["空收藏夹","emptyFav"],["条件后记","epilogue"],["章节转场","passage"],["亚衣线通关","aiReward"],["空播放列表","emptySongs"],["快速档为空","noQuick"],["截图完成","snapped"],["后日谈操作","sideNav"]]]];
const firstFifty=visitSample;
reviewMore.push(
 ['排版与选择','Typography',[['单项居中','one'],['两项居中','two'],['四项两侧','four'],['五项两侧','five'],['六项两侧','six'],['长选项','wordy'],['长对白','dialog'],['长章节名','longTitle'],['全角英文章名','latinTitle'],['大字号对白','largeText']]],
 ['更多操作','Controls',[['档位备注','memo'],['自动存档页','autoBank'],['快速存档页','quickBank'],['删除确认','erase'],['重置设置','reset'],['录入按键','binding'],['快速读取确认','quickAsk'],['流程图帮助','flowHelp'],['结局鉴赏帮助','shelfHelp'],['第七条线通关','lastED']]]
);
const finalePages=['end','grand','benefits','allRewards','shelf','newEntry','endNav','film'];
reviewMore.push(['明暗与分页','Reading studies',[['晴昼 · 天台','daySky'],['深夜 · 街道','nightSky'],['街景 · 旁白','loneSky'],['明亮 CG','lightSky'],['夜色 CG','darkSky'],['双页 · 前页','pgSky'],['双页 · 续页','pgEnd'],['长对白与选择','pgChoice'],['深色 · 高对比','contrastSky'],['浅色 · 月白','milkSky']]]);
reviewMore.push(['个人线与附篇','Routes',[...shortName.slice(1,8).map((n,i)=>[n+'线入口','skPath'+(i+1)]),['后日谈','skPath8'],['前奏诗','skPath9'],['NavelPlus','skPath10']]]);
const groups=[...reviewGroups,...reviewMore];
const sheets=groups.flatMap(([title,en,rows],g)=>rows.map(([name,key],j)=>({name,key,g,id:10*g+j+1,title,en})));
const board=$('#review'),byKey=k=>sheets.find(t=>t.key===k);
let cursor='title',reviewY=0,boardFocus=null,stress='';
const soloKey=k=>/^ed[1-7]$/.test(k)||k==='lastED';
function panel(){
 board.innerHTML=`<div class="reviewWrap"><header class="skyBand"><div><div class="eyebrow">${winglet} UNDER THE INNOCENT SKY <i>／　双城水彩　r23</i></div><h1>我们没有翅膀 <small>重制版</small></h1><p>全界面审阅　·　${sheets.length} 幅　　<kbd>I</kbd> 返回总览　 <kbd>[</kbd> <kbd>]</kbd> 前后切换　 <kbd>H</kbd> 隐藏工具栏</p></div><div class="jumpReview">${B('sample:title',icon('start')+'进入标题')}${B('sample:story',icon('book')+'试读正文')}${B('changeCategory:12',icon('grid')+'明暗与分页')}</div></header>
 <div class="reviewBody"><nav class="indexRail"><label>${icon('find')}<input type="search" placeholder="搜索界面或编号" aria-label="搜索界面或编号"></label>
 ${B('changeCategory:-1',icon('grid')+'全部界面 <i>'+sheets.length+'</i>')}
 ${groups.map(([t],i)=>B('changeCategory:'+i,'<b>'+num(i+1)+'</b>'+t)).join('')}
 <small>HTML 体验稿　／　4∶3<br>只在本页模拟游戏进度</small></nav>
 <div class="galleryWall">${groups.map(([t,en,rows],g)=>`<section data-group="${g}"><h2>${t}<em>${en}</em><small>${pad(10*g+1)} – ${pad(10*g+rows.length)}</small></h2>
 ${g===5?'<p>点击个人线播放 ED，随后自动进入结尾 CG。点击「定格」直接看成片。日和子暂用原版片尾。</p>':''}
 <div class="contactGrid">${rows.map(([title,key])=>{const j=byKey(key);return `<article data-sample="${key}">
 ${B('sample:'+key,`<img loading="lazy" src="晴空-r23/thumbs/${pad(j.id)}.jpg" alt="" width="480" height="360"><span><i>${pad(j.id)}</i>${title}</span>`,'proof',soloKey(key)?title+'　播放片尾曲':title)}
 ${soloKey(key)?B('startFrom:'+key,'定格','shortCut','直接查看'+title+'结尾定格'):''}</article>`}).join('')}</div></section>`).join('')}<div class="zeroMatch" hidden>没有匹配的界面</div></div></div></div>`;
 $('.indexRail input').oninput=()=>filterBoard(-1,false)
}
function filterBoard(group,reset=true){
 const search=$('.indexRail input');if(reset)search.value='';
 const q=search.value.trim().toLowerCase();
 $$('.indexRail button').forEach((b,i)=>b.setAttribute('aria-pressed',i-1===group));
 let n=0;
 for(const item of $$('.galleryWall article')){
  const t=byKey(item.dataset.sample);
  item.hidden=!(group<0||group===t.g)||![t.name,t.title,t.en,pad(t.id),t.key].join(' ').toLowerCase().includes(q);
  if(!item.hidden)n++
 }
 $$('.galleryWall section').forEach(el=>el.hidden=!el.querySelector('article:not([hidden])'));
 $('.zeroMatch').hidden=!!n;board.scrollTop=0;
}
function showBoard(group){
 const isNew=!board.children.length;
 if(isNew)panel();
 if(page==='flow')saveCam();undoModal=null;closeModal();clearEffects();stopMusic();dismissTip();home.replaceChildren();page='board';
 document.body.classList.add('overview');board.hidden=false;
 if(group!==undefined||isNew)filterBoard(group??-1);else{board.scrollTop=reviewY;boardFocus?.focus({preventScroll:true})}
}
function dock(){
 const db=(a,t,y=false)=>B(a,t,y?'current':'');
 const extra=page==='title'?db('sample:chapter','章节过场'):page==='choice'?[1,2,3,4,5,6,7].map(i=>db('count:'+i,i,count===i)).join('')+db('guideStory','推荐',readHint):page==='flow'?db('guide','攻略轮盘')+db('peek','章节选项'):page==='story'?db('changeSky','换景')+db('quickMenu','侧栏')+db('annotate','注释'):page==='config'?db('testRead','试读'):page==='save'||page==='load'?db('fromTitle','标题进入',fromTitle):'';
 const ends=finalePages.includes(page);
 const navigation=ends?[1,2,3,4,5,6,7].map(n=>db('sample:ed'+n,shortName[n],['end','film'].includes(page)&&finale==='good'&&hero===n)).join('')+'<i></i>'+db('sample:normal','普通')+db('sample:bad','坏结局')+db('sample:side','后日谈')+db('sample:all','全通',page==='grand')+db('sample:albumAll','结局鉴赏',page==='shelf'):doors.map(([a,t])=>B('jump:'+a,t,page===a?'cur':'')).join('')+db('sample:ed1','结局');
 $('#dock').innerHTML=B('index',icon('grid')+'总览','key','全页总览 I')+I('stepUI:-1','left','上一稿 [')+'<span>'+pad(byKey(cursor)?.id||1)+'</span>'+I('stepUI:1','right','下一稿 ]')+'<i></i><div class="g">'+navigation+'</div>'+(extra?'<i></i><div class="g">'+extra+'</div>':'')+'<i></i>'+I('soundPanel','music','界面音效')+I('silence',hush?'mute':'sound',hush?'恢复声音 M':'静音 M')+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F')
}
const longDialog='「我本来想赶在第一场雪落下来以前，把这条街从头到尾再走一遍。可是走到这里才发现，原来只要你在身边，就算一直站在这扇橱窗前，等到最后一班电车开走也没关系。」';
function polish(){
 if(page==='film'){document.body.classList.add('filmMode');playED()}
 if(page==='end')runCut();
 if(stress==='wordy'&&page==='choice')$$('.words').forEach((el,i)=>el.textContent=['就在这儿等她回来，然后再一起去车站','沿着商店街慢慢走，一直走到那家书店','追上准备过马路的明日香','去天桥的另一头看看雪景','折回刚才路过的咖啡店，再买两杯热可可','站在屋檐下，等这场突如其来的雪停下来','问问她，今天还想不想一起去看电影'][i]);
 refreshSky();
 for(const el of $$('.options .words')){
  const row=el.closest('.letter');if(el.scrollWidth<=el.clientWidth+1)continue;
  row.classList.add('wrapChoice');
  let size=parseFloat(getComputedStyle(el).fontSize);while(el.scrollHeight>row.clientHeight-8&&size>17){el.style.fontSize=(--size)+'px'}
 }
}
function resetPreview(){
 stress='';showAllNext=false;stillOnly=false;fromAlbum=false;chapterNo=0; sceneIndex=0;leafNum=0;lineCursor=8;storyHidden=false;readingMode="";marked=-1;readHint=false;
 historyPages=[];undoModal=null;closeModal();albumComplete=false;sampleOwner=hero=shelfPick=1;finale='good';
}
visitSample=function(k,still=false){
 if(!byKey(k))k='title';
 if(!board.hidden){reviewY=board.scrollTop;boardFocus=document.activeElement.closest('#review button');board.hidden=true;document.body.classList.remove('overview');fit()}
 cursor=k;resetPreview();holdStudy=k; if(skySample(k))return;
 if(soloKey(k)){showAllNext=albumComplete=k==='lastED';playHero(showAllNext?7:+k.slice(2),false,still,still);return}
 if(['normal','side','bad','badNav','normalNav','sideNav'].includes(k)){finale=k.replace('Nav','');stillOnly=still;go(k.endsWith('Nav')?'endNav':'end',false);return}
 if(['benefit','aiReward','albumFew','albumAll','all','complete','end','shelfHelp'].includes(k)){
  hero=sampleOwner=shelfPick=k==='aiReward'?5:['end','all','complete','albumAll'].includes(k)?7:1;
  albumComplete=['albumAll','all','complete'].includes(k);
  go(({albumAll:'shelf',albumFew:'shelf',all:'grand',complete:'allRewards',shelfHelp:'shelf'})[k]||'benefits',false);
  if(k==='shelfHelp')helpPanel();return
 }
 if(Object.hasOwn(extraItems,k)){delivered=extraItems[k];hero=delivered.r===8?3:delivered.r;go('newEntry',false);return}
 if(k==='fast'){cleared=true;route=7;part=0;go('flow',false);$('.jumpMore').click();return}
 if(k==='longTitle'||k==='latinTitle'){cam={};mapKey='';openSection(0,0,k==='longTitle'?7:100);return}
 const n=({one:1,two:2,four:4,five:5,six:6,wordy:7})[k];
 if(n){stress=k;count=n;readHint=false;jump('choice');return}
 if(k==='dialog'||k==='largeText'){stress=k;firstFifty('story');return}
 const more=({memo:['save','noteSave'],autoBank:['load','bank:2'],quickBank:['load','bank:1'],erase:['save','deleteSave'],reset:['pref0','resetPage'],binding:['pref6','binding:0'],quickAsk:['story','qload'],flowHelp:['flow','help']})[k];
 if(more){firstFifty(more[0]);run(more[1]);return}
 if(byKey(k).g>=5){feedbackSample(k);return}
 firstFifty(k)
}
function stepUI(d){
 const list=board.children.length?sheets.filter(t=>!board.querySelector('[data-sample="'+t.key+'"]').hidden):sheets;
 const pos=list.findIndex(t=>t.key===cursor);const next=list[(Math.max(0,pos)+d+list.length)%list.length];
 if(next)visitSample(next.key,soloKey(next.key)||['normal','bad','side'].includes(next.key))
}
function go(p,push=true){
 if(page==='flow')saveCam();
 if(push&&page!==p)historyPages.push(page);
 undoModal=null;closeModal();dismissTip();page=p;showPage()
}
function back(){
 if(modal){closeModal();return}
 if(page==='story'&&storyHidden){storyHidden=false;showPage();return}
 if(page==='viewer'){go('gallery',false);return}
 if(page==='replay'){go('gallery',false);return}
 if(page==='title'){askQuit();return}
 if(!historyPages.length&&finalePages.includes(page)){showBoard();return}
 const prev=historyPages.pop()||'title';go(prev,false)
}
function showPage(refresh=true,to=null){
 const old=home.firstElementChild?.className;clearEffects();dismissTip();$('#notice').classList.remove('visible');
 const views={flow:mapView,title:()=>cover(person,head),story:()=>storyView(),choice:()=>storyView(),replay:()=>storyView(),config:()=>configView(),save:()=>storageView(),load:()=>storageView(),gallery:()=>galleryView(),viewer:()=>fullArt(),capture:()=>captureView(),log:()=>logView(),chapter:()=>transitionView(),opening:()=>openingView(),end:endScene,grand:groupFinale,film:movieRoom,benefits:unlockView,shelf:shelfView,allRewards:allRewards,newEntry:newEntryView,endNav:endOptions,loading:loadingView,audio:audioView};
 home.innerHTML=(views[page]||views.title)();
 fitSky(); if(page==='flow')buildMap(to);
 screenEl.style.setProperty('--glow','url("'+new URL(page==='title'?skyImage:bg(isStory()?'bg13a':'bg14b'),document.baseURI).href+'")');dock();fit();
 if(typeof afterPage==='function')afterPage();finishView(old,to)
}
function jump(p){
 if(p==='choice'||p==='story'){marked=-1;storyHidden=false;readingMode=''}
 if(p==='save'||p==='load')fromTitle=false;
 historyPages=[];go(p,false)
}
function run(a){
 gestureTone(a); if(skyAction(a))return;
 const [cmd,k,v,t]=a.split(':'),i=+k;
 switch(cmd){
 case 'hide':document.body.classList.toggle('pure');fit();break;
 case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen?.().catch(()=>{});break;
 case 'jump':holdStudy='';stress='';sceneIndex=0;leafNum=0;cursor=({config:'pref0',choice:'three',gallery:'album'})[k]||k;if(k==='choice')count=3;jump(k);break;
 case 'go':go(k);break;
 case 'back':back();break;
 case 'close':closeModal();break;
 case 'yes':{const f=confirmAction;undoModal=null;closeModal();f?.();break}
 case 'photo':person=k===undefined?(person+1)%3:i;showPage();break;
 case 'stamp':head=3-head;showPage();break;
 case 'item':selected=i;sceneIndex=0;stress='';leafNum=0;if(i===1||i===2)fromTitle=true;if(i===0){lineCursor=0;storyHidden=false;readingMode=''}go(['chapter','load','load','flow','gallery','config'][i]);break;
 case 'help':helpPanel();break;
 case 'index':showBoard();break;
 case 'changeCategory':filterBoard(i);break;
 case 'stepUI':stepUI(i);break;
 case 'startFrom':visitSample(k,true);break;
 case 'cross':switchPart(i,+v,+t);break;
 case 'peek':{const x=[...graphData.items].find(n=>n.menu&&!n.locked&&n.i>=chosenNode)||graphData.items.find(n=>n.menu&&!n.locked);if(x){centerNode(x.i);branchPanel(x.i)}else directionPanel('sections');break}
 
 case 'sample':visitSample(k);break;
 default:if(endCommand(cmd,k,v)||feedbackAction(cmd,k,v))break;if(mapAct(cmd,k,v))break;if(typeof systemAct==='function'&&systemAct(cmd,k,v))break;if(typeof archiveAct==='function'&&archiveAct(cmd,k,v))break;if(typeof storyAct==='function'&&storyAct(cmd,k,v))break;toast('当前仅供预览')
 }
}
document.addEventListener('click',e=>{
 if(performance.now()<dragEnd&&e.target.closest('#port'))return;
 const b=e.target.closest('[data-a]');if(b&&!b.disabled){if(modal&&b.closest('#dock')&&!['hide','full'].includes(b.dataset.a)){undoModal=null;closeModal()}run(b.dataset.a)}
 else if(e.target.hasAttribute('data-mask'))closeModal()
});
document.addEventListener('pointermove',e=>{
 if(grab){let g=grab,x=(e.clientX-g.x)/zoom,y=(e.clientY-g.y)/zoom;if(Math.hypot(x,y)>7)g.move=true;
 if(g.move){dismissTip();g.el.setPointerCapture(e.pointerId);g.el.scrollTo(g.left-x,g.top-y);g.el.style.cursor='grabbing'}}
});
function release(){if(grab?.move){dragEnd=performance.now()+110;grab.el.style.cursor=''}grab=null}
document.addEventListener('pointerup',release);document.addEventListener('pointercancel',release);
document.addEventListener('keydown',e=>skyKeys(e),true);
document.addEventListener('contextmenu',e=>{if(page==='board'||e.target.matches('input,textarea'))return;e.preventDefault();if(isStory()&&!modal&&!storyHidden)run(['hideText','quickMenu','go:config'][val('右键操作')]);else back()});
document.addEventListener('keydown',e=>{
 if(page==='board')return;
 if((e.key==='['||e.key===']')&&modal!=='keycap'&&!e.target.matches('textarea,input,select')&&!e.repeat){e.preventDefault();stepUI(e.key==='['?-1:1);return}
 if(e.key==='Escape'){e.preventDefault();back();return}
 if((page!=='film'&&e.target.matches('input,textarea,select'))||e.ctrlKey||e.altKey||e.metaKey)return;
 const k=e.key.toLowerCase();
 if(modal==='keycap'){e.preventDefault();setBinding(e.key);return}
 if(k==='h'||k==='f'){run(k==='h'?'hide':'full');return}
 if(k==='m'){run('silence');return}
 if(k==='i'){run('index');return}
 if(modal)return;
 if(page==='film'){
  if(k===' '&&!e.target.closest('button')){e.preventDefault();if(!e.repeat)run('edToggle')}
  if(k==='s'&&!e.repeat)run('filmSkip');return
 }
 if(['end','grand'].includes(page)){
  if(k==='r'&&!e.repeat)showPage();
  if((k==='enter'||k===' ')&&!e.target.closest('#dock')){e.preventDefault();if(!e.repeat)run(page==='end'?'cut':'completeSky')}
  if(k==='end'&&page==='end')doneCut=true;
 }
 if(k==='f1'){e.preventDefault();run('help');return}
 if(page==='flow'&&['arrowdown','arrowup','+','=','-'].includes(k)){e.preventDefault();run(k==='arrowdown'?'near:1':k==='arrowup'?'near:-1':k==='-'?'zoom:-1':'zoom:1');return}
 if(page==='title'&&['arrowleft','arrowright','arrowup','arrowdown'].includes(k)){e.preventDefault();moveTitle((titleAt+(['arrowleft','arrowup'].includes(k)?5:1))%6,true);return}
 if(page==='choice'&&/^[1-7]$/.test(k)){run('count:'+k);return}
 if(typeof keyPage==='function')keyPage(e,k)
});
document.addEventListener('wheel',e=>{if(!modal&&typeof wheelPage==='function'&&e.target.closest('#base'))wheelPage(e)},{passive:false});
