'use strict';
const finArt38=['','asu21b','miy14','hiy26','nar26a','ai_39','kob28a','mis79'];
const films38=['','Asuka','Miyako','Hiyoko','Naru','Ai','Kobato','Misaki'].map((f,j)=>j===3?'../../资源组/片尾/_src/psv_ed/ed_hiyoko.mp4':'file:///X:/超分视频/最终版/ED_'+f+'_中日双语歌词字幕.mp4');
const artSrc38=n=>n.startsWith('cin')?base+'CG背景/'+n+'.png':bg(n);
let albumTab=0,albumPage=0,onlyLikes=false,role38=0,artAt38=0,variant38=0,magnify38=1,track38=0,loop38=0,song38=null,clip38=null,ending38=1,watch38=false,finalRoute38=false,albumHero38=1;
const genres38=['CG 鉴赏','场景回想','音乐','影片','语音收藏','结局鉴赏'];
const time38=n=>isFinite(n)?num(Math.floor(n/60))+':'+num(Math.floor(n%60)):'--:--';
const storeArt38=()=>albumTab===1?recall38:works38;
const sealed38=a=>a.at(-1)===null&&choice==='我的进度';
const favArt38=i=>user38().pics.has(albumTab*100+i);
const visibleArt38=()=>storeArt38().map((a,i)=>i).filter(i=>(!role38||storeArt38()[i][0]===role38)&&(!onlyLikes||favArt38(i)&&!sealed38(storeArt38()[i])));
function albumHead38(){
 return head38('鉴赏模式','Gallery')+group38('鉴赏分类',genres38.map((s,j)=>tab38('genre:'+j,s,j===albumTab)),'brush38 albumNav')
}
const none38=t=>'<div class="none38">'+icon('heart')+t+'</div>';
function drawAlbum38(){
 const indices=visibleArt38(),list=storeArt38(),total=Math.max(1,Math.ceil(indices.length/9));
 albumPage=clamp(albumPage,0,total-1);
 const tiles=indices.slice(albumPage*9,albumPage*9+9).map(i=>{
  const a=list[i],seal=sealed38(a),count=a.slice(2).filter(Boolean).length;
  return '<div class="piece38">'+B('viewArt:'+i,(seal?'<div class="veil38">'+icon('lock')+'</div>':'<img draggable="false" alt="" src="'+artSrc38(a[2])+'">')+'<span><i>'+num(i+1)+'</i>'+(seal?'未解锁':a[1])+(count>1?' <small> × '+count+'</small>':'')+'</span>','tile38',seal?'尚未解锁':a[1],seal?'disabled':'')+(seal?'':I('heartArt:'+i,'heart',favArt38(i)?'取消收藏':'收藏',favArt38(i)?'liked':''))+'</div>'
 }).join('');
 const rail=[0,...people,...(albumTab===1?[10]:[8,9,10])].map(j=>B('filter38:'+j,(j>0&&j<8?castArt38(j)+cast[j][0]:icon(j===0?'grid':j===8?'gallery':j===9?'film':'book')+({0:'全部',8:'背景',9:'切入图',10:'共通与其他'})[j]),role38===j?'chosen':'')).join('');
 const foot=foot38(btn('only38','heart',onlyLikes?'查看全部':'只看收藏',onlyLikes?'liked':'')+'<small>已开放　'+indices.filter(i=>!sealed38(list[i])).length+' / '+indices.length+'</small>',hint38('滚轮翻页，点击画面'+(albumTab?'进入回想':'查看原图')),group38('翻页',[I('albumPage:-1','left','上一页','',albumPage?'':'disabled'),num(albumPage+1)+' / '+num(total),I('albumPage:1','right','下一页','',albumPage+1<total?'':'disabled')],'numbers38'));
 paint38(albumHead38()+'<div class="artGrid">'+(tiles||none38('没有符合条件的画面'))+'</div><nav class="route38 galleryRail">'+rail+'</nav>'+foot)
}

