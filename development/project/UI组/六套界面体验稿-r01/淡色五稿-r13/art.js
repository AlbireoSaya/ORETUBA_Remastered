'use strict';
const paths={
 log:'M5 5h14v15H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h13M8 9h7m-7 4h6M4 16h15',
 auto:'M4 7a9 9 0 1 1-1 8M3 3v5h5M10 8l6 4-6 4z',
 skip:'M3 6l8 6-8 6zM12 6l8 6-8 6z',
 save:'M4 5v15h16V5H4M7 5v6h9V5M8 20v-6h8v6M13 7v2',
 load:'M3 18V6h6l2 3h9v4M3 19l3-7h16l-3 7z',
 flow:'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
 config:'M4 6h8m4 0h4M4 12h2m4 0h10M4 18h10m4 0h2M16 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0M10 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0M18 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
 hide:'M2 12Q12 -2 22 12Q12 26 2 12M9 12a3 3 0 1 0 6 0 3 3 0 0 0-6 0M3 21 21 3',
 home:'M2 11l10-8 10 8m-3-2v11h-5v-6h-4v6H5V9',
 gallery:'M3 4h18v16H3zM3 17l6-6 5 5 3-3 4 4M18 9a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0',
 right:'M8 5l7 7-7 7',left:'M16 5l-7 7 7 7',down:'M6 9l6 6 6-6',
 full:'M3 9V3h6M15 3h6v6M3 15v6h6M15 21h6v-6',close:'M5 5l14 14M5 19 19 5',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3M12 20v3M1 12h3M20 12h3M4 4l2 2M18 18l2 2M4 20l2-2M18 6l2-2',
 heart:'M12 20 4 12C-2 5 8 0 12 7c4-7 14-2 8 5Z',
 back:'M4 12h16M10 6l-6 6 6 6',menu:'M4 6h16M4 12h16M4 18h16',
 tune:'M4 19h16M5 15l5-11 5 11M7 11h6M16 15l3-7 3 7',
 person:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 1 1 16 0',
 choice:'M4 18l5-6-5-6m7 12h9M11 6h9M11 12h9',story:'M3 5h18v12h-9l-5 4v-4H3zM7 9h10m-10 4h6',
 pause:'M8 5v14M16 5v14',play:'M7 4l12 8-12 8z',refresh:'M20 12a8 8 0 1 1-2-5M19 2v6h-6',
 check:'M4 12l5 5L20 6',spark:'M12 2Q12 12 22 12Q12 12 12 22Q12 12 2 12Q12 12 12 2Z'
};
const svg=(body,box,c='')=>`<svg class="${c}" aria-hidden="true" viewBox="${box}" xmlns="http://www.w3.org/2000/svg" fill="none">${body}</svg>`;
const icon=k=>svg(`<path d="${paths[k]}" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.65"/>`,'0 0 24 24','ico');
const repeat=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('');
const star=(x,y,s,c='currentColor')=>`<path fill="${c}" transform="translate(${x} ${y}) scale(${s})" d="M0-12Q.8-.7 9 0Q.8.7 0 12Q-.8.7-9 0Q-.8-.7 0-12"/>`;
const plane=svg('<path d="m3 36 82-30-28 55-13-17-16 12 3-15z" fill="#29a7c9"/><path d="m31 41 54-35-41 38-16 12z" fill="#167da9"/><path d="M3 36 85 6 31 41z" fill="#9fe5ef"/><path d="m28 56 16-12-8-4 49-34-54 35z" fill="#ecffff"/><path d="m36 40 21 21L85 6z" fill="#50c4d8"/>','0 0 88 68','plane');
const flight=svg(`<path d="M-30 138C223 30 341 93 700 45S1080 13 1320 45" stroke="#fff" stroke-width="2"/><path d="M-40 116Q100 74 330 72T870 27T1320 65" stroke="#65c3d6" opacity=".74"/><path d="M1030 34q58 47 128-6q35-27 12-25c-25 2-45 60 129 33" stroke="#2889ae" stroke-dasharray="5 6" stroke-width="1.5"/>${star(900,24,.9,'#f5b335')+star(330,71,1.22,'white')+star(1072,46,.6,'#329bbb')}`,'0 0 1280 156','flight');
function flower(x,y,r,c='#ed99a9',a=0){
 return `<g transform="translate(${x} ${y}) rotate(${a}) scale(${r})">${repeat(5,i=>`<path transform="rotate(${72*i})" d="M0 0C-13-3-15-21-4-25L0-20 4-25C15-19 12-4 0 0" fill="${c}" stroke="#fff9f5" stroke-width="1.1"/>`)}<circle r="5" fill="#fff3db"/>${repeat(8,i=>`<circle cx="${Math.cos(i*.7854)*7}" cy="${Math.sin(i*.7854)*7}" r="1.3" fill="#bb8651"/>`)}</g>`
}
const bloom=svg(`<path d="M14 100q84-100 201-75M65 65q54-17 102-10M82 56q77-20 116-49M5 111q36-25 50-81" stroke="#bc865c" stroke-width="1.5"/><g fill="#94b3a0"><path d="M98 42Q109 4 149 9Q129 33 98 42M161 31Q183 37 199 20Q189 39 161 31M76 66Q128 50 128 84Q102 81 76 66M27 88Q35 48 23 24Q7 49 27 88M54 52Q51 30 80 14Q78 39 54 52"/></g>${flower(64,59,1.2,'#e991a4',14)+flower(112,43,.88,'#f3b8bc',-24)+flower(152,58,.48,'#e9a8b3')+flower(28,93,.72,'#fff4ee')+flower(85,26,.55,'#fffdf6')+star(164,18,.74,'#b78b58')+star(14,68,.72,'#c79661')}`,'0 0 220 130','bloom')
const blossom=svg(flower(32,32,1.2,'#e995aa',16),'0 0 64 64','blossom')
const soda=svg(`<g stroke="#fff" stroke-width="3.5" fill="#e4feef" fill-opacity=".5"><circle cx="59" cy="81" r="32"/><circle cx="121" cy="42" r="23"/><circle cx="151" cy="99" r="10"/><circle cx="26" cy="23" r="9"/></g><path d="M39 75q5-13 15-14M109 38q4-8 10-8" stroke="white" stroke-width="5" stroke-linecap="round"/>${star(84,25,1.4,'#fff29e')+star(113,100,.86,'#ffc787')+star(10,50,.7,'#ffbd82')}`,'0 0 167 132','soda')
const moon=svg(`<g stroke="currentColor"><circle cx="70" cy="70" r="54" stroke-dasharray="1 4"/><circle cx="70" cy="70" r="46" opacity=".55"/><path d="M70 7v13m0 101v13M7 70h14m99 0h13M13 40l112 64M13 102l111-63" opacity=".6"/></g><path d="M75 31a39 39 0 1 0 32 55A37 37 0 0 1 75 31" fill="#e2bc83" stroke="#fffbf0"/>${star(88,49,1.2)+star(113,92,.85)+star(64,65,.65,'#fff')+star(53,100,.63,'#fff')}`,'0 0 140 140','moon')
const stars=svg(`<path d="M0 93 78 50l68 19 84-50 53 37 91-29 35 46 63-8" stroke="currentColor" opacity=".67"/>${[[0,93,.5],[78,50,1.1],[146,69,.7],[230,19,1.35],[283,56,1],[374,27,.75],[409,73,1],[472,65,.61]].map(([x,y,s])=>star(x,y,s)).join('')}${repeat(32,i=>`<circle cx="${(i*271.9)%465}" cy="${(i*i*43.3)%92}" r="${i%3+.6}" fill="currentColor" opacity=".65"/>`)}`,'-8 0 492 106','stars')
const bird=svg('<path d="M5 46Q27 15 51 40Q77 7 109 19Q74 22 53 52Q29 27 5 46" fill="currentColor"/><path d="M23 18Q37 3 49 15Q61 1 76 4Q59 8 50 21Q38 11 23 18" fill="currentColor" opacity=".65"/>','0 0 116 60','bird');
const emblem=[plane,blossom,soda,moon,bird];
const cosmos=svg(`<g stroke="currentColor"><circle cx="450" cy="450" r="368"/><circle cx="450" cy="450" r="357" stroke-dasharray="1 6"/><circle cx="450" cy="450" r="402" opacity=".3"/><ellipse cx="450" cy="450" rx="430" ry="313" transform="rotate(32 450 450)" opacity=".64"/><ellipse cx="450" cy="450" rx="461" ry="280" transform="rotate(-33 450 450)" opacity=".52"/>${repeat(72,i=>`<path d="M450 74v${i%3?9:18}" transform="rotate(${i*5} 450 450)"/>`)}</g>${repeat(13,i=>star(450+368*Math.sin(i*.4833),450+368*Math.cos(i*.4833),i%2?1:1.8))}`,'0 0 900 900','cosmos')
