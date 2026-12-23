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
const feather=svg(`<path fill="currentColor" d="M4 83Q20 62 31 48Q48 16 105 16Q142 16 163 1C153 19 137 29 114 34L128 34Q120 45 100 48L65 53L89 55Q70 67 43 60L49 64L31 62L24 65Q16 72 4 83Z"/><path d="M4 83Q31 45 70 39Q127 28 160 4" stroke="#a3c0d8" opacity=".8" stroke-width="2.1"/><path d="M43 37L50 43L62 60M60 28L69 39L77 47M81 21L91 33L98 40M98 19L110 28L114 31M115 18L123 23" stroke="#a3c0d8" opacity=".42" stroke-width="1.5"/>`,'0 0 167 85','feather');
const flock=svg([[46,109,1],[200,67,.55],[302,148,.73],[563,35,.35],[913,119,.48],[807,67,.84],[1068,37,.96],[1000,180,.28]].map(([x,y,n])=>`<path transform="translate(${x} ${y}) scale(${n}) rotate(${n>.7?-12:12})" d="M0 0Q24 -12 44 9Q59 -8 95 -1Q63 -3 44 19Q28 0 0 0Z" fill="currentColor"/>`).join(''),'0 0 1190 240','flock');
const floating=[[11,25,126,-15],[23,10,56,7],[71,11,78,137],[83,39,158,-141],[66,55,42,9],[5,71,42,-86],[87,87,103,145],[24,60,66,-55],[2,5,57,120],[92,9,39,60]].map(([x,y,n,r],i)=>`<i class="quill" style="left:${x}%;top:${y}%;width:${n}px;rotate:${r}deg;animation-delay:-${i*1.6}s">${feather}</i>`).join('');
const lights=svg(repeat(60,i=>star((i*i*137+23)%1280,i*97%960, .15+(i*23%20)/36,'white')),'0 0 1280 960','lights');
const dial=svg(`<g stroke="currentColor"><circle cx="300" cy="300" r="295" stroke-width="2.5"/><circle cx="300" cy="300" r="288"/><circle cx="300" cy="300" r="215"/><circle cx="300" cy="300" r="210" stroke-width="2"/><circle cx="300" cy="300" r="11"/>
${repeat(60,i=>`<path transform="rotate(${i*6} 300 300)" d="M300 17v${i%5?7:18}" stroke-width="${i%5?1:4}"/>`)}
<path d="M300 300L237 66M300 300L454 390" stroke-width="3"/><path d="M300 300L267 220L237 66L279 217Z M300 300L384 340L454 390L379 350Z" fill="currentColor"/></g>
${['XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI'].map((n,i)=>`<text x="300" y="69" text-anchor="middle" font-family="Georgia" font-size="36" transform="rotate(${i*30} 300 300)" fill="currentColor">${n}</text>`).join('')}`,'-4 -4 608 608','dial');
const knot=svg(`<g stroke="currentColor" stroke-width="2.3"><path d="M34 1V65Q1 113 5 77T53 55Q69 76 58 86Q54 94 34 68V129M14 73L34 49L54 73L34 95Z"/><path d="M34 40l21 24L34 87L13 64Z"/><circle cx="34" cy="67" r="6" fill="currentColor"/><circle cx="34" cy="112" r="4" fill="currentColor"/><path d="M26 177Q33 150 31 120M42 177Q35 144 37 120M34 125v55" stroke-width="4"/></g>`,'0 0 68 185','knot');
const disk=svg(`<circle cx="120" cy="120" r="117" fill="#273469" stroke="#fff" stroke-width="3"/>
${repeat(15,i=>`<circle cx="120" cy="120" r="${110-i*4.2}" stroke="${i%4?'#90aad6':'#d8fffc'}" opacity=".45"/>`)}
<path d="M120 120L39 41Q70 8 114 8L120 120L204 194Q170 231 126 232Z" fill="#a0daf3" opacity=".42"/><circle cx="120" cy="120" r="47" fill="#fff490"/><path fill="#ff6f83" d="M77 102A47 47 0 0 1 163 138Z"/>
<circle cx="120" cy="120" r="9" fill="#fff"/>`,'0 0 240 240','disk');
const signal=svg(repeat(23,i=>{let m=2+Math.abs(Math.sin(i*1.13)*Math.sin(i*.31))*15;return `<path d="M${i*6+3} ${20-m}v${m*2}" stroke="currentColor" stroke-width="3.6" stroke-linecap="round"/>`}),'0 0 138 40','signal');
const jewel=svg(`<g stroke="currentColor" stroke-width="1.7">${repeat(6,i=>`<g transform="rotate(${i*60} 50 50)"><path d="M50 4v46M50 20L42 12M50 20L58 12M50 31L35 23M50 31L65 23M50 29L39 31L44 43L50 50L56 43L61 31Z"/><path d="M50 1l3 6-3 6-3-6Z" fill="currentColor"/></g>`)}<circle cx="50" cy="50" r="9" fill="#effcff"/></g>`,'0 0 100 100','ice');
const rosette=svg(`<circle cx="350" cy="350" r="333" fill="#4f7eab" opacity=".2"/><g stroke="currentColor" stroke-width="2">
${repeat(16,i=>`<g transform="rotate(${i*22.5} 350 350)"><path d="M350 20Q239 104 350 281Q461 104 350 20Z" fill="${['#c0e8ef94','#dbc9ff85','#ffe5cb66','#c4dcff90'][i%4]}"/><path d="M350 53Q276 128 350 252Q424 128 350 53Z"/><path d="M350 28L330 89L350 154L370 89Z" fill="#ffefc67a"/><path d="M350 245Q337 115 287 29Q276 145 350 245Z" fill="#b6fcfa79"/><circle cx="350" cy="108" r="9" fill="#fffacf"/><path d="M350 119V224"/></g>`)}
<circle cx="350" cy="350" r="325" stroke-width="4"/><circle cx="350" cy="350" r="339"/><circle cx="350" cy="350" r="344" stroke-width="3"/>
${repeat(8,i=>`<path d="M350 170Q257 250 350 344Q443 250 350 170Z" transform="rotate(${i*45} 350 350)" fill="#abddffb3"/>`)}
<circle cx="350" cy="350" r="107" stroke-width="4"/><circle cx="350" cy="350" r="120"/></g>`,'0 0 700 700','rose');
const filigree=svg(`<g stroke="currentColor" stroke-width="1.6"><path d="M3 155V40Q35 37 40 3H203M13 206V57L57 13H251M33 141C45 77 93 43 170 31Q92 73 65 129C43 171 21 143 33 119Q45 98 52 113Q55 119 49 124M73 40Q175 35 203 3M76 10Q10 18 10 76"/><path d="M22 91L31 31L91 22L40 40Z" fill="#e9fafa"/><path d="M74 78Q88 46 150 39Q117 67 74 78Z" fill="#bbddef"/><path d="M5 2L35 12L14 33Z" fill="#c2d4f6"/><circle cx="33" cy="33" r="6" fill="#ffefcc"/><path d="M95 87L138 56L103 94L69 104Z" fill="#dfccf7"/></g>${star(13,165,.75)}${star(201,13,.85)}`,'0 0 260 208','filigree');
const corners=()=>repeat(4,i=>`<div class="edge e${i}">${filigree}</div>`);