// 原图与操作层分离。缩放、移动、切换显示和收藏均不重新装载图片。
const line40={
 back:'M20 12H4m7-7-7 7 7 7',
 less:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5M7.5 10.5h6',
 more:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5M7.5 10.5h6m-3-3v6',
 fill:'M8 3.75H3.75V8M16 3.75h4.25V8M3.75 16v4.25H8m8 0h4.25V16',
 shrink:'M3 8.5h5.5V3m7 0v5.5H21M8.5 21v-5.5H3m18 0h-5.5V21',
 fav:'M12 20.5C9.8 18.8 2.7 14.2 2.7 8.8a5.2 5.2 0 0 1 9.3-3.1 5.2 5.2 0 0 1 9.3 3.1c0 5.4-7.1 10-9.3 11.7Z',
 clean:'M3 3l18 18M8.4 5.9a10.9 10.9 0 0 1 3.6-.6c4.9 0 8.5 4.2 10 6.7a19 19 0 0 1-3.2 3.8M15.5 18.1a10 10 0 0 1-3.5.6C7.2 18.7 3.6 14.5 2 12a17 17 0 0 1 3.2-3.8M9.5 9.5a3.5 3.5 0 0 0 5 5',
 prev:'M14.75 5.5 8.25 12l6.5 6.5',next:'m9.25 5.5 6.5 6.5-6.5 6.5'
};
const glyph40=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+line40[k]+'"/></svg>';
const tool40=(action,k,name,extra='')=>B(action,glyph40(k),'key40 '+extra,'','aria-label="'+esc(name)+'"');
function drawViewer38(){
 const a=storeArt38()[artAt38],sources=a.slice(2).filter(Boolean);
 const stepper=sources.length>1?'<div class="step40">'+tool40('diff38:-1','prev','上一差分')+'<output id="step40" aria-live="polite"></output>'+tool40('diff38:1','next','下一差分')+'</div><i></i>':'';
 paint38(`<section class="viewer40" aria-label="${esc(a[1])}">
  <img id="full38" alt="${esc(a[1])}" draggable="false">
  <div class="tools40">
   <header>${tool40('back','back','返回鉴赏','return40')}<h2>${esc(a[1])}</h2></header>
   <nav aria-label="看图工具">${stepper}
    <div>${tool40('magnify:-1','less','缩小')}${B('magnify:0','100%','key40 scale40','','aria-label="恢复原始视野"')}${tool40('magnify:1','more','放大')}</div>
    <i></i><div>${tool40('heartArt:'+artAt38,'fav','收藏','save40')}${tool40('refFull','fill','全屏','screen40')}${tool40('showArt','clean','隐藏工具栏')}</div>
   </nav>
  </div>
 </section>`,'imagePage40');
 const root=$('.viewer40'),img=$('#full38'),tools=$('.tools40'),pct=$('.scale40'),heart=$('.save40'),screen=$('.screen40');
 let x=0,y=0,pan=null,shown=true;
 const syncHeart=()=>{
  const liked=favArt38(artAt38);
  heart.setAttribute('aria-label',liked?'取消收藏':'收藏');
  heart.setAttribute('aria-pressed',String(liked))
 };
 const syncScreen=()=>{
  screen.setAttribute('aria-label',document.fullscreenElement?'退出全屏':'全屏');
  screen.innerHTML=glyph40(document.fullscreenElement?'shrink':'fill')
 };
 function update(){
  const iw=img.naturalWidth||1440,ih=img.naturalHeight||1080;
  const ratio=Math.min(1440/iw,1080/ih)*magnify38;
  const dx=Math.max(0,(iw*ratio-1440)/2),dy=Math.max(0,(ih*ratio-1080)/2);
  x=clamp(x,-dx,dx);y=clamp(y,-dy,dy);
  img.style.transform='translate('+x+'px,'+y+'px) scale('+magnify38+')';
  img.style.cursor=magnify38>1?'grab':'default';
  pct.textContent=Math.round(magnify38*100)+'%';
  $('[data-a="magnify:-1"]',tools).disabled=magnify38<=1;
  $('[data-a="magnify:1"]',tools).disabled=magnify38>=4
 }
 function pick(){
  img.src=artSrc38(sources[variant38]);
  if(sources.length>1)$('#step40').innerHTML='<b>'+num(variant38+1)+'</b><span>/</span>'+num(sources.length);
  update()
 }
 function zoom(step,dx=0,dy=0){
  const old=magnify38;
  magnify38=step?clamp(old+step*.25,1,4):1;
  const k=magnify38/old;x=dx-(dx-x)*k;y=dy-(dy-y)*k;
  update()
 }
 function toggle(){
  shown=!shown;tools.inert=!shown;
  root.classList.toggle('clear40',!shown);tools.setAttribute('aria-hidden',String(!shown))
 }
 function turn(direction){
  if(sources.length<2)return;
  variant38=(variant38+direction+sources.length)%sources.length;pick()
 }
 calls.diff38=i=>turn(+i);
 calls.magnify=i=>zoom(+i);
 calls.showArt=toggle;
 img.onload=update;img.onerror=()=>{if(img.isConnected)problem38('galleryFail')};
 img.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary)return;
  pan={px:e.clientX,py:e.clientY,x,y,moved:false};img.setPointerCapture(e.pointerId)
 };
 img.onpointermove=e=>{
  if(!pan)return;
  const dx=(e.clientX-pan.px)/scale(),dy=(e.clientY-pan.py)/scale();
  if(!pan.moved&&Math.hypot(dx,dy)<5)return;
  pan.moved=true;x=pan.x+dx;y=pan.y+dy;update();if(magnify38>1)img.style.cursor='grabbing'
 };
 img.onpointerup=e=>{if(!pan)return;const tap=!pan.moved;pan=null;update();if(tap)toggle()};
 img.onpointercancel=img.onlostpointercapture=()=>{pan=null;update()};
 img.onwheel=e=>{
  e.preventDefault();if(!e.deltaY)return;
  const b=root.getBoundingClientRect();
  zoom(-Math.sign(e.deltaY),(e.clientX-b.left-b.width/2)/scale(),(e.clientY-b.top-b.height/2)/scale())
 };
 syncHeart();syncScreen();pick();
 document.addEventListener('fullscreenchange',syncScreen);
 onLeave=()=>{document.removeEventListener('fullscreenchange',syncScreen);img.onload=img.onerror=null;delete calls.diff38;delete calls.magnify;delete calls.showArt};
 root.syncHeart=syncHeart
}
function tune38(){if(song38)song38.volume=channelLevel('背景音乐');if(clip38)clip38.volume=channelLevel('影片音量')}
function halt38(){for(const a of [song38,clip38]){if(!a)continue;a.onended=a.onerror=a.ontimeupdate=null;a.pause();a.removeAttribute('src');a.load()}song38=clip38=null;stopVoice38()}
const songIndices38=()=>tracks.map((s,j)=>j).filter(j=>!onlyLikes||user38().songs.has(j));
function syncSong38(){
 if(!song38||!$('#seek38'))return;
 $('#seek38').value=1000*song38.currentTime/(song38.duration||1);$('#now38').textContent=time38(song38.currentTime);
 $('#total38').textContent=time38(song38.duration||tracks[track38][1]);
 const b=$('[data-a=playMusic]');b.innerHTML=icon(song38.paused?'play':'pause');b.title=song38.paused?'播放':'暂停';b.setAttribute('aria-label',b.title);
 $('.disc38')?.classList.toggle('spinning',!song38.paused)
}
function playSong38(i){
 halt38();track38=i;const src=bgm38[i];if(!src)return problem38('galleryFail');
 const a=song38=new Audio('../../资源组/BGM统一/'+src);
 a.ontimeupdate=a.onloadedmetadata=a.onpause=a.onplaying=()=>{if(a===song38)syncSong38()};
 a.onended=()=>{if(a!==song38)return;const songs=songIndices38(),ix=songs.indexOf(i);if(loop38===1)return playSong38(i);if(ix+1<songs.length||loop38===2)calls.nextTrack(1);else syncSong38()};
 tune38();drawSongs38();a.play().catch(()=>{if(song38===a)problem38('galleryFail')})
}
function drawSongs38(){
 const songs=songIndices38(),u=user38();if(songs.length&&!songs.includes(track38)){halt38();track38=songs[0]}
 const list=songs.map(j=>'<div class="track38 '+(j===track38?'selected':'')+'">'+B('track38:'+j,'<i>'+num(j+1)+'</i><span>'+esc(tracks[j][0])+'</span><small>'+time38(tracks[j][1])+'</small>')+I('favSong:'+j,'heart',u.songs.has(j)?'取消收藏':'收藏歌曲',u.songs.has(j)?'liked':'')+'</div>').join('');
 const player=`<div class="player38"><div class="disc38"></div><h2>${esc(tracks[track38][0])}</h2><div><span id="now38">00:00</span><input aria-label="播放进度" id="seek38" type="range" min="0" max="1000" value="0"><span id="total38">${time38(tracks[track38][1])}</span></div><div>${I('nextTrack:-1','left','上一曲')}${I('playMusic','play','播放','primary')}${I('nextTrack:1','right','下一曲')}</div></div>`;
 const foot=foot38(btn('only38','heart',onlyLikes?'全部曲目':'只看收藏')+'<small>'+songs.length+' 首</small>',btn('musicLoop','loop',['顺序播放','单曲循环','列表循环'][loop38])+btn('volume38','sound','播放音量'));
 paint38(albumHead38()+'<div class="body38 tunes38">'+(list?player+'<div class="playlist38">'+list+'</div>':none38('收藏列表为空'))+'</div>'+foot);
 if(!list){halt38();return}
 $('#seek38').oninput=e=>{if(song38&&isFinite(song38.duration))song38.currentTime=e.target.value/1000*song38.duration};
 $('.track38.selected')?.scrollIntoView({block:'nearest'});syncSong38()
}
function drawClips38(){
 const films=people.map(i=>B('clip:'+i,'<img alt="" src="'+bg(finArt38[i])+'"><span>'+icon('play')+cast[i][0]+'　ED</span>','movie38')).join('');
 paint38(albumHead38()+'<div class="body38 cine38">'+films+'</div>'+foot38(hint38('选择片尾曲播放。日和子使用 PSV 版片尾。'),btn('movieVolume','volume','影片音量')))
}
function drawVoices38(){
 const ls=user38().logs.filter(d=>user38().likes.has(d.uid)&&d.voice);
 const rows=ls.map(d=>'<article class="savedVoice" data-voice="'+d.uid+'">'+castArt38(1)+'<div><b>'+personName(d)+'</b><p>'+esc(d.text)+'</p></div>'+I('listen:'+d.uid,'play','重听语音')+I('unvoice:'+d.uid,'heart','取消收藏','liked')+'</article>').join('');
 paint38(albumHead38()+'<div class="body38">'+(rows||none38('还没有收藏带语音的台词'))+'</div>'+foot38(hint38('这里只显示带有语音的收藏。'),btn('open:logs:1','book','查看收藏台词')))
}
const unlocked38=i=>choice==='全通关进度'||user38().clears?.has(i)||[1,3,4].includes(i);
function drawShelf38(){
 if(!unlocked38(albumHero38))albumHero38=1;
 const nav=people.map(i=>B('finSelect:'+i,castArt38(i)+cast[i][0]+icon(unlocked38(i)?'right':'lock'),i===albumHero38?'chosen':'','',unlocked38(i)?'':'disabled')).join('');
 paint38(albumHead38()+'<div class="body38 shelf38"><div><img alt="" src="'+bg(finArt38[albumHero38])+'"><p>'+cast[albumHero38][0]+'　·　Good End</p></div><nav>'+nav+btn('all38','feather','七线全通','',people.every(unlocked38)?'':'disabled')+'</nav></div>'+foot38(hint38('播放 ED 后显示结尾定格。'),action38('watchEnd','play','重温结局')))
}
function repaintAlbum38(){[drawAlbum38,drawAlbum38,drawSongs38,drawClips38,drawVoices38,drawShelf38][albumTab]()}
handlers.album=i=>{if(i!==undefined){albumTab=+i;onlyLikes=false;role38=albumPage=0}repaintAlbum38();onLeave=halt38};
handlers.viewer=drawViewer38;
Object.assign(calls,{
 genre:i=>{halt38();handlers.album(+i)},filter38:i=>{role38=+i;albumPage=0;drawAlbum38()},
 only38:()=>{onlyLikes=!onlyLikes;albumPage=0;repaintAlbum38()},albumPage:i=>{albumPage+=+i;drawAlbum38()},
 heartArt:i=>{const id=albumTab*100+(+i),set=user38().pics;set.has(id)?set.delete(id):set.add(id);view38==='viewer'?$('.viewer40').syncHeart():drawAlbum38()},
 viewArt:i=>{artAt38=+i;const a=storeArt38()[i];if(sealed38(a))return;variant38=0;magnify38=1;
  if(!albumTab)goto38('viewer');else goto38('reader',{...dialog38(),image:a[2],actor:'',role:a[0]<8?a[0]:0,title:a[1],text:'—— '+a[1]+' ——',notes:[],recall:true})},


 track38:i=>playSong38(+i),playMusic:()=>{if(!song38)return playSong38(track38);if(song38.paused)song38.play().catch(()=>problem38('galleryFail'));else song38.pause()},
 nextTrack:n=>{const ls=songIndices38();if(ls.length)playSong38(ls[(ls.indexOf(track38)+ls.length+(+n))%ls.length])},
 musicLoop:()=>{loop38=(loop38+1)%3;drawSongs38()},favSong:i=>{const set=user38().songs;set.has(+i)?set.delete(+i):set.add(+i);drawSongs38()},
 volume38:()=>volumeBox38('背景音乐'),movieVolume:()=>volumeBox38('影片音量'),
 unvoice:i=>{user38().likes.delete(+i);stopVoice38();drawVoices38()},finSelect:i=>{albumHero38=+i;drawShelf38()},
 clip:i=>runED38(+i,'movie'),watchEnd:()=>runED38(albumHero38,'shelf'),all38:()=>goto38('all')
});
function volumeBox38(k){
 pop('volume',k,'<input id="vol38" aria-label="'+k+'" type="range" min="0" max="100" value="'+val(k)+'"><output>'+val(k)+'%</output>');
 $('#vol38').oninput=e=>{settings[k]=+e.target.value;$('.popBody output').textContent=val(k)+'%';tune38()}
}
hotkeys.viewer=e=>{
 const k=e.key;
 if(k==='ArrowLeft'||k==='ArrowRight')calls.diff38(k==='ArrowRight'?1:-1);
 else if(k===' '||k.toLowerCase()==='h')calls.showArt();
 else if(k==='+'||k==='=')calls.magnify(1);
 else if(k==='-')calls.magnify(-1);
 else if(k==='0')calls.magnify(0);
 else return false;
 return true
};
document.addEventListener('wheel',e=>{if(view38==='album'&&albumTab<2&&!panel&&e.deltaY&&performance.now()-(calls.last38||0)>220){calls.last38=performance.now();calls.albumPage(Math.sign(e.deltaY))}},{passive:true});
routes38.album='CG 可以按角色、类别和收藏筛选。点击放大后，滚轮缩放，拖动查看细节。音乐页可切换顺序播放、单曲循环和列表循环。结局鉴赏从片尾曲开始，按 S 跳过。';


