'use strict';
// r23 is a file:// review app. All play state belongs to this tab.
const winglet='<svg viewBox="0 0 89 67" class="winglet" aria-hidden="true"><path d="M88 19 76 15C71 -2 51 2 45 17 41 24 32 31 25 38L1 55 17 52 4 60 29 51C36 54 39 56 45 57L42 65 35 67 50 67 46 65 51 57 56 56 58 65 52 67 69 67 61 64 60 55C70 51 76 41 75 29L76 21Z" fill="currentColor"/><path fill="#fff" d="M30 45Q44 29 58 28 51 26 45 29 36 33 30 45ZM48 44Q58 32 68 33 61 30 55 34Z"/><circle fill="white" cx="66.5" cy="13.6" r="2"/></svg>';
const skyImage='双城水彩-标题定稿-r22/我们没有翅膀-标题定稿.png';
const watery=`<svg class="blueWash" aria-hidden="true" viewBox="0 0 218 37"><defs><filter id="paper" x="-20%" y="-90%" width="140%" height="280%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".077 .16" numOctaves="3" seed="3"/><feDisplacementMap in="SourceGraphic" scale="14" xChannelSelector="R" yChannelSelector="G"/></filter>
<linearGradient id="azure"><stop stop-color="#71c8fa" stop-opacity=".2"/><stop offset=".24" stop-color="#189de7" stop-opacity=".62"/><stop offset=".64" stop-color="#52c0ed" stop-opacity=".42"/><stop offset="1" stop-color="#3098dc" stop-opacity=".15"/></linearGradient></defs>
<g filter="url(#paper)" fill="url(#azure)"><path d="M11 21L55 12L167 8L200 11L191 18L206 18L171 24L70 24L30 27L18 25Z"/><path d="M26 29L46 19L99 20L173 11L182 14L165 19L178 20L61 27Z" opacity=".6"/></g></svg>`;
let titleAt=0,sceneIndex=0,leafNum=0,leaves=[],storyTimer=0,readStart=0;
const backdrops=['bg13a','bg02','bg13b','bg13','asu21b','miy14'];
const serifSet=['var(--ser)','SimSun,serif','var(--ui)'];
const skyPref={'窗口尺寸':4,'对话字号':34,'行间距':12,'对话框不透明度':59,'对话框颜色':2};
for(const [, , ,opts] of pref)for(const o of opts){
 if(Object.hasOwn(skyPref,o.name))defaults[o.name]=settings[o.name]=o.v=skyPref[o.name];
 if(o.name==='对话框颜色')o.items=['雾蓝','月白','夜蓝'];
 if(o.name==='对话框不透明度')o.hi=85
}
icons.star='M6 3h12v18l-6-4-6 4z';icons.mail=icons.book;
const isLarge=()=>page==='title'||isStory()||page==='chapter'||page==='opening';
function fitSky(){
 const n=isLarge(),w=n?1440:1280;
 stage.classList.toggle('fullStage',n);
 zoom=Math.min(screenEl.clientWidth/w,screenEl.clientHeight/(w*.75));stage.style.setProperty('--scale',zoom)
}
fit=fitSky;new ResizeObserver(fitSky).observe(screenEl);
cover=function(){
 titleAt=0;
 return `<section class="skyTitle"><img src="${skyImage}" alt="我们没有翅膀　重制版"><nav aria-label="主菜单"><div class="washTitle">${watery}</div>${titles.map(([name,en],i)=>B('item:'+i,`<span>${name}</span><em>${en}</em>`,i?'':'lit')).join('')}</nav></section>`
};
function moveTitle(i,focus=false){
 const title=$('.skyTitle');if(!title)return;
 titleAt=i;title.classList.toggle('other',!!i);
 title.style.setProperty('--place',i);
 $$('button',title).forEach((b,j)=>{b.classList.toggle('lit',i===j);if(i===j&&focus)b.focus({preventScroll:true})})
}
openingView=()=>`<section class="skyOpening" data-a="jump:title"><img src="${skyImage}" alt="我们没有翅膀　重制版"><aside>${icon('sound')}<div>建议佩戴耳机，享受更好的听觉体验。</div><small>游戏会自动记录阅读进度。出现存档标记时，请勿关闭游戏。</small></aside>${B('jump:title','进入标题'+icon('right'))}<small>来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode</small></section>`;
transitionView=()=>`<section class="skyChapter" data-a="go:story"><div class="chWords"><span>Chapter　${num(chapterNo+1)}</span><h2>${chapterNo?'冬日的约定':'橱窗里的雪'}</h2><em>${chapterNo?'A Winter Promise':'Snow in the Window'}</em>${winglet}</div><span>${chapterNo?'12.25':'12.24'}　 /　 柳木原</span>${B('go:story','继续'+icon('right'))}</section>`;
function skySample(k){
 if(byKey(k).g===13){routeSample(k);return true}
 if(byKey(k).g!==12)return false;
 stress=k;sceneIndex=({daySky:1,nightSky:2,loneSky:3,lightSky:4,darkSky:5,pgSky:0,pgEnd:0,pgChoice:0,contrastSky:3,milkSky:0})[k];
 if(k==='pgEnd')leafNum=1;
 if(k==='pgChoice'){count=7;readHint=true;guide=1;jump('choice')}else jump('story');return true
}
const studyLines=[null,[1,'「天气这么好，连扶手都暖和起来了。再陪我坐一会儿吧。」'],[1,'「已经这么晚了啊。奇怪，刚才还觉得有好多时间呢。」'],[0,'风停了。街上只剩下脚步声。抬起头，两座大厦之间，露出一小片蓝得透明的天空。'],[1,'「你看，今天的天空，和那天一模一样。」'],[2,'「不用再说什么啦。就这样，再过一会儿。」']];
const extendedLine=longDialog.slice(0,-1)+'你看，那片雪花，明明快要落下来了，却又飘了起来。要是再等上一会儿，说不定，我们就能看清它究竟会飞到什么地方了。」';
const readTools=['log','auto','skip','save','load','map','settings','hide','home'];
function toneValues(preview=false){
 const shade=(!preview&&stress==='milkSky')?1:val('对话框颜色'),strong=val('高对比度')||!preview&&stress==='contrastSky';
 const opacity=strong?.79:val('对话框不透明度')/100;
 return {shade,co:['19 59 91','239 249 255','7 24 48'][shade],opacity}
}
function skyChoices(){
 let hint=readHint&&guide?guide%count:-1;
 const list=answers.slice(0,count).map((w,i)=>B('mark:'+i,`<i>${num(i+1)}</i><span class="words">${w}</span>${icon('right')}${hint===i?'<b>推荐</b>':''}`,'letter'+(i===marked?' marked':'')+(i===hint?' advised':''),'',hint===i?'aria-description="攻略推荐"':''));
 const mid=count<=3,cut=mid?count:Math.ceil(count/2);
 return `<nav class="skyOptions ${mid?'centered':'flank'} n${count}" aria-label="选择"><div>${list.slice(0,cut).join('')}</div>${mid?'':'<div>'+list.slice(cut).join('')+'</div>'}</nav>`
}
const skyLine=()=>{if(page==='replay'){const r=albumList()[artIndex]||collections[0];return [r[0]<8?r[0]:1,'「那一天的事，你还记得吗？」']}
 if(['pgSky','pgEnd','pgChoice'].includes(stress))return [1,extendedLine];
 if(['largeText','dialog'].includes(stress))return [1,longDialog];
 return studyLines[sceneIndex]||demoLines[lineCursor]};
