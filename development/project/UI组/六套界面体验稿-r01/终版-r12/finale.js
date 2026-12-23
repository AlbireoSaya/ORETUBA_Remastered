// HTML review only. The route IDs and preview media are fixed, never player data.
const scenes=[["asu21b","渡来明日香","light"],["miy14","山科京","dark"],["hiy26","玉泉日和子","book"],["nar26a","凤鸣","dark"],["ai_39","香田亚衣","night"],["kob28a","羽田小鸠","door"],["mis79","林田美咲","dinner"]];
const filmFiles=[null,...['Asuka','Miyako','Hiyoko','Naru','Ai','Kobato','Misaki'].map(name=>
 name==='Hiyoko'?'../../资源组/片尾/_src/psv_ed/ed_hiyoko.mp4':'file:///X:/超分视频/最终版/ED_'+name+'_中日双语歌词字幕.mp4')];
const storySource=i=>i===5?'otr':i===7?'otv':'ot';
const markPath=k=>['ot','otv'].includes(k)?'十二月来信-r08/'+k+'.png':markDir+k+'.png';
const littleMark=(key,cls='')=>`<img class="tinyArt ${cls}" src="${markPath(key)}" alt="${esc(({ot:'本篇',otv:'美咲篇',...sourceNames})[key]||cast.find(x=>x[4]===key)?.[0]||'')}">`;
const keyFor=i=>cast[i][4],sealFor=i=>littleMark(keyFor(i),'tinyHero');
const sourceOf=n=>({OT:'ot',OTA:'ota',Prelude:'prelude',OTV:'otv',OTR:'otr',NP:'np'})[n[0].split(':')[0]];
const sourceOfPart=(r,s)=>sourceOf(pages[r].sections[s].nodes[0]);

const extraItems={
 routeNew:{r:6,s:0,title:'新路线已开放',desc:'可在流程图中查看个人线入口',btn:'定位起点'},
 afterNew:{r:1,s:1,title:'后日谈已开放',desc:'渡来明日香　·　后日谈',btn:'查看篇章'},
 preNew:{r:8,s:0,title:'前奏诗已开放',desc:'额外剧情　·　前奏诗',btn:'查看篇章'},
 npNew:{r:1,s:4,title:'新短篇已开放',desc:'渡来明日香　·　NavelPlus',btn:'查看篇章'},
 appendix:{r:4,s:2,title:'新篇目已开放',desc:'凤鸣　·　后日谈',btn:'查看篇章'}
};
let delivered=extraItems.afterNew;
function openSection(r,p,at=0){
 const s=pages[r].sections[p]; if(!s?.nodes[at])return;
 // 原型只设置目录中的浏览位置。不会更改游戏存档。
 cleared=true;expanded=false;route=r;part=p;
 if(page!=='flow'){go('flow')}else{closeModal();showPage(false,at)}
 centerNode(at);saveCam();
 $('[data-node="'+at+'"]')?.closest('.stop')?.classList.add('landed')
}

let hero=1,finale='good',shelfPick=1,sampleOwner=1,albumComplete=false,fromAlbum=false,stillOnly=false,showAllNext=false;
const kept=()=>albumComplete?[1,2,3,4,5,6,7]:[...new Set([1,4,sampleOwner])];
const otherEnds={
 normal:['bg75','Normal End','果然我们没有翅膀',0,0,'OT:s04_06l.sob'],
 bad:['bg22c','Bad End','我的泪啊，传达给谁',8,9,'OTA:24_5c'],
 side:['bg19b','After Story','太好了哥哥',8,9,'OTA:24_5b']
};
const finPhoto=i=>bg(scenes[i-1][0]);
const tilde='<span class="swing" aria-hidden="true"><svg aria-hidden="true" viewBox="0 0 44 14" fill="currentColor"><path d="M.5 12C12.4 -11.6 29.3 20.1 43.4 1.3C31.8 25.8 14 -6 .5 12Z"/></svg></span>';
const heavyTilde=tilde.replace('12.4 -11.6 29.3 20.1','12.4 -13.6 29.3 18.1').replace('31.8 25.8 14 -6','31.8 27.8 14 -4');
const mark=i=>{
 const wave=i===1?heavyTilde:tilde;
 return '<span class="signature" aria-label="~ Fin ~">'+wave+' <em>Fin</em> '+wave+'</span>'
};

