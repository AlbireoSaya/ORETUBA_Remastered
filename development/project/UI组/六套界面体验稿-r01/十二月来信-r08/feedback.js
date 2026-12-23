let loadLine='正在读取存档',loadSlot='001',flashID=0,linger=0,replayTimer=0,lastBase='',lastTheme='',pendingAnimation='';
const newViews={grand:'bg72b',thanks:'bg72a',shelf:'bg14b',audio:'bg14b'};
function clearEffects(){
 clearTimeout(linger);clearTimeout(replayTimer);clearTimeout(flashID);
 $('.alertStrip')?.remove();soundWanted='';if(soundPlaying)stopMusic()
}
function effectsPref(){
 const reduce=!!val('减少动态效果')||matchMedia('(prefers-reduced-motion:reduce)').matches;
 document.body.classList.toggle('lessFx',reduce);document.body.classList.toggle('inkCursor',!!val('光标样式'));
 document.body.classList.toggle('contrastUI',!!val('高对比度'));document.body.classList.toggle('softLight',!!val('降低闪光'))
}
function finishView(old){
 effectsPref();const swapped=page!==lastBase;
 if(swapped){for(const k of ['finish','all'])fxBank.get(k)?.pause()}
 if(page==='end'&&finale==='good')effect('finish');
 if(page==='grand')effect('all');
 if(page==='letter')linger=setTimeout(()=>effect('stamp'),540);
 if(page==='thanks')linger=setTimeout(()=>effect('stamp'),1030);
 if(page==='newMail')effect('gain');
 if(page==='shelf')$('.memPhoto').style.setProperty('--accent',letters[shelfPick][7]);
 if(page==='chapter')effect('page');
 if(page==='gallery'&&galleryMode===2&&!$('.scrollSongs button'))$('.scrollSongs').innerHTML='<div class="unheard">'+icon('music')+'还没有收藏的曲目</div>';
 if(page==='gallery'&&galleryMode===4&&!$('.speech'))$('.logEmpty').innerHTML=icon('heart')+'还没有收藏的语音';
 if(page==='gallery')$('.leafTitle').insertAdjacentHTML('afterend',I('openShelf','mail','通关纪念册','shelfKey'));
 supplementPrefs();
 if(ghostEmpty&&page==='gallery'){
   const box=$('.albumGrid')||$('.scrollSongs');
   if(box)box.innerHTML='<div class="unheard">'+icon('heart')+(galleryMode===2?'还没有收藏的曲目':'还没有收藏的图片')+'</div>';
   if($('.tally'))$('.tally').textContent='0 / 0'; if($('.soundList small'))$('.soundList small').textContent='0 Tracks';
   ghostEmpty=false
 }
 if(page==='loading')loadAnimation();
 if(page==='story'||page==='replay'||page==='choice'){
  const p=$('.dialogue>p');if(p)p.style.webkitTextStroke=(val('文字描边')*.34)+'px';
 }
 if(swapped&&page!=='title'&&$('.leaf'))$('.leaf').classList.add('leafEnter');
 const sky=(newViews[page]||(['end','letter','photoCard','benefits','newMail'].includes(page)?letters[hero][1]:''));
 if(sky)screenEl.style.setProperty('--glow','url("'+new URL(bg(sky),document.baseURI).href+'")');
 lastBase=page;
}
function putMark(node,key){if(!node||node.querySelector('.chapterSource'))return;node.insertAdjacentHTML('afterbegin',littleMark(key,'chapterSource'))}
const chapterListBase=directionPanel;
directionPanel=function(kind){
 chapterListBase(kind);const mode=kind==='sections';
 const ids=graphData.items.filter(a=>a.show);
 $$('.dirPaper .chapters button').forEach((b,i)=>{
  if(!mode&&ids[i]?.locked)return;
  const n=mode?byPage().sections[i].nodes[0]:ids[i].n;
  const key=mode?(byPage().sections[i].kind==='main'?keyFor(route):sourceOf(n)):signFor(n[0]).key;
  putMark(b,key)
 })
};
const openBranchBase=branchPanel;
branchPanel=function(i){
 openBranchBase(i);const a=graphData.items[i];if(!a||a.locked||modal!=='branch')return;
 putMark($('.branchHead'),signFor(a.id).key)
};
const immediateClose=closeModal;
closeModal=function(){
 const v=$('#layer>.veil'),soft=v&&!document.body.classList.contains('lessFx')&&!['index','ask','keycap'].includes(modal);
 if(soft){
  const copy=v.cloneNode(true);copy.inert=true;copy.classList.add('leavePaper');copy.setAttribute('aria-hidden','true');
  copy.querySelectorAll('[id]').forEach(el=>el.removeAttribute('id'));copy.querySelectorAll('[data-a],[data-quick]').forEach(el=>{el.removeAttribute('data-a');el.removeAttribute('data-quick')});
  stage.append(copy);setTimeout(()=>copy.remove(),155)
 }
 immediateClose()
};
function feedbackAction(cmd,k,v){

 return doFeedback(cmd,k,v)
}

