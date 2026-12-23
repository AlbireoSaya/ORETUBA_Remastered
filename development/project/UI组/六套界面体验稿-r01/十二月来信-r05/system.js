let config=0,settings={},trialText=false,shortcutPage=0,binding=0,device=0,fromTitle=false,slotIndex=0,bank=0;
const opt=(name,items=['关闭','开启'],v=1)=>({name,items,v}),range=(name,v=80,lo=0,hi=100,unit='%',step=1)=>({name,v,lo,hi,unit,step}),switches=(...keys)=>keys.map(k=>opt(k));
const pref=[
 ['画面','Display','full',[opt('显示模式',['窗口','全屏','无边框'],0),opt('窗口尺寸',['800 × 600','960 × 720','1024 × 768','1280 × 960','1440 × 1080','1600 × 1200','自定义'],3),range('画面亮度',100,70,120),opt('画面比例',['保持原比例','适应屏幕'],0),opt('垂直同步'),opt('帧率上限',['30','60','120','不限']),opt('影片播放',['原始比例','铺满屏幕'],0),opt('影片字幕')]],
 ['文本','Typography','book',[opt('阅读字体',['汇文正楷','宋体','黑体'],0),range('对话字号',32,24,40,' px'),range('行间距',15,4,22,' px'),range('文字速度',65),range('对话框不透明度',96,25,100),opt('对话框颜色',['信纸','月白','夜蓝'],0),opt('文字描边',['无','细','粗'],0),opt('已读文字变色'),opt('姓名显示')]],
 ['阅读','Playback','auto',[range('自动阅读间隔',3.5,.8,8,' 秒',.1),opt('根据字数调节停顿'),opt('等语音播完再推进'),opt('快进范围',['仅已读','全部文本'],0),range('快进速度',80),opt('选择后继续自动'),opt('选择后继续快进',['关闭','开启'],0),opt('跳过转场演出'),opt('跳过已看影片'),opt('章节标题时长',['不显示','短','标准','长'],2)]],
 ['声音','Sound','music',[...['主音量','背景音乐','语音音量','音效音量','界面音量','影片音量','系统语音'].map((k,i)=>range(k,[80,55,90,70,45,70,75][i])),opt('语音不中断'),opt('对话时降低音乐'),opt('窗口失焦时静音')]],
 ['角色语音','Voices','sound',[]],
 ['鼠标','Mouse','locate',[opt('右键操作',['隐藏对话框','快捷菜单','打开设置']),opt('中键操作',['隐藏对话框','快进','自动'],0),...switches('滚轮上翻打开日志','滚轮下翻推进台词','右侧边缘唤出菜单','指针自动隐藏','选项自动聚焦'),range('滚轮灵敏度',60),opt('光标样式',['系统','羽毛'],0)]],
 ['快捷键','Controls','keyboard',[]],
 ['存档与进度','Progress','save',[opt('自动存档',['关闭','每章','选择前','章节和选择前'],3),opt('快速档数量',['1','3','6','12'],2),...switches('保存画面缩略图','记住上次页码','覆盖前确认','读取前确认','回标题前确认','退出前确认')]],
 ['辅助功能','Accessibility','help',[...switches('对话注释','显示操作提示','当前语音高亮','记住窗口位置'),opt('减少动态效果',['关闭','开启'],0),opt('降低闪光',['关闭','开启'],0),opt('画面震动'),opt('显示已读标记'),opt('高对比度',['关闭','开启'],0),opt('界面音声',['默认','关闭',...shortName.slice(1,8)],0)]]
];
const binds=['推进对话','隐藏对话框','自动阅读','按住快进','开关快进','重听语音','台词日志','截图','存档','读档','快速存档','快速读档','打开流程图','设置','前一选项','后一选项','收藏台词','全屏'];
const bindingDefaults=[['Enter','Space','A','Ctrl','S','V','L','P','F5','F6','F7','F8','M','C','PageUp','PageDown','B','F11'],['A','Y','X','RT','LT','RB','上','视图','左','右','L3','R3','下','菜单','LB','RB + Y','X + A','未设置']];
let keybinds=bindingDefaults.map(x=>x.slice());
const defaults={};pref.forEach((p,i)=>p[3].forEach(it=>defaults[it.name]=it.v));
for(let i=1;i<=9;i++)defaults['角色'+i]=90;
settings={...defaults};let muted={};
const val=k=>settings[k],optKey=(a,i)=>pref[a][3][i];
function sliderHTML(o,token){
 let n=val(o.name),wd=100*(n-o.lo)/(o.hi-o.lo);
 return `<div class="slider"><input aria-label="${o.name}" data-range="${token}" type="range" value="${n}" min="${o.lo}" max="${o.hi}" step="${o.step}" style="--wd:${wd}%"><output>${n+o.unit}</output></div>`
}
function settingRow(o,i){
 const k=o.name,n=val(k),tok=config+'-'+i;
 let ctrl=o.items?(o.items.length>4?`<select data-pref="${tok}" aria-label="${k}">${o.items.map((w,j)=>'<option value="'+j+'" '+(j===n?'selected':'')+'>'+w+'</option>').join('')}</select>`:`<div class="seg">${o.items.map((t,j)=>B('opt:'+i+':'+j,t,j===n?'checked':'',k+' · '+t,'aria-pressed="'+(j===n)+'"')).join('')}</div>`):sliderHTML(o,tok);
 return `<div class="settingRow"><div class="settingLabel">${esc(k)}</div>${ctrl}${config===3&&!o.items?I('mute:'+k,muted[k]?'mute':'sound',k+'静音',muted[k]?'redink':'')+I('listen:'+i,'start','试听'+k):''}</div>`
}
function voiceLine(i){
 const k='角色'+i,name=cast[i]?.[0]||'其他角色';
 return `<div class="settingRow voiceRow">${i<8?avatar(i):avatar(0)}<div class="settingLabel">${name}</div>${sliderHTML(range(k),'v-'+i)}${I('mute:'+k,muted[k]?'mute':'sound',name+'静音',muted[k]?'redink':'')}${action('listen:'+i,'start','试听','small')}</div>`
}
function configBody(){
 const [name,en,ic,rows]=pref[config];
 if(config===6)return `<div class="flex spread">${tabs('device',['键盘','手柄'],device)}${note('选择按键进行更改')}</div><div class="keys">${binds.map((w,j)=>B('binding:'+j,w+'<kbd>'+esc(keybinds[device][j])+'</kbd>','keyrow')).join('')}</div>`;
 if(config===4)return `<div class="spread flex"><span class="smalltype">按角色调节音量　／　随语音总音量变化</span>${action('allMute','mute','全体静音','small')}${action('unmute','sound','全部开启','small')}</div>${[1,2,3,4,5,6,7,9].map(voiceLine).join('')}`;
 const progress=`<div class="domainCard"><div>${quill}<b>进度选择</b></div><div>${tabs('chooseMode',['我的进度','全通关进度'],+cleared)}<p>阅读记录、收藏与存档分别保留。</p></div></div>`;
 const sample=config<2?`<div class="settingSample" style="background-image:url('${bg('bg13a')}')"><img src="${face('asu01')}" alt=""><div class="sampleMsg"><b>渡来明日香</b><p>「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」</p></div>${config===1?B('testRead',icon('start')+'开始试读','startSample'):'<em>画面预览</em>'}</div>`:config===7?progress:'';
 return sample+rows.map(settingRow).join('')+(config===3?`<div class="soundTests">${action('listen:ui','sound','界面音效试听','small')}${action('listen:talk','sound','对话示例试听','small')}</div>`:'')
}
function configView(){
 const list=pref.map(([s,en,ic],i)=>B('tab:'+i,icon(ic)+s,config===i?'on':'')).join('');
 const content=`<div class="configSide"><nav class="railList">${list}</nav><div class="exitArea">${B('homeAsk',icon('home')+'回到标题画面')}${B('quit',icon('exit')+'退出游戏')}</div></div><div class="prefBody"><div class="prefHeading"><h2>${pref[config][0]}</h2><em class="english">${pref[config][1]}</em>${B('resetPage',icon('loop')+'重置本页','textLink flex')}</div><div class="prefScroll">${configBody()}</div></div>`;
 return section('系统设置','Configuration',content,note('试读和画面预览会随参数即时变化。','feather')+'<div class="flex">'+action('resetAll','loop','恢复默认')+action('back','check','完成','red')+'</div>',B('domain',icon('swap')+currentMode(),'modeKey'),'prefs')
}
function previewStyles(){
 const sample=$('.settingSample');if(!sample)return;
 sample.style.setProperty('--light',val('画面亮度')/100);
 const m=$('.sampleMsg');m.style.cssText=`font-size:${val('对话字号')*.8}px;line-height:${(val('对话字号')+val('行间距'))*.8}px;font-family:${['var(--ser)','SimSun','var(--ui)'][val('阅读字体')]};background:${['#fffaee','#f5fbff','#102943'][val('对话框颜色')]+Math.round(val('对话框不透明度')*2.55).toString(16)};color:${val('对话框颜色')===2?'white':'var(--ink)'};-webkit-text-stroke:${val('文字描边')*.34}px`;
 $('b',m).hidden=!val('姓名显示')
}
function progressAsk(target=!cleared){
 if(target===cleared)return;
 ask('切换阅读进度？',target?'将显示全通关进度，可以浏览完整章节目录。<br>其中包含未读剧情的标题。':'回到我的进度，未读章节将恢复锁定。','切换',()=>{saveCam();cleared=target;expanded=false;selection={};slotIndex=0;galleryPage=0;showPage();toast('已切换到'+currentMode()+' · 预览')})
}
function setBinding(k){keybinds[device][binding]=k==='Backspace'?'未设置':k===' '?'Space':k.length===1?k.toUpperCase():k;closeModal();showPage()}
function refreshPref(){
 const el=$('.prefScroll');if(!el)return;const pos=el.scrollTop;el.innerHTML=configBody();el.scrollTop=pos;previewStyles()
}
document.addEventListener('input',e=>{
 const b=e.target;
 if(b.dataset.range){const [l,i]=b.dataset.range.split('-'),k=l==='v'?'角色'+i:optKey(+l,+i).name;
 settings[k]=+b.value;b.style.setProperty('--wd',((+b.value-b.min)/(b.max-b.min)*100)+'%');b.nextElementSibling.textContent=b.value+(l==='v'?'%':optKey(+l,+i).unit);previewStyles()}
 if(b.dataset.pref){const [l,i]=b.dataset.pref.split('-');settings[optKey(+l,+i).name]=+b.value;if(+l===0&&+i===1&&+b.value===6)openModal('custom',paper('自定义窗口','Window size','<div class="question flex"><input type="number" min="640" value="1280"> × <input type="number" min="480" value="960"></div>',action('close','check','确认','red')))}
});

