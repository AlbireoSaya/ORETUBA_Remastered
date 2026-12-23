// 结尾画面与纪念信均为展示状态。章名、个人线入口和附篇取自现有目录。
const letters=[null,
 ['asu01','bg13a','Asuka','街角的灯亮了。','今年的初雪，还是落在了那扇橱窗里。','那天等雪，先等来了末班车。','这次慢一点走吧。街角那家店还亮着灯，我想和你一起，看看橱窗外面真正的雪。','#b64352','Asuka Watarai'],
 ['miy01','bg41a','Miyako','放学铃响过两遍。','这一次，终于有人一起走了。','明明已经放学了，我还在慢吞吞地收拾书包。','你站在门边，没有催我。那一刻，我忽然觉得，明天早点来学校也不错。','#766295','Miyako Yamashina'],
 ['hiy03','bg37a','Hiyoko','书页翻到最后。','那张书签，留在了明天。','有一页，我悄悄折了个角。','下次一起去书店的时候，你要是猜得出我最喜欢哪一句，我就念给你听。','#a55164','Hiyoko Tamaizumi'],
 ['nar04','bg14b','Naru','商店街的灯，一盏一盏亮了。','原来绕远路也有绕远路的好处。','我把车铃擦得亮亮的，连你都能照进去。','明天也从那条小巷经过吧。听见铃声就回头，我会骑得很慢。','#a95c33','Naru Ootori'],
 ['ai_03','bg36a','Ai','晚霞还没有散。','明天见。这三个字，终于说出了口。','回去的路上，我把那句话又默念了一次。','其实还有好多话想说。就留到下次见面吧，反正我们已经约好了。','#99652a','Ai Kouda'],
 ['kob01','bg36b','Kobato','楼上的窗户透出暖光。','门的另一边，有人等你说「我回来了」。','那幅画还差一点点就画完了。','屋顶、路灯，还有我们一起走过的那条路。最后那扇窗，想等你回来一起涂上颜色。','#406899','Kobato Haneda'],
 ['mis03','bg14a','Misaki','车站前的钟，走得刚刚好。','这回，我们谁也没有迟到。','我把两张车票并排夹进了笔记本。','有一天，票上的字也许会淡掉。不过没关系，那天的晚霞和你的表情，我都记得。','#33726b','Misaki Hayashida']
];
let hero=1, finale='good',albumComplete=false,shelfPick=1,openedFromShelf=false;
const storySource=i=>i===5?'otr':i===7?'otv':'ot';
const markPath=k=>['ot','otv'].includes(k)?'十二月来信-r08/'+k+'.png':markDir+k+'.png';
const littleMark=(key,cls='')=>`<img class="tinyArt ${cls}" src="${markPath(key)}" alt="${esc(({ot:'本篇',otv:'美咲篇',...sourceNames})[key]||cast.find(x=>x[4]===key)?.[0]||'')}">`;
const keyFor=i=>cast[i][4],sealFor=i=>littleMark(keyFor(i),'tinyHero');
const sourceOf=n=>({OT:'ot',OTA:'ota',Prelude:'prelude',OTV:'otv',OTR:'otr',NP:'np'})[n[0].split(':')[0]];
const sourceOfPart=(r,s)=>sourceOf(pages[r].sections[s].nodes[0]);
let sampleOwner=1;
const kept=()=>albumComplete?[1,2,3,4,5,6,7]:[...new Set([1,4,sampleOwner])];
const heroTag=i=>`<div class="mailStamp" style="--idx:${i};--stamp:${letters[i][7]}">${sealFor(i)}<b>${shortName[i]}</b></div>`;
const endAction=(cmd,key,label,kind='')=>B(cmd,icon(key)+label,'endingKey '+kind);
const endTools=()=>`<div class="endTools">${I('repeatEnd','loop','重看演出')}${I('still','hide','隐藏文字与按钮')}${I('endExit','home','返回标题')}</div>`;
const filigree=`<div class="quillRule"><i></i>${quill}<i></i></div>`;
const portrait=(i,cls='')=>`<img class="portrait ${cls}" src="${face(letters[i][0])}" alt="${cast[i][0]}">`;
function skySnow(count=54,rain=false){
 let r=47;const rand=()=>((r=r*16807%2147483647)/2147483647);
 return '<div class="winter '+(rain?'raining':'')+'" aria-hidden="true">'+Array.from({length:count},()=>{
  const size=rain?1:rand()**3*6.3+1,tm=rain?.54+rand()*.47:18-size*1.2+rand()*5;
  return `<i style="left:${(rand()*114-7).toFixed(1)}%;--sz:${size.toFixed(1)}px;--time:${tm.toFixed(2)}s;--lag:-${(rand()*tm).toFixed(2)}s;--alpha:${(.23+rand()*.61).toFixed(2)};--wind:${Math.floor(130*rand()-55)}px"></i>`
 }).join('')+'</div>'
}
function endScene(){
 const i=hero,l=letters[i],good=finale==='good',bad=finale==='bad',normal=finale==='normal',side=finale==='side',bonus=bad||side;
 const picture=good?l[1]:bad?'bg13c':normal?'bg76a':'bg72a';
 const words=good?[l[3],l[4]]:bad?['那封没有寄出的信，','还在等一个不同的回答。']:normal?['站台的风吹过空荡的长椅。','末班车开走了，明天还有第一班。']:['纸飞机绕过屋顶，','终于飞到了那个人的手心。'];
 const title=good?cast[i][0]:bad?'我的泪啊，传达给谁':normal?'果然我们没有翅膀':'太好了哥哥';
 const act=good?endAction('openLetter','mail','拆开回信','primary'):bad?endAction('lastChoice','back','回到上一个选择','primary'):endAction('endIndex','map','查看结局位置','primary');
 const image=good?portrait(i):'';
 return `<section class="cinema finale-${finale} hero${i}" data-a="unveil">
  <img class="vista" src="${bg(picture)}" alt="">${image}<div class="caesura"></div>${skySnow(bad?114:68,bad)}<div class="giltFrame"></div>
  <div class="finBrand">${quill}<span>${bonus?'AFTER STORY':'UNDER THE INNOCENT SKY'}</span></div>${endTools()}
  <div class="finWords"><div class="finOver">${good?'GOOD END':bad?'BAD END':normal?'NORMAL END':'GOOD END'}</div>
  <h1>${title}</h1><div class="finLine">${filigree}</div>
  <div class="finVerse">${words.join('<br>')}</div>
  ${good?'<em>'+l[8]+'</em>':'<em>'+(bonus?'After Story　·　24':'Yanagihara　·　Winter')+'</em>'}</div>
  <div class="finKeys">${act}${good?endAction('shelf','book','纪念册'):bad?endAction('endIndex','map','流程图')+endAction('endLoad','load','读档'):endAction('endLoad','load','读档')+endAction('endExit','home','回到标题')}</div>
 </section>`
}
function endBackdrop(i){
 return `<img class="paperBackdrop" alt="" src="${bg(letters[i][1])}"><div class="shade"></div>${skySnow(32)}`
}
function memPhoto(i){
 return `<div class="memPhoto"><div class="memLandscape" style="background-image:url('${bg(letters[i][1])}')">${portrait(i)}</div><div class="memTape"></div><em>${letters[i][8]}</em></div>`
}
function letterScreen(){
 const i=hero,l=letters[i],next=pages[i].sections.length>1;
 const forward=openedFromShelf?endAction('shelf','book','返回纪念册','primary'):endAction('benefits','mail',next?'查看新来信':'查看通关纪念','primary');
 return `<section class="letterScene" style="--accent:${l[7]}">${endBackdrop(i)}
  <div class="wideLetter">
   <div class="postalLeft">${memPhoto(i)}<div class="mailID">${quill} <span>YANAGIHARA</span> <i>№　${num(i)}</i></div></div>
   <div class="postalRight">
    <div class="marksTop"><div>${heroTag(i)}${pmark('WINTER','YANAGIHARA','POST OFFICE')}${cancel}</div></div>
    <div class="toSomeone"><em>To</em>　同一片天空下的你</div>
    <div class="correspondence"><p>${l[5]}</p><p>${l[6]}</p></div>
    <div class="signed"><i>From</i>${cast[i][0]}</div>
   </div>
  </div>
  <div class="cardActions">${endAction('endAgain','back','返回结尾')}${endAction('turnLetter','swap','翻到正面')}${forward}</div>
 </section>`
}
function frontScreen(){
 const i=hero,l=letters[i];
 return `<section class="letterScene">${endBackdrop(i)}<div class="photoFace" data-a="turnLetter"><div class="scenery" style="background-image:url('${bg(l[1])}')">${portrait(i)}<div class="inscription">${quill}<em>December letters</em><div>${l[3]}<br>${l[4]}</div></div></div><div class="imprint"><i>${l[8]}</i><span>${cast[i][0]}</span></div>${pmark('WINTER','YANAGIHARA','GOOD END')}</div><div class="cardActions">${endAction('turnLetter','swap','翻回信面','primary')}${endAction('shelf','book','纪念册')}</div></section>`
}
function groupFinale(){
 return `<section class="cinema grand" data-a="unveil"><img class="vista" src="${bg('bg72b')}" alt=""><div class="caesura"></div>
  <div class="panels">${[5,4,2,1,3,6,7].map((i,k)=>`<div class="pane panel${i}" style="--idx:${k};--wash:${letters[i][7]};background-image:url('${bg(letters[i][1])}')">${portrait(i)}</div>`).join('')}</div>
  ${skySnow(92)}<div class="giltFrame"></div>${endTools()}
  <div class="finBrand">${quill}<span>UNDER THE INNOCENT SKY</span></div>
  <div class="grandText"><div class="finOver">ALL ROUTES CLEAR</div><h1>同一片天空下</h1><p>七封信，都寄到了。</p></div>
  <div class="finKeys">${endAction('thankYou','mail','拆开最后一封信','primary')}${endAction('fullShelf','book','通关纪念册')}</div></section>`
}
function lastLetter(){
 return `<section class="letterScene thanks"><img class="paperBackdrop" src="${bg('bg72a')}" alt=""><div class="shade"></div>${skySnow(55)}
  <div class="farewell"><div class="folds"></div>${quill}<em>Under the innocent sky.</em>
   <h1>致读完这些故事的你</h1><p>还记得第一次走过柳木原的街角吗？<br>那时候，谁也不知道下一条路会通向哪里。</p>
   <p>后来，站前的钟、书店的灯、冬夜里的车铃，<br>都有了一个会让你想起的名字。</p>
   <p>谢谢你，愿意一次又一次回到这里。</p><div class="fromCity">十二月，寄自柳木原。</div>
   <div class="sevenStamps">${people.map(i=>heroTag(i)).join('')}</div>${pmark('7 / 7','YANAGIHARA','ALL CLEAR')}</div>
  <div class="cardActions">${endAction('repeatAll','loop','重看终幕')}${endAction('fullShelf','book','收进纪念册','primary')}${endAction('endExit','home','返回标题')}</div></section>`
}

