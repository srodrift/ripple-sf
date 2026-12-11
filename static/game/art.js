/* RIPPLE original art: all shapes are hand-written SVG. No external assets. */
(function(){
const W = 1600, H = 1215;
const C = {cream:'#FBF7F0', lav:'#9B8FD0', sage:'#7FA58A', terra:'#D98262', blue:'#8FB8DE', ink:'#3b3446'};
// floor geometry
const F = {
  f1:{y:392,h:190}, f2:{y:612,h:190}, f3:{y:832,h:180}, f4:{y:1042,h:160}
};
const ROOMS = {
  apartments:{x:120,y:F.f1.y,w:1440,h:F.f1.h,label:'Residential Apartments'},
  cafe:{x:120,y:F.f2.y,w:660,h:F.f2.h,label:'Fogline Café'},
  muni:{x:790,y:F.f2.y,w:770,h:F.f2.h,label:'Muni Station'},
  cityhall:{x:120,y:F.f3.y,w:520,h:F.f3.h,label:'City Hall Chamber'},
  hospital:{x:650,y:F.f3.y,w:290,h:F.f3.h,label:'Hospital',deco:true},
  school:{x:950,y:F.f3.y,w:280,h:F.f3.h,label:'School',deco:true},
  offices:{x:1240,y:F.f3.y,w:320,h:F.f3.h,label:'Offices & Warehouse',deco:true},
  vault:{x:120,y:F.f4.y,w:1440,h:F.f4.h,label:'Durable Memory Vault'}
};
const floorY = r => r.y + r.h - 14;

function roomShell(id, r, wall, floor, extra){
  const {x,y,w,h} = r, d = 16;
  const lab = r.label + (r.deco ? '' : '');
  return `<g class="room" id="${id}" data-room="${id}">
  <rect x="${x-6}" y="${y-6}" width="${w+12}" height="${h+12}" rx="8" fill="#5d4a3f" opacity=".9"/>
  <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${wall}"/>
  <polygon points="${x},${y} ${x+w},${y} ${x+w-d},${y+d} ${x+d},${y+d}" fill="#000" opacity=".16"/>
  <polygon points="${x},${y} ${x+d},${y+d} ${x+d},${y+h-30} ${x},${y+h}" fill="#000" opacity=".1"/>
  <polygon points="${x+w},${y} ${x+w-d},${y+d} ${x+w-d},${y+h-30} ${x+w},${y+h}" fill="#000" opacity=".1"/>
  <polygon points="${x+d},${y+h-30} ${x+w-d},${y+h-30} ${x+w},${y+h} ${x},${y+h}" fill="${floor}"/>
  <line x1="${x+d}" y1="${y+h-30}" x2="${x+w-d}" y2="${y+h-30}" stroke="#000" stroke-opacity=".12"/>
  ${extra||''}
  <rect x="${x-6}" y="${y+h+2}" width="${w+12}" height="8" fill="#000" opacity=".18"/>
  <g class="plate"><rect x="${x+22}" y="${y+20}" width="${lab.length*7.6+22}" height="22" rx="11" fill="#fffdf9" opacity=".92"/>
  <text x="${x+33}" y="${y+36}">${lab}</text></g>
  ${r.deco ? `<text class="decotag" x="${x+24}" y="${y+56}">decorative · future expansion</text>` : ''}
  <rect class="hl" x="${x}" y="${y}" width="${w}" height="${h}" rx="4"/>
</g>`;
}
function lamp(x,y,len){ return `<line x1="${x}" y1="${y}" x2="${x}" y2="${y+len}" stroke="#6b5a4e" stroke-width="1.5"/>
<path d="M${x-12} ${y+len+12} L${x-6} ${y+len} L${x+6} ${y+len} L${x+12} ${y+len+12}Z" fill="#f3c770"/>
<ellipse cx="${x}" cy="${y+len+40}" rx="46" ry="34" fill="#ffe7a8" opacity=".22"/>`; }
function plant(x,y,s=1){ return `<g transform="translate(${x},${y}) scale(${s})"><path d="M-8 0 L8 0 L6 -14 L-6 -14Z" fill="${C.terra}"/>
<ellipse cx="-6" cy="-22" rx="5" ry="10" fill="${C.sage}" transform="rotate(-25 -6 -22)"/><ellipse cx="6" cy="-24" rx="5" ry="11" fill="#6d9578" transform="rotate(22 6 -24)"/><ellipse cx="0" cy="-28" rx="4" ry="11" fill="${C.sage}"/></g>`; }

/* ---------- sky + skyline ---------- */
function sky(){
  let s = `<defs>
  <linearGradient id="gsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe2f3"/><stop offset=".7" stop-color="#f6efe6"/><stop offset="1" stop-color="#fbe9dc"/></linearGradient>
  <linearGradient id="gearth" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c9a78a"/><stop offset="1" stop-color="#8d6d5c"/></linearGradient>
  <radialGradient id="gvault" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="#7ef0d8" stop-opacity=".55"/><stop offset="1" stop-color="#7ef0d8" stop-opacity="0"/></radialGradient>
  <filter id="softglow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="blur6"><feGaussianBlur stdDeviation="6"/></filter>
  </defs>
  <rect width="${W}" height="345" fill="url(#gsky)"/>
  <circle cx="1380" cy="70" r="34" fill="#fff4d8" opacity=".8"/>`;
  // far hills
  s += `<path d="M0 260 Q120 170 260 220 T520 200 T820 230 T1100 190 T1380 215 T1600 180 L1600 345 L0 345Z" fill="#b9cdb8" opacity=".75"/>`;
  // golden gate bridge
  s += `<g opacity=".9"><rect x="0" y="262" width="430" height="10" fill="#9fc0dc" opacity=".6"/>
  <rect x="90" y="140" width="10" height="130" fill="${C.terra}"/><rect x="112" y="140" width="10" height="130" fill="${C.terra}"/>
  <rect x="88" y="160" width="36" height="5" fill="${C.terra}"/><rect x="88" y="200" width="36" height="5" fill="${C.terra}"/>
  <rect x="300" y="150" width="10" height="120" fill="${C.terra}"/><rect x="322" y="150" width="10" height="120" fill="${C.terra}"/>
  <rect x="298" y="168" width="36" height="5" fill="${C.terra}"/><rect x="298" y="208" width="36" height="5" fill="${C.terra}"/>
  <path d="M0 225 Q50 250 105 142 Q210 255 316 152 Q370 250 430 220" stroke="${C.terra}" stroke-width="3" fill="none"/>
  <rect x="0" y="240" width="430" height="6" fill="#c56f50"/>
  ${Array.from({length:21},(_,i)=>`<line x1="${i*20+10}" y1="240" x2="${i*20+10}" y2="${[0,1,2,3,4].includes(i)?230-i*14:i<16?205:228}" stroke="${C.terra}" stroke-width="1" opacity=".6"/>`).join('')}
  </g>
  <g class="fog"><ellipse cx="180" cy="235" rx="230" ry="26" fill="#fff" opacity=".7" filter="url(#blur6)"/><ellipse cx="380" cy="210" rx="160" ry="20" fill="#fff" opacity=".55" filter="url(#blur6)"/></g>`;
  // mid skyline: pyramid, towers, city hall dome, ferry building
  s += `<g fill="#a99fd6" opacity=".85">
  <rect x="560" y="190" width="40" height="120"/><rect x="610" y="160" width="34" height="150"/><rect x="760" y="175" width="44" height="135"/><rect x="980" y="200" width="36" height="110"/>
  </g>
  <path d="M690 310 L715 105 L740 310Z" fill="#ece6f7" stroke="#b7acdc"/><path d="M700 240 L690 240 L692 225 L700 225Z M730 240 L740 240 L738 225 L730 225Z" fill="#ece6f7" stroke="#b7acdc"/>
  <g>
  <rect x="840" y="250" width="150" height="60" fill="#f2ead9" stroke="#d8ccb6"/>
  ${Array.from({length:8},(_,i)=>`<rect x="${848+i*18}" y="262" width="7" height="42" fill="#e3d7c0"/>`).join('')}
  <rect x="885" y="222" width="60" height="30" fill="#f2ead9" stroke="#d8ccb6"/>
  <path d="M885 224 Q915 160 945 224Z" fill="#d9c27a" stroke="#c4a95c"/>
  <rect x="910" y="168" width="10" height="14" fill="#d9c27a"/><circle cx="915" cy="164" r="4" fill="#d9c27a"/>
  </g>
  <g><rect x="1090" y="262" width="150" height="48" fill="#efe2cc" stroke="#d8c6a6"/>
  ${Array.from({length:9},(_,i)=>`<path d="M${1096+i*16} 300 v-18 a5 5 0 0 1 10 0 v18z" fill="#dccab0"/>`).join('')}
  <rect x="1152" y="165" width="26" height="100" fill="#efe2cc" stroke="#d8c6a6"/><circle cx="1165" cy="190" r="9" fill="#fff" stroke="#9a8a6e"/>
  <line x1="1165" y1="190" x2="1165" y2="184" stroke="#555" stroke-width="1.5"/><line x1="1165" y1="190" x2="1170" y2="190" stroke="#555" stroke-width="1.5"/>
  <path d="M1150 165 L1165 140 L1180 165Z" fill="#cdbb98"/></g>`;
  // near: painted ladies on hill
  s += `<path d="M1180 345 Q1350 230 1600 250 L1600 345Z" fill="#9fbf9c"/>`;
  const lady = ['#f4c2c2','#c9e4f0','#f7e3a8','#cfe8cf','#d9cdf2','#f6cfb2'];
  lady.forEach((col,i)=>{ const x=1290+i*52, y=268-i*3; s += `<g>
    <rect x="${x}" y="${y}" width="48" height="${345-y}" fill="${col}" stroke="#8a7a70" stroke-width=".8"/>
    <path d="M${x-3} ${y} L${x+24} ${y-26} L${x+51} ${y}Z" fill="${['#7b6aa8','#d98262','#5f8f6f'][i%3]}"/>
    <rect x="${x+8}" y="${y+12}" width="12" height="16" fill="#fff6dc" stroke="#8a7a70" stroke-width=".6"/><rect x="${x+28}" y="${y+12}" width="12" height="16" fill="#fff6dc" stroke="#8a7a70" stroke-width=".6"/>
    <path d="M${x+4} ${y+58} L${x+8} ${y+34} L${x+40} ${y+34} L${x+44} ${y+58}Z" fill="${col}" stroke="#8a7a70" stroke-width=".8"/><rect x="${x+11}" y="${y+38}" width="8" height="16" fill="#fff6dc"/><rect x="${x+21}" y="${y+38}" width="8" height="16" fill="#fff6dc"/><rect x="${x+31}" y="${y+38}" width="7" height="16" fill="#fff6dc"/>
    <path d="M${x+6} ${y-2} L${x+24} ${y-20} L${x+42} ${y-2}" stroke="#fff" stroke-width="1.5" fill="none"/><circle cx="${x+24}" cy="${y-10}" r="3" fill="#fff6dc" stroke="#8a7a70" stroke-width=".6"/>
    <rect x="${x+30}" y="${y+60}" width="12" height="${Math.max(8,345-y-66)}" fill="#8b6b5a"/>${[0,1,2].map(k=>`<rect x="${x+26-k*4}" y="${339-k*4}" width="${20+k*4}" height="3" fill="#efe2cc"/>`).join('')}</g>`; });
  // street
  s += `<rect x="0" y="330" width="${W}" height="10" fill="#d9cfc1"/>
  <rect x="0" y="340" width="${W}" height="36" fill="#6c6470"/>
  <line x1="0" y1="358" x2="${W}" y2="358" stroke="#f1e3a0" stroke-width="2" stroke-dasharray="22 16"/>
  <line x1="0" y1="350" x2="${W}" y2="350" stroke="#9a929e" stroke-width="1.5"/><line x1="0" y1="366" x2="${W}" y2="366" stroke="#9a929e" stroke-width="1.5"/>
  <rect x="0" y="376" width="${W}" height="8" fill="#d9cfc1"/>
  ${[260,560,860,1160,1460].map(x=>`<g><rect x="${x}" y="296" width="3" height="36" fill="#5d5560"/><circle cx="${x+1.5}" cy="295" r="5" fill="#ffe7a8"/></g>`).join('')}
  <g class="veh cable"><g transform="translate(0,316)">
    <rect x="0" y="6" width="130" height="30" rx="4" fill="#c0503c"/><rect x="-4" y="0" width="138" height="8" rx="3" fill="#7a3a2c"/>
    ${[8,32,56,80,104].map(x=>`<rect x="${x}" y="12" width="18" height="12" fill="#fff4d8"/>`).join('')}
    <rect x="0" y="28" width="130" height="5" fill="#e9c46a"/><circle cx="24" cy="38" r="5" fill="#333"/><circle cx="106" cy="38" r="5" fill="#333"/>
    <text x="40" y="34" font-size="6" fill="#fff" font-weight="700">POWELL · HYDE</text></g></g>
  <g class="veh bus"><g transform="translate(0,328)">
    <rect x="0" y="0" width="150" height="34" rx="6" fill="#f2efe6" stroke="#b7aa95"/><rect x="0" y="22" width="150" height="6" fill="${C.terra}"/>
    ${[10,38,66,94,122].map(x=>`<rect x="${x}" y="5" width="22" height="13" rx="2" fill="#8fb8de"/>`).join('')}
    <circle cx="28" cy="36" r="6" fill="#333"/><circle cx="122" cy="36" r="6" fill="#333"/><text x="6" y="31" font-size="6" fill="#fff" font-weight="700">MUNI 22</text></g></g>`;
  return s;
}

/* ---------- underground ---------- */
function ground(){
  let s = `<rect x="0" y="384" width="${W}" height="${H-384}" fill="url(#gearth)"/>
  ${[470,700,930,1130].map(y=>`<path d="M0 ${y} Q400 ${y-10} 800 ${y+6} T1600 ${y}" stroke="#7d604f" stroke-opacity=".25" fill="none" stroke-width="3"/>`).join('')}`;
  // elevator shaft + stairs
  s += `<rect x="18" y="380" width="88" height="${H-392}" rx="6" fill="#4d3f37"/>
  <rect x="26" y="384" width="34" height="${H-400}" fill="#3a2f29"/>
  ${[F.f1,F.f2,F.f3,F.f4].map(f=>`<rect x="18" y="${f.y+f.h-6}" width="102" height="8" fill="#7a6355"/>`).join('')}
  <g class="elev"><g transform="translate(0,${F.f1.y+F.f1.h-70})"><rect x="28" y="0" width="30" height="62" rx="3" fill="#d7c8a8" stroke="#a48d68"/><rect x="31" y="6" width="24" height="30" fill="#ffe7a8" opacity=".7"/></g></g>
  ${[F.f1,F.f2,F.f3].map(f=>Array.from({length:9},(_,i)=>`<rect x="${66+ (i%2?0:0)}" y="${f.y+f.h+ i*(220/9) - 4}" width="${40 - (i*2)}" height="5" fill="#a88d76"/>`).join('')).join('')}
  <path d="M64 384 L64 376 L120 376" stroke="#a88d76" stroke-width="5" fill="none"/>
  <text x="62" y="372" font-size="9" fill="#fff" text-anchor="middle" font-weight="700">▼ MUNI</text>`;
  return s;
}

function apartments(r){
  const n=6, uw=r.w/n; let ex='';
  for(let i=0;i<n;i++){
    const x=r.x+i*uw, y=r.y, fy=y+r.h-30;
    const wall=['#f7e7da','#e9e4f6','#e3efe4','#fbefd3','#e2edf6','#f6e2e2'][i];
    ex += `<rect x="${x+16}" y="${y+16}" width="${uw-16}" height="${r.h-46}" fill="${wall}"/>
    ${i>0?`<rect x="${x}" y="${y}" width="6" height="${r.h}" fill="#8b7262"/>`:''}
    <rect x="${x+uw*0.44}" y="${y+56}" width="46" height="34" rx="3" fill="#ffe9b0" stroke="#b49a7a" stroke-width="3"/>
    <line x1="${x+uw*0.44+23}" y1="${y+56}" x2="${x+uw*0.44+23}" y2="${y+90}" stroke="#b49a7a" stroke-width="2"/>
    <rect x="${x+uw*0.44-6}" y="${y+52}" width="58" height="42" fill="#ffe7a8" opacity=".25"/>
    <!-- bed -->
    <rect x="${x+24}" y="${fy-26}" width="64" height="22" rx="4" fill="#fff" stroke="#c9b9a6"/>
    <rect x="${x+24}" y="${fy-16}" width="64" height="12" rx="3" fill="${[C.lav,C.sage,C.blue,C.terra,'#e6b1c3','#c9a77a'][i]}"/>
    <rect x="${x+22}" y="${fy-38}" width="8" height="36" rx="2" fill="#a07b62"/>
    <rect x="${x+28}" y="${fy-24}" width="16" height="8" rx="3" fill="#fbf7f0"/>
    <!-- kitchen -->
    <rect x="${x+uw-62}" y="${fy-36}" width="44" height="36" fill="#d8c4ad" stroke="#a88d76"/>
    <rect x="${x+uw-62}" y="${fy-40}" width="44" height="5" fill="#f2ead9"/>
    <rect x="${x+uw-56}" y="${y+46}" width="32" height="16" fill="#d8c4ad" stroke="#a88d76"/>
    <circle cx="${x+uw-48}" cy="${fy-44}" r="3" fill="#7a6355"/>
    ${plant(x+uw*0.44-12, fy-2, .8)}
    ${lamp(x+uw/2, y+16, 18)}`;
  }
  return roomShell('apartments', r, '#f3e9df', '#d6b89c', ex);
}

function cafe(r){
  const {x,y,w,h}=r, fy=y+h-30;
  let ex = `<rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#f6e3d2"/>
  ${Array.from({length:20},(_,i)=>`<rect x="${x+16+i*31}" y="${y+16}" width="15" height="${h-46}" fill="#f1d9c4" opacity=".6"/>`).join('')}
  <rect x="${x+140}" y="${y+28}" width="130" height="24" rx="12" fill="${C.terra}"/><text x="${x+205}" y="${y+45}" font-size="13" fill="#fff" text-anchor="middle" font-weight="800">FOGLINE</text>
  <!-- menu board (decorative, no prices) -->
  <rect x="${x+290}" y="${y+20}" width="114" height="42" rx="4" fill="#3f3a3a" stroke="#8b6b5a" stroke-width="3"/>
  <text x="${x+300}" y="${y+34}" font-size="9.5" fill="#f6efe6" font-weight="700">MENU</text>
  <text x="${x+300}" y="${y+46}" font-size="8.5" fill="#f6efe6">espresso · latte · tea</text>
  <text x="${x+300}" y="${y+57}" font-size="8.5" fill="#f6efe6">pour-over · buns</text>
  <!-- shelves -->
  <rect x="${x+w-96}" y="${y+40}" width="66" height="4" fill="#8b6b5a"/><rect x="${x+w-96}" y="${y+70}" width="66" height="4" fill="#8b6b5a"/>
  ${[0,1,2,3].map(i=>`<rect x="${x+w-92+i*16}" y="${y+28}" width="10" height="12" rx="2" fill="${[C.lav,C.sage,C.blue,C.terra][i]}"/><circle cx="${x+w-87+i*16}" cy="${y+64}" r="5" fill="#fff"/>`).join('')}
  ${lamp(x+200,y+16,30)}${lamp(x+470,y+16,30)}
  <!-- counter -->
  <rect x="${x+w-250}" y="${fy-50}" width="230" height="10" rx="3" fill="#a5735a"/>
  <rect x="${x+w-246}" y="${fy-40}" width="222" height="40" fill="#c58e6e"/>
  ${[0,1,2,3,4,5].map(i=>`<rect x="${x+w-240+i*36}" y="${fy-34}" width="30" height="28" rx="3" fill="#b77f60"/>`).join('')}
  <!-- espresso machine -->
  <rect x="${x+w-112}" y="${fy-80}" width="56" height="30" rx="4" fill="#c9ccd1" stroke="#8a8f96"/>
  <rect x="${x+w-104}" y="${fy-88}" width="40" height="8" rx="2" fill="#a3a8af"/>
  <circle cx="${x+w-96}" cy="${fy-68}" r="4" fill="#d98262"/><circle cx="${x+w-72}" cy="${fy-68}" r="4" fill="#7fa58a"/>
  <path d="M${x+w-84} ${fy-92} q4 -8 0 -14 q-4 -6 0 -12" stroke="#fff" stroke-width="2" fill="none" opacity=".8" class="glow"/>
  <rect x="${x+w-200}" y="${fy-62}" width="16" height="12" rx="2" fill="#efe2cc"/><rect x="${x+w-180}" y="${fy-58}" width="26" height="8" rx="4" fill="#e9c46a"/>
  <rect x="${x+w-250}" y="${fy-86}" width="46" height="32" rx="3" fill="#8a8f96" stroke="#5d5560"/><rect x="${x+w-246}" y="${fy-92}" width="38" height="6" fill="#3b3446"/>
  <rect x="${x+w-240}" y="${fy-104}" width="16" height="12" rx="2" fill="#5d5560"/><path d="M${x+w-232} ${fy-108} q4 -7 0 -13" stroke="#fff" stroke-width="2" fill="none" opacity=".8" class="glow"/>
  <text x="${x+w-227}" y="${fy-64}" font-size="7" text-anchor="middle" fill="#fff" font-weight="700">STOVE</text>
  ${[80,165,250,335].map(dx=>`<ellipse cx="${x+dx}" cy="${fy-2}" rx="14" ry="3" fill="#000" opacity=".12"/><rect x="${x+dx-11}" y="${fy-14}" width="22" height="5" rx="2" fill="#a5735a"/><rect x="${x+dx-9}" y="${fy-9}" width="3" height="9" fill="#7a6355"/><rect x="${x+dx+6}" y="${fy-9}" width="3" height="9" fill="#7a6355"/>`).join('')}
  ${plant(x+40,fy+2,1.1)}`;
  // tables (customers sit around)
  [0,1].forEach(i=>{ const tx=x+122+i*170; ex += `<ellipse cx="${tx}" cy="${fy-22}" rx="26" ry="6" fill="#efe2cc" stroke="#b49a7a"/><rect x="${tx-2}" y="${fy-22}" width="4" height="22" fill="#8b6b5a"/><rect x="${tx-10}" y="${fy-2}" width="20" height="3" fill="#8b6b5a"/>
    <rect x="${tx-14}" y="${fy-32}" width="8" height="10" rx="2" fill="#fff" stroke="#c9b9a6"/><rect x="${tx+6}" y="${fy-32}" width="8" height="10" rx="2" fill="#fff" stroke="#c9b9a6"/><path d="M${tx-10} ${fy-36} q2 -4 0 -7" stroke="#c9b9a6" fill="none"/>`; });
  return roomShell('cafe', r, '#f6e3d2', '#c99f7f', ex);
}

function muni(r){
  const {x,y,w,h}=r, fy=y+h-30;
  let ex = `<rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#e3ecf4"/>
  ${Array.from({length:24},(_,i)=>`<rect x="${x+16+i*31}" y="${y+16}" width="30" height="20" fill="#d6e2ee" stroke="#c5d4e2"/>`).join('')}
  <!-- train at the back -->
  <rect x="${x+170}" y="${y+60}" width="${w-210}" height="70" rx="14" fill="#f4f1ea" stroke="#9aa7b4" stroke-width="2"/>
  <rect x="${x+170}" y="${y+108}" width="${w-210}" height="8" fill="${C.terra}"/>
  ${Array.from({length:9},(_,i)=>`<rect x="${x+190+i*60}" y="${y+72}" width="40" height="28" rx="4" fill="#9fc3e4"/><rect x="${x+190+i*60}" y="${y+72}" width="40" height="28" rx="4" fill="#ffe7a8" opacity=".35"/>`).join('')}
  <rect x="${x+180}" y="${y+64}" width="34" height="12" rx="3" fill="#3b3446"/><text x="${x+197}" y="${y+73}" font-size="8" fill="#f1e3a0" text-anchor="middle" font-weight="700">N</text>
  <rect x="${x+16}" y="${fy-6}" width="${w-32}" height="6" fill="#e9c46a"/>
  <!-- fare gate -->
  <rect x="${x+40}" y="${fy-58}" width="16" height="58" rx="3" fill="#8a96a3"/><rect x="${x+92}" y="${fy-58}" width="16" height="58" rx="3" fill="#8a96a3"/>
  <rect x="${x+56}" y="${fy-36}" width="36" height="5" fill="${C.terra}"/>
  <rect x="${x+30}" y="${y+56}" width="96" height="44" rx="5" fill="#2f3440"/>
  <text x="${x+78}" y="${y+70}" font-size="9" fill="#9fc3e4" text-anchor="middle" font-weight="700">CLIPPER FARE</text>
  <text id="faretext" x="${x+78}" y="${y+90}" font-size="13" fill="#f1e3a0" text-anchor="middle" font-weight="800">…</text>
  ${lamp(x+300,y+16,10)}${lamp(x+560,y+16,10)}`;
  return roomShell('muni', r, '#e3ecf4', '#b9b3ad', ex);
}

function cityhall(r){
  const {x,y,w,h}=r, fy=y+h-30;
  let ex = `<rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#efe9f8"/>
  ${[0,1,2,3,4,5].map(i=>`<rect x="${x+40+i*88}" y="${y+16}" width="16" height="${h-46}" fill="#e2daf2"/><rect x="${x+36+i*88}" y="${y+16}" width="24" height="8" fill="#d6cbec"/>`).join('')}
  <path d="M${x+w/2-60} ${y+58} Q${x+w/2} ${y+10} ${x+w/2+60} ${y+58}Z" fill="#d9c27a" opacity=".55"/>
  <!-- policy board -->
  <rect x="${x+w-230}" y="${y+50}" width="200" height="76" rx="5" fill="#fffdf9" stroke="${C.lav}" stroke-width="2"/>
  <text x="${x+w-220}" y="${y+66}" font-size="10" font-weight="800" fill="#5a4b9c">POLICY BOARD</text>
  <g id="policyboard"></g>
  <!-- dais -->
  <rect x="${x+90}" y="${fy-44}" width="170" height="44" rx="4" fill="#9b8fd0"/>
  <rect x="${x+80}" y="${fy-50}" width="190" height="8" rx="3" fill="#7f72b9"/>
  <circle cx="${x+175}" cy="${fy-24}" r="11" fill="#d9c27a"/><text x="${x+175}" y="${fy-20}" font-size="10" text-anchor="middle" fill="#5a4b9c" font-weight="800">SF</text>
  <rect x="${x+120}" y="${fy-80}" width="8" height="30" fill="#7a6355"/><rect x="${x+222}" y="${fy-80}" width="8" height="30" fill="#7a6355"/>
  <path d="M${x+128} ${fy-80} h20 v12 h-20z" fill="${C.blue}"/>
  ${lamp(x+175,y+16,10)}`;
  return roomShell('cityhall', r, '#efe9f8', '#cdbfa8', ex);
}

function hospital(r){ const {x,y,w,h}=r, fy=y+h-30; return roomShell('hospital', r, '#eaf3f2', '#c7d2cf', `
  <rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#eaf3f2"/>
  <rect x="${x+w-80}" y="${y+30}" width="40" height="40" rx="6" fill="#fff" stroke="#c9d9d6"/><rect x="${x+w-64}" y="${y+38}" width="8" height="24" fill="${C.terra}"/><rect x="${x+w-72}" y="${y+46}" width="24" height="8" fill="${C.terra}"/>
  <rect x="${x+30}" y="${fy-26}" width="90" height="20" rx="4" fill="#fff" stroke="#b9cbc8"/><rect x="${x+30}" y="${fy-36}" width="10" height="34" fill="#9fb5b1"/>
  <rect x="${x+150}" y="${y+70}" width="34" height="26" rx="3" fill="#2f3440"/><polyline points="${x+153},${y+84} ${x+160},${y+84} ${x+164},${y+76} ${x+168},${y+90} ${x+172},${y+84} ${x+181},${y+84}" stroke="#7ef0a0" fill="none" stroke-width="1.5" class="glow"/>
  <line x1="${x+167}" y1="${y+96}" x2="${x+167}" y2="${fy}" stroke="#8a96a3" stroke-width="2"/>`); }
function school(r){ const {x,y,w,h}=r, fy=y+h-30; return roomShell('school', r, '#f7f0dc', '#cdb48f', `
  <rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#f7f0dc"/>
  <rect x="${x+90}" y="${y+64}" width="150" height="56" rx="3" fill="#4f6b5a" stroke="#a07b62" stroke-width="4"/>
  <text x="${x+102}" y="${y+86}" font-size="11" fill="#f6efe6">H₂O  ·  photosynthesis</text><circle cx="${x+210}" cy="${y+104}" r="8" fill="none" stroke="#f6efe6"/>
  ${[0,1,2].map(i=>`<rect x="${x+40+i*70}" y="${fy-22}" width="40" height="6" fill="#c58e6e"/><rect x="${x+44+i*70}" y="${fy-16}" width="3" height="16" fill="#8b6b5a"/><rect x="${x+73+i*70}" y="${fy-16}" width="3" height="16" fill="#8b6b5a"/>`).join('')}`); }
function offices(r){ const {x,y,w,h}=r, fy=y+h-30; return roomShell('offices', r, '#ecebf2', '#bdb6ad', `
  <rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#ecebf2"/>
  ${[0,1,2,3].map(i=>`<rect x="${x+w-110+ (i%2)*44}" y="${fy-30-Math.floor(i/2)*30}" width="40" height="28" fill="#c9a77a" stroke="#9c7f58"/><line x1="${x+w-110+(i%2)*44}" y1="${fy-16-Math.floor(i/2)*30}" x2="${x+w-70+(i%2)*44}" y2="${fy-16-Math.floor(i/2)*30}" stroke="#9c7f58"/>`).join('')}
  <rect x="${x+40}" y="${fy-30}" width="90" height="6" fill="#a5735a"/><rect x="${x+60}" y="${fy-56}" width="38" height="26" rx="2" fill="#3b3446"/><rect x="${x+63}" y="${fy-53}" width="32" height="18" fill="#8fb8de"/>
  <rect x="${x+46}" y="${fy-24}" width="4" height="24" fill="#7a6355"/><rect x="${x+120}" y="${fy-24}" width="4" height="24" fill="#7a6355"/>`); }

function vault(r){
  const {x,y,w,h}=r, fy=y+h-30, cx=x+w/2;
  let ex = `<rect x="${x+16}" y="${y+16}" width="${w-32}" height="${h-46}" fill="#283041"/>
  <ellipse class="vglow" cx="${cx}" cy="${y+h/2}" rx="420" ry="90" fill="url(#gvault)"/>`;
  // ledger shelves left and right
  for(let side=0; side<2; side++){
    const sx = side? cx+120 : x+40, sw = cx-120-(x+40)-20;
    for(let row=0; row<3; row++){
      const yy = y+40+row*30;
      ex += `<rect x="${sx}" y="${yy+20}" width="${sw}" height="4" fill="#5b6b86"/>`;
      for(let b=0;b<Math.floor(sw/14);b++){ const hgt=14+((b*7+row*3)%7); ex += `<rect x="${sx+b*14+2}" y="${yy+20-hgt}" width="10" height="${hgt}" rx="1.5" fill="${['#7ef0d8','#9b8fd0','#8fb8de','#f3c770'][ (b+row)%4]}" opacity="${.55+((b*13)%5)/12}"/>`; }
    }
    // server racks
    const rx = side? x+w-150 : x+40;
  }
  [x+w-170, x+w-120, x+w-70].forEach((rx,i)=>{ ex += `<rect x="${rx}" y="${fy-30}" width="40" height="30" fill="#1b2130" stroke="#5b6b86"/>${[0,1,2].map(j=>`<circle cx="${rx+8+j*10}" cy="${fy-18}" r="2" fill="${j==i?'#7ef0a0':'#f3c770'}" class="glow"/>`).join('')}`; });
  // vault door
  ex += `<circle cx="${cx}" cy="${y+h/2-4}" r="62" fill="#5b6b86" stroke="#9aa7b4" stroke-width="6"/>
  <circle cx="${cx}" cy="${y+h/2-4}" r="46" fill="#46536b" stroke="#7ef0d8" stroke-width="2" class="vglow"/>
  ${Array.from({length:8},(_,i)=>{const a=i*Math.PI/4; return `<line x1="${cx}" y1="${y+h/2-4}" x2="${cx+Math.cos(a)*34}" y2="${y+h/2-4+Math.sin(a)*34}" stroke="#c9d3de" stroke-width="5" stroke-linecap="round"/>`;}).join('')}
  <circle cx="${cx}" cy="${y+h/2-4}" r="10" fill="#c9d3de"/>
  <text id="ledgertext" x="${cx}" y="${y+h-12}" font-size="11" fill="#7ef0d8" text-anchor="middle" font-weight="700"></text>`;
  return roomShell('vault', r, '#283041', '#3a4256', ex).replace('<text x="'+(x+33)+'"', '<text x="'+(x+33)+'"');
}

function frame(x,y,w,h,inner){ return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#fffdf9" stroke="#a07b62" stroke-width="2"/>${inner||''}`; }
function decor(id, ux, y, uw, fy){
  const X = ux;
  switch(id){
    case 'daniel': // family of three, nurse
      return frame(X+28,y+50,30,24,`<circle cx="${X+36}" cy="${y+62}" r="4" fill="#c68a62"/><circle cx="${X+46}" cy="${y+60}" r="4" fill="#d9a882"/><circle cx="${X+42}" cy="${y+67}" r="3" fill="#c68a62"/>`)
        + frame(X+64,y+54,22,18,`<path d="M${X+67} ${y+68} l5 -8 l5 6 l6 -9" stroke="#d98262" fill="none" stroke-width="1.5"/><circle cx="${X+81}" cy="${y+58}" r="2" fill="#f3c770"/>`)
        + `<rect x="${X+104}" y="${fy-14}" width="12" height="12" rx="2" fill="#7fb9b0"/><text x="${X+110}" y="${fy-5}" font-size="8" text-anchor="middle" fill="#fff">+</text>`;
    case 'leo': // student: desk, laptop, posters
      return `<rect x="${X+28}" y="${y+46}" width="24" height="32" fill="#8f86c9"/><circle cx="${X+40}" cy="${y+58}" r="6" fill="#f3c770"/><rect x="${X+56}" y="${y+50}" width="22" height="28" fill="#d98262"/><path d="M${X+60} ${y+72} l7 -16 l7 16z" fill="#fff" opacity=".8"/>
        <rect x="${X+100}" y="${fy-30}" width="44" height="5" fill="#a5735a"/><rect x="${X+104}" y="${fy-25}" width="3" height="25" fill="#7a6355"/><rect x="${X+138}" y="${fy-25}" width="3" height="25" fill="#7a6355"/>
        <rect x="${X+110}" y="${fy-42}" width="20" height="12" rx="1" fill="#3b3446"/><rect x="${X+112}" y="${fy-40}" width="16" height="8" fill="#8fb8de"/><rect x="${X+132}" y="${fy-38}" width="8" height="8" fill="#f2ead9"/>`;
    case 'maya': // plants, pastry books
      return `<rect x="${X+30}" y="${y+76}" width="54" height="4" fill="#a07b62"/>${['#d98262','#9b8fd0','#e9c46a','#7fa58a'].map((c,i)=>`<rect x="${X+33+i*11}" y="${y+60}" width="8" height="16" fill="${c}"/>`).join('')}<text x="${X+57}" y="${y+56}" font-size="7" text-anchor="middle" fill="#7a6355">pastry</text>
        ${plant(X+110,fy-2,.9)}${plant(X+130,fy-2,.7)}${plant(X+92,y+52,.55)}`;
    case 'priya': // drawing table, pencils, sketches
      return frame(X+28,y+48,22,28,`<path d="M${X+31} ${y+70} q8 -16 16 -4" stroke="#9b8fd0" fill="none" stroke-width="1.5"/>`) + frame(X+56,y+52,26,20,`<circle cx="${X+69}" cy="${y+62}" r="5" fill="none" stroke="#d98262" stroke-width="1.5"/>`)
        + `<path d="M${X+96} ${fy-40} l46 -8 l2 6 l-46 8z" fill="#efe2cc" stroke="#a88d76"/><line x1="${X+104}" y1="${fy-36}" x2="${X+100}" y2="${fy}" stroke="#7a6355" stroke-width="3"/><line x1="${X+134}" y1="${fy-42}" x2="${X+140}" y2="${fy}" stroke="#7a6355" stroke-width="3"/>
        <rect x="${X+112}" y="${fy-50}" width="3" height="10" fill="#d98262" transform="rotate(20 ${X+112} ${fy-50})"/><rect x="${X+120}" y="${fy-52}" width="3" height="10" fill="#7fa58a" transform="rotate(-15 ${X+120} ${fy-52})"/>`;
    case 'ruth': // bookshelves, science model (atom), mother's armchair
      return `<rect x="${X+26}" y="${y+44}" width="58" height="40" fill="#a07b62"/>${[0,1,2].map(r=>[0,1,2,3,4,5].map(i=>`<rect x="${X+29+i*9}" y="${y+47+r*12}" width="6" height="10" fill="${['#6d8fb5','#d98262','#7fa58a','#e9c46a','#9b8fd0','#f2ead9'][(i+r)%6]}"/>`).join('')).join('')}
        <g transform="translate(${X+140},${fy-46})"><ellipse rx="10" ry="4" fill="none" stroke="#6d8fb5" stroke-width="1.5"/><ellipse rx="10" ry="4" fill="none" stroke="#d98262" stroke-width="1.5" transform="rotate(60)"/><ellipse rx="10" ry="4" fill="none" stroke="#7fa58a" stroke-width="1.5" transform="rotate(-60)"/><circle r="2.5" fill="#3b3446"/></g>
        <rect x="${X+136}" y="${fy-34}" width="8" height="34" fill="#7a6355"/>`;
    case 'tomas': // family photos, home kitchen with pot
      return frame(X+28,y+50,22,26,`<circle cx="${X+39}" cy="${y+60}" r="4" fill="#c99068"/><rect x="${X+33}" y="${y+66}" width="12" height="7" fill="#d98262"/>`) + frame(X+54,y+50,30,22,`<circle cx="${X+62}" cy="${y+60}" r="3.5" fill="#c99068"/><circle cx="${X+71}" cy="${y+59}" r="3.5" fill="#b07a58"/><circle cx="${X+79}" cy="${y+61}" r="3" fill="#c99068"/>`)
        + `<ellipse cx="${X+uw-40}" cy="${fy-46}" rx="10" ry="3" fill="#5d5560"/><rect x="${X+uw-50}" y="${fy-56}" width="20" height="10" rx="2" fill="#8a8f96"/><path d="M${X+uw-42} ${fy-60} q3 -6 0 -10" stroke="#fff" fill="none" opacity=".8" class="glow"/>`;
  }
  return '';
}
function buildScene(){
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">
  ${sky()}${ground()}
  ${apartments(ROOMS.apartments)}${cafe(ROOMS.cafe)}${muni(ROOMS.muni)}
  ${cityhall(ROOMS.cityhall)}${hospital(ROOMS.hospital)}${school(ROOMS.school)}${offices(ROOMS.offices)}
  ${vault(ROOMS.vault)}
  <g id="nameplates"></g><g id="paths"></g><g id="people"></g><g id="bubbles"></g>
  </svg>`;
}

/* ---------- characters ---------- */
const SPECS = {
  daniel:{skin:'#c68a62', hair:'#2b211c', style:'short', top:'#7fb9b0', pants:'#6aa39a', acc:'lanyard', shoes:'#fff'},
  leo:{skin:'#e9c7a4', hair:'#1d1a1f', style:'messy', top:'#8f86c9', pants:'#4b5a75', acc:'headphones', shoes:'#e8e2da'},
  maya:{skin:'#7a4a32', hair:'#1f1512', style:'puffs', top:'#f2ead9', pants:'#54485e', acc:'apron', shoes:'#3b3446'},
  priya:{skin:'#a8714f', hair:'#241816', style:'long', top:'#d9a24f', pants:'#5a5f7a', acc:'glasses', shoes:'#7a3a2c'},
  ruth:{skin:'#f1d3bf', hair:'#b9b4b0', style:'bob', top:'#6d8fb5', pants:'#46506a', acc:'readers', shoes:'#5a3f33'},
  tomas:{skin:'#c99068', hair:'#2b1d17', style:'cap', top:'#ffffff', pants:'#3b3446', acc:'chef', shoes:'#2b2b2b'}
};
const FALLBACK = [{skin:'#d9a882',hair:'#4a3528',style:'short',top:'#9b8fd0',pants:'#555',acc:'',shoes:'#333'}];

function hair(sp){
  const h=sp.hair;
  switch(sp.style){
    case 'short': return `<path d="M-18 -64 Q-19 -84 0 -84 Q19 -84 18 -64 Q14 -74 0 -74 Q-12 -74 -18 -64Z" fill="${h}"/>`;
    case 'messy': return `<path d="M-19 -62 Q-22 -86 0 -86 Q22 -86 19 -62 L15 -70 L10 -66 L6 -73 L0 -68 L-6 -74 L-11 -67 L-15 -72Z" fill="${h}"/><path d="M-4 -86 l3 -6 l3 6" fill="${h}"/>`;
    case 'puffs': return `<circle cx="-16" cy="-82" r="9" fill="${h}"/><circle cx="16" cy="-82" r="9" fill="${h}"/><path d="M-18 -62 Q-18 -82 0 -82 Q18 -82 18 -62 Q12 -74 0 -74 Q-12 -74 -18 -62Z" fill="${h}"/><rect x="-18" y="-76" width="36" height="5" rx="2" fill="#d98262"/>`;
    case 'long': return `<path d="M-20 -40 Q-24 -86 0 -84 Q24 -86 20 -40 L15 -40 Q16 -60 12 -70 Q0 -76 -12 -70 Q-16 -60 -15 -40Z" fill="${h}"/>`;
    case 'bob': return `<path d="M-21 -50 Q-24 -86 0 -84 Q24 -86 21 -50 L16 -50 Q17 -66 10 -72 Q-6 -70 -16 -64 L-16 -50Z" fill="${h}"/>`;
    case 'cap': return `<path d="M-18 -66 Q-18 -84 0 -84 Q18 -84 18 -66Z" fill="#fff" stroke="#ddd"/><rect x="-19" y="-70" width="38" height="6" rx="2" fill="#e8e8e8"/><path d="M-17 -64 Q-16 -60 -18 -56" stroke="${h}" stroke-width="3" fill="none"/>`;
  }
  return '';
}
function accessory(sp){
  switch(sp.acc){
    case 'lanyard': return `<path d="M-7 -46 L0 -32 L7 -46" stroke="#d98262" stroke-width="2" fill="none"/><rect x="-4" y="-33" width="8" height="10" rx="1" fill="#fff" stroke="#999" stroke-width=".6"/>`;
    case 'headphones': return `<path d="M-19 -62 Q-20 -88 0 -88 Q20 -88 19 -62" stroke="#d98262" stroke-width="3.5" fill="none"/><rect x="-23" y="-66" width="7" height="12" rx="3" fill="#d98262"/><rect x="16" y="-66" width="7" height="12" rx="3" fill="#d98262"/>
      <rect x="-21" y="-44" width="8" height="22" rx="3" fill="#7fa58a"/>`;
    case 'apron': return `<path d="M-10 -40 L10 -40 L12 -18 L-12 -18Z" fill="#7fa58a"/><line x1="-10" y1="-40" x2="-6" y2="-47" stroke="#7fa58a" stroke-width="2"/><line x1="10" y1="-40" x2="6" y2="-47" stroke="#7fa58a" stroke-width="2"/>`;
    case 'glasses': return `<g fill="none" stroke="#3b3446" stroke-width="1.6"><circle cx="-7" cy="-60" r="5"/><circle cx="7" cy="-60" r="5"/><line x1="-2" y1="-60" x2="2" y2="-60"/></g>
      <rect x="12" y="-36" width="12" height="16" rx="2" fill="#e9c46a"/><line x1="15" y1="-36" x2="14" y2="-44" stroke="#d98262" stroke-width="2"/><line x1="19" y1="-36" x2="20" y2="-45" stroke="#7fa58a" stroke-width="2"/>`;
    case 'readers': return `<g fill="none" stroke="#7a3a2c" stroke-width="1.5"><rect x="-12" y="-60" width="9" height="6" rx="2"/><rect x="3" y="-60" width="9" height="6" rx="2"/><line x1="-3" y1="-58" x2="3" y2="-58"/></g>
      <path d="M-15 -46 L-15 -50 M15 -46 L15 -50" stroke="#46506a" stroke-width="3"/><rect x="-26" y="-34" width="12" height="15" rx="2" fill="#efe2cc" stroke="#a88d76"/><line x1="-24" y1="-30" x2="-17" y2="-30" stroke="#999"/>`;
    case 'chef': return `<g fill="#3b3446"><circle cx="-4" cy="-41" r="1.3"/><circle cx="4" cy="-41" r="1.3"/><circle cx="-4" cy="-34" r="1.3"/><circle cx="4" cy="-34" r="1.3"/></g>`;
  }
  return '';
}
/* mood: 'ok' | 'worried' (worried only when the data says weekly balance < 0) */
function makeCitizen(id, mood, scale){
  const sp = SPECS[id] || FALLBACK[0];
  const mouth = mood==='worried' ? `<path d="M-5 -51 Q0 -55 5 -51" stroke="#5a2e22" stroke-width="1.8" fill="none" stroke-linecap="round"/>`
                                 : `<path d="M-5 -53 Q0 -48 5 -53" stroke="#5a2e22" stroke-width="1.8" fill="none" stroke-linecap="round"/>`;
  const brows = mood==='worried' ? `<path d="M-10 -68 L-4 -66 M10 -68 L4 -66" stroke="#3b2a24" stroke-width="1.8" stroke-linecap="round"/>`
                                 : `<path d="M-10 -67 Q-7 -69 -4 -67 M4 -67 Q7 -69 10 -67" stroke="#3b2a24" stroke-width="1.6" fill="none" stroke-linecap="round"/>`;
  const moustache = id==='tomas' ? `<path d="M-7 -54 Q0 -58 7 -54 Q0 -55 -7 -54Z" fill="#2b1d17" stroke="#2b1d17" stroke-width="1.5"/>` : '';
  return `<g transform="scale(${scale||1})">
  <ellipse class="selring" cx="0" cy="0" rx="24" ry="6" fill="none" stroke="#9B8FD0" stroke-width="3"/>
  <ellipse cx="0" cy="0" rx="16" ry="4" fill="#000" opacity=".18"/>
  <g class="bob">
   <rect class="legL" x="-9" y="-22" width="7" height="20" rx="3" fill="${sp.pants}"/>
   <rect class="legR" x="2" y="-22" width="7" height="20" rx="3" fill="${sp.pants}"/>
   <ellipse cx="-6" cy="-2" rx="5" ry="2.6" fill="${sp.shoes}"/><ellipse cx="6" cy="-2" rx="5" ry="2.6" fill="${sp.shoes}"/>
   <rect x="-20" y="-45" width="7" height="22" rx="3.5" fill="${sp.top}" stroke="#0002"/>
   <circle cx="-16.5" cy="-22" r="3.5" fill="${sp.skin}"/>
   <path d="M-15 -46 Q0 -50 15 -46 L14 -20 L-14 -20Z" fill="${sp.top}" stroke="#0002"/>
   <g class="armR"><rect x="13" y="-45" width="7" height="22" rx="3.5" fill="${sp.top}" stroke="#0002"/><circle cx="16.5" cy="-22" r="3.5" fill="${sp.skin}"/></g>
   ${accessory(sp)}
   <rect x="-4" y="-50" width="8" height="6" fill="${sp.skin}"/>
   ${sp.style==='long'||sp.style==='bob' ? hair(sp).replace(/^<path/,'<path opacity="1"') : ''}
   <circle cx="-18" cy="-60" r="4" fill="${sp.skin}"/><circle cx="18" cy="-60" r="4" fill="${sp.skin}"/>
   <circle cx="0" cy="-62" r="18" fill="${sp.skin}"/>
   ${sp.style==='long'||sp.style==='bob' ? `<path d="M-17 -64 Q-10 -78 4 -76 Q14 -74 17 -64 Q12 -82 0 -82 Q-14 -82 -17 -64Z" fill="${sp.hair}"/>` : hair(sp)}
   <circle cx="-10" cy="-55" r="3" fill="#e88a7a" opacity=".35"/><circle cx="10" cy="-55" r="3" fill="#e88a7a" opacity=".35"/>
   <g class="eyes"><ellipse cx="-6" cy="-60" rx="2.2" ry="2.8" fill="#2a2030"/><ellipse cx="6" cy="-60" rx="2.2" ry="2.8" fill="#2a2030"/><circle cx="-5.3" cy="-61" r=".8" fill="#fff"/><circle cx="6.7" cy="-61" r=".8" fill="#fff"/></g>
   ${brows}${moustache}${mouth}
   ${sp.acc==='glasses'||sp.acc==='readers'? accessory({acc:sp.acc}).split('</g>')[0]+'</g>' : ''}
  </g>
  <g class="think"><circle cx="22" cy="-82" r="2.5" fill="#9B8FD0"/><circle cx="29" cy="-90" r="3.5" fill="#9B8FD0"/><circle cx="38" cy="-100" r="5" fill="#9B8FD0"/></g>
  </g>`;
}

window.RippleArt = {W, H, ROOMS, F, floorY, buildScene, makeCitizen, SPECS, decor};
})();