// ED 与鉴赏影片由同一播放器管理。离页撤销旧片尾的回调。
function runED38(i,origin='story',still=false,last=false){
 gift38='';ending38=i;watch38=origin;finalRoute38=last;
 goto38(still?'still':'movie')
}
function endMovie38(){
 if(watch38==='movie')return back38();
 goto38('still',null,'replace');fx('finish')
}
handlers.movie=()=>{
 const id=ending38;
 paint38('<div class="film38"><video id="film38" aria-label="'+cast[id][0]+' ED" playsinline controls></video><div>'+btn('back','back','返回')+btn('skipED','skip',watch38==='movie'?'结束播放':'跳过片尾')+'</div></div>');
 const v=clip38=$('#film38');v.src=films38[id];tune38();onLeave=halt38;
 v.onended=()=>{if(v===clip38)endMovie38()};
 v.onerror=()=>{if(v===clip38)pop('miss','无法播放片尾','<p>没有找到可播放的片尾文件，请检查本机媒体路径或解码支持。</p>',btn('back','back','返回')+btn('retryClip','loop','重试')+(watch38==='movie'?'':action38('skipED','skip','跳过片尾')))};
 v.play().catch(e=>{if(e.name==='NotAllowedError'&&v===clip38)say('点击播放按钮开始片尾')})
};
const others38={normal:['bg75','Normal End','果然我们没有翅膀'],bad:['bg22c','Bad End','我的泪啊，传达给谁'],side:['bg19b','After Story','太好了哥哥']};
handlers.still=()=>{
 const pair=others38[ending38],pic=pair?pair[0]:finArt38[ending38];
 paint38(B('afterFin','<img src="'+bg(pic)+'" alt="'+(pair?pair[2]:cast[ending38][0])+'"><i></i><em>'+(pair?pair[1]:'~ Fin ~')+'</em>','plain38 still38','继续'),'stillPage')
};
function result38(){
 if(watch38==='shelf')return back38();
 if(others38[ending38])return goto38('result',null,'replace');
 const u=user38();(u.clears??=new Set()).add(ending38);
 if(finalRoute38||people.every(unlocked38)&&u.clears.size===7){people.forEach(i=>u.clears.add(i));goto38('all',null,'replace');fx('all')}
 else goto38('result',null,'replace')
}
const rewards38={routeNew:[6,0,'新路线已开放','羽田小鸠'],afterNew:[1,1,'后日谈已开放','渡来明日香'],preNew:[8,0,'前奏诗已开放','额外剧情'],npNew:[1,4,'特别短篇已开放','NavelPlus'],appendix:[4,2,'新篇目已开放','凤鸣 · 后日谈']};
let gift38='';
handlers.result=()=>{
 const other=others38[ending38],gift=rewards38[gift38],r=gift?gift[0]:other?0:ending38;
 const label=gift?gift[2]:other?other[1]:cast[r][0]+'线通关',caption=gift?gift[3]:other?other[2]:'已加入结局鉴赏';
 paint38(`<section class="award38">${gift?castArt38(r):'<img class="stillThumb" src="'+bg(other?other[0]:finArt38[r])+'" alt="">'}<h2>${label}</h2><p>${caption}</p><div>${btn('toTitle','home','标题画面')}${btn('open:album:5','gallery','结局鉴赏')}${action38(gift?'accept38':'open:map','map',gift?'查看篇章':'流程图')}</div></section>`)
};
handlers.all=()=>paint38(B('endFlight40','<div class="flight38">'+[26,36,29,45,23,31,28].map((w,i)=>'<svg width="'+w+'" height="30" viewBox="0 0 60 36" style="transform:translateY('+[40,18,29,-4,4,-22,-50][i]+'px)"><path d="M0 7Q16 5 30 20Q44 5 60 7Q40 11 30 30Q23 13 0 7" fill="currentColor"/></svg>').join('')+'</div><em>All Clear</em><strong>七 线 全 通</strong>','all38 plain38',trail.at(-1)?.v==='album'?'回到结局鉴赏':'返回标题'));

Object.assign(calls,{
 skipED:endMovie38,retryClip:()=>goto38('movie',null,'replace'),afterFin:result38,endFlight40:()=>trail.at(-1)?.v==='album'?back38():calls.toTitle(),
 accept38:()=>{const [r,s]=rewards38[gift38];(user38().unlocked??=new Set()).add(r+'/'+s);mapPoint38(r,s,r===6?entry38(6):0)}
});
hotkeys.movie=e=>{if(e.key.toLowerCase()==='s')endMovie38();else if(e.key===' '){if(clip38.paused)clip38.play().catch(()=>{});else clip38.pause()}else return false;return true};
hotkeys.still=e=>{if(e.key==='Enter')result38();else if(e.key.toLowerCase()==='r')handlers.still();else if(e.key==='End')$$('.still38 *').forEach(a=>a.getAnimations().forEach(an=>an.finish()));else return false;return true};
hotkeys.all=e=>{if(['Enter','Escape',' '].includes(e.key)){calls.endFlight40();return true}};