function shelfView(){
 const seen=kept();if(!seen.includes(shelfPick))shelfPick=seen[0];
 const i=shelfPick;
 const row=n=>B('pickLetter:'+n,seen.includes(n)?sealFor(n)+'<b>'+cast[n][0]+'</b><i>№ '+num(n)+'</i>':icon('mail')+'<b>尚未收到</b><i>№ '+num(n)+'</i>','shelfLine '+(i===n?'on':''),'',seen.includes(n)?'':'disabled');
 return section('通关纪念册','Letters',`<div class="leftShelf">${memPhoto(i)}<div class="belowPhoto">${littleMark(storySource(i))}<h2>${cast[i][0]}</h2></div><p>${letters[i][3]}${letters[i][4]}</p></div>
  <div class="rightShelf">${capLine('个人线回信　·　'+seen.length+' / 7')}${[1,2,3,4,5,6,7].map(row).join('')}</div>`,
  `<div class="flex">${albumComplete?action('repeatAll','star','全通纪念','soft'):note('收齐七封回信后，可以拆开最后一封信。','mail')}</div><div class="flex">${action('rewatch','loop','重看结尾')}${action('lookLetter','mail','阅读回信','red')}</div>`,'','letterShelf')
}
function unlockView(){
 const i=hero,extras=pages[i].sections.map((s,p)=>[s,p]).filter(([s,p])=>p&&s.kind==='extra');
 const rows=extras.map(([section,p])=>B('follow:'+i+':'+p,littleMark(sourceOfPart(i,p))+'<span>'+esc(section.label)+'</span>'+icon('right'),'bonusLine')).join('');
 const memento=extras.length>1?'':`<div class="memento" style="--inked:${letters[i][7]}">
   <div><small>№ ${num(i)}　 /　${letters[i][8]}</small><p>${letters[i][3]}<br>${letters[i][4]}</p></div>
   ${littleMark(storySource(i),'mementoMark')}</div>`;
 const add=B('memGallery:'+i,icon('gallery')+'<span>鉴赏模式　·　'+cast[i][0]+'</span>'+icon('right'),'bonusLine mediaUnlock');
 return `<section class="letterScene unlockSheet">${endBackdrop(i)}
  <div class="parcel paper"><div class="parcelLeft"><img src="${bg(letters[i][1])}" alt="">${portrait(i)}
   <div class="parcelCap"><em>Good End</em><h1>${cast[i][0]}</h1></div></div>
  <div class="incoming"><div class="parcelHead">${quill}<h1>${extras.length?'新的来信':'通关纪念'}</h1></div><p>${shortName[i]}的回信已收进纪念册。${albumComplete?'七封回信已经收齐。':''}</p>
   ${memento}<div class="parcelList">${rows}${add}</div>
   <div class="parcelBar">${action('endExit','home','返回标题')}${albumComplete?action('repeatAll','star','七线全通纪念','red'):action('shelf','book','纪念册','red')}</div>
  </div></div></section>`
}
function newEntryView(){
 const item=delivered, {r,s,title,desc,btn}=item,k=s===0?keyFor(r):sourceOfPart(r,s);
 return `<section class="letterScene newMail">${endBackdrop(hero)}
 <div class="parcelNotice paper"><div class="notificationHead">${quill}${title}<em>New arrival</em></div>
 <div class="airInside"><div class="ribbonMark">${littleMark(k)}</div><div><span>${desc}</span><h2>${item.post?'幕间～从前在奈落～':s===0&&r!==8?cast[r][0]+'线':esc(pages[r].sections[s].label)}</h2></div></div>
 <div class="pfoot">${action('endExit','home','返回标题')}${action('follow:'+r+':'+s,'map',btn,'red')}</div></div></section>`
}
const mailItems={
 routeNew:{r:6,s:0,title:'新路线已开放',desc:'可在流程图中查看个人线入口',btn:'定位起点'},
 afterNew:{r:1,s:1,title:'后日谈已开放',desc:'渡来明日香　·　后日谈',btn:'查看篇章'},
 preNew:{r:8,s:0,title:'前奏诗已开放',desc:'额外剧情　·　前奏诗',btn:'查看篇章'},
 npNew:{r:1,s:4,title:'新短篇已开放',desc:'渡来明日香　·　NavelPlus',btn:'查看篇章'},
 appendix:{r:4,s:2,title:'新篇目已开放',desc:'凤鸣　·　后日谈',btn:'查看篇章'}
};
let delivered=mailItems.afterNew;
function openSection(r,p,at=0){
 const s=pages[r].sections[p]; if(!s?.nodes[at])return;
 // 原型只设置目录中的浏览位置。不会更改游戏存档。
 cleared=true;expanded=false;route=r;part=p;
 if(page!=='flow'){go('flow')}else{closeModal();showPage(false,at)}
 centerNode(at);saveCam();
 $('[data-node="'+at+'"]')?.closest('.stop')?.classList.add('landed')
}
function showEnd(type,i=hero,history=false){
 finale=type;hero=i;shelfPick=i;openedFromShelf=false;go('end',history)
}
function endCommand(a,k,v){
 const i=+k;
 switch(a){
 case 'unveil':if($('.cinema')?.classList.contains('quiet'))$('.cinema').classList.remove('quiet');else if(page==='grand')run('thankYou');else if(finale==='good')run('openLetter');break;
 case 'still':$('.cinema').classList.toggle('quiet');break;
 case 'repeatEnd':showPage();break;
 case 'endAgain':if(historyPages.at(-1)==='end')back();else showEnd('good',hero,true);break;
 case 'endExit':jump('title');break;
 case 'endLoad':fromTitle=false;go('load');break;
 case 'lastChoice':openSection(8,9,16);branchPanel(16);break;
 case 'openLetter':openedFromShelf=false;go('letter');break;
 case 'turnLetter':go(page==='letter'?'photoCard':'letter',false);break;
 case 'benefits':go('benefits');break;
 case 'fullShelf':albumComplete=true;go('shelf');break;
 case 'shelf':shelfPick=hero;if(historyPages.at(-1)==='shelf')back();else go('shelf');break;
 case 'pickLetter':shelfPick=i;showPage();break;
 case 'rewatch':showEnd('good',shelfPick,true);break;
 case 'lookLetter':openedFromShelf=true;hero=shelfPick;go('letter');break;
 case 'repeatAll':albumComplete=true;if(historyPages.at(-1)==='grand')back();else go('grand');break;
 case 'thankYou':albumComplete=true;go('thanks');break;
 case 'follow':{
  if(page==='newMail'&&delivered.post){openSection(1,0,pages[1].sections[0].nodes.findIndex(n=>n[0]==='OT:s03_24.sob'));break}
  let p=+v;const at=p===0?pages[i].sections[p].nodes.findIndex(n=>n[0]===entryIds[pages[i].id]):0;
  openSection(i,p,Math.max(0,at));break}
 case 'memGallery':galleryMode=0;filter=i;favoriteArt=false;galleryPage=0;go('gallery');break;
 case 'endIndex':if(finale==='normal')openSection(0,0,170);else openSection(8,9,finale==='bad'?18:19);break;
 default:return false
 }return true
}

