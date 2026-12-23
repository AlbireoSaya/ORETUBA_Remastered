'use strict';
const references=[
 [
  "X　无垢之空",
  "画幅与留白",
  "让白羽从蓝天中斜落，菜单沿着它让出的空隙展开。阅读时只保留角色名、台词和羽尖。",
  [
   [
    "AIR",
    "www.prot.co.jp/switch/air/system.html"
   ],
   [
    "苍之彼方的四重奏",
    "sprite.net/aokana/story"
   ],
   [
    "星之梦",
    "www.prot.co.jp/switch/planetarian/system.html"
   ],
   [
    "星之终途",
    "key.visualarts.gr.jp/kinetic/stella/"
   ]
  ]
 ],
 [
  "Y　柳木原三景",
  "同一地点的不同视角",
  "在同一个天际线上并置清晨、黄昏与夜晚。三道细色线从标题延伸到正文，分别呼应鹰志、鹫介与隼人。",
  [
   [
    "9-nine-",
    "9-nine-project.com/about/"
   ],
   [
    "Ever17",
    "game.mages.co.jp/infinity/ever17/"
   ],
   [
    "Little Busters!",
    "www.prot.co.jp/switch/lbc/system.html"
   ],
   [
    "Rewrite Harvest festa!",
    "www.prot.co.jp/psv/rewritehf/introduction.html"
   ]
  ]
 ],
 [
  "Z　镜中之国",
  "现实与异境",
  "柳木原的高楼倒映成格雷塔迦露德的尖塔。把水线放在屏幕中间，菜单和姓名栏都沿镜面对称展开。",
  [
   [
    "秽翼的尤斯蒂娅",
    "august-soft.com/eustia/gallery.html"
   ],
   [
    "ATRI",
    "atri-mdm.com/story/"
   ],
   [
    "海市蜃楼之馆",
    "dramaticcreate.com/fatamorgana/story.html"
   ],
   [
    "魔法使之夜",
    "typemoon.com/products/mahoyo/keyword.html"
   ]
  ]
 ],
 [
  "AA　屋顶初雪",
  "季节与记忆",
  "把冬天留在栏杆上的积雪和两只靠在一起的雀鸟里。竖行菜单顺着落雪，正文只在细线尽头留下小鸟。",
  [
   [
    "Kanon",
    "www.prot.co.jp/switch/kanon/system.html"
   ],
   [
    "WHITE ALBUM2",
    "aquaplus.jp/wa2/story.html"
   ],
   [
    "樱之刻",
    "www.makura-soft.com/sakuranotoki/"
   ],
   [
    "GINKA",
    "store-jp.nintendo.com/item/software/D70010000080524"
   ]
  ]
 ],
 [
  "AB　夜隼",
  "都市剪影与阅读节奏",
  "隼人的夜街藏在振翅的轮廓里。把街头霓虹压成两根短线，搭配斜切的菜单和紧凑的图标。",
  [
   [
    "STEINS;GATE",
    "steinsgate.jp/sgflash.html"
   ],
   [
    "月姬",
    "typemoon.com/products/tsukihime/"
   ],
   [
    "LOOPERS",
    "key.visualarts.gr.jp/kinetic/loopers/manual/index.html"
   ],
   [
    "WHITE ALBUM",
    "aquaplus.jp/wa/system.html"
   ]
  ]
 ]
];

const referenceBox=document.querySelector('#sources');
referenceBox.innerHTML=`<header><h2>设计参照</h2><span>20 部作品</span><button data-do="doneRefs" aria-label="关闭参照">×</button></header>
<p>从<a href="https://game.mages.co.jp/oretsuba/outline.html" target="_blank" rel="noopener noreferrer">《我们没有翅膀》</a>的柳木原与原版对白框出发。原版把羽毛放在蓝紫圆弧的两端，这轮沿用把装饰留在文字之外的思路。下列链接为各作的故事、画廊或系统介绍，说明文字是本次的设计取舍。</p>
${references.map(([name,theme,desc,links],j)=>`<section class="t${j}"><h3>${name}<small>${theme}</small></h3><p>${desc}</p><div>${links.map(([label,url])=>`<a href="https://${url}" rel="noopener noreferrer" target="_blank">${label} ↗</a>`).join('')}</div></section>`).join('')}`;
referenceBox.addEventListener('click',e=>{if(e.target!==referenceBox)return;const r=referenceBox.getBoundingClientRect();if(e.clientX<r.x||e.clientX>r.right||e.clientY<r.y||e.clientY>r.bottom)referenceBox.close()});