storyView=function(){
 const choice=page==='choice',replay=page==='replay',r=albumList()[artIndex]||collections[0];
 const [who,line]=skyLine(),{shade,co,opacity}=toneValues(),font=stress==='largeText'?40:val('对话字号'),lead=font+val('行间距');
 const name=who&&val('姓名显示')?speaker(who):'';
 const panel=`<section class="skyTalk ${shade===1?'lightTone':''}" style="--inkRGB:${co};--glass:${opacity};--fs:${font}px;--lead:${lead}px;--readFont:${serifSet[val('阅读字体')]};--stroke:${val('文字描边')*.34}px">
 <header>${name?B('voiceSettings',name,'skName','角色语音设置'):''}<span class="restline">${winglet}</span>
 <div>${I('listen:talk','sound','重听本句','',who<=0?'disabled':'')}${I('bookmark:'+lineCursor,'heart',book().has(lineCursor)?'取消收藏':'收藏本句',book().has(lineCursor)?'loved':'')}${val('对话注释')?I('annotate','info','注释'):''}</div></header>
 <p>${esc(line)}</p><aside aria-live="polite"></aside><footer>${actionsStory.map(([a,t],i)=>B(a,icon(readTools[i])+t,t===readingMode?'readingNow':'')).join('')}</footer></section>`;
 const art=`<img class="skBackdrop" src="${bg(replay?r[2]:backdrops[sceneIndex])}" alt="">${!replay&&sceneIndex<3?'<img class="skFigure" src="'+face('asu01')+'" alt="渡来明日香">':''}`;
 if(storyHidden)return `<section class="skScene" data-a="bodyClick">${art}</section>`;
 return `<section class="skScene" data-a="bodyClick">${art}
 <div class="skLabel"><em>${replay?'Scene':num(chapterNo+1)}</em><span>${replay?albumCaption(r):chapterNo?'冬日的约定':'橱窗里的雪'}</span></div>
 <div class="skNav">${replay?B('back',icon('back')+'退出回想','flex'):I('reached:-1','left','上一个已达选项')+I('reached:1','right','下一个已达选项')}${I('quickMenu','menu','快捷菜单')}</div>${panel}${choice?skyChoices():''}${readingMode?'<div class="skAuto">'+icon(readingMode==='自动'?'auto':'skip')+readingMode+'中</div>':''}</section>`
};
// Measure after the intended font loads, in CSS pixels before viewport scaling.
function paginate(){
 const el=$('.skyTalk p');if(!el)return;
 const raw=skyLine()[1],chars=Array.from(raw),lh=parseFloat(getComputedStyle(el).lineHeight);
 el.style.height=Math.max(1,Math.floor(144/lh))*lh+'px';
 const fragments=[];let pos=0;
 while(pos<chars.length){
  const fits=n=>{el.textContent=chars.slice(pos,n).join('');return el.scrollHeight<=el.clientHeight+1&&el.scrollWidth<=el.clientWidth+1};
  let low=pos+1,high=chars.length;
  if(fits(high))low=high;
  else while(low<high){const mid=Math.ceil((low+high)/2);if(fits(mid))low=mid;else high=mid-1}
  while(low>pos+1&&(/[「『（《【“]/u.test(chars[low-1])||/[」』），。！？、：；…》】”]/u.test(chars[low]||'')))low--;
  fragments.push(chars.slice(pos,low).join(''));pos=low
 }
 leaves=fragments;leafNum=clamp(leafNum,0,leaves.length-1);
 el.textContent=leaves[leafNum];const last=leafNum===leaves.length-1;
 const options=$('.skyOptions');if(options)options.hidden=!last;
 $('.skyTalk aside').innerHTML=(leaves.length>1?(leafNum?I('prevLeaf','left','上一页'):'')+'<span>'+(leafNum+1)+' / '+leaves.length+'</span>':'')+(!options||!last?B('bodyClick',icon(last?'nextPage':'right'),'more',last?'下一句':'下一页'):'');
 for(const word of $$('.skyOptions .words')){let size=parseFloat(getComputedStyle(word).fontSize);while((word.scrollHeight>word.parentElement.clientHeight-6||word.scrollWidth>word.clientWidth+1)&&size>18)word.style.fontSize=--size+'px'}
}
function refreshSky(){
 clearTimeout(storyTimer);
 if(page==='title'){
   $$('.skyTitle button').forEach((b,i)=>b.onpointerenter=b.onfocus=()=>moveTitle(i));return
 }
 if(!isStory()||storyHidden)return;
 paginate();
 document.fonts.ready.then(()=>{if($('.skyTalk'))paginate()});
 if(page==='choice'&&readingMode&&leafNum>=leaves.length-1){readingMode='';showPage();return}
 if(readingMode&&['story','choice'].includes(page)&&!['auto','skip'].includes(holdStudy)){
  storyTimer=setTimeout(function advance(){if(!readingMode||!['story','choice'].includes(page)||storyHidden)return;
   if(modal||document.hidden){storyTimer=setTimeout(advance,300);return}
   skyNext()
  },readingMode==='快进'?Math.max(150,540-val('快进速度')*4):val('自动阅读间隔')*1000)
 }
}
let holdStudy='';
document.addEventListener('auxclick',e=>{if(e.button===1&&isStory()&&!modal&&e.target.closest('.skScene'))run(['hideText','skip','auto'][val('中键操作')])});
document.addEventListener('mousedown',e=>{if(e.button===1&&e.target.closest('.skScene'))e.preventDefault()});
function skyNext(){
 if(leafNum+1<leaves.length){leafNum++;showPage();return}
 if(page!=='story')return;
 leafNum=0;
 if(stress||sceneIndex){stress='';sceneIndex=0;lineCursor=8;showPage();return}
 if(lineCursor>=demoLines.length-1){count=3;readHint=!!(guide&&storyHint);readingMode='';marked=-1;go('choice',false);return}
 lineCursor++;showPage()
}
function skyAction(a){
 if(a==='changeSky'){sceneIndex=(sceneIndex+1)%backdrops.length;leafNum=0;stress='';storyHidden=false;showPage();return true}
 if(a==='prevLeaf'){leafNum=Math.max(0,leafNum-1);paginate();return true}
 if(isStory()&&!storyHidden){
  if(a==='bodyClick'&&!readingMode&&page!=='replay'){skyNext();return true}
  if(a.startsWith('mark:')&&leafNum+1<leaves.length)return true;
  if(a==='skip'||a==='auto'){
   if(page==='choice'&&leafNum>=leaves.length-1){toast('请先选择');return true}
   if(holdStudy)holdStudy='';
  }
 }
 return false
}
function skyKeys(e){
 if(modal||e.ctrlKey||e.altKey||e.metaKey||e.target.matches('input,textarea,select')||e.target.closest('#dock'))return;
 const k=e.key.toLowerCase();
 let act='';
 if(page==='title'&&k==='enter'&&!e.target.closest('button'))act='item:'+titleAt;
 if(['opening','chapter'].includes(page)&&k==='enter')act=page==='opening'?'jump:title':'go:story';
 if(isStory()){
  if(k==='pageup'&&leafNum&&!storyHidden)act='prevLeaf';
  if(k==='pagedown'&&leafNum<leaves.length-1&&!storyHidden)act='bodyClick';
  if(k==='enter'&&!e.target.closest('button'))act='bodyClick';
  if(!storyHidden)act=act||({l:'go:log',a:'auto',s:'skip',v:'listen:talk',b:'bookmark:'+lineCursor,c:'go:config',p:'go:capture',f5:'storySave',f6:'storyLoad',f7:'qsave',f8:'qload'})[k];
  if(page==='choice'&&k.startsWith('arrow')&&$('.skyOptions:not([hidden])')){
   const row=$$('.skyOptions button'),index=row.indexOf(document.activeElement),d=({arrowleft:-1,arrowright:1,arrowdown:1,arrowup:-1})[k];
   row[index<0?0:(index+d+row.length)%row.length]?.focus();e.preventDefault();e.stopImmediatePropagation();return
  }
 }
 if(act){e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)run(act)}
}
const prefsBefore=previewStyles;
previewStyles=function(){
 prefsBefore();const box=$('.sampleMsg');if(!box)return;
 const {shade,co,opacity}=toneValues(true);box.style.background='rgb('+co+' / '+opacity+')';box.style.color=shade===1?'#112f50':'white';box.classList.toggle('lightTone',shade===1)
};
const quickBefore=quickMenu;
quickMenu=function(){quickBefore();const tag=$('.sideSheet .ruler span');if(tag)tag.textContent='柳木原';const label=$('.sideSheet button[data-a="go:flow"] i');if(label)label.textContent=''};
document.addEventListener('wheel',e=>{if(!modal&&isStory()&&e.deltaY>0&&val('滚轮下翻推进台词')&&e.target.closest('#base')&&performance.now()-readStart>190){readStart=performance.now();run('bodyClick')}},{passive:true});

