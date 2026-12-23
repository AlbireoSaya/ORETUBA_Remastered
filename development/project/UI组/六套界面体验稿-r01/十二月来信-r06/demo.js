const doors=[['title','标题'],['story','正文'],['choice','选项'],['flow','流程图'],['config','设置'],['save','存档'],['load','读档'],['gallery','鉴赏'],['log','日志'],['capture','截图']];
function dock(){
 if(page==='flow'){$('#dock').innerHTML=cardPreviewBar();return}
 const button=(a,t,yes)=>B(a,t,yes?'current':'');
 const more=page==='title'?photos.map((p,i)=>button('photo:'+i,p[1],i===person)).join('')+button('stamp',head===1?'晴雪':'夜蓝',false):page==='choice'?[1,2,3,4,5,6,7].map(i=>button('count:'+i,i,count===i)).join('')+button('guideStory','推荐',readHint):page==='flow'?button('guide','攻略轮盘')+button('peek','章节选项'):page==='story'?button('quickMenu','侧栏')+button('annotate','注释'):page==='config'?button('testRead','试读'):page==='save'||page==='load'?button('fromTitle','标题进入',fromTitle):'';
 $('#dock').innerHTML=B('index',icon('grid')+'全页索引','key')+'<i></i><div class="g">'+doors.map(([a,s])=>B('jump:'+a,s,page===a?'cur':'')).join('')+'</div>'+(more?'<i></i><div class="g">'+more+'</div>':'')+'<i></i>'+I('hide','hide','隐藏预览栏 H')+I('full','full','全屏 F')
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
 go(historyPages.pop()||'title',false)
}
function showPage(refresh=true,to=null){
 dismissTip();$('#notice').classList.remove('visible');
 const views={flow:mapView,title:()=>cover(person,head),story:()=>storyView(),choice:()=>storyView(),replay:()=>storyView(),config:()=>configView(),save:()=>storageView(),load:()=>storageView(),gallery:()=>galleryView(),viewer:()=>fullArt(),capture:()=>captureView(),log:()=>logView(),chapter:()=>transitionView(),opening:()=>openingView(),end:()=>endingView()};
 home.innerHTML=(views[page]||views.title)();
 if(page==='flow')buildMap(to);
 screenEl.style.setProperty('--glow','url("'+new URL(page==='title'?imageURL(person):bg(isStory()?'bg13a':'bg14b'),document.baseURI).href+'")');dock();fit();
 if(typeof afterPage==='function')afterPage()
}
function jump(p){
 if(p==='choice'||p==='story'){marked=-1;storyHidden=false;readingMode=''}
 if(p==='save'||p==='load')fromTitle=false;
 historyPages=[];go(p,false)
}
function run(a){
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
 default:if(mapAct(cmd,k,v))break;if(typeof systemAct==='function'&&systemAct(cmd,k,v))break;if(typeof archiveAct==='function'&&archiveAct(cmd,k,v))break;if(typeof storyAct==='function'&&storyAct(cmd,k,v))break;toast('当前仅供预览')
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
 if(k==='i'){run('index');return}
 if(modal)return;
 if(k==='f1'){e.preventDefault();run('help');return}
 if(page==='flow'&&/^[123]$/.test(k)){e.preventDefault();styleChange(['','sticker','post','classic'][+k]);return}
 if(page==='flow'&&['arrowdown','arrowup','+','=','-'].includes(k)){e.preventDefault();run(k==='arrowdown'?'near:1':k==='arrowup'?'near:-1':k==='-'?'zoom:-1':'zoom:1');return}
 if(page==='title'&&['arrowleft','arrowright'].includes(k)){run('photo:'+((person+(k==='arrowleft'?2:1))%3));return}
 if(page==='choice'&&/^[1-7]$/.test(k)){run('count:'+k);return}
 if(typeof keyPage==='function')keyPage(e,k)
});
document.addEventListener('wheel',e=>{if(!modal&&typeof wheelPage==='function'&&e.target.closest('#base'))wheelPage(e)},{passive:false});
if(qs.get('pure')==='1')document.body.classList.add('pure');
page=qs.get('view')||'flow';if(qs.get('sample'))visitSample(qs.get('sample'));else if(page==='flow'){guide=2;cardScene(qs.get('scene')||'naru',false)}else showPage();