// 反馈不接触本地文件。索引里的短通知停留到点击，游戏内预览则自动收起。
const faultTypes={
 broken:['load','存档无法打开','档位 003 的记录不完整。','原文件会保留。可以选择其他档位，或查看最近的自动存档。','查看自动档','autoBank','load'],
 saveFail:['save','存档没有写入','未能写入档位 001，原存档已保留。','请检查可用空间和写入权限，再试一次。','重试保存','retrySave','save'],
 loadFail:['load','读档未完成','没能读取档位 001。','当前阅读位置仍然保留。可以重试，或选择另一封存档。','重试读取','retryLoad','load'],
 nowhere:['story','暂时不能存档','当前演出尚未结束。','请等到下一句对白出现后再保存。','继续阅读','dismiss','clock'],
 restoreFail:['load','无法恢复上次位置','切换进度前的暂存记录不可用。','已保留当前进度。你可以从现有存档继续阅读。','查看存档','dismiss','book'],
 configFail:['config','设置未能保存','本次调整只在当前会话中生效。','请确认设置文件夹可以写入，然后重试。','重新保存','retryConfig','settings'],
 captureFail:['capture','截图未能保存','未能将图片写入系统图片文件夹。','预览已保留。请检查可用空间和文件夹权限。','重试保存','retryShot','camera'],
 modeFail:['config','进度切换未完成','原来的进度和存档仍在使用。','目标进度暂时无法读取，可以稍后重试。','重新选择','tryMode','swap'],
 galleryFail:['gallery','鉴赏资料暂不可用','没能打开这组图片。','收集记录未改变。可以重试，或返回相册选择其他图片。','重新载入','retryAlbum','gallery'],
 favFail:['log','收藏未能保存','本句仍在台词日志里。','请稍后再试一次。','重试收藏','retryFav','heart'],
 voiceFail:['log','本句语音暂不可用','没有找到可以播放的语音。','可继续阅读，或从台词日志中选择另一句。','返回日志','dismiss','sound'],
 noQuick:['story','暂无快速存档','当前进度下还没有快速存档。','可以从手动档或自动档继续阅读。','查看存档','otherSaves','load']
};
function problem(key){
 const [basePage,heading,description,detail,label,op,ic]=faultTypes[key];
 const content=`<div class="issueBody"><div class="incidentIcon">${icon(ic)}<b>!</b></div><div><strong>${description}</strong><p>${detail}</p></div></div>`;
 const footer=(op==='dismiss'?'':action('close','back','返回'))+action('recover:'+op,op==='dismiss'?'check':op.startsWith('retry')?'loop':'right',label,'red');
 openModal('problem',paper(heading,'Notice',content,footer,'incident'));effect('issue')
}
function recover(op){
 closeModal();
 switch(op){
 case 'autoBank':run('bank:2');break;
 case 'retrySave':saveDemo();break;
 case 'retryLoad':showLoading('正在读取存档','001');break;
 case 'retryShot':signal('snapped');break;
 case 'tryMode':progressAsk();break;
 case 'retryConfig':signal('configok');break;
 case 'retryAlbum':showPage();signal('albumok');break;
 case 'retryFav':book().add(8);showPage();signal('favok');break;
 case 'otherSaves':fromTitle=false;go('load');break;
 }
}
const signalData={
 autosaved:['自动存档','已记下当前阅读位置','mail'],quicksaved:['快速存档完成','Q001　橱窗里的雪','save'],quickread:['已读取快速存档','Q001　橱窗里的雪','load'],newcg:['新 CG 已收录','渡来明日香　·　鉴赏模式','gallery'],snapped:['截图完成','已保存至图片文件夹','camera'],configok:['设置已保存','当前偏好已更新','check'],albumok:['图集已重新载入','鉴赏模式','gallery'],favok:['已加入收藏','请在台词日志中查看','heart'],removed:['档位已清空','可在此保存新的阅读位置','mail'],loaded:['读取完成','橱窗里的雪','load'],saved:['保存完成','阅读位置已更新','check'],voiceoff:['语音试听','正式语音暂未接入','sound']
};
function signal(type,stay=false,sub=''){
 const [heading,copy,ic]=signalData[type];
 clearTimeout(flashID);$('.alertStrip')?.remove();$('#notice').classList.remove('visible');
 const content=type==='autosaved'?'<div class="flyingMail"><i></i><b></b><u></u></div>':type==='newcg'?'<div class="newPhoto"><img alt="" src="'+bg('asu06')+'"></div>':icon(ic);
 const actionName=type==='newcg'?'readCG':'dismissSignal';
 const notice=`<div class="alertStrip ${isStory()?'overScene':'overSystem'} ${type}" role="status"><button data-a="${actionName}">${content}<span><strong>${heading}</strong><small>${sub||copy}</small></span>${type==='newcg'?icon('right'):''}</button>${I('dismissSignal','close','关闭提示','dismissNotice')}</div>`;
 stage.insertAdjacentHTML('beforeend',notice);if(type!=='voiceoff')effect(type==='newcg'?'gain':'save');
 if(!stay)flashID=setTimeout(()=>{$('.alertStrip')?.classList.add('evaporate');flashID=setTimeout(()=>$('.alertStrip')?.remove(),300)},type==='newcg'?4200:2300)
}
let loadingHold=false,targetPage='story',afterLoad='loaded';
function showLoading(s,n,hold=false,dest='story',which='loaded'){
 loadLine=s;loadSlot=n;loadingHold=hold;targetPage=dest;afterLoad=which;go('loading');effect('paper')
}
function loadingView(){
 return `<section class="transfer"><div class="transit">${quill}<div class="travel">${icon('mail')}<i></i>${icon('pin')}</div><h1>${loadLine}</h1><div class="loadCaption">${loadSlot}</div><div class="loadingTrack"><i></i></div>${action('completeLoad','right','继续','red finishLoad')}</div></section>`
}
function loadAnimation(){
 linger=setTimeout(()=>{if(page!=='loading')return;if(loadingHold)$('.transit').classList.add('arrived');else finishLoad()},1300)
}
function finishLoad(){
 if(page!=='loading')return;
 clearTimeout(linger);readingMode='';storyHidden=false;lineCursor=8;
 if(targetPage==='chapter'){chapterNo=1}
 go(targetPage,false);if(afterLoad)signal(afterLoad)
}
const oldModal=openModal;
openModal=function(...args){$('.alertStrip')?.remove();$('#notice').classList.remove('visible');oldModal(...args)};
function feedbackSample(k){
 if(faultTypes[k]){
  const basePage=faultTypes[k][0];
  if(basePage==='config')config=k==='modeFail'?7:0;
  if(basePage==='save'||basePage==='load'){bank=0;slotIndex=k==='broken'?2:0;fromTitle=k==='restoreFail'}
  if(basePage==='gallery'){galleryMode=0;filter=0;favoriteArt=false;galleryPage=0}
  logMode=0;logChunk=1;logSearch='';logPerson=0;storyHidden=false;readingMode='';
  go(basePage,false);problem(k);return
 }
 if(signalData[k]){firstFifty(k==='snapped'?'capture':'story');signal(k,true);return}
 switch(k){
 case 'loading':showLoading('正在读取存档','001　／　橱窗里的雪',true);break;
 case 'passage':showLoading('正在进入下一章','02　／　十二月的来信',true,'chapter','');break;
 case 'foley':go('audio',false);break;
 case 'motion':config=5;go('config',false);motionMenu();break;
 case 'conflict':device=0;config=6;binding=0;go('config',false);proposeBinding(keybinds[0].find((s,j)=>j&&s!=='未设置'),true);break;
 case 'emptyFav':filter=0;galleryPage=0;galleryMode=0;favoriteArt=true;ghostEmpty=true;go('gallery',false);break;
 case 'emptySongs':galleryMode=2;musicFilter=true;ghostEmpty=true;go('gallery',false);break;
 case 'epilogue':delivered={r:1,s:0,title:'后记已开放',desc:'渡来明日香　·　本篇',btn:'查看后记',post:true};hero=1;go('newMail',false);break;
 }
}

