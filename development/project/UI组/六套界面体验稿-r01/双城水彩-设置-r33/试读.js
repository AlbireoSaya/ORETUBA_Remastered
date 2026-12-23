'use strict';
const scenery=[['黄昏街角','bg13a','asu01'],['冬夜街灯','bg13b','asu01'],['晴空之下','asu21b'],['晴昼天台','bg02','asu01'],['深夜街角','miy14'],['柳木原','bg13']];
const dango=['「鹰志君，我叫你来看雪，你却一直盯着蛋糕。\\n　人家是『花不如团子』，你是『雪不如蛋糕』吧？」'.replace('\\n','\n'),['「花不如团子」是日本俗语，\n意思是比起风雅，更看重实惠。']];
const lines=[
 ['「等到零点的钟声一响，我们就去初诣。\n　今年，我想许个跟去年不一样的愿望。」',['新年第一次去神社或寺院参拜，\n在日本叫作「初诣」。','也有人等到正月头几天，\n才和家人一起去参拜。']],
 ['「听说那里的绘马是小鸟的形状。\n　鹰志君，你想在上面写什么？」',['「绘马」是用来许愿的小木牌。\n人们会把它挂在神社或寺院里。']],
 ['「我本来想赶在第一场雪落下来之前，把这条街从头到尾再走一遍。可是走到这里才发现，原来只要你在身边，就算一直站在这扇橱窗前，等到最后一班电车开走也没关系。我想过好多次，到底该怎样才能把那一天记住。后来才明白，哪怕只是街角的一块招牌，或者擦肩而过的人说了一句再普通不过的话，也会让我忽然想起那时候的天空，想起站在我身边的你。」',[]],
 dango
];
let part=0,leaf=0,chapterNo=0,chapterNames=['橱窗里的雪'],sheets=[],typing=0,timer=0,auto=false,fast=false,bubbleFrame=0,chapterTimer=0,bookmarked=true,isRead=false;
const currentScene=()=>changedScene?sceneId:0,sceneName=()=>scenery[currentScene()][0];
function changeScene(n){sceneId=(currentScene()+scenery.length+n)%scenery.length;changedScene=true;$$('.sceneName').forEach(el=>el.textContent=sceneName());fillScene()}
function line(){return [1,lines[part][0]]}
function drawText(){
 const box=$('.qBox');if(!box)return;
 [sheets,leaf]=distribute(box,leaf);
}
function updateScene(){
 const box=$('.qBox');if(!box)return;
 const font=val('对话字号'),lh=Math.max(font+val('行间距')+4,Math.ceil(font*1.26));
 const shade=val('对话框颜色'),light=shade===1||shade===3,alp=val('高对比度')?Math.max(.79,val('对话框不透明度')/100):val('对话框不透明度')/100;
 const outline=[0,.046,.083][val('文字描边')];
 box.style.cssText=`--ink:${['17 59 86','236 247 255','7 16 34','255 248 227'][shade]};--a:${alp};--qsize:${font}px;--qlh:${lh}px;--qfont:${['Hui,KaiTi,serif','SimSun,serif','"Noto Sans SC","Microsoft YaHei",sans-serif'][val('阅读字体')]};--edge:${outline*font}px;--stroke:0px`;
 box.classList.toggle('pale',light);box.classList.toggle('tint',isRead&&!!val('已读文字变色'));
 box.classList.toggle('noSpeaker',!val('姓名显示'));
 $('.by26').hidden=!val('姓名显示');
 $('.qBar').dataset.view=val('底部工具栏');
 drawText();
 $('.illust').style.filter='brightness('+val('画面亮度')/100+')';
}
function note32(live=false,force=false){
 cancelAnimationFrame(bubbleFrame);
 const slip=$('#slip31'),info=$('.qMini [data-a="annotate"],.noteIcon');if(!slip||!info)return;
 const texts=lines[part][1],mode=val('显示方式'),n=texts.length;
 const hint=$('#noteHint');if(hint){
  const type=n===1?'单页 · 停留 '+val('单页停留时间')+' 秒':'两页 · 每 '+val('多页翻页间隔')+' 秒翻页';
  hint.textContent=mode===2?'注释已关闭':mode===1&&!force?'点击右侧图标查看注释':type;
  $('[data-a="replay"]').disabled=mode===2;
 }
 info.hidden=!n||mode===2;slip.hidden=info.hidden||(!force&&mode===1);
 info.classList.toggle('attached',!slip.hidden);
 if(slip.hidden){slip.replaceChildren();return}
 const size=val('注释字号');
 slip.style.width=(394+Math.max(0,size-23)*16)+'px';
 slip.style.setProperty('--bs',size+'px');slip.style.setProperty('--bl',Math.ceil(size*1.5)+'px');
 slip.style.setProperty('--bo',[0,1.5,2.8][val('注释描边')]+'px');
 slip.innerHTML=bubble31(Math.max(...texts.map(t=>t.split('\n').length)),val('显示页码')?n:1);
 const word=$('.words31'),folio=$('.folio31');
 const step=val('多页翻页间隔')*1000,end=n>1?n*step:val('单页停留时间')*1000;
 const fade=!!val('淡入淡出')&&!val('减少动态效果');
 let last=performance.now(),elapsed=0,index=-1;
 function stepFrame(now){
  if(!document.hidden&&!panel&&!(val('悬停暂停计时')&&slip.matches(':hover')))elapsed+=Math.min(now-last,150);
  last=now;
  if(live&&elapsed>=end){if(hint)hint.textContent='播放完毕，点击图标可再次查看';slip.hidden=true;info.classList.remove('attached');return}
  const i=live?Math.min(n-1,Math.floor(elapsed/step)):0;
  if(index!==i){
   index=i;word.textContent=texts[i];if(folio)folio.textContent=(i+1)+' / '+n
  }
  const a=live&&fade?clamp(Math.min(elapsed/380,(end-elapsed)/480),0,1):1;
  slip.style.opacity=a*a*(3-2*a);
  if(live)bubbleFrame=requestAnimationFrame(stepFrame)
 }
 stepFrame(last)
}
function readPage(animate=true){
 clearInterval(typing);clearTimeout(timer);typing=0;
 const target=$('.qText'),letters=Array.from(sheets[leaf]||'');
 if(!target)return;
 const next=()=>{if(auto||fast)timer=setTimeout(()=>{if(panel||document.hidden||$('.shell').classList.contains('vanish')){next();return}advance()},fast?Math.max(100,700-val('快进速度')*6):val('自动阅读间隔')*1000+(val('根据字数调节停顿')?letters.length*20:0))};
 const speed=val('文字速度');if(!animate||fast||speed>=100||val('减少动态效果')){next();return}
 target.textContent='';let pos=0;
 typing=setInterval(()=>{
  if(panel||document.hidden)return;
  target.textContent+=letters[pos++];if(pos===letters.length){clearInterval(typing);typing=0;next()}
 },Math.max(12,111-speed))
}
function chapterMotion(){
 clearTimeout(chapterTimer);const el=$('.episode28');if(!el)return;
 const seconds=[0,4,7,10][val('章节标题时长')];
 el.classList.remove('show');void el.offsetWidth;
 if(trial&&seconds){el.classList.add('show');chapterTimer=setTimeout(()=>el.classList.remove('show'),seconds*1000-600)}
}
function fillScene(animate=false){
 cancelAnimationFrame(bubbleFrame);
 if(!trial&&config!==1){
  scene.hidden=true;scene.replaceChildren();
  if(config===9)note32();
  return
 }
 if(trial)$('.specimen')?.remove();
 scene.hidden=false;
 const [,b,s]=scenery[currentScene()];
 const tools=['log','auto','skip','save','load','map','settings','hide','home'];
 const items=['历史','自动','快进','存档','读档','流程图','设置','隐藏','标题'].map((t,i)=>btn('tool:'+i,tools[i],t,(i===1&&auto||i===2&&fast)?'readingNow':''));
 items.splice(3,0,seekButton(-1),seekButton(1));
 const mini=I('hear:语音音量','volume','重听本句')+I('bookmark','heart','收藏本句',bookmarked?'love':'')+I('annotate','info','查看注释');
 const old=$('.episode28'),keep=old&&trial;
 scene.innerHTML=`<div class="shell sample26"><div class="illust"><img class="wall" alt="" src="${bg(b)}">${s?'<img class="figure" alt="" src="'+face(s)+'">':''}</div>
  ${trial?'<div class="chapterHot"></div>'+chapterLabel(false)+B('leave',menuGlyph,'menu28','返回设置'):''}
  <section class="qBox lower27 lookA alignB" aria-label="剧情对白">
  <div class="qGlass"></div><div class="by26">${B('voice','渡来明日香','qName')}</div><div class="qMini">${mini}</div>
  <p class="qText"></p><div class="cue26"></div><nav class="qBar">${items.join('')}</nav></section><aside id="slip31" hidden></aside></div>`;
 if(keep)$('.episode28').replaceWith(old);
 if(trial){$('.chapterHot').onpointerenter=()=>{if(val('左上角唤回章名'))$('.episode28').classList.add('manual')};$('.chapterHot').onpointerleave=()=>$('.episode28').classList.remove('manual')}
 updateScene();note32(trial);if(trial)readPage(animate);
}
function playTrial(chapter=false){
 closeFloat();clearInterval(typing);clearTimeout(timer);auto=fast=false;part=(config===9&&part===3)?3:0;leaf=0;isRead=false;trial=true;
 plane.classList.add('trial');app.inert=true;dismiss();fillScene(!chapter);chapterMotion()
}
function leaveTrial(){
 clearInterval(typing);clearTimeout(timer);cancelAnimationFrame(bubbleFrame);clearTimeout(chapterTimer);
 timer=typing=0;trial=auto=fast=isRead=false;part=leaf=0;app.inert=false;dismiss();render()
}
function advance(){
 if(!trial||panel)return;
 const shell=$('.shell');
 if(shell.classList.contains('vanish')){shell.classList.remove('vanish');return}
 if(typing){clearInterval(typing);typing=0;drawText();readPage(false);return}
 if(leaf+1<sheets.length){leaf++;drawText();readPage();return}
 const end=part===lines.length-1;
 if(end){auto=fast=false;isRead=true}
 part=(part+1)%lines.length;leaf=0;fillScene(true)
}
document.fonts.ready.then(()=>{if(!typing)drawText()})
