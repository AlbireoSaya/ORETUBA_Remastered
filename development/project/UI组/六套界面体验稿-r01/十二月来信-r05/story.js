let storyHidden=false,readingMode='',logMode=0,logChunk=1,bookmarks=[new Set([1,5,8]),new Set([4,8])],lineCursor=8,chapterNo=0,logSearch='',logPerson=0,readHint=false;
const book=()=>bookmarks[+cleared];
const demoLines=[
 [0,'十二月的柳木原，连街角的邮筒都戴上了一顶白帽子。'],
 [1,'「鹰志君，能陪我绕一点路吗？」'],[-1,'「好啊。想去哪儿？」'],
 [1,'「先保密。等你看到就知道了。」'],[0,'她把手藏进围巾里，三两步走到我的前面。'],
 [1,'「其实，我一直想给未来的自己寄一封信。」'],[-1,'「写给明年吗？」'],
 [0,'她没有回答。橱窗里的灯忽然亮了起来。'],[1,'「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」']
];
const older=[[4,'「今天的风好大，差一点就把它吹走了。」'],[0,'顺着她指的方向，我看见一只摇摇晃晃的纸飞机。'],[3,'「书签还给你。书的话，可以再借我两天吗？」'],[-1,'「当然。」'],[6,'「哥哥，外面下雪了吗？」'],[0,'从车站到商店街，路上的积雪渐渐深了。']];
const speaker=id=>id===-1?'羽田鹰志':id===0?'旁白':cast[id][0];
const actionsStory=[['go:log','历史'],['auto','自动'],['skip','快进'],['storySave','存档'],['storyLoad','读档'],['go:flow','流程图'],['go:config','设置'],['hideText','隐藏'],['homeAsk','标题']];
function storyView(){
 const choice=page==='choice',replay=page==='replay',r=albumList()[artIndex]||collections[0],a=replay?[r[0]<8?r[0]:1,'「那一天的事，你还记得吗？」']:demoLines[lineCursor];
 const setting=val('对话框颜色'),panel=`<div class="dialogue tone${setting}" style="--alpha:${val('对话框不透明度')/100}">${a[0]&&val('姓名显示')?'<b data-a="voiceSettings" title="角色语音设置">'+speaker(a[0])+'</b>':''}<p style="font-size:${val('对话字号')}px;line-height:${val('对话字号')+val('行间距')}px;font-family:${['var(--ser)','SimSun','var(--ui)'][val('阅读字体')]}">${a[1]}</p>${rose}<div class="extraBtns">${I('listen:talk','sound','重听本句','',a[0]<=0?'disabled':'')}${I('bookmark:'+lineCursor,'heart','收藏本句',book().has(lineCursor)?'loved':'')}${val('对话注释')?I('annotate','info','注释'):''}</div><div class="tools">${actionsStory.map(([cmd,w])=>B(cmd,w,w===readingMode?'readOn':'')).join('')}</div></div>`;
 const scene=replay?'<img class="street" src="'+bg(r[2])+'" alt="">':'<img class="street" src="'+bg('bg13a')+'" alt=""><img class="girl" src="'+face('asu01')+'" alt="渡来明日香">';
 const nav=`<div class="storyTop">${replay?B('back',icon('back')+'退出回想','flex'):I('reached:-1','left','上一个已达选项')+I('reached:1','right','下一个已达选项')}${I('quickMenu','menu','快捷菜单')}</div>`;
 let opts=choice?choiceList(count):'';
 const recommendation=guide?guide%count:-1;
 if(choice&&guide&&readHint)opts=opts.replace('data-a="mark:'+recommendation+'"','data-a="mark:'+recommendation+'" data-recommend="◆ 推荐"');
 return `<section class="read" data-a="bodyClick">${scene}${storyHidden?'':'<div class="wash"></div><div class="chap"><i></i>'+(replay?'场景回想　／　'+albumCaption(r):'01　／　橱窗里的雪')+'</div>'+nav+panel+opts+(readingMode?'<div class="readingMode">'+icon(readingMode==='自动'?'auto':'skip')+readingMode+'中</div>':'')}</section>`
}
function quickMenu(){
 const cmds=[['go:log','log','台词日志'],['go:flow','map','流程图'],['go:config','settings','系统设置'],['go:capture','camera','截图'],['storySave','save','存档'],['storyLoad','load','读档'],['qsave','save','快速存档'],['qload','load','快速读档']];
 openModal('side',`<div class="sideSheet"><div class="phead">${quill}<b>快捷菜单</b>${I('close','close','收起菜单')}</div>${cmds.map(([a,i,t],k)=>B(a,icon(i)+'<span>'+t+'</span><i>'+(['L','M','C','P','F5','F6','F7','F8'][k])+'</i>')).join('')}<div class="ruler"><span>PAR AVION</span></div>${B('homeAsk',icon('home')+'回到标题')}${B('quit',icon('exit')+'退出游戏','redink')}</div>`,'sideMask')
}
function speechList(favs=false){
 const list=(favs||logMode===1?[...older,...demoLines].map((a,i)=>[...a,i-older.length]).filter(a=>book().has(a[2])):(logChunk?demoLines:older).map((a,i)=>[...a,logChunk?i:i-older.length])).filter(a=>!favs||a[0]>0);
 return `<div class="speeches">${list.map(([who,text,id])=>`<div class="speech ${who===0?'narration':''}" data-who="${who}" data-word="${esc(speaker(who)+text)}"><div class="who">${who>0?avatar(who):'<span class="narrIcon">'+(who===0?quill:icon('pen'))+'</span>'}<b>${speaker(who)}</b></div><button class="utterance" data-a="${who>0?'listen:talk':'logJump:'+id}">${text}</button><div class="lineTools">${I('listen:talk','sound','重听此句','',who>0?'':'disabled')}${I('bookmark:'+id,'heart',book().has(id)?'取消收藏':'收藏台词',book().has(id)?'loved':'')}${favs?'':I('logJump:'+id,'back','跳转到此句')}</div></div>`).join('')}<div class="logEmpty" ${list.length?'hidden':''}>${icon('mail')}还没有相符的台词</div></div>`;
}
function logView(){
 const sub=`<div class="logTop">${tabs('logTab',['全部台词','我的收藏'],logMode)}<div class="flex grow"></div><select id="logPerson" aria-label="发言人"><option value="0">全部发言人</option>${[1,3,4,6,-1].map(i=>'<option value="'+i+'" '+(logPerson===i?'selected':'')+'>'+speaker(i)+'</option>').join('')}</select><div class="searchbox">${icon('find')}<input id="logSearch" placeholder="搜索台词" value="${esc(logSearch)}"></div></div>`;
 return section('台词日志','Backlog',sub+speechList(),action('logPage:0','left','较早','',''+(logMode||!logChunk?'disabled':''))+note('点台词重听　·　点回转箭头跳至该句　·　向下滚动回到正文','sound')+action('logPage:1','right','较新','',''+(logMode||logChunk?'disabled':'')),'','backlog')
}
function filterLog(){
 const rows=$$('.speech');for(let r of rows)r.hidden=(!r.dataset.word.includes(logSearch)||logPerson&&logPerson!==+r.dataset.who);
 $('.logEmpty').hidden=rows.some(r=>!r.hidden)
}
function transitionView(){
 const n=chapterNo?['十二月的来信','December Letters','bg13b','12 · 25']:['橱窗里的雪','Snow in the Window','bg13a','12 · 24'];
 return `<section class="transition" data-a="go:story" style="background-image:url('${bg(n[2])}')"><div class="chapterLetter">${quill}<em>Chapter　${num(chapterNo+1)}</em><h2>${n[0]}</h2><i>${n[1]}</i>${pmark(n[3])}${cancel}</div><div class="enterHint">${icon('mail')}　点击继续</div></section>`
}
function openingView(){
 return `<section class="opening" data-a="jump:title"><div class="opWings"><img src="${wings}" alt="我们没有翅膀"><p>为了获得更好的阅读体验，建议佩戴耳机。</p><small>游戏会自动记录阅读进度。显示信封标记时，请勿关闭游戏。</small>${B('jump:title',icon('mail')+'进入标题','btn dark')}</div><div class="opFoot">来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode</div></section>`
}
function endingView(){return `<section class="endView"><div class="endImage"><img alt="" src="${bg('asu06')}"></div><div class="endWords">${quill}<em>Good End</em><h2>渡来明日香</h2>${capLine('寄自柳木原')}<p>已开放后日谈与新的鉴赏内容。</p>${action('extraAsuka','mail','阅读后日谈','dark')}${action('jump:gallery','gallery','进入鉴赏模式')}${action('jump:title','home','返回标题')}</div></section>`}
function askQuit(){ask('退出游戏？','尚未保存的阅读进度将丢失。','退出游戏',()=>mockNotice('退出确认'))}
function storyAct(a,k){
 const i=+k;
 switch(a){
 case 'quickMenu':quickMenu();break;
 case 'chapterNo':chapterNo=1-chapterNo;showPage();break;
 case 'storyLoad':case 'storySave':fromTitle=false;go(a==='storyLoad'?'load':'save');break;
 case 'count':count=i;marked=-1;storyHidden=false;showPage();break;
 case 'mark':marked=i;$$('.letter').forEach((b,j)=>b.classList.toggle('marked',i===j));break;
 case 'guideStory':readHint=!readHint;if(!guide)guide=1;showPage();break;
 case 'annotate':openModal('annotation',paper('注释','Reading notes','<div class="question"><b>柳木原</b>　<i>Yanagihara</i><p>故事发生的街区。十二月的商店街里，许多店铺都在橱窗中装饰了圣诞树和人造雪。</p></div>',action('close','back','继续阅读')));break;
 case 'auto':case 'skip':{let s=a==='auto'?'自动':'快进';readingMode=readingMode===s?'':s;showPage();break}
 case 'bodyClick':if(storyHidden)storyHidden=false;else if(readingMode)readingMode='';else if(page==='replay'){back();break}else if(page==='choice')break;else lineCursor=(lineCursor+1)%demoLines.length;showPage();break;
 case 'hideText':storyHidden=!storyHidden;showPage();break;
 case 'bookmark':{const b=book(),el=$('.speeches'),top=el?.scrollTop;b.has(i)?b.delete(i):b.add(i);showPage();if(el)$('.speeches').scrollTop=top;toast(b.has(i)?'已加入收藏':'已取消收藏');break}
 case 'voiceSettings':config=4;go('config');break;
 case 'reached':ask(i<0?'回到上一个选项？':'前往下一个选项？','跳转后可以重新选择。','前往',()=>{count=i<0?2:4;marked=-1;go('choice',page!=='choice')});break;
 case 'qsave':case 'qload':{const save=a==='qsave';undoModal=null;ask(save?'快速存档？':'读取快速存档？',save?'当前阅读位置将保存至快速档。':'当前未保存的阅读进度将丢失。',save?'快速存档':'快速读档',()=>mockNotice(save?'快速档已保存':'快速档已读取'));break}
 case 'logTab':logMode=i;showPage();break;
 case 'logPage':logChunk=i;showPage();break;
 case 'logJump':ask('跳转到对应位置？','返回该句并继续阅读。','跳转',()=>{lineCursor=i<0?0:i;storyHidden=false;go('story',false);mockNotice('回到该句')});break;
 case 'homeAsk':ask('返回标题画面？','尚未保存的阅读进度将丢失。','返回标题',()=>jump('title'));break;
 case 'quit':askQuit();break;
 case 'extraAsuka':route=1;part=1;go('flow');break;
 case 'sample':visitSample(k);break;
 default:return false
 }return true
}

