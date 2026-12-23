let galleryMode=0,galleryPage=0,artIndex=0,variant=0,favoriteArt=false,artHidden=false,artScale=1,track=0,playing=false,loopMode=0,musicFilter=false,watching=false,shotMode=0,shotStyle=0;
const collections=[
 [1,'寄往冬日','asu06'],[4,'怀中的小猫','nar10a','nar10','nar10b'],[3,'灯火阑珊','hiy10','hiy10a'],
 [6,'小小画家','kob61'],[2,'给你的礼物','miy06','miy06a'],[8,'十二月的街道','bg13a','bg13','bg13b'],
 [5,'午休时分','ai_33','ai_33a','ai_33b'],[7,'午后小憩','mis51'],[1,'未解锁','asu06',null],
 [8,'车站前','bg14','bg14a','bg14b'],[8,'教室','bg41','bg41a'],[8,'街角咖啡店','bg47','bg47b'],[8,'格雷塔迦露德','bg63'],[8,'放学后','bg45','bg45c'],[8,'旅途','bg72','bg72a'],[8,'归途','bg05','bg05b'],[8,'十字路口','bg01','bg01b'],[8,'入夜','bg13b'],
 [9,'切入图 01','cin001'],[9,'切入图 02','cin002'],[9,'切入图 03','cin003'],[9,'切入图 04','cin004'],[10,'天空','ef10'],[10,'街头','bg14c']
];
const memories=collections.slice(0,9).filter(a=>a[0]!==8).concat([[10,'初次相遇','bg41'],[10,'在车站等你','bg14b'],[10,'再会','bg47']]);
const favoriteSet=()=>artStars[+cleared],artStars=[new Set(['asu06','miy06']),new Set()],songStars=new Set([0,1,3]);
const artItems=()=>galleryMode===1?memories:collections;
const artLocked=a=>!cleared&&a.at(-1)===null;
const albumList=()=>artItems().filter(a=>(!filter||filter===a[0])&&(!favoriteArt||favoriteSet().has(a[2])&&!artLocked(a)));
const albumCaption=a=>a.at(-1)===null?'冬日的约定':a[1];
const tabnames=['CG 鉴赏','场景回想','音乐','影片','语音收藏'];
function artNav(){
 const ls=[0,...people,...(galleryMode===1?[10]:[8,9,10])];
 return `<div class="albumFilter"><div class="ruler"><span>筛选</span></div><nav class="railList">${ls.map(i=>B('filter:'+i,i>0&&i<8?avatar(i)+cast[i][0]:icon(({0:'grid',8:'gallery',9:'film',10:'mail'})[i])+({0:'全部',8:'背景',9:'切入图',10:'共通与其他'})[i],i===filter?'on':'')).join('')}</nav></div>`
}
const artCard=(a,i)=>{
 const locked=artLocked(a),act=galleryMode===1?'recall:':'art:',star=favoriteSet().has(a[2]);
 return B(act+i,locked?`<div class="sealed">${icon('lock')}<em>未解锁</em></div>`:`<div class="artCrop"><img alt="" src="${artURL(a[2])}">${galleryMode===1?icon('start'):''}</div><div class="caption"><i>${num(artItems().indexOf(a)+1)}</i>${esc(albumCaption(a))}${star?icon('heart'):''}<small>${a.length>3&&a.at(-1)!==null?'× '+(a.length-2):''}</small></div>`,'artTile',locked?'未解锁':albumCaption(a),locked?'disabled':'')
}
function galleryView(){
 const list=albumList(),max=Math.ceil(list.length/9)||1;
 galleryPage=clamp(galleryPage,0,max-1);
 if(galleryMode>=2)return mediaView();
 const tiles=list.slice(galleryPage*9,galleryPage*9+9).map((a,i)=>artCard(a,galleryPage*9+i)).join('');
 const body=`<div class="albumGrid">${tiles||'<div class="emptyLetter">'+icon('heart')+'这里还没有收藏</div>'}</div>${artNav()}`;
 const foot=`<div class="flex">${B('starFilter',icon('heart')+'只看收藏','flex starFilter '+(favoriteArt?'loved':''))}<span class="tally">${list.filter(a=>!artLocked(a)).length} / ${list.length}</span></div>${pager('galPage',galleryPage,max)}${note(galleryMode?'选择场景开始回想':'滚轮翻页　·　点击查看原图','gallery')}`;
 return section('鉴赏模式','Gallery',body,foot,tabs('galleryMode',tabnames,galleryMode,'albumTabs'),'album')
}
function fullArt(){
 let list=albumList(),a=list[artIndex],variants=a.slice(2).filter(Boolean),url=artURL(variants[variant]),star=favoriteSet().has(a[2]);
 return `<section class="artViewer ${artHidden?'conceal':''}"><div id="artCanvas"><img src="${url}" alt="${albumCaption(a)}" style="width:${100*artScale}%;height:${100*artScale}%"></div><header><b>${albumCaption(a)}</b><small>${num(artIndex+1)}　/　${num(list.length)}</small><span class="grow"></span>${I('loveArt','heart','收藏原图',star?'loved':'')}${I('artHide','hide','隐藏界面')}${I('back','close','返回相册')}</header>${I('flipArt:-1','left','上一张','artPrev')}${I('flipArt:1','right','下一张','artNext')}<footer>${I('artZoom:-1','minus','缩小')}${B('artZoom:0',Math.round(100*artScale)+'%','artScale')}${I('artZoom:1','plus','放大')}<div class="grow"></div>${I('variant:-1','left','上一差分','',variants.length===1?'disabled':'')}差分　${num(variant+1)} / ${num(variants.length)}${I('variant:1','right','下一差分','',variants.length===1?'disabled':'')}</footer></section>`
}
function mediaView(){
 const mode=galleryMode;
 let body='',foot='';
 if(mode===2){
 const subset=tracks.map((a,i)=>[i,...a]).filter(r=>!musicFilter||songStars.has(r[0]));
 const duration=s=>num(Math.floor(s/60))+':'+num(s%60);
 body=`<div class="recordPage"><div class="record ${playing?'spins':''}"><div style="background-image:url('${bg('bg13b')}')"></div></div><em>Oretachi ni Tsubasa wa Nai</em><h3>${esc(tracks[track][0])}</h3>
 <div class="playerTime">00:00<input aria-label="播放进度" type="range" value="0">${duration(tracks[track][1])}</div>
 <div class="playerBtns">${I('loop','loop',['顺序播放','单曲循环','列表循环'][loopMode],loopMode?'redink':'')}${I('track:-1','prev','上一曲')}${I('playing',playing?'pause':'start',playing?'暂停':'播放','bigPlay')}${I('track:1','next','下一曲')}${I('songStar','heart','收藏曲目',songStars.has(track)?'loved':'')}</div></div><div class="soundList"><div class="flex spread">${tabs('songFilter',['全部曲目','我的收藏'],+musicFilter)}<small>${subset.length} Tracks</small></div><div class="scrollSongs">${subset.map(([i,title,sec])=>B('song:'+i,'<i>'+num(i+1)+'</i><span>'+esc(title)+'</span><small>'+duration(sec)+'</small>'+icon(i===track&&playing?'pause':'start'),i===track?'playing':'' )).join('')}</div></div>`;
 foot=note('选择曲目　·　再次点击可切换播放状态','music')+B('loop',icon('loop')+['顺序播放','单曲循环','列表循环'][loopMode],'flex textLink')
 }else if(mode===3){
 const films=[['本篇 · Opening','ef10'],['本篇 · 第二片头','bg13b'],['前奏诗 · Opening','bg41'],['后日谈 · Opening','bg47'],['片尾曲 · 明日香','asu06'],['片尾曲 · 鸣','nar10a']];
 body='<div class="movies">'+films.map(([label,key],i)=>B('film:'+i,`<img src="${bg(key)}"><span>${icon(i>3&&!cleared?'lock':'start')}${label}</span>`,'movie',label,i>3&&!cleared?'disabled':'')).join('')+'</div>';
 foot=note('通关相应剧情后解锁影片','film')+B('domain',currentMode()+icon('swap'),'modeKey')
 }else{
 body=speechList(true);foot=note('从台词日志或正文收藏喜欢的声音。','heart')+action('listen:all','start','连续播放')
 }
 return section('鉴赏模式','Gallery',body,foot,tabs('galleryMode',tabnames,galleryMode,'albumTabs'),'album media')
}
function captureView(){
 const body=`<div class="shotPreview">${shotPreview()}</div><div class="capturePrefs">${capLine('画面内容')}<nav class="railList">${['完整画面','保留对白','纯净画面'].map((k,i)=>B('shotMode:'+i,icon(shotMode===i?'check':'gallery')+k,shotMode===i?'on':'')).join('')}</nav>${capLine('截图风格')}<nav class="railList">${['无效果','航空明信片','梗图'].map((k,i)=>B('shotStyle:'+i,icon(shotStyle===i?'check':'camera')+k,shotStyle===i?'on':'','',i===2?'disabled':'' )).join('')}</nav>${pmark()}</div>`;
 return section('截图','Snapshot',body,note('保存至 Windows 默认图片文件夹　·　PNG','camera')+'<div class="flex">'+action('shotZoom','full','预览')+action('export','camera','截图','red')+'</div>','','capture')
}
function shotPreview(){
 return `<div class="snap ${shotStyle?'airShot':''}"><div class="snapIn">${scenePhoto(slotSamples[0])}${shotMode===0?'<span class="shotChap">01　／　橱窗里的雪</span>':''}${shotMode!==2?'<div class="shotText"><b>渡来明日香</b>「'+slotSamples[0][3]+'」'+(shotMode===0?'<small>历史　　自动　　快进　　存档　　读档　　流程图　　设置　　隐藏　　标题</small>':'')+'</div>':''}</div>${shotStyle?'<em>十二月，寄自柳木原。</em>'+pmark():''}</div>`
}
function archiveAct(a,k){
 const i=+k;
 switch(a){
 case 'filter':filter=i;galleryPage=0;break;
 case 'galleryMode':galleryMode=i;filter=0;galleryPage=0;favoriteArt=false;break;
 case 'starFilter':favoriteArt=!favoriteArt;galleryPage=0;break;
 case 'galPage':galleryPage=i;break;
 case 'art':artIndex=i;variant=0;artHidden=false;artScale=1;go('viewer',false);return true;
 case 'loveArt':{const list=albumList(),key=list[artIndex][2],s=favoriteSet();if(s.has(key))s.delete(key);else s.add(key);
 if(!albumList().length){go('gallery',false);return true}artIndex=Math.min(artIndex,albumList().length-1);if(favoriteArt)variant=0;break}
 case 'variant':{let len=albumList()[artIndex].slice(2).filter(Boolean).length;variant=(variant+i+len)%len;break}
 case 'flipArt':{const ar=albumList();do{artIndex=(artIndex+i+ar.length)%ar.length}while(artLocked(ar[artIndex]));variant=0;artScale=1;break}
 case 'artZoom':{const next=i===0?1:clamp(artScale+i*.25,1,4),el=$('#artCanvas'),w=$('img',el),x=(el.scrollLeft+640)*next/artScale-640,y=(el.scrollTop+480)*next/artScale-480;artScale=next;w.style.width=w.style.height=next*100+'%';el.scrollTo(x,y);$('.artScale').textContent=Math.round(next*100)+'%';return true}
 case 'artHide':artHidden=!artHidden;$('.artViewer').classList.toggle('conceal',artHidden);return true;
 case 'recall':artIndex=i;ask('开始场景回想？',albumCaption(albumList()[i])+'<br>回想结束后返回本页。','开始回想',()=>{storyHidden=false;go('replay',false)});return true;
 case 'songFilter':musicFilter=!!i;break;
 case 'songStar':if(songStars.has(track))songStars.delete(track);else songStars.add(track);break;
 case 'loop':loopMode=(loopMode+1)%3;break;
 case 'song':if(track===i)playing=!playing;else{track=i;playing=true}break;
 case 'track':track=(track+i+tracks.length)%tracks.length;break;
 case 'playing':playing=!playing;break;
 case 'film':openModal('film','<div class="filmScreen"><div style="background-image:url('+bg(['ef10','bg13b','bg41','bg47','asu06','nar10a'][i])+')">'+I('moviePlay','start','播放影片')+'</div><footer>'+I('close','back','返回')+'<span>00:00</span><input type="range" aria-label="影片进度" value="0">'+I('moviePlay','sound','音量')+I('full','full','全屏')+'</footer></div>','filmVeil');return true;
 case 'moviePlay':mockNotice('影片控制');return true;
 case 'shotMode':shotMode=i;break;
 case 'shotStyle':shotStyle=i;break;
 case 'shotZoom':openModal('shot','<div class="enlarged">'+shotPreview()+I('close','close','返回截图')+'</div>');return true;
 case 'export':mockNotice('截图完成提示');return true;
 default:return false
 }
 const top=$('.scrollSongs')?.scrollTop;showPage();if($('.scrollSongs')){if(a==='track')$('.scrollSongs .playing')?.scrollIntoView({block:'nearest'});else if(a!=='songFilter')$('.scrollSongs').scrollTop=top||0}return true
}