let activeFilm=null,cutFrame=0,filmUI=0,bufferTimer=0,doneCut=false;
function stopEnding(){
 cancelAnimationFrame(cutFrame);clearTimeout(filmUI);clearTimeout(bufferTimer);
 const old=activeFilm;activeFilm=null;
 if(old){old.pause();old.removeAttribute('src');old.load()}
 document.body.classList.remove('filmMode')
}
function mixVideo(){
 const v=activeFilm;if(!v)return;
 v.volume=val('主音量')*val('影片音量')/10000;
 v.muted=hush||!!muted['主音量']||!!muted['影片音量']||backgroundMute();
 const b=$('[data-a="filmSound"]');if(b){b.innerHTML=icon(v.muted?'mute':'sound');b.title=b.ariaLabel=v.muted?'打开声音':'静音'}
}
function movieRoom(){
 return `<section class="movieRoom">
  <video playsinline preload="auto" aria-label="${cast[hero][0]}片尾曲" data-a="edToggle"></video>
  <div class="cinemaWait" role="status"></div>
  <div class="filmBar">${I('edToggle','pause','暂停片尾曲')}<time>00:00</time><input type="range" value="0" min="0" max="100" step=".1" aria-label="片尾进度"><time>--:--</time>${I('filmSound','sound','静音')}${B('filmSkip','跳过片尾'+icon('next'))}</div>
 </section>`
}
function filmClock(n){return Number.isFinite(n)?num(Math.floor(n/60))+':'+num(Math.floor(n%60)):'--:--'}
function playED(){
 const room=$('.movieRoom'),v=activeFilm=$('.movieRoom video'),p=$('.filmBar input'),tip=$('.cinemaWait'),button=$('.filmBar button');
 const valid=()=>page==='film'&&activeFilm===v;
 function wake(){
  if(!valid())return;
  room.classList.remove('recede');clearTimeout(filmUI);
  if(!v.paused)filmUI=setTimeout(()=>{if(valid()&&!v.paused)room.classList.add('recede')},2100)
 }
 function paused(){
  if(!valid())return;
  button.innerHTML=icon(v.paused?'start':'pause');button.title=button.ariaLabel=v.paused?'播放片尾曲':'暂停片尾曲';wake()
 }
 function play(){
  v.play().catch(err=>{if(valid()&&!v.error&&err.name!=='AbortError')tip.innerHTML=B('edToggle',icon('start')+'播放片尾曲')})
 }
 function error(){
  if(!valid())return;
  tip.innerHTML='<p>片尾曲暂时无法播放</p>'+B('retryFilm',icon('loop')+'重试')+B('filmSkip',icon('next')+'查看结尾 CG');
  button.disabled=p.disabled=true;wake()
 }
 room.onpointermove=room.onfocusin=wake;
 function buffered(){
  if(!valid())return;
  clearTimeout(bufferTimer);
  if(!v.error)tip.replaceChildren()
 }
 function buffering(){
  clearTimeout(bufferTimer);
  bufferTimer=setTimeout(()=>{
   if(valid()&&!v.error&&!tip.children.length&&(v.seeking||v.readyState<3))
    tip.innerHTML='<span class="waitingED">正在缓冲…</span>'
  },550)
 }
 v.onwaiting=v.onseeking=buffering;
 v.onseeked=v.oncanplay=v.onplaying=buffered;
 v.onpause=paused;v.onplay=()=>{if(valid()){buffered();paused();if(v.readyState<3)buffering()}};
 v.onloadedmetadata=()=>{if(valid()){p.max=v.duration;$$('.filmBar time')[1].textContent=filmClock(v.duration)}};
 v.ontimeupdate=()=>{if(valid()){p.value=v.currentTime;$('.filmBar time').textContent=filmClock(v.currentTime)}};
 v.onerror=error;v.onended=()=>{if(valid())go('end',false)};
 p.oninput=()=>{if(valid()&&Number.isFinite(v.duration))v.currentTime=+p.value;wake()};
 v.toggle=()=>{if(!v.error){if(v.paused)play();else v.pause()}};
 v.src=filmFiles[hero];mixVideo();buffering();play()
}
function endScene(){
 const solo=finale==='good',other=otherEnds[finale],cls=solo?scenes[hero-1][2]:finale;
 const sign=solo?mark(1):'<span class="signature"><em>'+other[1]+'</em></span>';
 return `<button type="button" class="afterShot" aria-label="${solo?cast[hero][0]:other[2]}　结尾定格，点击继续" data-a="cut">
 <span class="frame look0 newCut ${cls}"><span class="finPaper">
 <img draggable="false" class="cg" src="${solo?finPhoto(hero):bg(other[0])}" alt=""><span class="wash"></span><span class="grain"></span>${sign}</span></span></button>`
}
function runCut(){
 const el=$('.afterShot'),img=$('.afterShot img');doneCut=false;
 const instant=stillOnly||document.body.classList.contains('lessFx');stillOnly=false;
 const ease=v=>{v=clamp(v,0,1);return v*v*(3-2*v)};
 let start;
 img.onerror=()=>{if(el.isConnected&&page==='end'){doneCut=true;el.innerHTML='<span class="noArt">结尾 CG 暂不可用　·　点击继续</span>'}};
 function paint(now){
  if(!el.isConnected||page!=='end')return;
  start??=now;
  const t=instant||doneCut?4000:now-start;
  el.style.setProperty('--age1',(ease((t-2000)/1250)*1.5625).toFixed(5));
  el.style.setProperty('--ink1',ease((t-3250)/750).toFixed(5));
  if(t<4000)cutFrame=requestAnimationFrame(paint);else doneCut=true
 }
 if(img.complete){if(img.naturalWidth)paint(performance.now());else img.onerror()}else img.onload=()=>paint(performance.now())
}
function cutNext(){
 if(page!=='end')return;
 if(!doneCut){doneCut=true;return}
 if(fromAlbum){fromAlbum=false;back();return}
 if(finale==='good'&&showAllNext){showAllNext=false;go('grand',false);return}
 go(finale==='good'?'benefits':'endNav',false)
}
function starArc(){
 return `<svg viewBox="0 0 640 112" aria-hidden="true"><path d="M10 100 Q320 -58 630 100" fill="none" stroke="currentColor" opacity=".7" stroke-dasharray="1 6" stroke-width="2"/>${[0,1,2,3,4,5,6].map(i=>{
 const x=(i+1)/8;return `<path style="--order:${i}" transform="translate(${10+620*x} ${100-316*x*(1-x)}) scale(${i===3?1.23:.71})" d="M0 -16 Q1 -1 12 0 Q1 1 0 16 Q-1 1 -12 0 Q-1 -1 0 -16" fill="currentColor"/>`
 }).join('')}</svg>`
}
function groupFinale(){
 return `<button class="skyEnd" data-a="completeSky" aria-label="七线全通，点击继续" style="background-image:url('${bg('bg72b')}')"><span>${starArc()}<em>All Clear</em><small>七 线 全 通</small></span></button>`
}
function stillPlate(i){
 return `<div class="finishPlate"><img src="${finPhoto(i)}" alt="${cast[i][0]}"><div>${littleMark(storySource(i))}<b>${cast[i][0]}</b> <i>Good End</i></div></div>`
}
function shelfView(){
 const seen=kept();if(!seen.includes(shelfPick))shelfPick=seen[0];
 const row=n=>B('pickEnd:'+n,`<i>${num(n)}</i>${seen.includes(n)?sealFor(n):icon('lock')}<strong>${seen.includes(n)?cast[n][0]:'尚未解锁'}</strong>${n===shelfPick?icon('right'):''}`,'endRow '+(n===shelfPick?'picked':''),'',seen.includes(n)?'aria-pressed="'+(n===shelfPick)+'"':'disabled');
 return section('结局鉴赏','Endings',`<div class="finShow">${stillPlate(shelfPick)}</div><div class="endRail">${[1,2,3,4,5,6,7].map(row).join('')}${B('fullView',icon(albumComplete?'star':'lock')+'七线全通','endRow fullRow','',albumComplete?'':'disabled')}</div>`,
 note('个人线　'+num(seen.length)+' / 07','star')+'<div class="flex">'+action('reel','film','从片尾曲播放')+action('replayCG','gallery','重看结尾 CG','red')+'</div>','','endShelf')
}
function unlockView(){
 const i=hero,extras=pages[i].sections.map((s,p)=>[s,p]).filter(([s,p])=>p&&s.kind==='extra');
 const rows=extras.map(([section,p])=>B('follow:'+i+':'+p,littleMark(sourceOfPart(i,p))+'<span>'+esc(section.label)+'</span>'+icon('right'),'extraLine')).join('');
 const collect=B('memGallery:'+i,icon('gallery')+'<span>CG 鉴赏　·　'+cast[i][0]+'</span>'+icon('right'),'extraLine cgLink');
 return `<section class="results" style="--image:url('${new URL(finPhoto(i),document.baseURI).href}')"><div class="paper resultBox">
   ${stillPlate(i)}<div class="gain"><div class="gainTitle">${quill}<b>个人线通关</b><em>Route Clear</em></div>
   <p>${shortName[i]}的结局已收录至「结局鉴赏」。</p>
   <div class="available">${rows?capLine('后续剧情')+rows:capLine('鉴赏内容')}${collect}</div>
   <div class="gainBar">${action('endExit','home','返回标题')}${action('shelf','star','结局鉴赏','red')}</div></div>
 </div></section>`
}
function resultsPanel(key,cn,en,inner,buttons,art='bg72a'){
 return `<section class="results" style="--image:url('${new URL(bg(art),document.baseURI).href}')">${paper(cn,en,`<div class="newChapter">${littleMark(key)}<div>${inner}</div></div>`,buttons,'afterPaper').replace(I('close','close','关闭'),I('back','back','返回'))}</section>`
}
function newEntryView(){
 const {r,s,title,desc,btn,post}=delivered,k=r===8||s!==0?sourceOfPart(r,s):keyFor(r);
 const title2=post?'幕间～从前在奈落～':s===0&&r!==8?cast[r][0]+'线':esc(pages[r].sections[s].label);
 return resultsPanel(k,title,'Unlocked','<small>'+desc+'</small><h2>'+title2+'</h2>',action('endExit','home','返回标题')+action('follow:'+r+':'+s,'map',btn,'red'),cast[hero][3])
}
function endOptions(){
 const [art,tag,title]=otherEnds[finale],bad=finale==='bad';
 return resultsPanel(finale==='normal'?'ot':'ota',bad?'重新选择':'章节结束',tag,'<small>'+(finale==='normal'?'共通线':'后日谈　·　第 24 篇')+'</small><h2>'+title+'</h2>',action('endExit','home','标题')+action('endLoad','load','读档')+action('endIndex','map','流程图',bad?'':'red')+(bad?action('lastChoice','back','上一个选择','red'):''),art)
}
function allRewards(){
 return `<section class="results" style="--image:url('${new URL(bg('bg72b'),document.baseURI).href}')"><div class="paper allReward"><em>All Clear</em><h1>七条个人线已全部通关</h1><div>${[1,2,3,4,5,6,7].map(i=>B('goToEnd:'+i,sealFor(i)+'<span>'+shortName[i]+'</span>')).join('')}</div><p>在「结局鉴赏」中可以重看全通画面。</p><footer>${action('endExit','home','返回标题')}${action('benefits','grid','本线内容')}${action('shelf','star','结局鉴赏','red')}</footer></div></section>`
}
function playHero(i,replay=false,cgOnly=false,still=false){
 hero=shelfPick=i;finale='good';fromAlbum=replay;stillOnly=still;
 if(!replay)sampleOwner=i;
 go(cgOnly?'end':'film',replay)
}
function endCommand(a,k,v){
 const i=+k;
 switch(a){
 case 'cut':cutNext();break;
 case 'edToggle':activeFilm?.toggle();break;
 case 'retryFilm':showPage();break;
 case 'filmSkip':if(page==='film')go('end',false);break;
 case 'filmSound':run('silence');break;
 case 'endExit':jump('title');break;
 case 'endLoad':fromTitle=false;go('load');break;
 case 'lastChoice':openSection(8,9,16);branchPanel(16);break;
 case 'benefits':go('benefits');break;
 case 'shelf':shelfPick=hero;go('shelf');break;
 case 'goToEnd':shelfPick=i;go('shelf');break;
 case 'pickEnd':shelfPick=i;showPage();break;
 case 'reel':case 'replayCG':showAllNext=false;playHero(shelfPick,true,a==='replayCG');break;
 case 'fullView':if(albumComplete){fromAlbum=true;go('grand')}break;
 case 'completeSky':if(fromAlbum){fromAlbum=false;back()}else go('allRewards',false);break;
 case 'endIndex':{const [,,,r,p,id]=otherEnds[finale];openSection(r,p,pages[r].sections[p].nodes.findIndex(n=>n[0]===id));break}
 case 'follow':{
  if(page==='newEntry'&&delivered.post){openSection(1,0,pages[1].sections[0].nodes.findIndex(n=>n[0]==='OT:s03_24.sob'));break}
  const p=+v,at=p===0?pages[i].sections[p].nodes.findIndex(n=>n[0]===entryIds[pages[i].id]):0;
  openSection(i,p,Math.max(0,at));break}
 case 'memGallery':galleryMode=0;filter=i;favoriteArt=false;galleryPage=0;go('gallery');break;
 default:return false
 }return true
}
