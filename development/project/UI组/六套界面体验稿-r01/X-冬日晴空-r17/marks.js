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
 check:'M4 12l5 5L20 6'
};
const svg=(body,box,c='')=>`<svg class="${c}" aria-hidden="true" viewBox="${box}" xmlns="http://www.w3.org/2000/svg" fill="none">${body}</svg>`;
const icon=k=>svg(`<path d="${paths[k]}" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.65"/>`,'0 0 24 24','ico');
const repeat=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('');

const windowpane=svg('<path d="M5 34V6H34V34ZM5 19H34M18 6V34" stroke="currentColor" stroke-width="2"/>','0 0 40 40','windowpane')
const plaid=svg('<g transform="rotate(45 20 20)"><path d="M8 8H32V32H8Z" fill="#a94253"/><path d="M8 14H32M14 8V32" stroke-width="6" stroke="#ffeebd" opacity=".52"/><path d="M8 25H32M25 8V32" stroke-width="2" stroke="#5c3849"/><path d="M6 20H34M20 6V34" stroke="#fff" stroke-width="1.5"/></g>','0 0 40 40','plaid')
const wash=svg('<g fill="currentColor"><path d="M4 31Q14 10 45 7L39 12L48 11L27 24L35 22L18 31L12 30L6 37Z" opacity=".68"/><path d="M11 31L28 13L43 5L27 22L18 28ZM9 22L18 10L33 8L19 14Z" opacity=".51"/><circle cx="43" cy="23" r="2.8"/><circle cx="34" cy="31" r="1.5"/></g>','0 0 54 41','wash')
const cross=svg('<path d="M5 34L25 6H17L-3 34" fill="#fb8592"/><path d="M24 34L44 6H36L16 34" fill="currentColor"/><path d="M44 34L64 6H56L36 34" fill="#6be1ec"/>','-3 0 70 40','cross')
const ripple=svg('<g stroke="currentColor" stroke-width="1.8"><ellipse cx="41" cy="38" rx="35" ry="10"/><ellipse cx="41" cy="38" rx="21" ry="5" opacity=".63"/></g><path fill="currentColor" d="M41 5C41 12 34 18 34 22A7 7 0 0 0 48 22C48 18 41 12 41 5"/>','0 0 82 54','ripple')
const emblem=[windowpane,plaid,wash,cross,ripple]
const brush=svg(`<defs><filter id="paper" x="-20%" y="-90%" width="140%" height="280%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".077 .16" numOctaves="3" seed="3"/><feDisplacementMap in="SourceGraphic" scale="14" xChannelSelector="R" yChannelSelector="G"/></filter>
<linearGradient id="azure"><stop stop-color="#71c8fa" stop-opacity=".2"/><stop offset=".24" stop-color="#189de7" stop-opacity=".62"/><stop offset=".64" stop-color="#52c0ed" stop-opacity=".42"/><stop offset="1" stop-color="#3098dc" stop-opacity=".15"/></linearGradient></defs>
<g filter="url(#paper)" fill="url(#azure)"><path d="M11 21L55 12L167 8L200 11L191 18L206 18L171 24L70 24L30 27L18 25Z"/><path d="M26 29L46 19L99 20L173 11L182 14L165 19L178 20L61 27Z" opacity=".6"/></g>`,'0 0 218 37','brush')
