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

const bird=svg('<path d="M5 46Q27 15 51 40Q77 7 109 19Q74 22 53 52Q29 27 5 46" fill="currentColor"/><path d="M23 18Q37 3 49 15Q61 1 76 4Q59 8 50 21Q38 11 23 18" fill="currentColor" opacity=".65"/>','0 0 116 60','bird');

// Five original sets of menu marks, ornaments, and reading cursors.
const carriage=svg(`<g stroke="currentColor" stroke-width="3.8" stroke-linecap="round" stroke-linejoin="round"><rect x="15" y="13" width="42" height="44" rx="9"/><path d="M26 8h20M36 8v5M22 22h28v16H22zM36 22v16M26 57l-7 9M46 57l7 9M23 62h26"/><circle cx="25" cy="47" r="1.7" fill="currentColor"/><circle cx="47" cy="47" r="1.7" fill="currentColor"/></g>`,'0 0 72 72','carriage')
const routePath=svg(`<g stroke-linecap="round" fill="none"><path d="M-44 733 H24 Q81 733 81 678 V456 Q81 424 46 404 L-18 375" stroke="#a3d9e0" stroke-width="5"/><path d="M-10 17H57 Q121 17 121 77V569Q121 643 192 643H258Q328 643 394 693" stroke="#2489a0" stroke-width="7"/><path d="M-10 32H44 Q106 32 106 92V493Q106 560 53 560H-20" stroke="#e0ac50" stroke-width="3"/><g fill="#fff" stroke="#006884" stroke-width="3">${[[53,17],[289,647],[318,658],[354,672]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="7"/>`).join('')}</g></g>`,'0 0 420 760','routePath');
const transit=svg(`<g stroke="currentColor" stroke-width="1.8"><path d="M12 10h365q30 0 45 17l39 40q18 15 45 15h550" fill="none"/><path d="M186 10h81q30 0 45 17l49 50q18 15 45 15h720" stroke="#cca250"/>${[515,702,764,900].map(x=>`<circle cx="${x}" cy="82" r="5.2" fill="#fcfcf5"/>`).join('')}</g>`,'0 0 1127 113','transit')
const note=svg(`<g fill="currentColor"><path d="M25 7l31-6-1 40h-4l1-29-23 5-1 31h-4z"/><ellipse cx="17" cy="49" rx="12" ry="8" transform="rotate(-24 17 49)"/><ellipse cx="45" cy="41" rx="12" ry="8" transform="rotate(-24 45 41)"/></g>`,'0 0 64 62','note');
const bow=svg(`<g stroke="#893846" stroke-width="1.2" stroke-linejoin="round"><path d="M61 50Q50 98 13 118L42 114L47 135Q79 94 70 49M68 52Q83 94 118 92L105 77L118 67Q86 65 72 48Z" fill="#9b2a42"/><path d="M63 39Q17 -13 6 12Q-9 65 22 63Q47 64 65 49M69 41Q103 -12 119 14Q141 59 111 58Q89 59 67 47Z" fill="#ad344a"/><path d="M64 42Q20 21 11 37T63 48M65 43Q102 20 117 32T70 49" fill="#742537"/></g><path d="M10 18Q11 3 35 24M93 25Q112 5 117 26M25 108Q41 97 52 74M81 65L105 78" stroke="#ffcdb9" stroke-width="2.2" opacity=".85"/>
<g fill="#fffbe7" stroke="#b18246">${repeat(7,i=>`<ellipse cx="66" cy="35" rx="4.7" ry="9" transform="rotate(${i*360/7} 66 45)"/>`)}<circle cx="66" cy="45" r="7.5" fill="#f2cb8b"/><circle cx="64" cy="43" r="4"/><path d="M66 57V72" stroke-width="2.5"/><circle cx="66" cy="77" r="6"/></g>`,'-4 -4 140 145','bow')
const score=svg(`<g stroke="currentColor">${repeat(5,i=>`<path d="M-4 ${43+i*9} C 119 ${5+i*12}, 166 ${150+i*9}, 323 ${85+i*10} S 676 ${-58+i*15},804 ${77+i*10}" stroke-width="1.35"/>`)}</g>${[[65,61,-21],[159,104,-8],[196,125,-6],[294,114,-25],[433,38,-30],[508,21,-12],[540,18,-11],[678,49,7],[727,63,21]].map(([x,y,r])=>`<g transform="translate(${x} ${y}) rotate(${r})"><ellipse rx="9" ry="6" fill="currentColor"/><path d="M8 0V-42" stroke="currentColor" stroke-width="2.6"/></g>`).join('')}`,'0 -38 800 233','score')
const fleur=svg(`<g stroke="currentColor" stroke-width="1.25" stroke-linecap="round">${repeat(2,i=>`<g transform="translate(${i*352},0) scale(${i?-1:1},1)"><path d="M1 21Q60 18 124 21C158 23 152 3 138 7C127 11 137 21 141 13M121 20Q146 18 151 27C163 49 172 21 156 26Q152 28 158 31M145 18Q163 24 176 7"/><path d="M106 20L139 24L124 27Z" fill="currentColor"/><circle cx="99" cy="20" r="2.8" fill="currentColor"/></g>`)}<path d="M176 5l8 16-8 16-8-16Z"/><circle cx="176" cy="21" r="3.8" fill="currentColor"/></g>`,'0 0 352 42','fleur')
const crane=svg(`<path fill="#d5432e" d="M2 37L40 21L74 59L117 4L99 55L144 18L116 65L140 94L76 78L34 29Z"/><path fill="#95272a" d="M2 37L40 21L34 29ZM34 29L76 78L74 59L40 21ZM76 78L99 55L116 65Z"/><path fill="#fc9c78" d="M74 59L117 4L76 78ZM116 65L144 18L99 55Z"/><path fill="#be2e20" d="M76 78L116 65L140 94Z"/><path d="M76 78L116 65L140 94M76 78L117 4" stroke="#ffb38c" stroke-width="1.4"/>`,'0 0 146 100','crane');
const waves=svg(repeat(3,j=>repeat(9,i=>`<g transform="translate(${i*62-(j%2)*31} ${j*28+60})">${repeat(5,k=>`<path d="M-${30-k*6} 0a${30-k*6} ${30-k*6} 0 0 1 ${60-k*12} 0" stroke="currentColor" stroke-width="1.3" ${k===0?'fill="#fff8ec"':''}/>`)}</g>`)),'0 0 462 107','waves')
const moon=svg(`<path d="M51 7C21 24 44 69 75 45C73 72 30 83 14 52C1 24 29 1 51 7Z" fill="currentColor"/>${star(55,27,1)}${star(70,11,.44)}`,'0 0 80 80','moon')
const planet=svg(`<g stroke="currentColor" stroke-width="1.3"><circle cx="45" cy="45" r="21"/><ellipse cx="45" cy="45" rx="44" ry="10" transform="rotate(-32 45 45)"/><path d="M24 45a21 21 0 0 0 42 0"/><circle cx="45" cy="45" r="29" stroke-dasharray="2 7"/></g>${star(45,45,1.2)}${star(13,24,.56)}${star(68,69,.58)}`,'0 0 90 90','planet')
const constellations=svg(`<path d="M13 219L110 179L325 77L538 141L743 48L958 91L1170 24L1284 76M325 77L392 13L470 49L538 141M958 91L1060 156L1081 202" stroke="#f6fcff" stroke-width="1.6" opacity=".74"/>${[[392,13],[470,49],[1060,156],[1081,202],[34,87],[856,212]].map(([x,y])=>star(x,y,.8,'white')).join('')}`,'0 0 1280 238','constellation')
const whale=svg(`<g fill="currentColor"><path d="M6 65C4 44 38 14 84 25C131 37 155 73 219 47C245 36 239 18 270 16Q263 30 253 34Q270 27 287 55Q268 54 245 44C210 70 173 99 100 88Q76 108 56 103L68 82C27 84 6 78 6 65Z"/><path d="M86 58Q137 58 168 106Q120 102 86 58Z"/></g><g stroke="#362d69" stroke-width="1.4"><path d="M9 60Q36 73 81 64M11 66Q38 76 62 73M19 72L23 73M30 76L34 77M103 69Q134 78 148 95"/><circle cx="68" cy="54" r="2" fill="#362d69"/></g>${star(157,27,1.3)}${star(200,11,.89)}`,'0 0 290 115','whale')

const cup=svg(`<g stroke="currentColor" stroke-width="2.8" stroke-linecap="round"><path d="M12 34H71Q67 67 43 67Q18 67 12 34ZM69 39Q91 34 83 48Q78 56 62 55M5 67Q44 76 80 67M32 27C24 18 39 17 34 8M45 26C34 16 55 13 47 3M56 27C51 20 62 15 58 12"/></g>`,'0 0 92 78','cup')
const paw=svg(`<g fill="currentColor"><path d="M12 42C8 36 16 31 20 24S32 17 37 25S50 36 44 42S34 41 27 41S17 48 12 42"/><ellipse cx="8" cy="23" rx="5" ry="7" transform="rotate(-30 8 23)"/><ellipse cx="20" cy="11" rx="5.5" ry="8" transform="rotate(-15 20 11)"/><ellipse cx="34" cy="10" rx="5.5" ry="8" transform="rotate(19 34 10)"/><ellipse cx="46" cy="22" rx="5" ry="7" transform="rotate(29 46 22)"/></g>`,'0 0 55 50','paw')
const kitten=svg(`<g stroke="#5e4736" stroke-linecap="round" stroke-linejoin="round" stroke-width="3"><path d="M28 95Q13 71 22 53L27 12Q30 4 63 31Q84 24 105 31Q137 -3 139 15L144 53Q153 78 135 95Z" fill="#fffbef"/>
<path d="M23 52L28 12Q31 7 60 31Q41 30 23 52M105 32Q136 0 138 16L143 53Q125 34 105 32" stroke="none" fill="#db9f64"/>
<path d="M34 31L38 22L48 31M124 32L132 22L133 34" stroke="#a45842" fill="#ebb298" stroke-width="1.4"/>
<path d="M63 31Q78 27 98 31L91 47L83 40L77 50Z" fill="#e3b781" stroke="none"/>
<g class="blink" stroke="none" fill="#513931"><ellipse cx="58" cy="63" rx="4" ry="6"/><ellipse cx="110" cy="63" rx="4" ry="6"/></g><path d="M80 70h8L84 74Z" fill="#d49380" stroke-width="1.7"/><path d="M74 76Q80 80 84 74Q89 81 94 76M35 69L7 64M33 76L5 80M130 69L158 61M131 76L159 79" stroke-width="2"/>
<path d="M17 97Q22 80 44 86Q55 90 54 104Q50 115 34 113Q14 112 17 97M110 98Q117 80 136 86Q149 92 147 106Q141 118 122 113Q107 111 110 98Z" fill="#fff9e9"/><path d="M30 106L31 112M40 106L42 112M123 106L122 112M134 106L133 112" stroke-width="2"/></g>`,'0 0 163 117','kitten')
const sprout=svg(`<g stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M5 5Q49 65 142 61M39 37Q39 19 26 7M85 55Q65 53 49 68M49 42Q70 48 91 36"/><path d="M53 45Q59 17 40 3Q30 25 53 45M35 33Q8 11 6 42Q27 45 35 33M102 59Q98 29 69 23Q62 47 102 59M84 55Q55 46 47 74Q64 77 84 55" fill="currentColor" opacity=".85"/></g>`,'0 0 150 82','sprout')
const emblem=[carriage,note,crane,planet,cup];
const cursor=[carriage,note,crane,icon('spark'),paw];
function effects(t){
 if(t===2)return '';
 const num=[17,31,0,45,16][t];
 return '<div class="effects">'+repeat(num,i=>{
 const x=((i*823+183)%981)/10,y=((i*173+87)%914)/10;
 return `<i style="left:${x}%;top:${y}%;--t:${4+(i*29%93)/10}s;--d:-${(i*117%133)/10}s;--s:${3+i*47%8}px">${t===3&&i%3===0?icon('spark'):''}</i>`
 })+'</div>'
}
