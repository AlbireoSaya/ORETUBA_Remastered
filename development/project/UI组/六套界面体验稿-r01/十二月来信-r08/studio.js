const doors=[['title','标题'],['story','正文'],['choice','选项'],['flow','流程图'],['config','设置'],['save','存档'],['load','读档'],['gallery','鉴赏'],['log','日志'],['capture','截图']];
const reviewMore=[["个人线与结局","Finale",[["明日香","ed1"],["京","ed2"],["日和子","ed3"],["鸣","ed4"],["亚衣","ed5"],["小鸠","ed6"],["美咲","ed7"],["普通结局","normal"],["坏结局","bad"],["后日谈好结局","side"]]],["回信与解锁","Letters",[["打开回信","mail"],["明信片正面","facecard"],["通关所得","benefit"],["纪念册","albumFew"],["七封回信","albumAll"],["七线全通","all"],["最后一封信","last"],["新路线","routeNew"],["后日谈","afterNew"],["特别短篇","npNew"]]],["日常反馈","Notices",[["前奏诗","preNew"],["附加篇目","appendix"],["自动存档","autosaved"],["快速保存","quicksaved"],["快速读取","quickread"],["载入过渡","loading"],["新 CG","newcg"],["快速跳转","fast"],["界面音效","foley"],["动效与指针","motion"]]],["操作提示","Recovery",[["存档损坏","broken"],["存档失败","saveFail"],["读档失败","loadFail"],["不可存档","nowhere"],["恢复失败","restoreFail"],["设置保存失败","configFail"],["截图失败","captureFail"],["进度切换失败","modeFail"],["鉴赏资源缺失","galleryFail"],["按键冲突","conflict"]]],["更多状态","Details",[["收藏失败","favFail"],["语音不可用","voiceFail"],["空收藏夹","emptyFav"],["条件后记","epilogue"],["章节转场","passage"],["本篇纪念","aiReward"],["空播放列表","emptySongs"],["快速档为空","noQuick"],["截图完成","snapped"],["再看回信","reread"]]]];
const firstFifty=visitSample;
let indexSet=1;
const finalePages=['end','grand','letter','photoCard','benefits','thanks','shelf','newMail'];
function dock(){
 const db=(a,t,y=false)=>B(a,t,y?'current':'');
 const extra=page==='title'?photos.map((p,i)=>db('photo:'+i,p[1],i===person)).join('')+db('stamp',head===1?'晴雪':'夜蓝'):page==='choice'?[1,2,3,4,5,6,7].map(i=>db('count:'+i,i,count===i)).join('')+db('guideStory','推荐',readHint):page==='flow'?db('guide','攻略轮盘')+db('peek','章节选项'):page==='story'?db('quickMenu','侧栏')+db('annotate','注释'):page==='config'?db('testRead','试读'):page==='save'||page==='load'?db('fromTitle','标题进入',fromTitle):'';
 const ends=finalePages.includes(page);
 const navigation=ends?[1,2,3,4,5,6,7].map(n=>db('sample:ed'+n,shortName[n],page==='end'&&finale==='good'&&hero===n)).join('')+'<i></i>'+db('sample:normal','普通')+db('sample:bad','坏结局')+db('sample:side','后日谈')+db('sample:all','全通',page==='grand')+db('sample:albumAll','纪念册',page==='shelf'):doors.map(([a,s])=>B('jump:'+a,s,page===a?'cur':'')).join('')+db('sample:ed1','结局');
 $('#dock').innerHTML=B('index',icon('grid')+'全页索引','key')+'<i></i><div class="g">'+navigation+'</div>'+(extra?'<i></i><div class="g">'+extra+'</div>':'')+'<i></i>'+I('soundPanel','music','界面音效')+I('silence',hush?'mute':'sound',hush?'恢复音效 M':'静音 M')+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F')
}
indexPanel=function(which=indexSet){
 indexSet=which;
 const groups=which?reviewMore:reviewGroups;
 const tab=B('indexList:0','01 – 50　游戏界面',!which?'on':'')+B('indexList:1','51 – 100　结局与反馈',which?'on':'');
 const cols=groups.map(([cn,en,links],i)=>'<div><h3>'+cn+'</h3><em>'+en+'</em>'+links.map(([t,k],j)=>B('sample:'+k,'<i>'+num(50*which+10*i+j+1)+'</i>'+t)).join('')+'</div>').join('');
 undoModal=null;openModal('index',paper('全页索引','December letters','<div class="indexTabs">'+tab+'</div><div class="samples">'+cols+'</div>',note('I 索引　·　H 隐藏预览栏　·　F 全屏　·　M 静音　·　Esc 返回')+action('close','back','返回'),'indexSheet indexEight'))
}
visitSample=function(k){
 historyPages=[];undoModal=null;closeModal();openedFromShelf=false;
 const found=reviewMore.some(q=>q[2].some(x=>x[1]===k));
 indexSet=found?1:0;
 if(k==='end'){sampleOwner=hero=shelfPick=7;albumComplete=true;finale='good';go('benefits',false);return}
 if(/^ed[1-7]$/.test(k)){albumComplete=false;sampleOwner=+k.slice(2);showEnd('good',sampleOwner);return}
 if(['normal','side','bad'].includes(k)){showEnd(k);return}
 if(['mail','facecard','benefit','aiReward','albumFew','albumAll','all','last','reread'].includes(k)){
  hero=k==='aiReward'?5:k==='reread'?4:1;sampleOwner=shelfPick=hero;finale='good';albumComplete=['albumAll','all','last','reread'].includes(k);
  if(k==='reread'){openedFromShelf=true;historyPages.push('shelf')}
  go(({mail:'letter',facecard:'photoCard',benefit:'benefits',aiReward:'benefits',albumAll:'shelf',albumFew:'shelf',all:'grand',last:'thanks',reread:'letter'})[k],false);return
 }
 if(Object.hasOwn(mailItems,k)){delivered=mailItems[k];hero=delivered.r===8?3:delivered.r;go('newMail',false);return}
 if(k==='fast'){cleared=true;route=7;part=0;go('flow',false);$('.jumpMore').click();return}
 if(found){feedbackSample(k);return}
 firstFifty(k)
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
 const prev=historyPages.pop()||'title';go(prev,false)
}
function showPage(refresh=true,to=null){
 const old=home.firstElementChild?.className;clearEffects();dismissTip();$('#notice').classList.remove('visible');
 const views={flow:mapView,title:()=>cover(person,head),story:()=>storyView(),choice:()=>storyView(),replay:()=>storyView(),config:()=>configView(),save:()=>storageView(),load:()=>storageView(),gallery:()=>galleryView(),viewer:()=>fullArt(),capture:()=>captureView(),log:()=>logView(),chapter:()=>transitionView(),opening:()=>openingView(),end:endScene,grand:groupFinale,letter:letterScreen,photoCard:frontScreen,benefits:unlockView,shelf:shelfView,thanks:lastLetter,newMail:newEntryView,loading:loadingView,audio:audioView};
 home.innerHTML=(views[page]||views.title)();
 if(page==='flow')buildMap(to);
 screenEl.style.setProperty('--glow','url("'+new URL(page==='title'?imageURL(person):bg(isStory()?'bg13a':'bg14b'),document.baseURI).href+'")');dock();fit();
 if(typeof afterPage==='function')afterPage();finishView(old,to)
}
function jump(p){
 if(p==='choice'||p==='story'){marked=-1;storyHidden=false;readingMode=''}
 if(p==='save'||p==='load')fromTitle=false;
 historyPages=[];go(p,false)
}
function run(a){
 gestureTone(a);
 const [cmd,k,v,t]=a.split(':'),i=+k;
 switch(cmd){
 case 'hide':document.body.classList.toggle('pure');fit();break;
 case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen?.().catch(()=>{});break;
 case 'jump':jump(k);break;
 case 'go':go(k);break;
 case 'back':back();break;
 case 'close':closeModal();break;
 case 'yes':{const f=confirmAction;undoModal=null;closeModal();f?.();break}
 case 'photo':person=k===undefined?(person+1)%3:i;showPage();break;
 case 'stamp':head=3-head;showPage();break;
 case 'item':selected=i;if(i===1||i===2)fromTitle=true;if(i===0){storyHidden=false;readingMode=''}go(['chapter','load','load','flow','gallery','config'][i]);break;
 case 'help':helpPanel();break;
 case 'index':indexPanel();break;
 case 'cross':switchPart(i,+v,+t);break;
 case 'peek':{const x=[...graphData.items].find(n=>n.menu&&!n.locked&&n.i>=chosenNode)||graphData.items.find(n=>n.menu&&!n.locked);if(x){centerNode(x.i);branchPanel(x.i)}else directionPanel('sections');break}
 case 'indexList':indexPanel(i);break;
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
document.addEventListener('contextmenu',e=>{if(e.target.matches('input,textarea'))return;e.preventDefault();if(page==='story'&&!modal&&!storyHidden)run('quickMenu');else back()});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){e.preventDefault();back();return}
 if(e.target.matches('input,textarea,select')||e.ctrlKey||e.altKey||e.metaKey)return;
 const k=e.key.toLowerCase();
 if(modal==='keycap'){e.preventDefault();setBinding(e.key);return}
 if(k==='h'||k==='f'){run(k==='h'?'hide':'full');return}
 if(k==='m'){run('silence');return}
 if(k==='i'){run('index');return}
 if(modal)return;
 if(finalePages.includes(page)&&!e.repeat){
  if(k===' '&&['end','grand'].includes(page)){e.preventDefault();run('still');return}
  if(k==='r'){run('repeatEnd');return}
  if(k==='enter'&&!e.target.closest('button')){const b=$('.endingKey.primary')||$('.parcelBar .red')||$('.parcelNotice .red');if(b){e.preventDefault();b.click();return}}
 }
 if(k==='f1'){e.preventDefault();run('help');return}
 if(page==='flow'&&['arrowdown','arrowup','+','=','-'].includes(k)){e.preventDefault();run(k==='arrowdown'?'near:1':k==='arrowup'?'near:-1':k==='-'?'zoom:-1':'zoom:1');return}
 if(page==='title'&&['arrowleft','arrowright'].includes(k)){run('photo:'+((person+(k==='arrowleft'?2:1))%3));return}
 if(page==='choice'&&/^[1-7]$/.test(k)){run('count:'+k);return}
 if(typeof keyPage==='function')keyPage(e,k)
});
document.addEventListener('wheel',e=>{if(!modal&&typeof wheelPage==='function'&&e.target.closest('#base'))wheelPage(e)},{passive:false});
if(qs.get('pure')==='1')document.body.classList.add('pure');
page=qs.get('view')||'end';if(qs.get('sample'))visitSample(qs.get('sample'));else showPage();