const helpData={
 title:['标题画面','选择「开始游戏」查看章节过场，选择「继续游戏」可找到切换进度前的位置。','右侧照片可点击轮换。设置中可以切换进度、调整声音或退出游戏。'],
 story:['正文阅读','点击推进一句，右键打开快捷菜单。点姓名调整角色语音，点信笺上的小图标重听、收藏和查看注释。','上方的左右箭头用于返回已到达的选项。自动与快进可再次点击解除，右侧菜单包含截图和快速存读档。'],
 choice:['剧情选项','一至三项居中，四项起在人物两侧分列。序号由左列至右列依次递增。','在流程图中选择攻略目标后，可以查看推荐提示。选择结果与图中的试选分开。'],
 flow:['流程图','用鼠标拖动画布，滚轮上下滚动，按住 Ctrl 滚轮缩放。点击百分比恢复 74%。右下小地图提示当前视野。','点章卡预览跳转确认，悬停静音查看已读画面。章卡旁的问号展开原组选项，绿色勾与红色叉标识已选和未选。','点击攻略模式选择主角。蓝色标识路线建议，金色同时提示未收集的 CG。后日谈提供本故事的好结局提示。','定位当前章跟随阅读位置，最新进度指向该篇的最近记录。切换全通关进度后可展开完整目录。'],
 config:['系统设置','选择左栏分类，右侧滚动查看全部条目。调整字体、字号、间距或底色时可以直接试读。','在进度页切换我的进度、全通关进度。快捷键页点选按键后进行更改，按 Backspace 清除。'],
 save:['保存与读取','手动档共有 20 页，每页 6 槽。点击页码可跳页。选择档位后，可在右侧添加备注、保护或收藏。','保护后不能覆盖或删除。快速档和自动档单独列出，自动档仅供读取。从标题进入时，读档页可继续切换前的位置。'],
 gallery:['鉴赏模式','选择右侧角色或素材分类来筛选原图。点击放大，在原图上滚轮缩放，拖动平移，左右箭头换图。','图集有多个差分时可用底栏切换。点击画面隐藏工具。场景回想结束后返回此前的分类和页码。','在音乐、影片和语音收藏中浏览已开放的内容。未解锁内容使用封缄标记。'],
 log:['台词日志','搜台词或筛选发言人。点击台词或扬声器重听，点击爱心收藏，回转箭头可跳回该句。','点击「较早」「较新」翻页。已至最后一句时，再向下滚动一次返回阅读。'],
 capture:['截图','在完整画面、保留对白、纯净画面中选择截图内容，选择风格后可先预览大图。','默认格式为 PNG，保存位置是系统图片文件夹。梗图模式暂未开放。']
};
function helpPanel(){
 const [label,...lines]=helpData[page==='load'?'save':page]||helpData.story;
 openModal('help',paper('操作帮助','How to play','<div class="helpText"><h3>'+label+'</h3>'+lines.map((s,i)=>'<p><i>'+num(i+1)+'</i>'+s+'</p>').join('')+'</div>',action('close','check','知道了'),'helpBox'))
}
const reviewGroups=[
 ['开始与正文','Story',[['启动提示','opening'],['标题画面','title'],['章节过场','chapter'],['正文','story'],['快捷侧栏','sidebar'],['注释','note'],['自动阅读','auto'],['快进','skip'],['隐藏对话框','clean'],['结局解锁','end']]],
 ['选择与攻略','Flowchart',[['三项居中','three'],['七项两侧','seven'],['正文推荐','suggest'],['流程图','flow'],['章节选项','branch'],['新 CG 提示','gold'],['攻略轮盘','wheel'],['全通目录','catalog'],['额外剧情','extra'],['好结局提示','ota']]],
 ['存读与回顾','Archive',[['保存进度','save'],['读取进度','load'],['空档位','empty'],['覆盖确认','overwrite'],['快速存档','quick'],['标题续玩','resume'],['台词日志','log'],['我的收藏','favorite'],['截图','capture'],['明信片预览','postcard']]],
 ['系统设置','Configuration',pref.map((a,i)=>[a[0],'pref'+i]).concat([['切换进度','progress']])],
 ['鉴赏与退出','Extras',[['CG 鉴赏','album'],['原图差分','viewer'],['场景回想','recall'],['音乐','music'],['影片','movies'],['语音收藏','voices'],['操作帮助','help'],['返回标题','return'],['退出确认','quit'],['阅读回想','replay']]]
];
function indexPanel(){
 undoModal=null;openModal('index',paper('全页索引','December letters',`<div class="samples">${reviewGroups.map(([cn,en,links],i)=>'<div><h3>'+cn+'</h3><em>'+en+'</em>'+links.map(([t,k],j)=>B('sample:'+k,'<i>'+num(10*i+j+1)+'</i>'+t)).join('')+'</div>').join('')}</div>`,note('I 打开索引　·　H 隐藏预览栏　·　F 全屏　·　Esc 返回')+action('close','back','返回'),'indexSheet'))
}
function visitSample(k){
 historyPages=[];undoModal=null;closeModal();storyHidden=false;readingMode='';lineCursor=8;marked=-1;logPerson=0;logSearch='';logChunk=1;logMode=0;
 if(k.startsWith('pref')){config=+k.slice(4);jump('config');return}
 if(['album','viewer','recall','music','movies','voices','replay'].includes(k)){
 filter=0;galleryPage=0;favoriteArt=false;galleryMode=({recall:1,music:2,movies:3,voices:4,replay:1})[k]||0;artIndex=k==='viewer'?1:0;variant=0;artScale=1;artHidden=false;jump(['viewer','replay'].includes(k)?k:'gallery');return
 }
 if(['flow','branch','gold','wheel','catalog','extra','ota'].includes(k)){
 cleared=k==='catalog'||k==='ota';expanded=k==='catalog';route=k==='extra'||k==='ota'?8:0;part=k==='ota'?9:0;guide=1;storyHint=true;cam={};mapKey='';jump('flow');
 if(k==='wheel')guidePanel();if(['branch','gold','ota'].includes(k)){const j=k==='ota'?graphData.items.find(a=>a.menu)?.i:k==='branch'?4:7;if(j!=null){centerNode(j);branchPanel(j)}}if(k==='extra')directionPanel('sections');return
 }
 if(['three','seven','suggest'].includes(k)){readHint=k==='suggest';guide=guide||1;count=k==='seven'?7:3;jump('choice');return}
 if(['save','load','empty','overwrite','resume'].includes(k)){bank=0;slotIndex=k==='empty'?3:0;fromTitle=k==='resume';go(k==='resume'||k==='load'?'load':'save',false);if(k==='overwrite')run('operate');return}
 if(k==='progress'){config=7;jump('config');progressAsk();return}
 if(k==='favorite'||k==='log'){logMode=k==='favorite'?1:0;jump('log');return}
 if(k==='postcard'||k==='capture'){shotStyle=k==='postcard'?1:0;shotMode=shotStyle?2:0;jump('capture');if(shotStyle)run('shotZoom');return}
 if(['title','opening','chapter','end','story'].includes(k)){jump(k);return}
 jump('story');run(({sidebar:'quickMenu',note:'annotate',auto:'auto',skip:'skip',quick:'qsave',help:'help',return:'homeAsk',quit:'quit',clean:'hideText'})[k]||'help')
}
function afterPage(){
 previewStyles();
 if(page==='log'){
 filterLog();$('#logSearch').oninput=e=>{logSearch=e.target.value.trim();filterLog()};$('#logPerson').onchange=e=>{logPerson=+e.target.value;filterLog()};const el=$('.speeches');el.scrollTop=el.scrollHeight
 }
 if(page==='viewer'){
 const el=$('#artCanvas');el.onpointerdown=e=>{if(!e.button)grab={x:e.clientX,y:e.clientY,top:el.scrollTop,left:el.scrollLeft,move:false,el}};
 el.onclick=()=>{if(performance.now()>dragEnd)run('artHide')}
 }
}
function keyPage(e,k){
 if(k===' '&&isStory()){e.preventDefault();run('hideText');return}
 if(k==='enter'&&e.target===document.body&&isStory())run('bodyClick');
 if(['arrowleft','arrowright','pageup','pagedown'].includes(k)){
 const d=['arrowleft','pageup'].includes(k)?-1:1;
 if(page==='viewer')run('flipArt:'+d);
 if(page==='gallery'&&galleryMode<2)run('galPage:'+(galleryPage+d));
 if(page==='save'||page==='load')run('savePage:'+(Math.floor(slotIndex/6)+d))
 }
}
let scrollAt=0;
function wheelPage(e){
 const d=Math.sign(e.deltaY);if(!d||page==='flow')return;
 if(page==='viewer'){e.preventDefault();run('artZoom:'+(-d));return}
 if(performance.now()-scrollAt<145)return;
 scrollAt=performance.now();
 if(page==='save'||page==='load'){e.preventDefault();run('savePage:'+(Math.floor(slotIndex/6)+d))}
 if(page==='gallery'&&galleryMode<2){e.preventDefault();run('galPage:'+(galleryPage+d))}
 if(page==='story'&&d<0&&val('滚轮上翻打开日志'))go('log');
 else if(page==='log'&&!logMode){const el=$('.speeches');if(d>0&&el.scrollTop+el.clientHeight>=el.scrollHeight-1){if(logChunk){if(historyPages.length)back();else jump('story')}else run('logPage:1')}else if(d<0&&el.scrollTop===0&&logChunk)run('logPage:0')}
}