const leaf=(x,y,a,s,tint)=>`<g transform="translate(${x} ${y}) rotate(${a}) scale(${s})"><path fill="${tint}" d="M0 0Q-6 -52 29 -70L38 -76L38 -72L55 -83L53 -78L87 -86Q75 -73 74 -57L69 -60L65 -35L62 -38Q50 -4 0 0"/><path d="M0 0Q40 -54 85 -85M13 -17L19 -57M24 -30L53 -36M37 -45L47 -71M57 -60L65 -61" stroke="#f8ffc8" stroke-width="1.2" opacity=".77"/></g>`;
function tuft(x,y,r,t){
 return `<g transform="translate(${x} ${y}) scale(${r})"><circle r="70" fill="${t[0]}" opacity=".56"/>${repeat(32,i=>{
 const a=i*2.4,d=Math.sqrt(31-i)*12;
 return `<g transform="translate(${(Math.cos(a)*d).toFixed(1)} ${(Math.sin(a)*d*.91).toFixed(1)}) rotate(${i*31}) scale(${.63+(i*7%11)*.045})">${repeat(4,j=>`<path transform="rotate(${j*90})" fill="${t[(i+(j>2?1:0))%t.length]}" opacity=".91" stroke="#f8fffec9" stroke-width=".9" d="M0 0C-14 -7 -15 -19 -7 -21C-3 -23 -3 -19 0 -22C11 -30 15 -7 0 0Z"/>`)}<circle r="3.4" fill="#fff3bb" stroke="#78a999" stroke-width=".7"/></g>`
 })}</g>`
}
const iris=['#619cc6','#95c1ec','#9ca9da','#b6d2f4','#ddedff','#91cbe0','#93ade2'];
const lilac=['#8592cd','#cfbcdf','#afa9e0','#c3bfe9','#eae3ff','#b8cfee'];
const garden=svg(`<path stroke="#6e9361" stroke-width="3" d="M-15 235Q99 228 281 154Q296 145 355 151M167 190L180 88"/>
${leaf(84,227,-59,1.43,'#649676')+leaf(130,232,-19,1.48,'#9fc26b')+leaf(210,191,1,1.22,'#8abb8a')+leaf(251,174,60,.83,'#66996a')+leaf(160,201,67,.99,'#477e62')+leaf(311,154,-11,.66,'#92ba61')+leaf(332,151,53,.48,'#86af75')+leaf(66,139,-39,1.05,'#a1c686')+leaf(199,136,-30,1.12,'#699f85')+leaf(191,124,13,.77,'#b4d479')}
${tuft(167,126,.79,lilac)}${tuft(80,147,1.10,iris)}${tuft(191,181,.51,iris)}${leaf(44,225,38,.67,'#86b668')+leaf(107,228,22,.48,'#69976f')}`,'0 0 387 237','garden');
function chime(i){
 return svg(`<g stroke="currentColor" stroke-width="1.8"><path d="M68 0V195M68 132V256"/><circle cx="68" cy="111" r="6" fill="#f8f2c8"/>
 <path d="M9 204C-9 89 141 89 127 204Q67 221 9 204" fill="#e9ffffa6" stroke="#fff" stroke-width="2.5"/><ellipse cx="68" cy="204" rx="59" ry="10" fill="#93c2cf66" stroke="#faffff"/><path d="M18 178Q23 143 54 134" stroke="#fff" stroke-width="7" stroke-linecap="round"/><path d="M111 157Q119 171 118 194" stroke="#fff" stroke-width="3"/>
 <g fill="currentColor" stroke="none">${repeat(5,j=>`<g transform="translate(${28+j*21} ${177+Math.sin((i+j)*2)*10}) scale(${.7+((j+i)%3)*.32})">${repeat(5,k=>`<ellipse cy="-6" rx="3.8" ry="6.2" transform="rotate(${k*72})"/>`)}<circle r="2.6" fill="#fffbc5"/></g>`)}<circle cx="68" cy="216" r="6"/><rect x="65" y="200" width="6" height="16"/></g></g>`,'0 0 136 251','bell')
}
const emblem=[feather,dial,signal,jewel,bird];