/* Secondary pages and the all-routes coda. */
const readBefore=storyAct;
storyAct=function(a,k,v){
 if(a==='logJump'){return ask('跳转到对应位置？','返回该句并继续阅读。','跳转',()=>{stress='';sceneIndex=leafNum=0;lineCursor=+k<0?0:+k;storyHidden=false;readingMode='';go('story',false);mockNotice('回到该句')})||true}
 return readBefore(a,k,v)
}
const birdFlights=[[0,106,-17,.55],[56,67,-4,.8],[121,74,8,.54],[169,38,-6,.96],[262,44,-5,.56],[321,32,7,.7],[377,4,-7,.47]];
groupFinale=()=>`<button class="skClear" data-a="completeSky" aria-label="七线全通，点击继续"><span><svg viewBox="0 0 430 138" aria-hidden="true">${birdFlights.map(([x,y,a,sz],i)=>`<g transform="translate(${x},${y}) rotate(${a}) scale(${sz})"><path style="--i:${i}" d="M0 2Q19 0 31 15Q39 3 66 0Q45 5 33 24L29 23Q23 10 0 2Z"/></g>`).join('')}</svg><em>All Clear</em><small>七线全通</small></span></button>`;
helpData.title[2]='方向键移动选择，按 Enter 确认。设置中可以切换进度、调整声音或退出游戏。';
helpData.story[1]='点击或按 Enter 继续阅读。长对白自动分页，按 Page Up 可回看上一页。点姓名调整角色语音，点右上角的图标重听、收藏或查看注释。';
helpData.capture[2]='可选原画、水彩相纸或对白字幕。体验稿只在页面内展示截图效果。';
icons.nextPage='M4 7l8 8 8-8M7 14l5 5 5-5';
const baseCapture=captureView;
captureView=()=>baseCapture().replace('航空明信片','水彩相纸').replace('梗图','对白字幕').replace(/(data-a="shotStyle:2"[^>]*?)disabled/,'$1').replace('保存至 Windows 默认图片文件夹　·　PNG','图片格式　PNG');
shotPreview=function(){
 const film=shotStyle===2;
 return `<div class="snap ${shotStyle===1?'airShot':film?'captionShot':''}"><div class="snapIn">${scenePhoto(slotSamples[0])}${shotMode===0?'<span class="shotChap">01　／　橱窗里的雪</span>':''}${shotMode!==2?'<div class="shotText"><b>渡来明日香</b>「'+slotSamples[0][3]+'」'+(shotMode===0&&!film?'<small>历史　　自动　　快进　　存档　　读档　　流程图　　设置　　隐藏　　标题</small>':'')+'</div>':''}</div>${shotStyle===1?'<em>十二月的柳木原　'+winglet+'</em>':''}</div>`
};
function routeSample(k){
 const i=+k.slice(6);cam={};mapKey='';
 if(i<8){
  const s=pages[i].sections.findIndex(s=>s.kind==='main'),at=pages[i].sections[s].nodes.findIndex(n=>n[0]===entryIds[pages[i].id]);
  guide=i;openSection(i,s,at)
 }else{
  const [r,p,n]=[[1,1,6],[8,3,6],[1,4,9]][i-8];guide=1;openSection(r,p,n)
 }
}
if(qs.get('pure')==='1')document.body.classList.add('pure');
if(qs.has('sample'))visitSample(qs.get('sample'),qs.get('still')==='1');
else if(qs.get('view')==='board')showBoard();
else jump(qs.get('view')||'title');

