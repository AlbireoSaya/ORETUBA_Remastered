'use strict';
const study=document.getElementById('study');
const readings=[
 ['仰视','教堂为什么显得那么高？','向日葵的花盘贴近镜头，远处的尖顶几乎戳到画框。两者之间没有地平线把视线拦住。站在花丛里仰望的视角，让人很容易想起小时候觉得夏天很长的感觉。','这幅双城图把两边的建筑压到同一片云层里。沿玻璃幕墙向右看，视线越过中央的光，最后落到城堡的尖顶。中间这条横向动线值得完整保留。'],
 ['色彩','先看到夏天，才读到“暑假”','深蓝色天空占了最大的面积。明黄花盘和浓绿叶片从下方涌上来，白色教堂在两种强色之间留出一块安静的亮面。花盘有大有小，形成了从近处通往门廊的距离。','这张画的暖色很少，日光和浅金色的笔触已经足够。菜单用深蓝字，选中时只在字下掠过一笔浅蓝，让最亮的位置留在两座城之间。'],
 ['题字','大字定节奏，小猫补齐空白','看右上角这版中文题字。“的”和“与”缩小错落，四个实词有各自的重音。第二行左边的白猫填住短行的空缺，尾巴把视线带回文字。深色投影让白字跨过云层也读得清。图上的汉化署名说明这是一幅中文化画面。','原有 Logo 里的日文、西文、雪花和翅膀本身就有主次。上方留白只放这一枚标志，按整组笔画的重心居中。'],
 ['菜单','让花从按钮后面接着长','从第一行蓝天到最后一行花叶，半透明的深蓝把复杂背景压在相近的亮度里。白色菜单字始终清楚。外框左上、右下的曲线走向相反，把画面收在两个角之间。','水彩画纸的下缘有一段天然的空白，六项菜单沿它排成一行。中文负责辨认功能，较小的英文沿用 Logo 中的斜体节奏。'],
 ['4∶3','直接裁成 4∶3 会丢掉什么？','原图是 1920 × 1080。现在两侧的暗区各宽 240 像素，中间恰好是 1440 × 1080。右侧题字会被切去一部分，左边的近景向日葵和两角装饰也会缺失。','水彩双城底图与 1440 × 1080 的窗口同为 4∶3，可以完整显示。上下留白分别承接原标志和菜单，避免裁掉两端的街景和城堡。']
];
study.innerHTML=`<header><div><small>标题画面赏析</small><h2 id="topic">向日葵的教会与长长的暑假</h2></div><button type="button" id="studyClose" aria-label="关闭解读">${icon('close')}</button></header>
<div class="spread"><div class="plate"><div class="sourceView"><img alt="用户提供的中文标题界面，左侧是教堂，右侧是游戏标题和菜单" src="X-冬日晴空-r17/reference.png"><div class="gate"></div></div>
<div class="caption"><span>你提供的中文标题画面　·　1920 × 1080</span><button id="crop" type="button"></button></div></div>
<div class="essay"><nav aria-label="解读章节">${readings.map(([k],i)=>`<button type="button" data-at="${i}">${k}</button>`).join('')}</nav>
<h3 id="subj"></h3><p id="read"></p><h4>回到柳木原</h4><p id="apply"></p></div></div>`;
let part=0;
function showMask(on){
 study.classList.toggle('guide',on);
 const btn=document.getElementById('crop');
 btn.setAttribute('aria-pressed',String(on));btn.textContent=on?'还原完整画幅':'显示 4∶3 裁切范围'
}
function setPart(i){
 part=(i+readings.length)%readings.length;
 document.getElementById('subj').textContent=readings[part][1];
 document.getElementById('read').textContent=readings[part][2];
 document.getElementById('apply').textContent=readings[part][3];
 study.querySelectorAll('[data-at]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===part)));
 showMask(part===4)
}
function openStudy(){study.showModal();setPart(0)}
study.addEventListener('click',event=>{
 event.stopPropagation();
 const b=event.target.closest('button');
 if(b?.id==='studyClose')study.close();
 else if(b?.id==='crop')showMask(!study.classList.contains('guide'));
 else if(b?.hasAttribute('data-at'))setPart(+b.dataset.at);
 else if(event.target===study){
 const r=study.getBoundingClientRect();if(event.clientX<r.x||event.clientX>r.right||event.clientY<r.y||event.clientY>r.bottom)study.close()
 }
});
study.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();setPart(part+(e.key==='ArrowRight'?1:-1));study.querySelector('[data-at="'+part+'"]').focus()}});