let ghostEmpty=false;

function motionMenu(){
 const item=(name,cmd,valA,valB='开启',invert=false)=>{
  const value=!!val(name);
  return `<div class="fxSetting"><span>${name}</span><div class="seg">${[valA,valB].map((x,i)=>B('tune:'+cmd+':'+i,x,+value===i?'checked':'','', 'aria-pressed="'+(+value===i)+'"')).join('')}</div></div>`
 };
 openModal('motion',paper('动效与指针','Motion',`<div class="fxSettings">${item('光标样式','pen','系统','羽毛')}${item('减少动态效果','reduce','关闭')}${item('降低闪光','soft','关闭')}${item('高对比度','contrast','关闭')}</div>`,note('更改即时预览')+action('motionDemo','start','试看翻页')+action('close','check','完成','red'),'tuneSheet'))
}
function proposeBinding(key,example=false){
 const list=keybinds[device];
 const index=list.findIndex((w,i)=>i!==binding&&w.toLowerCase()===key.toLowerCase()&&key!=='未设置');
 if(index<0){list[binding]=key;closeModal();showPage();return}
 const previous=list[binding];
 const details=`<div class="keySwap"><div><b>${binds[index]}</b><kbd>${esc(key)}</kbd></div>${icon('swap')}<div><b>${binds[binding]}</b><kbd>${esc(previous)}</kbd></div></div>`;
 openModal('conflict',paper('按键已被使用','Key binding',details+'<p class="keyDesc">「'+esc(key)+'」已分配给「'+binds[index]+'」。要交换这两个操作的按键吗？</p>',action('close','back','取消')+action('binding:'+binding,'keyboard','重新录入')+action('swapKeys:'+index,'swap','交换按键','red'),'keysPaper'));effect('issue')
}
setBinding=function(key){proposeBinding(key==='Backspace'?'未设置':key===' '?'Space':key.length===1?key.toUpperCase():key)};
const sampleChanges=new Map(),baseSlot=slotEntry;
slotEntry=function(n){const key=slotKey(n);return sampleChanges.has(key)?sampleChanges.get(key):baseSlot(n)};
function saveDemo(){
 const n=slotIndex+1;
 if(bank===2||protectedSlots.has(slotKey(n))||fromTitle)return;
 sampleChanges.set(slotKey(n),[n,...slotSamples[0].slice(1)]);showPage();signal('saved',false,'档位 '+slotId(n)+'　·　橱窗里的雪')
}
function doFeedback(a,k,v){
 const idx=+k;
 if(audioCommand(a,k))return true;
 switch(a){
 case 'openShelf':shelfPick=hero;go('shelf');break;
 case 'recover':recover(k);break;
 case 'completeLoad':finishLoad();break;
 case 'dismissSignal':$('.alertStrip')?.remove();break;
 case 'readCG':galleryMode=0;galleryPage=0;filter=1;favoriteArt=false;go('gallery');run('art:0');break;
 case 'motionDemo':effect('page');$('.fxSettings').classList.remove('pageTest');void $('.fxSettings').offsetWidth;$('.fxSettings').classList.add('pageTest');break;
 case 'motionMenu':motionMenu();break;
 case 'tune':settings[({pen:'光标样式',reduce:'减少动态效果',soft:'降低闪光',contrast:'高对比度'})[k]]=+v;refreshPref();effectsPref();motionMenu();break;
 case 'swapKeys':{const keys=keybinds[device],b=keys[binding];keys[binding]=keys[idx];keys[idx]=b;closeModal();showPage();toast('已交换按键');break}
 case 'qsave':case 'qload':{
  const save=a==='qsave';
  ask(save?'快速存档？':'读取快速存档？',save?'将当前阅读位置保存到快速档。':'未保存的进度将丢失。',save?'快速存档':'快速读档',()=>{
    if(save){signal('quicksaved')}else showLoading('正在读取快速存档','Q001　／　橱窗里的雪',false,'story','quickread')
  });break}
 case 'operate':{
  const save=page==='save',n=slotIndex+1,record=slotEntry(n),label=slotId(n);
  if(save&&(bank===2||fromTitle||protectedSlots.has(slotKey(n)))||!save&&!record)return true;
  const done=()=>{if(save)saveDemo();else showLoading('正在读取存档',label+'　／　'+record[2])};
  if((save&&record&&!val('覆盖前确认'))||(!save&&!val('读取前确认'))){done();break}
  ask(save?record?'覆盖已有存档？':'保存到这个档位？':'读取此存档？','档位 '+label+(save?record?' 中的记录将被替换。':' 将记录当前阅读位置。':' 将恢复至「'+record[2]+'」。<br>未保存的进度将丢失。'),save?record?'覆盖':'保存':'读取',done);break}
 case 'deleteSave':{
  const key=slotKey(slotIndex+1);if(protectedSlots.has(key))break;
  ask('删除这个档位？','删除档位 '+slotId(slotIndex+1)+' 中的记录。','删除',()=>{sampleChanges.set(key,null);slotStar.delete(key);delete slotNotes[key];showPage();signal('removed')});break}
 case 'export':signal('snapped');break;
 case 'listen':if(k==='ui'||k==='4'&&page==='config'&&config===3)effect('ok',true);else signal('voiceoff');break;
 case 'resetPage':case 'resetAll':case 'opt':{
  systemAct(a,k,v);effectsPref();break}
 case 'commitWindow':{
  const fields=$$('.customSize input'),ok=fields.every(f=>f.checkValidity()&&f.value);
  if(!ok){$('.sizeMsg').textContent='宽度至少为 640，高度至少为 480。请输入整数。';break}
  pref[0][3][1].items[6]=fields.map(f=>+f.value).join(' × ');closeModal();refreshPref();break}
 default:return false
 }
 return true
}
const systemRefresh=refreshPref;
refreshPref=function(){systemRefresh();supplementPrefs()};
function supplementPrefs(){
 if(page!=='config')return;
 const panel=$('.prefHeading');
 if(panel&&[5,8].includes(config)&&!$('.tuneBtn'))panel.insertAdjacentHTML('beforeend',B('motionMenu',icon('feather')+'动效与指针','flex textLink tuneBtn'));
 if(config===3&&panel&&!$('.tuneBtn'))panel.insertAdjacentHTML('beforeend',B('soundPanel',icon('music')+'界面音效','flex textLink tuneBtn'));
 const busy=$('#notice');if(busy&&modal)busy.classList.remove('visible')
}
document.addEventListener('input',e=>{
 if(e.target.matches('select[data-pref="0-1"]')&&+e.target.value===6){
  openModal('sizeEdit',paper('自定义窗口','Window size','<div class="customSize"><input aria-label="宽度" type="number" min="640" max="16384" value="1280" required> × <input aria-label="高度" type="number" min="480" max="16384" value="960" required></div><p class="sizeMsg">设定窗口的宽度和高度。</p>',action('close','back','取消')+action('commitWindow','check','确认','red')))
 }
});
helpData.shelf=['通关纪念册','选择已收到的回信，可以翻面查看纪念照片，也可以重看角色的结尾。','收齐七封信后，纪念册左下角会出现全通纪念。'];
helpData.audio=['界面音效','选择一种声音试听，再次点击停止。音效会随主音量和界面音量一起变化。','按 M 静音，再按一次恢复。'];
helpData.end=['结局','点击拆开回信，或打开纪念册。空格隐藏按钮，R 重看演出。未达成结局可返回选择或查看流程图。'];
helpData.grand=helpData.end;helpData.letter=helpData.shelf;helpData.photoCard=helpData.shelf;helpData.thanks=helpData.shelf;helpData.benefits=helpData.shelf;helpData.newMail=helpData.shelf;
helpData.gallery.push('点击顶部的信封打开通关纪念册，查看已收到的回信。');