const slotSamples=[
 [1,1,'橱窗里的雪','鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。','bg13a','asu01'],
 [2,3,'藏在书页里的话','这本书，我能再多借几天吗？','hiy10'],
 [3,4,'黄昏的商店街','天色还早，我们去那边走走吧。','nar10a'],
 [5,2,'留到明天的礼物','拆开之前，先闭上眼睛哦。','miy06'],
 [6,0,'格雷塔迦露德','风从城墙那边吹了过来。','bg63'],
 [7,6,'写在画纸的背面','那一天，我们一起画了一幅画。','kob61'],
 [8,5,'午后的便当','午休的铃已经响了。','ai_33'],
 [9,7,'冬日小憩','连呼吸也变得轻轻的。','mis51']
];
let slotNotes={},protectedSlots=new Set(['0:0:2']),slotStar=new Set(['0:0:1','0:0:5']);
const slotKey=n=>[+cleared,bank,n].join(':');
function slotEntry(n){if(bank)return n<=(bank===1?3:5)?slotSamples[(n+(bank===1?0:2)-1)%slotSamples.length]:null;return slotSamples.find(x=>x[0]===n)}
const slotId=n=>(['','Q','A'][bank])+pad(n);
const dateFor=n=>'12.'+num(24-Math.floor((n-1)/2))+'　'+num(21-n%4)+':'+num(57-(n*7)%55);
const scenePhoto=(a,cls='')=>`<div class="scenePhoto ${cls}"><img src="${bg(a[4])}" alt="">${a[5]?'<img class="person" src="'+face(a[5])+'" alt="">':''}</div>`;
function storageView(){
 const saving=page==='save',pg=Math.floor(slotIndex/6),n=slotIndex+1,a=slotEntry(n),key=slotKey(n),lock=protectedSlots.has(key),star=slotStar.has(key),max=bank?1:20,unavailable=bank===2||fromTitle||lock;
 const list=Array.from({length:6},(_,i)=>{
 const j=pg*6+i+1,s=slotEntry(j),key=slotKey(j),highlight=j===n;
 return B('slot:'+(j-1),`<i>${slotId(j)}</i>${s?scenePhoto(s):'<span class="blankPic">'+icon('mail')+'</span>'}<div class="letterIndex"><b>${s?s[2]:'空档位'}</b><small>${s?dateFor(j):'No data'}</small></div>${protectedSlots.has(key)?icon('lock'):slotStar.has(key)?icon('star'):icon('right')}`,'saveLetter '+(highlight?'pick ':'')+(s?'':'vacant'),'档位 '+slotId(j))
 }).join('');
 const detail=a?`<div class="savePhoto">${scenePhoto(a)}<span class="tape"></span><em>${cast[a[1]][0]}　·　${a[2]}</em><i>${slotId(n)}</i></div><p class="archiveTime">${icon('clock')}2026.${dateFor(n)}<span>游玩时间　01 : 26 : 45</span></p><div class="lines">「${a[3]}」</div><div class="memo">${I('protect','lock',lock?'解除保护':'保护档位',lock?'redink':'')}${I('starSave','star','收藏档位',star?'filled':'')}${B('noteSave',icon('pen')+esc(slotNotes[key]||'添加备注'),'flex textLink')}${I('deleteSave','bin','删除档位','',lock?'disabled':'')}</div>`:`<div class="emptyLetter">${icon('mail')}<h2>空档位　${slotId(n)}</h2><p>${saving&&!unavailable?'保存当前阅读位置':'暂时没有可以读取的故事'}</p></div>`;
 const content=`<div class="saveList"><div class="flex spread">${tabs('bank',['手动','快速','自动'],bank)}${B('pages','第 '+num(pg+1)+' 页 '+icon('down'),'flex pageBtn')}</div>${list}</div><div class="saveDetail">${detail}</div>`;
 const disabled=saving?unavailable:!a;
 return section(saving?'保存进度':'读取进度',saving?'Save':'Load',content,`<div class="savePages">${pager('savePage',pg,max)}</div>${fromTitle?action('resume','clock','继续切换前的位置'):note(saving&&unavailable?(fromTitle?'进入剧情后可保存':lock?'该档位已保护':'自动档只供读取'):currentMode(),'book')}<div class="flex">${action('swapSave','swap',saving?'读档':'存档')}${action('operate',saving?'save':'load',saving?'保存':'读取','red',disabled?'disabled':'')}</div>`,B('domain',icon('swap')+currentMode(),'modeKey'),'storage')
}
function mockNotice(t){toast(t+' · 仅预览')}
function systemAct(a,k,m){
 const i=+k,n=slotIndex+1,key=slotKey(n);switch(a){
 case 'tab':config=i;showPage();break;
 case 'opt':settings[pref[config][3][i].name]=+m;refreshPref();break;
 case 'mute':muted[k]=!muted[k];refreshPref();break;
 case 'allMute':case 'unmute':for(let i=1;i<=9;i++)muted['角色'+i]=a==='allMute';refreshPref();break;
 case 'listen':mockNotice('试听中　▏▎▦▎▏');break;
 case 'testRead':if(config!==1){config=1;showPage()}{
 const p=$('.sampleMsg p'),line=p.textContent;clearInterval(trialText);let j=0;const text='「鹰志君，你看那扇橱窗。玻璃里面的雪，好像是往上飘的。」';p.textContent='';trialText=setInterval(()=>{if(!p.isConnected||j>=text.length)clearInterval(trialText);else p.textContent+=text[j++]},Math.max(12,124-val('文字速度')))}break;
 case 'device':device=i;refreshPref();break;
 case 'binding':binding=i;openModal('keycap',paper('更改按键','Key binding','<p class="question">请按下用于「'+binds[i]+'」的新按键。<br>Backspace 清除绑定，Esc 取消。</p>',action('close','','取消')));break;
 case 'resetPage':case 'resetAll':ask('恢复默认设置？',a==='resetPage'?'恢复「'+pref[config][0]+'」的初始设置。':'恢复所有偏好，保留阅读进度和存档。','恢复默认',()=>{if(a==='resetAll')settings={...defaults};else{pref[config][3].forEach(o=>settings[o.name]=o.v);if(config===4)for(let j=1;j<=9;j++)settings['角色'+j]=90}
 if(a==='resetAll'||config===6)keybinds=bindingDefaults.map(x=>x.slice());if(a==='resetAll'||config===3||config===4)muted={};showPage()});break;
 case 'domain':progressAsk();break;
 case 'chooseMode':progressAsk(!!i);break;
 case 'slot':slotIndex=i;showPage();break;
 case 'bank':bank=i;slotIndex=0;showPage();break;
 case 'fromTitle':fromTitle=!fromTitle;showPage();break;
 case 'swapSave':go(page==='save'?'load':'save',false);break;
 case 'savePage':slotIndex=clamp(i,0,bank?0:19)*6;closeModal();showPage();break;
 case 'pages':openModal('pagePick',paper('选择页码','Pages','<div class="pagePick">'+Array.from({length:bank?1:20},(_,j)=>B('savePage:'+j,num(j+1),'btn '+(Math.floor(slotIndex/6)===j?'red':''))).join('')+'</div>'));break;
 case 'starSave':if(slotStar.has(key))slotStar.delete(key);else slotStar.add(key);showPage();break;
 case 'protect':if(protectedSlots.has(key))protectedSlots.delete(key);else protectedSlots.add(key);showPage();break;
 case 'noteSave':openModal('memo',paper('档位备注','Memo',`<textarea id="noteField" maxlength="20" placeholder="写下想记住的一句话">${esc(slotNotes[key])}</textarea>`,action('close','','取消')+action('setNote','check','完成','red')));$('#noteField').focus();break;
 case 'setNote':slotNotes[key]=$('#noteField').value.trim();closeModal();showPage();break;
 case 'deleteSave':ask('删除这个档位？','档位 '+slotId(n)+' 的记录将被删除。','删除',()=>mockNotice('删除确认'));break;
 case 'resume':ask('继续切换前的位置？','恢复上次切换进度前的阅读位置。','继续',()=>go('story'));break;
 case 'operate':{const save=page==='save',over=save&&slotEntry(n);ask(save?over?'覆盖已有存档？':'保存到这个档位？':'读取此存档？','档位 '+slotId(n)+(over?' 中的记录将被替换。':save?' 将记录当前阅读位置。':' 将恢复至「'+slotEntry(n)[2]+'」。<br>未保存的进度将丢失。'),save?over?'覆盖':'保存':'读取',()=>{if(!save)go('story');mockNotice(save?'保存确认':'读档画面')});break}
 default:return false
 }return true
}

