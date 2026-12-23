'use strict';
const params=new URLSearchParams(location.hash.slice(1));
const scheme='A';
let panel='',choice='我的进度',custom=[1440,1080],trial=false,sceneId=0,changedScene=false;
config=clamp(Number(params.get('tab'))||1,0,9);if(params.get('tab')==='0')config=0;
const plane=$('#plane'),app=$('#app'),scene=$('#scene'),ov=$('#overlay'),fly=$('#float');
const order=[0,1,9,2,3,4,5,6,7,8],ids=[1,2,3,4,5,6,7,9];
const pretty=['画面','对白','阅读','声音','角色语音','鼠标','快捷键','存档与进度','辅助功能','注释气泡'];
const translations=['Display','Dialogue','Playback','Sound','Voices','Mouse','Controls','Progress','Accessibility','Reading notes'];
const glyphs=['display','book','auto','music','person','mouse','keyboard','save','access','note'];
Object.assign(icons,{
 find:'M18 10a8 8 0 11-16 0 8 8 0 1116 0M16 16l6 6',
 feather:'M2 22L17 7M6 18C3 10 12 5 22 2C21 10 17 15 14 15L16 11L10 17L6 18Z',
 display:'M3 4h18v13H3z M8 21h8 M12 17v4',
 keyboard:'M2 5h20v14H2zM6 9h.3M10 9h.3M14 9h.3M18 9h.3M6 12h.3M10 12h.3M14 12h.3M18 12h.3M8 15h8',
 mouse:'M5 9a7 7 0 0114 0v6a7 7 0 01-14 0zM12 3v5',
 access:'M12 7a2.4 2.4 0 110-4.8A2.4 2.4 0 0112 7M3 8l9 2 9-2M12 10v4l-5 7M12 14l5 7',
 person:'M15 8a4 4 0 11-8 0 4 4 0 118 0M3 20a8 7 0 0115-2M19 5q5 4 0 8M17 7q2 2 0 4',
 note:'M5 3h14a3 3 0 013 3v8a3 3 0 01-3 3h-3l-5 4v-4H5a3 3 0 01-3-3V6a3 3 0 013-3ZM7 8h10M7 12h6',
 info:'M22 12a10 10 0 11-20 0 10 10 0 0120 0M12 11v6M12 7v.5',
 swap:'M3 8h17l-4-4M21 16H4l4 4',heart:'M12 21L3 12C-2 5 7 0 12 7 17 0 26 5 21 12Z',
 nextPage:'M5 8l7 7 7-7M8 15l4 4 4-4',grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 play:'M6 4l13 8-13 8Z',edit:'M17 3l4 4-13 13-5 1 1-5zM14 6l4 4',
 volume:'M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8M19 5q7 7 0 14',
 arrow:'M3 12h18m-6-6 6 6-6 6',wind:'M2 13h17q6-5 0-7-3 0-3 3M4 9h6q4-5-1-6-3 0-3 2M6 17h10q4 4-1 5-3 0-3-2'
});
const hCount=pref.reduce((n,p)=>n+p[3].length,0);
const spec=k=>pref.flatMap(p=>p[3]).find(o=>o.name===k);
spec('对话框颜色').items=['雾蓝','月白','夜蓝','信纸'];
spec('章节标题时长').items=['不显示','短 · 4 秒','标准 · 7 秒','长 · 10 秒'];
pref[1][3].push(opt('底部工具栏',['常驻','悬停','隐藏'],0));
pref[2][3].push(opt('左上角唤回章名'));
pref.push(['注释气泡','Reading notes','note',[
 opt('显示方式',['自动气泡','仅图标','关闭'],0),range('单页停留时间',8,4,16,' 秒'),range('多页翻页间隔',4,2,8,' 秒',.5),
 range('气泡不透明度',67,25,100),range('注释字号',23,18,28,' px'),opt('注释描边',['无','细','标准'],2),
 opt('显示页码'),opt('淡入淡出'),opt('悬停暂停计时',['关闭','开启'],0)
]]);
pref[3][3].push(opt('操作音效'),opt('悬停提示音'));
const initial={'显示模式':1,'窗口尺寸':4,'阅读字体':2,'对话字号':34,'行间距':12,'对话框不透明度':59,'对话框颜色':2,'文字描边':2};
for(const p of pref)for(const o of p[3])defaults[o.name]=settings[o.name]=o.v=initial[o.name]??o.v;
const labelMap={'自动阅读间隔':'自动阅读间隔','显示方式':'显示方式','底部工具栏':'底部工具栏','对话框不透明度':'对白背景不透明度','对话框颜色':'对白背景色','注释描边':'白色描边','左上角唤回章名':'悬停唤回章名'};
const btn=(cmd,g,name,cls='',more='')=>B(cmd,(g?icon(g):'')+(name?'<span>'+name+'</span>':''),cls,'',more);
const chip=(cmd,g,name,active=false)=>btn(cmd,g,name,active?'on':'','aria-pressed="'+active+'"');
const rail=()=>'<nav class="categories" aria-label="设置分类"><i class="brush" aria-hidden="true"></i>'+order.map(i=>chip('tab:'+i,glyphs[i],pretty[i],config===i)).join('')+'</nav>';
function volume(k){return I('mute:'+k,muted[k]?'mute':'volume',muted[k]?'取消静音':'静音',muted[k]?'silenced':'','aria-pressed="'+!!muted[k]+'"')+I('hear:'+k,'play','试听'+k)}
function row(o){
 const k=o.name,n=val(k),caption=labelMap[k]||k;
 const toggle=o.items&&o.items.join('')==='关闭开启';
 const optString=(v,j)=>k==='窗口尺寸'&&j===6?'自定义 · '+custom.join(' × '):v;
 const control=toggle?B('toggle:'+k,`<i></i><span>${n?'开':'关'}</span>`,'switch',k,'role="switch" aria-checked="'+!!n+'"'):
 o.items?(o.items.length>4||(k==='章节标题时长'))?
 `<button class="select" data-a="list:${k}" aria-haspopup="listbox" aria-expanded="false" aria-label="${k}　${optString(o.items[n],n)}"><span>${optString(o.items[n],n)}</span>${icon('down')}</button>`+(k==='窗口尺寸'&&n===6?I('custom','edit','修改尺寸'):''):
 '<div class="pills">'+o.items.map((x,j)=>chip('choose:'+k+':'+j,'',x,j===n)).join('')+'</div>':scrub(o);
 return `<div class="row ${toggle?'binary':''} ${config===3&&!o.items?'mix':''}" data-k="${k}"><span class="lab">${caption}</span><div class="pick">${control}${config===3&&!o.items?volume(k):''}</div></div>`
}
function scrub(o){
 const n=val(o.name),k=o.name,w=(n-o.lo)/(o.hi-o.lo)*100;
 return `<div class="scrub"><input type="range" min="${o.lo}" max="${o.hi}" value="${n}" step="${o.step}" aria-label="${k}" data-key="${k}" style="--level:${w}%"><button class="readout" data-a="exact:${k}" title="精确调整${k}" aria-label="精确调整${k}">${n+o.unit}</button></div>`
}
function who(i){return i<8?cast[i][0]:'其他角色'}
function voiceLine32(i){
 const k='角色'+i,img=i<8?`<img alt="" src="../Godot界面开发实例/标题界面试玩/flowchart/art/routes/${cast[i][4]}.png">`:winglet;
 return `<div class="row voice" data-k="${k}"><div class="lab"><div class="portrait">${img}</div>${who(i)}</div><div class="pick">${scrub(range(k))}${volume(k)}</div></div>`
}
// 分类下的两个分区按使用场景排列。只引用旧键，不改变其语义。
const sections=[
 [['显示与尺寸',[0,1,3,2]],['刷新与影片',[4,5,6,7]]],
 [['文字排版与速度',[0,1,2,6,3]],['对话框与工具栏',[5,4,8,7,9]]],
 [['自动阅读与章名',[0,1,2,5,9,10]],['快进与跳过',[3,4,6,7,8]]],
 [['音量调节',[0,1,2,3,5,6]],['界面与播放',[4,10,11,7,8,9]]],
 [['角色音量',[1,2,3,4]],['角色音量',[5,6,7,9]]],
 [['按键与滚轮',[0,1,2,3,7]],['指针与焦点',[4,5,6,8]]],
 [['阅读与语音',[0,1,2,3,4,5,6,14,15]],['存档与界面',[7,8,9,10,11,12,13,16,17]]],
 [['进度与保存方式',[-1,0,1,2,3]],['操作确认',[4,5,6,7]]],
 [['阅读与提示',[0,1,2,7,9]],['画面与动效',[8,4,5,6,3]]],
 [['显示与翻页',[0,1,2,8,7]],['气泡外观',[3,4,5,6]]]
];
function partRow(i){
 if(config===6)return B('key:'+i,`<span>${binds[i]}</span><kbd>${esc(keybinds[device][i])}</kbd>`,'keyRow','','data-k="key'+i+'"');
 if(config===4)return voiceLine32(i);
 if(i===-1)return `<div class="row domain" data-k="阅读进度"><span class="lab">阅读进度</span><div class="pills">${['我的进度','全通关进度'].map((t,i)=>chip('progress:'+i,'',t,choice===t)).join('')}</div></div>`;
 return row(pref[config][3][i])
}
const subheads=[
 ['显示模式、画面比例和亮度','帧率、同步和视频播放'],
 [],['自动推进的节奏和章名提示','选择快进范围与可跳过的内容'],
 ['设置整体音量和各声道的平衡','调节操作提示音和语音播放方式'],
 ['',''],['为按键、滚动方向指定操作','设置指针样式与菜单唤出方式'],
 ['对白、语音和选项跳转','存读档、菜单和全屏'],
 ['选择进度和自动保存时机','执行下列操作前先询问'],
 ['调整辅助信息的显示','设置画面效果与窗口行为'],
 ['气泡出现时机与停留时间','调整文字、底色和页码']
];
const symbols=[['display','play'],[],['auto','skip'],['volume','music'],[],['mouse','wind'],['book','save'],['save','check'],['info','wind'],['auto','note']];
function twinHeading(i,title){
 if(config===1)return '<h3>'+title+'</h3>';
 if(config===4)return '';
 return `<h3>${icon(symbols[config][i])}<span>${title}<small>${subheads[config][i]}</small></span></h3>`
}
function demo(){
 if(config===1)return `<div class="ribbon"><div class="floatTools">${sceneButtons()}${tryIt()}</div></div>`;
 if(config===9)return `<div class="specimen"><div class="noteLeft"><h3>气泡示例</h3><p id="noteHint"></p>${btn('noteType','swap',part===3?'切换至两页示例':'切换至单页示例')}${btn('replay','play','重播气泡')}</div>
 <div class="noteRight"><aside id="slip31" hidden></aside>${I('annotate','info','查看注释','noteIcon')}</div></div>`;
 return ''
}
function body(){
 const n=Math.max(...sections[config].map(p=>p[1].length));
 return sections[config].map(([title,list],i)=>`<section class="column" aria-label="${title}" style="--count:${n}">
  ${twinHeading(i,title)}${list.map(partRow).join('')}
  ${list.length<n?'<div class="extraLine">'+({'2':'快进遇到选项时自动停止。','5':btn('motion','wind','动效与指针'),'7':'切换进度不会合并原有存档。','9':'文字描边使用白色，适合深色背景。'}[config]||'')+'</div>':''}
 </section>`).join('')
}
function searchField(){return `<div class="searchBox">${icon('find')}<input type="search" id="find" autocomplete="off" placeholder="查找设置" aria-label="查找设置" aria-controls="float"><kbd>Ctrl F</kbd></div>`}
function contextual(){
 if(config===4)return btn('all:1','mute','全体静音')+btn('all:0','volume','全部开启');
 if(config===6)return '<div class="pills">'+chip('device:0','','键盘',!device)+chip('device:1','','手柄',!!device)+'</div>';
 if(config===3)return btn('tones','music','界面音效')+btn('hear:语音音量','volume','语音音量试听');
 if(config===8)return btn('motion','wind','动效与指针');
 
 if(config===2)return btn('chapter','book','章名预览');
 return ''
}
function tools(){
 return btn('switch','swap',choice)+I('help','help','操作帮助')+I('exitMenu','menu','返回标题或退出游戏')
}
const heading=()=>`<div class="brand">${winglet}<h1>系统设置</h1><em>Configuration</em></div>`;
const namePlate=()=>`<div class="namePlate"><h2>${pretty[config]}</h2><em>${translations[config]}</em></div>`;
const toolsRow=()=>`<div class="pageTools">${contextual()}${btn('reset','loop','重置本页')}</div>`;
const finish=()=>btn('resetAll','loop','恢复默认')+btn('done','check','完成','primary');
const sceneButtons=()=>`<div class="sceneTools">${I('previous','left','上一场景')}${B('next',sceneName(),'sceneName','更换场景')}${I('next','right','下一场景')}</div>`;
const tryIt=()=>btn('try','play','全屏试读','try');
const passage=()=>`<section id="rows" class="group g${config}" aria-label="${pretty[config]}">${body()}</section>`;
function render(){
 if(trial)return;
 closeFloat();
 plane.className='scheme'+scheme+' tab'+config+(val('高对比度')?' strong':'')+(val('降低闪光')?' gentle':'')+(val('减少动态效果')?' still':'')+(val('光标样式')?' feather':'');
 const tab=rail();
 app.innerHTML=`<header>${heading()}${searchField()}<div class="util">${tools()}</div></header>
 <aside class="bookside">${tab}<div class="bookExit">${btn('home','home','回到标题')+btn('quit','exit','退出游戏')}</div></aside>
 <article class="bookbody"><div class="lead">${namePlate()}${toolsRow()}</div>
 ${demo()}${passage()}</article>
 <footer><div class="explain">${icon('feather')}<span>${caption()}</span></div>${finish()}</footer>`;
 syncControls();fillScene();mixVolume()
}
function caption(){
 return ['按 T 全屏试读，查看画面亮度。','对白框高度固定，长句按实际行高分页。','移到画面左上角可以再次查看章名。','点播放图标试听音量，按 M 静音或恢复声音。','提示音随角色音量和语音总音量变化。','右键和中键可分别指定操作。','选中按键后重新指定，按 Esc 取消。','两种进度分别保留存档与阅读记录。','对话注释与气泡的显示方式同步。','遇到新注释，立即从新内容的第一页开始。'][config]
}
