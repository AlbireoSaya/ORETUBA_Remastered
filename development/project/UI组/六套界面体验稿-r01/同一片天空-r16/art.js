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


const quill=svg(`<path d="M4 93Q19 77 29 58Q35 30 82 21Q121 13 139 1Q130 23 106 35L125 28Q96 57 66 60L81 61Q61 72 36 67L41 71L26 71L6 96Z" fill="currentColor"/><path d="M7 90Q43 49 67 43Q108 26 135 5M41 55L51 40M50 51L64 56M65 44L78 29M77 39L98 39M93 32L107 19" fill="none" stroke="#6487b9" stroke-opacity=".65" stroke-width="1.75"/>`,'0 0 143 99','quill')
const featherTip=svg(`<g fill="currentColor"><path d="M14 153Q-6 110 20 76Q39 54 89 44Q124 37 153 5Q149 30 127 47Q156 37 177 0Q155 57 104 65Q90 67 82 71Q124 63 137 67Q109 83 73 83Q68 83 57 89L98 88Q78 98 51 103Q39 105 35 109L65 108Q39 125 29 121L32 125Q19 124 14 153Z"/><path d="M20 136Q12 175 39 201Q8 190 7 146ZM18 132Q16 157 28 177Q21 163 25 133Z"/></g><path d="M12 139Q17 76 86 61Q145 48 164 20" stroke="#8cb2da" stroke-width="2.2" opacity=".77"/>`,'0 0 180 209','edgewing')
const soar=svg(`<path fill="currentColor" d="M2 13Q35 12 48 31Q55 20 96 7Q84 18 65 22Q55 26 51 39L46 35Q36 20 2 13Z"/><path fill="currentColor" d="M42 27L51 30L56 24L52 32L55 39L48 36L42 43L45 34Z"/>`,'0 0 100 48','soar')
const flight=svg(`<g fill="currentColor"><path d="M19 58Q45 42 72 56Q79 31 129 14Q90 39 82 65L84 76L68 65Q45 46 19 58"/><path d="M2 22Q21 10 37 19Q53 2 80 4Q56 7 39 28Q24 14 2 22M107 74Q125 63 141 71Q152 53 179 50Q157 56 143 79Q126 68 107 74"/></g>`,'0 0 180 82','flight')
const crest=svg(`<g stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M52 7L67 36L52 67L36 36ZM52 19L58 36L52 54L45 36Z"/><path d="M36 36Q12 32 5 12Q16 20 28 21Q39 23 41 29M68 36Q91 32 99 12Q88 20 76 21Q65 23 63 29M18 29Q22 44 38 40M86 29Q82 44 66 40M19 45Q35 51 41 46M85 45Q69 51 63 46M24 56Q44 45 52 75Q60 45 80 56"/></g>${star(52,36,.62)}`,'0 0 104 78','crest')
const reflection=svg(`<g stroke="currentColor" stroke-width="1.4">${repeat(2,j=>`<g transform="translate(${j*540} 0) scale(${j?-1:1} 1)"><path d="M1 48H192Q221 48 237 30L255 12M145 48Q206 62 224 56Q246 49 251 60L267 78M246 20L232 22L240 28M210 48L224 41L236 48L224 55Z"/><path d="M88 48L108 44L160 48L109 52Z" fill="currentColor"/></g>`)}</g>${star(270,48,1.2)}${star(270,8,.4)}`,'0 0 540 87','reflection')
const sparrows=svg(`<path d="M7 66Q28 59 42 42Q64 25 68 24Q79 6 93 18L100 25L109 27L99 33Q96 53 82 58L70 59L61 67L56 66L60 57L41 58L12 74L26 62Z" fill="currentColor"/><path fill="currentColor" d="M109 29L117 25Q124 6 140 17L150 26Q158 36 149 40Q176 49 199 64L172 57L186 67L156 58L141 57L147 66L134 58L125 58L123 66L120 65L121 57Q108 54 114 33ZM136 27Q151 -3 178 2Q157 6 154 28Z"/><path d="M31 53Q70 46 73 31M135 32Q139 46 156 50" stroke="#fff5e6" stroke-width="2" opacity=".68"/><circle cx="88" cy="24" r="2.4" fill="#fff5ed"/><circle cx="126" cy="23" r="2.4" fill="#fff5ed"/>`,'0 0 201 76','sparrows')
const falcon=svg(`<path d="M2 53Q3 43 20 42L33 40L114 2L83 24L138 7L98 31L126 23L85 48L63 52L100 75L66 65L80 78L36 57L26 49Q7 45 2 53" fill="currentColor"/><path d="M51 42L98 22L74 39L44 46Z" fill="#76dafa"/><path d="M12 44L23 43L17 46Z" fill="white"/>`,'0 0 139 83','falcon')
const emblem=[quill,flight,crest,sparrows,falcon]
function motes(t){
 if(t===4)return '';
 return '<div class="motes">'+repeat([16,9,13,26][t],i=>`<i style="left:${(73*i+17)%99}%;top:${(i*47+23)%98}%;--s:${2+i*13%5}px;--d:-${(i*37%149)/10}s;--t:${7+i*17%11}s">${i%4===0&&t===2?icon('spark'):''}</i>`)+'</div>'
}
