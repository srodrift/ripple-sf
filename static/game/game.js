/* RIPPLE game view. Renders ONLY data returned by /api/*. */
(function(){
const A = window.RippleArt;
const $ = s => document.querySelector(s);
const esc = s => String(s==null?'':s).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = (v, sign) => v==null||isNaN(v) ? '–' : (sign && v>0?'+':'') + (v<0?'-':'') + '$' + Math.abs(+v).toLocaleString(undefined,{maximumFractionDigits:2});
function parseMaybe(v, dflt){
  if (v==null) return dflt;
  if (typeof v !== 'string') return v;
  try { return JSON.parse(v); } catch(e) {}
  try { return JSON.parse(v.replace(/'/g,'"').replace(/\bTrue\b/g,'true').replace(/\bFalse\b/g,'false').replace(/\bNone\b/g,'null')); } catch(e) {}
  return dflt;
}
function store(k, v){ try { if (v===undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch(e) { return null; } }

const qs = new URLSearchParams(location.search);
const pricingMode=qs.has('pricing');
let SIM = qs.get('pricing') || qs.get('sim') || store('ripple.sim') || 'ripple-demo-1330';
const recorded = !pricingMode && qs.has('recorded');
let snapshotId = '', worldRequest = 0;
const readOnly = () => pricingMode || recorded || !!snapshotId;
const cachedSnapshots = new Map();
async function savedWorld(id){
  if(cachedSnapshots.has(id)) return cachedSnapshots.get(id);
  const data = await api('GET','/api/recorded/'+encodeURIComponent(id));
  if(!data?.recorded || data.final_status?.status!=='COMPLETED' || data.world?.id!==id ||
     !data.world.metrics?.reconciliation?.ok || !data.world.citizens?.length) return null;
  const result = {...data.world, workflow_status:'COMPLETED',simulation_phase:'completed',
    recovered:data.world.attempts.some(a=>a.outcome==='reconciled')};
  cachedSnapshots.set(id,result);
  return result;
}
function portrait(id){
  const i = ['daniel','leo','maya','priya','ruth','tomas'].indexOf(id);
  return i<0 ? '' : `<span aria-hidden="true" class="face" style="background-position:${i%3*50}% ${i>=3?100:0}%"></span>`;
}
let world = null, workerOnline = null, monitor = null, labOpts = null, devstatus = null;
let selected = pricingMode ? {type:'room',id:'cafe'} : qs.has('lab') ? {type:'room',id:'cityhall'} : {type:'overview'};
let preset = qs.get('lab') || 'stress-combo', sending = false, crashArmed = false;
let pendingRun = '', launchNote = '';
const saved = ['ripple-demo-1330','ripple-stress-1400'];
const fallback = saved.includes(SIM) ? SIM : 'ripple-stress-1400';
$('#recordMode').href = '/?recorded&sim='+fallback;
$('#liveMode').href = '/?lab='+encodeURIComponent(preset)+'&sim='+encodeURIComponent(store('ripple.lastLive') || SIM);
$(recorded?'#recordMode':'#liveMode').setAttribute('aria-current','page');
$(recorded?'#recordMode':'#liveMode').onclick = e => { e.preventDefault(); if (!recorded) select({type:'room',id:pricingMode?'cafe':'cityhall'}); };
if(pricingMode){$('#liveMode').textContent='Pricing v2';$('#liveMode').href='/?pricing='+encodeURIComponent(SIM);}
let followId = '';
let positions = {};      // id -> {x,y}
let prevActivity = {};
let travelPaused=false,representativeRoutines=true;
const E=window.RippleActivity;
function evidence(c){return E.activity(c,world||{},readOnly()&&!pricingMode,representativeRoutines);}
function canTravel(){return !travelPaused&&(!readOnly()||pricingMode)&&workerOnline===true&&phase()==='running';}
function stopTravel(g,p){g._tok=(g._tok||0)+1;g._walking=false;g.classList.remove('walking','riding');g.style.transitionDuration='0s';if(p)g.style.transform=`translate(${p.x}px,${p.y}px)`;}
function showEvidence(txn){
 const ev=events().find(e=>e.txn_id===txn&&e.kind==='decision')||events().find(e=>e.txn_id===txn);
 if(ev){select({type:'event',ev});renderTimeline();return;}
 const c=citizens().find(c=>decisions(c).some(d=>d.txn_id===txn));
 if(c){select({type:'transaction',id:c.id,txn});renderTimeline();}
}
$('#pauseTravel').onclick=()=>{travelPaused=!travelPaused;$('#pauseTravel').textContent=travelPaused?'Resume travel':'Pause travel';$('#pauseTravel').setAttribute('aria-pressed',String(travelPaused));if(travelPaused)document.querySelectorAll('#people .cz').forEach(g=>stopTravel(g,positions[g.dataset.id]));if(world){renderWorld();renderPanel();}};
$('#routines').onchange=e=>{representativeRoutines=e.target.checked;if(world){renderWorld();renderPanel();}};
let seenEvents = new Set(), firstLoad = true;
let wasInterrupted = false, recShownAt = 0;
let cityState = {proposal:null, rec:null, branch:null, msg:''};
const view = {s:1, tx:0, ty:0};

/* ---------- boot ---------- */
$('#world').innerHTML = A.buildScene();
$('#simid').value = SIM;
$('#simid').addEventListener('change', e => switchSim(e.target.value.trim()));
function switchSim(id){
  if (!id) return; if(pricingMode){location.search='?pricing='+encodeURIComponent(id);return;} if(recorded){location.search="?recorded&sim="+encodeURIComponent(id); return;} SIM = id; store('ripple.sim', id); $('#simid').value = id;
  try { history.replaceState(null, '', '?sim=' + encodeURIComponent(id)); } catch(e) {}
  lastSig = ''; snapshotId=''; world = null; monitor = null; seenEvents = new Set(); firstLoad = true; prevActivity = {}; positions={}; document.querySelectorAll('#people .cz').forEach(g=>{stopTravel(g);g.remove();});
  pollWorld(); pollMonitor();
}

/* ---------- pan / zoom ---------- */
const wrap = $('#worldwrap'), wel = $('#world');
function applyView(){ wel.style.transform = `translate(${view.tx}px,${view.ty}px) scale(${view.s})`; }
function fit(){
  const r = wrap.getBoundingClientRect();
  const s = Math.min(r.width / A.W, r.height / A.H);
  view.s = s; view.tx = (r.width - A.W*s)/2; view.ty = (r.height - A.H*s)/2; applyView();
}
function zoomAt(f, cx, cy){
  const r = wrap.getBoundingClientRect(); cx = cx ?? r.width/2; cy = cy ?? r.height/2;
  const ns = Math.max(0.3, Math.min(3, view.s * f));
  view.tx = cx - (cx - view.tx) * ns / view.s; view.ty = cy - (cy - view.ty) * ns / view.s; view.s = ns; applyView();
}
function centerOn(x, y, s){
  const r = wrap.getBoundingClientRect(); if (s) view.s = s;
  view.tx = r.width/2 - x*view.s; view.ty = r.height/2 - y*view.s; applyView();
}
$('#zin').onclick = () => zoomAt(1.25); $('#zout').onclick = () => zoomAt(0.8); $('#zfit').onclick = () => { followId=''; $('#follow').value=''; fit(); };
wrap.addEventListener('wheel', e => { e.preventDefault(); const r = wrap.getBoundingClientRect(); wel.classList.add('nodrag'); zoomAt(e.deltaY < 0 ? 1.1 : 0.9, e.clientX - r.left, e.clientY - r.top); setTimeout(()=>wel.classList.remove('nodrag'), 50); }, {passive:false});
let drag = null;
wrap.addEventListener('mousedown', e => { if (e.button || e.target.closest('#sound,#zoomctl,#sceneControls')) return; drag = {x:e.clientX, y:e.clientY, tx:view.tx, ty:view.ty, moved:false}; });
window.addEventListener('mousemove', e => { if (!drag) return; const dx = e.clientX-drag.x, dy = e.clientY-drag.y; if (Math.abs(dx)+Math.abs(dy) > 4) { drag.moved = true; wrap.classList.add('drag'); wel.classList.add('nodrag'); } if (drag.moved) { view.tx = drag.tx+dx; view.ty = drag.ty+dy; applyView(); } });
window.addEventListener('mouseup', () => { setTimeout(()=>{ drag = null; }, 0); wrap.classList.remove('drag'); wel.classList.remove('nodrag'); });
window.addEventListener('resize', fit);
fit();

/* ---------- clicks in world ---------- */
wel.addEventListener('click', e => {
  if (drag && drag.moved) return;
  const bubble=e.target.closest('.bubble[data-txn]');if(bubble){showEvidence(bubble.dataset.txn);return;}
  const cz = e.target.closest('.cz,.bubble'); if (cz) { select({type:'citizen', id:cz.dataset.id}); return; }
  const room = e.target.closest('.room'); if (room) { select({type:'room', id:room.dataset.room}); }
});
function select(s){if($('#panel').contains(document.activeElement))document.activeElement.blur();selected = s; $("#side").scrollTop = 0; renderPanel(); markSelection(); }
function markSelection(){
  document.querySelectorAll('.room.sel,.cz.sel').forEach(n => n.classList.remove('sel'));
  if (selected.type==='room') { const n = document.getElementById(selected.id); n && n.classList.add('sel'); }
  if (selected.type==='citizen') { const n = document.getElementById('cz-'+selected.id); n && n.classList.add('sel'); }
}

/* ---------- data helpers ---------- */
function citizens(){ return (world && world.citizens) || []; }
function cz(id){ return citizens().find(c => c.id===id); }
function baseline(c){ return parseMaybe(c.baseline, {}) || {}; }
function decisions(c){ return parseMaybe(c.decisions, []) || []; }
function memories(c){ return parseMaybe(c.memories, []) || []; }
function connections(c){ return parseMaybe(c.connections, []) || []; }
function bizBaseline(){ return parseMaybe(world && world.business && world.business.baseline, {}) || {}; }
function firstName(c){ return (c.name||c.id).split(' ')[0]; }
function events(){ return (world && world.events) || []; }
function metrics(){ return (world && world.metrics) || {}; }
function phase(){
  if (!world) return 'starting';
  const p = world.simulation_phase || 'starting';
  return p;
}
function alertsFor(id){ return ((monitor && monitor.alerts) || []).filter(a => a.entity===id); }

/* ---------- positioning (follows real activity) ---------- */
const R = A.ROOMS;
function homeSlot(i){ const uw = R.apartments.w/6; return {x: R.apartments.x + i*uw + uw*0.72, y: A.floorY(R.apartments)}; }
function computePositions(){
 const pos={};
 citizens().forEach(c=>{
  const i=E.homes.indexOf(c.id);if(i<0)return;
  const e=evidence(c),h=homeSlot(i),old=positions[c.id];let p=h;
  if(e.location==='staff')p={x:R.cafe.x+R.cafe.w-(c.id==='maya'?130:215),y:A.floorY(R.cafe)-24};
  if(e.location==='cafe')p={x:R.cafe.x+80+i*55,y:A.floorY(R.cafe)};
  if(e.location==='muni')p={x:R.muni.x+90+i*83,y:A.floorY(R.muni)};
  if(travelPaused&&old)p=old;
  pos[c.id]={x:p.x,y:p.y,where:travelPaused&&old?old.where:e.location,home:h,visual:e};
 });return pos;
}
/* ---------- path graph + state machine ----------
   Waypoints: each floor is a walkway at its floor line; floors connect only through the
   elevator shaft (x = SHAFT_X). A move between floors = walk to shaft, ride, walk out.
   Character state is derived ONLY from the backend activity value. */
const SHAFT_X = 84;
function stateFor(act, where){
  if (act==='evaluating' || act==='responding') return 'think';
  if (act==='at_work') return where==='cafe-staff' ? 'work' : 'idle';
  if (act==='cafe') return 'sit';
  if (act==='commuting' || act==='waiting') return 'wait';
  return 'idle';
}
function walkPath(g, from, to){
  const legs = [];
  if (Math.abs(from.y - to.y) < 40) legs.push({x:to.x, y:to.y, mode:'walk'});
  else { legs.push({x:SHAFT_X, y:from.y, mode:'walk'}); legs.push({x:SHAFT_X, y:to.y, mode:'ride'}); legs.push({x:to.x, y:to.y, mode:'walk'}); }
  const token = (g._tok = (g._tok||0) + 1); let cur = {x:from.x, y:from.y};
  g._walking = true;
  const step = i => {
    if (token !== g._tok || !canTravel()) return;
    if (i >= legs.length) { g._walking = false; g.classList.remove('walking','riding'); g.style.transitionDuration = ''; return; }
    const L = legs[i]; const dist = Math.hypot(L.x-cur.x, L.y-cur.y);
    const dur = Math.max(0.3, Math.min(2.4, dist / (L.mode==='ride' ? 260 : 320)));
    g.classList.toggle('walking', L.mode==='walk'); g.classList.toggle('riding', L.mode==='ride');
    g.style.transitionDuration = dur + 's'; g.style.transform = `translate(${L.x}px,${L.y}px)`; cur = L;
    setTimeout(() => step(i+1), dur*1000 + 60);
  };
  step(0);
}
function whereLabel(c){const p=positions[c.id],e=evidence(c);return travelPaused&&p?'Travel paused · display anchor: '+p.where:e.destination+' · '+e.source;}
function activityCard(c){
 const e=evidence(c);
 return `<div class="card activity-card"><b>${esc(e.status)}</b><div class="sub">Home: ${esc(firstName(c))}'s own unit · ${esc(c.neighborhood||baseline(c).neighborhood||'')}</div><div class="sub">${esc(whereLabel(c))}</div><div>${esc(e.reason)}</div>${e.pending?'<p>Worker activity started; no new outcome has committed.</p>':''}${e.employment?`<div>${esc(e.employment.text)}</div><button data-txn="${esc(e.employment.txn_id)}">Employment evidence</button>`:''}<p>${esc(e.decisionReason)}</p>${e.latest?`<button data-txn="${esc(e.latest.txn_id)}">Inspect committed decision ↗</button><div class="sub txn-ref">${esc(e.latest.txn_id)}</div>`:''}${e.last?.status==='rejected'?`<div class="sub">Latest proposal rejected; no proposed effect applied. <button data-txn="${esc(e.last.txn_id)}">Inspect rejected proposal</button></div>`:''}</div>`;
}
function transactionDetails(txn){
  if(pricingMode){const v=window.RipplePricingLive.txn(world,txn);if(v)return v;}
 const c=citizens().find(c=>decisions(c).some(d=>d.txn_id===txn));
 if(!c)return '<div class="sub">Event evidence only; full transaction payload is not included in this snapshot.</div>';
 const d=decisions(c).find(d=>d.txn_id===txn);
 return `<h3>Ledger transaction</h3><div class="card"><b>${esc(d.status)} · ${esc(c.name)}</b> ${modeBadge(d.decision?._meta)}<div class="sub txn-ref">${esc(d.txn_id)}</div><p>${esc(d.decision?.reasoning||'')}</p><pre class="txn-ref">${esc(JSON.stringify(d.effects||{},null,2))}</pre></div><button data-cz="${esc(c.id)}">Open citizen</button>`;
}
function renderWorld(){
  if (!world) return;
  const pos = computePositions();
  const people = $('#people'); const plates = $('#nameplates');
  const ids = citizens().filter(c=>E.homes.includes(c.id)).map(c=>c.id);
  // remove stale
  people.querySelectorAll('.cz').forEach(n => { if (!ids.includes(n.dataset.id)) n.remove(); });
  // home nameplates
  plates.innerHTML = citizens().filter(c=>ids.includes(c.id)).map(c => {const i=E.homes.indexOf(c.id); const h = homeSlot(i); const uw = R.apartments.w/6; const ux = R.apartments.x + i*uw; return `<g>${A.decor(c.id, ux, R.apartments.y, uw, R.apartments.y+R.apartments.h-30)}<rect x="${h.x-118}" y="${A.ROOMS.apartments.y+20}" width="0" height="0"/><text x="${h.x-36}" y="${A.ROOMS.apartments.y+102}" font-size="10" fill="#7a6355" text-anchor="middle" font-weight="700">${esc(firstName(c))}'s home</text></g>`; }).join('');
  const bubbles = [];
  citizens().forEach(c => {
    const p = pos[c.id]; if(!p)return; const e=p.visual;
    const bal = (metrics().weekly_balance||{})[c.id];
    const mood = bal!=null && bal < 0 ? 'worried' : 'ok';
    let g = document.getElementById('cz-'+c.id);
    const moved = positions[c.id] && (positions[c.id].x!==p.x || positions[c.id].y!==p.y);
    if (!g) {
      g = document.createElementNS('http://www.w3.org/2000/svg','g');
      g.setAttribute('class','cz'); g.id = 'cz-'+c.id; g.dataset.id = c.id;
      g.style.transform = `translate(${p.x}px,${p.y}px)`;
      people.appendChild(g);
    }
    if (g.dataset.mood !== mood) { g.innerHTML = A.makeCitizen(c.id, mood, 1) + `<text class="nlabel" x="0" y="16" text-anchor="middle">${esc(firstName(c))}</text><g class="hb"></g>`; g.dataset.mood = mood; }
    if(!canTravel())stopTravel(g,p);
    else if(moved){g.style.transitionDuration='';walkPath(g,positions[c.id],p);}
    else if(!g._walking){g.style.transitionDuration='';g.style.transform=`translate(${p.x}px,${p.y}px)`;}
    g.dataset.state=e.pending?'think':p.where==='staff'?'work':p.where==='cafe'?'sit':p.where==='muni'?'wait':'idle';
    g.classList.toggle('thinking',e.pending);
    g.classList.toggle('working',p.where==='staff'&&!travelPaused);
    let tt=g.querySelector('title');if(!tt){tt=document.createElementNS('http://www.w3.org/2000/svg','title');g.appendChild(tt);}tt.textContent=firstName(c)+' · '+e.status+' · '+e.source+' · '+e.reason;
    let sl=g.querySelector('.activity-label');if(!sl){sl=document.createElementNS('http://www.w3.org/2000/svg','text');sl.setAttribute('class','activity-label');sl.setAttribute('text-anchor','middle');sl.setAttribute('y','31');g.appendChild(sl);}sl.textContent=travelPaused?'Travel paused':g._walking?(e.location==='home'?'Returning to own home':'Routine → '+e.destination.split(' (')[0]):e.pending?e.status:p.where!=='home'&&e.source.startsWith('Representative')?'Routine · '+p.where:e.status;
    // hardship badge: only from monitor alerts
    const al = alertsFor(c.id).filter(a => a.type==='household_hardship');
    g.querySelector('.hb').innerHTML = al.length ? `<g transform="translate(-30,-92)"><circle r="9" fill="#d9534f" stroke="#fff" stroke-width="2"/><text y="4" text-anchor="middle" font-size="12" font-weight="900" fill="#fff">!</text><title>${esc(al[0].metric)}: ${al[0].baseline} → ${al[0].current}</title></g>` : '';
    if(e.latest&&!g._walking)bubbles.push({id:c.id,text:e.bubble.slice(0,42),x:p.x,y:p.y-110,txn:e.latest.txn_id,detail:e.event?.text||e.decisionReason||'Committed decision'});
    if(e.pending&&!g._walking&&!e.latest)bubbles.push({id:c.id,text:'Evaluating…',x:p.x,y:p.y-110,detail:'Started activity; no committed decision yet',pending:true});
  });
  positions = pos;
  const bs=E.business(world,readOnly()&&!pricingMode);$('#businessActivity').textContent='Fogline · '+bs.status;$('#businessActivity').title=bs.event?.text||'Activity indicator';$('#businessActivity').onclick=()=>{if(bs.event)showEvidence(bs.event.txn_id);else select({type:'room',id:'cafe'});};
  const press0 = ((monitor&&monitor.alerts)||[]).find(a => a.type==='business_pressure');
  const obst = Object.values(R).map(r => ({x:r.x+20, y:r.y+18, w:r.label.length*7.6+26, h:26}));
  obst.push({x:R.cafe.x+140, y:R.cafe.y+26, w:130, h:28}, {x:R.cafe.x+288, y:R.cafe.y+18, w:118, h:46});
  if (press0) obst.push({x:R.cafe.x+R.cafe.w-180, y:R.cafe.y+2, w:170, h:24});
  layoutBubbles(bubbles, obst);
  // café pressure indicator only from monitor
  const press = ((monitor&&monitor.alerts)||[]).find(a => a.type==='business_pressure');
  setIndicator('cafe-press', press, R.cafe.x + R.cafe.w - 12, R.cafe.y + 16, '⚠ margin ' + (press? press.baseline+' → '+press.current : ''));
  const anyAlert = ((monitor&&monitor.alerts)||[]).length;
  setIndicator('ch-dot', anyAlert, R.cityhall.x + R.cityhall.w - 26, R.cityhall.y + 30, anyAlert ? String(anyAlert) : '', true);
  // fare display + policy board + ledger
  const pol = world.policy || {};
  $('#faretext').textContent = pol.fare_old!=null ? `$${(+pol.fare_old).toFixed(2)} → $${(+pol.fare_new).toFixed(2)}` : 'no fare data';
  const pols = events().filter(e => e.kind==='policy');
  $('#policyboard').innerHTML = pols.slice(-4).map((e,i) => `<text x="${R.cityhall.x+R.cityhall.w-220}" y="${R.cityhall.y+82+i*12}" font-size="8.5" fill="#3b3446">• W${e.period} ${esc((e.text||'').slice(0,38))}${(e.text||'').length>38?'…':''}</text>`).join('') || `<text x="${R.cityhall.x+R.cityhall.w-220}" y="${R.cityhall.y+84}" font-size="9" fill="#7a7186">no policy events yet</text>`;
  $('#ledgertext').textContent = world.ledger_count!=null ? `${world.ledger_count} committed ledger entries` : '';
  if (followId && pos[followId]) centerOn(pos[followId].x, pos[followId].y - 40, Math.max(view.s, 1.3));
  markSelection();
}
function setIndicator(id, on, x, y, label, dot){
  let n = document.getElementById(id);
  if (!on) { n && n.remove(); return; }
  if (!n) { n = document.createElementNS('http://www.w3.org/2000/svg','g'); n.id = id; $('#bubbles').appendChild(n); }
  if (dot) n.innerHTML = `<circle cx="${x}" cy="${y}" r="11" fill="#d9534f" stroke="#fff" stroke-width="2"/><text x="${x}" y="${y+4}" text-anchor="middle" font-size="11" font-weight="800" fill="#fff">${esc(label)}</text><title>Society Health Monitor alerts</title>`;
  else { const w = label.length*6+14; n.innerHTML = `<g class="glow"><rect x="${x-w}" y="${y-12}" width="${w}" height="20" rx="10" fill="#d9534f"/><text x="${x-w/2}" y="${y+2}" text-anchor="middle" font-size="10" font-weight="800" fill="#fff">${esc(label)}</text></g>`; }
}
const _mc = document.createElement('canvas').getContext('2d');
function measure(t){ _mc.font = '600 12px Avenir Next, Segoe UI, system-ui, sans-serif'; return _mc.measureText(t).width; }
function layoutBubbles(list, obstacles){
  const placed = (obstacles||[]).slice(); const H = 20;
  list.sort((a,b) => a.x - b.x);
  let out = '';
  list.forEach(b => {
    const w = Math.ceil(measure(b.text)) + 18; const hit = (x, y) => placed.some(p => x < p.x+p.w+4 && x+w+4 > p.x && y < p.y+(p.h||H)+3 && y+H+3 > p.y);
    let x = b.x - w/2, y = b.y - H; let found = false;
    for (let k = 0; k < 6 && !found; k++) for (const xo of [0, w*0.55, -w*0.55]) { const cx = b.x - w/2 + xo, cy = b.y - H - k*(H+4); if (!hit(cx, cy)) { x = cx; y = cy; found = true; break; } }
    placed.push({x, y, w});
    out += `<g class="bubble${b.pending?' pending':''}" data-id="${esc(b.id)}"${b.txn?` data-txn="${esc(b.txn)}"`:''} role="button" tabindex="0" aria-label="${esc(b.detail)}"><line x1="${Math.max(x+10, Math.min(x+w-10, b.x))}" y1="${y+H}" x2="${b.x}" y2="${b.y+6}" stroke="#cfc4e8" stroke-width="1.2"/><rect x="${x}" y="${y}" width="${w}" height="${H}" rx="10"/><text x="${x+w/2}" y="${y+14}" text-anchor="middle">${esc(b.text)}</text><title>${esc(b.detail)}</title></g>`;
  });
  const g = $('#bubbles');
  g.querySelectorAll('.bubble').forEach(n => n.remove());
  g.insertAdjacentHTML('afterbegin', out);
  g.querySelectorAll('.bubble').forEach(n=>n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();n.dispatchEvent(new MouseEvent('click',{bubbles:true}));}});
}

/* ---------- ripple chain ---------- */
function rippleStory(){
  // Built only from recorded events: cohort impacts -> staffing impact -> employee re-decision.
  const ev = events(); const steps = [];
  const cohort = ev.filter(e => e.kind==='impact' && /from (.+?)'s cohort/.test(e.text||''));
  const staff = ev.find(e => e.kind==='impact' && /cut (.+?)'s hours/.test(e.text||''));
  if (!cohort.length && !staff) return null;
  const parts = cohort.map(e => { const who = (e.text.match(/from (.+?)'s cohort/)||[])[1]; const amt = (e.text.match(/revenue ([-+]?\d[\d.,]*)\/wk/)||[])[1]; return {who, amt, e}; });
  let empName = null, empLater = null;
  if (staff) { empName = staff.text.match(/cut (.+?)'s hours/)[1]; const emp = citizens().find(c => c.name===empName); if (emp) empLater = ev.find(e => (e.kind==='decision'||e.kind==='rejected') && e.actor===emp.id && e.period > staff.period); }
  return {parts, staff, empName, empLater};
}
function storyHtml(st){
  if (!st) return '<div class="mut">No recorded causal chain yet.</div>';
  const chip = (t, neg) => `<span class="badge ${neg?'b-rej':'b-approved'}">${esc(t)}</span>`;
  const rows = [];
  st.parts.forEach(p => rows.push(['☕', `<b>${esc((p.who||'').split(' ')[0])}</b> reduced café spending`, p.amt ? chip(`${p.amt}/wk cohort`, String(p.amt).startsWith('-')) : '']));
  if (st.staff) { const t = st.staff.text; const h = (t.match(/hours by (\d+(?:\.\d+)?)/)||[])[1]; const inc = (t.match(/income ([-+]?\d[\d.,]*)\/wk/)||[])[1];
    rows.push(['🏪', `<b>Fogline</b> cut ${esc((st.empName||'').split(' ')[0])}'s hours${h?` by ${esc(h)} hours/wk`:''}`, inc ? chip(`${inc}/wk income`, true) : '']); }
  if (st.empLater) rows.push(['💭', `<b>${esc(st.empName.split(' ')[0])}</b> re-decided (W${st.empLater.period})`, st.empLater.kind==='rejected' ? chip('rejected by ledger rules', true) : chip(st.empLater.text.replace(/^.+? chose /,'').slice(0,26), false)]);
  return `<div class="card story" id="storycard" title="Click to replay the ripple">${rows.map((r,i)=>`<div class="srow"><span class="sic">${r[0]}</span><span class="stx">${r[1]}</span>${r[2]}</div>${i<rows.length-1?'<div class="sarrow">↓</div>':''}`).join('')}
  <details onclick="event.stopPropagation()"><summary class="sub">evidence</summary><div class="sub">${[...st.parts.map(p=>p.e), st.staff, st.empLater].filter(Boolean).map(e=>esc(e.txn_id)+' · '+esc(e.text)).join('<br>')}</div></details></div>`;
}
function drawRipple(){if(travelPaused)return;
  const st = rippleStory(); if (!st) return;
  const pts = [];
  st.parts.forEach(p => { const c = citizens().find(x => x.name===p.who); if (c && positions[c.id]) pts.push([positions[c.id].x, positions[c.id].y-40]); });
  pts.push([R.cafe.x + R.cafe.w - 150, R.cafe.y + 70]);
  const emp = st.empName && citizens().find(c => c.name===st.empName);
  if (emp && positions[emp.id]) pts.push([positions[emp.id].x, positions[emp.id].y-40]);
  if (pts.length < 2) return;
  const cafeP = pts[pts.length - (emp?2:1)];
  let d = '';
  st.parts.forEach((p, i) => { if (pts[i] && pts[i] !== cafeP) d += `M${pts[i][0]} ${pts[i][1]} Q${(pts[i][0]+cafeP[0])/2} ${Math.min(pts[i][1],cafeP[1])-80} ${cafeP[0]} ${cafeP[1]} `; });
  if (emp && positions[emp.id]) { const e = pts[pts.length-1]; d += `M${cafeP[0]} ${cafeP[1]} Q${(e[0]+cafeP[0])/2} ${Math.min(e[1],cafeP[1])-60} ${e[0]} ${e[1]}`; }
  $('#paths').innerHTML = `<path class="ripple-path" d="${d}"/>`;
  clearTimeout(drawRipple._t); drawRipple._t = setTimeout(() => { $('#paths').innerHTML = ''; }, 5000);
}
function pulseRoom(id){if(travelPaused)return; const n = document.getElementById(id); if (!n) return; n.classList.remove('pulse'); void n.getBBox(); n.classList.add('pulse'); setTimeout(()=>n.classList.remove('pulse'), 3200); }
function highlight(ids){if(travelPaused)return; document.querySelectorAll('.cz.hilite').forEach(n=>n.classList.remove('hilite')); ids.forEach(id => { const n = document.getElementById('cz-'+id); n && n.classList.add('hilite'); }); setTimeout(()=>document.querySelectorAll('.cz.hilite').forEach(n=>n.classList.remove('hilite')), 4000); }
function affectedByPolicy(e){
  const t = (e.text||'').toLowerCase();
  if (/fare|muni|sfmta/.test(t) && !/subsidy/.test(t)) return citizens().filter(c => (baseline(c).weekly_muni_trips||c.trips||0) > 0).map(c=>c.id);
  const kw = /minimum wage/.test(t) ? 'minimum wage' : /subsidy/.test(t) ? 'subsidy' : null;
  if (!kw) return [];
  return citizens().filter(c => memories(c).some(m => String(m).toLowerCase().includes(kw))).map(c=>c.id);
}
function processNewEvents(){
  const ev = events(); const fresh = ev.filter(e => !seenEvents.has(e.id ?? e.txn_id+e.kind+e.text));
  ev.forEach(e => seenEvents.add(e.id ?? e.txn_id+e.kind+e.text));
  if(firstLoad){firstLoad=false;return;} if(travelPaused||!canTravel())return;
  if (fresh.some(e => e.kind==='impact' && e.actor==='fogline')) { pulseRoom('cafe'); drawRipple(); }
  const p = fresh.filter(e => e.kind==='policy'); if (p.length) { pulseRoom('cityhall'); highlight(affectedByPolicy(p[p.length-1])); }
}

/* ---------- toolbar / phase ---------- */
function renderTop(){
  const m = metrics(); const pulse = (world && world.pulse) || {};
  $('#s-pop').textContent = citizens().length;
  $('#s-period').textContent = `${m.periods_completed ?? 0} / ${pricingMode?6:3}`;
  $('#s-pol').textContent = events().filter(e=>e.kind==='policy').length;
  const wb = pulse.wellbeing_index;
  $('#s-wb').textContent = wb && wb.value!=null ? (wb.before!=null ? (+wb.before).toFixed(2)+' → ' : '') + (+wb.value).toFixed(2) : '–';
  $('#s-wb-wrap').title = wb ? `${wb.formula}\n\nLimitations: ${wb.limitations||''}` : 'not available';
  const br = m.business_revenue_weekly;
  $('#s-cafe').textContent = br ? `${money(br.before)} → ${money(br.after)}` : '–';
  if(world?.exists===false) for(const key of ['pop','period','pol','wb','cafe']) $('#s-'+key).textContent='–';
  updateLaunch();
  const cat = (world && world.policy && world.policy.category) || '';
  let sb = document.getElementById('scen-badge'); if (!sb) { sb = document.createElement('span'); sb.id = 'scen-badge'; sb.className = 'pill'; $('#phase-badge').before(sb); }
  sb.hidden = !cat; sb.textContent = cat==='stress' ? 'STRESS TEST · hypothetical' : cat==='hypothetical' ? 'Hypothetical scenario' : cat==='actual' ? 'Actual SF policy' : cat; sb.title = (world && world.policy && (world.policy.title||world.policy.summary)) || '';
  sb.style.background = cat==='actual' ? '#dcefe1' : '#fbe7c8'; sb.style.color = cat==='actual' ? '#2f6b41' : '#8a5a12';
  const ph = phase(); const pb = $('#phase-badge');
  pb.textContent = snapshotId ? 'Recorded fallback' : recorded ? 'Read only' : world?.exists===false ? (pendingRun===SIM?'Awaiting data':'Ready to configure') : ph==='completed' ? 'Simulation complete' : ph; pb.className = 'pill ' + (ph==='completed' ? 'done' : ph==='interrupted'||ph==='failed' ? 'off' : 'on');
  document.body.className = 'phase-' + ph;
  $('#liveMode').toggleAttribute('data-waiting',!!snapshotId);
  $('#recordMode').toggleAttribute('data-preview',!!snapshotId);
  const ban = $('#banner');
  if(!recorded && !snapshotId && world?.exists && world.worker_online===false && ph==='completed'){
    ban.hidden=false; ban.className='rec';
    ban.textContent='Worker offline · completed local ledger · '+SIM;
  } else if (snapshotId) {
    ban.hidden=false; ban.className='rec';
    ban.innerHTML=`Worker offline · Recorded snapshot · <a href="/?recorded&sim=${snapshotId}">${snapshotId} ↗</a>`;
  } else if (ph==='interrupted') { ban.hidden = false; ban.className = 'int'; ban.textContent = 'Worker interrupted · last committed state preserved in the vault'; wasInterrupted = true; }
  else if (world && world.recovered && workerOnline && (wasInterrupted || (Date.now()-recShownAt < 6000))) {
    if (wasInterrupted) { recShownAt = Date.now(); wasInterrupted = false; }
    ban.hidden = false; ban.className = 'rec'; ban.textContent = 'Worker reconnected · activity reconciled'+(m.duplicate_effects===0?' · no duplicate effects':'');
  } else if (ph==='failed') { ban.hidden = false; ban.className = 'int'; ban.textContent = 'Simulation failed · see Observatory'; }
  else if (world && world.exists===false) { ban.hidden = false; ban.className = ''; ban.textContent = pendingRun===SIM ? 'Request sent · waiting for workflow data · '+SIM : 'Live mode · choose a scenario in City Hall'; }
  else ban.hidden = true;
  // follow list
  const fs = $('#follow'); const want = ['', ...citizens().map(c=>c.id)].join(',');
  if (fs.dataset.ids !== want) { fs.innerHTML = '<option value="">—</option>' + citizens().map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join(''); fs.dataset.ids = want; fs.value = followId; }
}
$('#follow').onchange = e => { followId = e.target.value; if (followId) { select({type:'citizen', id:followId}); renderWorld(); } else fit(); };

function renderTimeline(){
  const ev = events(); const tl = $('#timeline');
  const P = pricingMode?6:3; let h = '<div class="tl-axis"></div>';
  for (let p = 0; p <= P; p++) h += `<div class="tl-tick" style="left:${3 + p*(84/P)}%">${p===0?'start':'Week '+p}</div>`;
  const byP = {};
  ev.forEach((e,i) => { const p = Math.min(P, e.period||0); byP[p] = (byP[p]||0)+1; const k = byP[p]-1; h += `<div class="tl-m k-${esc(e.kind)}" data-i="${i}" data-txn="${esc(e.txn_id||'')}"${selected.type==='event'&&selected.ev?.txn_id===e.txn_id?' aria-current="true"':''} role="button" tabindex="0" title="W${e.period} ${esc(e.kind)}: ${esc(e.text)}" style="left:calc(${3 + p*(84/P)}% + ${8 + k*15}px)"></div>`; });
  tl.innerHTML = h;
  tl.querySelectorAll('.tl-m').forEach(n=>n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();n.click();}});
}
$('#timeline').addEventListener('click', e => {
  const m = e.target.closest('.tl-m'); if (!m) return; const ev = events()[+m.dataset.i]; if (!ev) return;
  select({type:'event', ev});renderTimeline();
  if (ev.kind==='policy') { pulseRoom('cityhall'); highlight(affectedByPolicy(ev)); }
  else if (ev.kind==='impact') { pulseRoom(ev.actor==='fogline'?'cafe':'apartments'); drawRipple(); }
  else if (cz(ev.actor)) highlight([ev.actor]);
});

/* ---------- side panel ---------- */
function renderPanel(){
  const P = $('#panel');
  if (P.contains(document.activeElement) && (document.activeElement.closest('#fogline-pricing')||document.activeElement.matches("textarea,select,input:not([type=radio]):not([type=checkbox])"))) return; // don't clobber typing
  if (!world) { P.innerHTML = '<h2>Loading…</h2><div class="sub">Waiting for /api/world/' + esc(SIM) + '</div>'; return; }
  const s = selected; let h = '';
  if (s.type==='citizen' && cz(s.id)) h = citizenPanel(cz(s.id));
  else if (s.type==='room') h = ({cafe:cafePanel, cityhall:cityPanel, muni:muniPanel, vault:vaultPanel, apartments:aptPanel}[s.id] || decoPanel)(s.id);
  else if (s.type==='event') h = eventPanel(s.ev);
  else if (s.type==='transaction'&&cz(s.id))h='<h2>Transaction record</h2>'+transactionDetails(s.txn);
  else h = overviewPanel();
  const query = '?sim='+encodeURIComponent(SIM);
  const links = [['futures','Alternative Futures'],['diaries','Citizen Diaries'],['replay','Recovery Replay']];
  P.innerHTML = h + (s.type==='overview' ? `<h3>Recorded experiments</h3>
    <div class="archives">${links.map(([key,label])=>`<a href="/records${recorded?query:''}#${key}">${label} ↗</a>`).join('')}</div>
    <a class="mode" href="${esc($(recorded?'#liveMode':'#recordMode').href)}">${recorded?'Return to live view':'Open saved city snapshot'} →</a>` : '');
  if (readOnly() && !pricingMode && s.id==='cityhall'){
    P.querySelector('#labcrash')?.closest('label').remove();
    P.querySelectorAll('button,textarea,input:not([name=labp]),select').forEach(el=>el.disabled=true);

  }
  if(s.type==='room'){
    P.insertAdjacentHTML('afterbegin','<button id="focusRoom">⤢ View interior</button>');
    $('#focusRoom').onclick = () => {
      const r = R[s.id];
      followId=''; $('#follow').value='';
      const scale = Math.min(2.2,wrap.clientWidth/(s.id==='vault'?760:r.w+48));
      centerOn(Math.max(wrap.clientWidth/scale/2,r.x+r.w/2),
        Math.min(A.H-wrap.clientHeight/scale/2,r.y+r.h/2),scale);
    };
  }
  bindPanel();
}
function overviewPanel(){
  const pulse = world.pulse || {}; const st = rippleStory();
  return `<h2>San Francisco</h2><div class="sub">${pricingMode?'Autonomous pricing run':readOnly()?'Recorded snapshot':'Simulation'} · ${esc(snapshotId||SIM)}</div>
  <h3>Residents</h3><div class="roster">${citizens().map(c=>`<button data-cz="${esc(c.id)}" title="${esc(c.name)} · ${esc(whereLabel(c))}">${portrait(c.id)}<b>${esc(firstName(c))}</b><small>${esc(evidence(c).status)}</small></button>`).join('')}</div>
  <h3>Ripple</h3>${pricingMode?window.RipplePricingLive.panel(world):storyHtml(st)}
  <h3>Society Health Monitor</h3>${monitorHtml(true)}
  ${!Array.isArray(pulse.alerts)?'<div class="sub">No pulse data.</div>':`<details><summary class="sub">Society Pulse alerts (${(pulse.alerts||[]).length})</summary>${(pulse.alerts||[]).map(a=>`<div class="card alert">${esc(a.text)}<div class="sub">evidence: ${(a.evidence_txn_ids||[]).map(esc).join(', ')}</div></div>`).join('') || '<div class="mut">none</div>'}</details>`}`;
}
function monitorHtml(compact){
  if(pricingMode)return '<div class="sub">Pricing v2 evaluates affordability, cash and ledger integrity. Original health score is not evaluated.</div>';
  if (readOnly()) return '<div class="sub">Snapshot only. Live monitoring is unavailable.</div>';
  if (!world?.exists || !citizens().length || !monitor || monitor.exists===false ||
      monitor.sim!==SIM || !Array.isArray(monitor.alerts) || !workerOnline ||
      ['interrupted','failed'].includes(phase()))
    return '<div class="mut">Health unavailable · no current assessment.</div>';
  const al = monitor.alerts || [];
  if (!al.length && monitor.healthy!==true) return '<div class="mut">Health unavailable.</div>';
  if (!al.length) return `<div class="card">Healthy · no threshold crossed</div>`;
  if (compact) return al.map(a => { const b = +a.baseline, c = +a.current, mx = Math.max(Math.abs(b), Math.abs(c)) || 1; const icon = {household_hardship:'🏠', transit_affordability:'🚋', employment_shock:'⏱', business_pressure:'☕', wellbeing:'♥'}[a.type] || '!';
    return `<div class="card alert" style="padding:7px 10px"><div style="display:flex;justify-content:space-between;align-items:center"><span>${icon} <b>${esc(a.name||a.entity)}</b> <span class="sub">${esc(a.metric)}</span></span><span class="badge b-rej">${a.change>0?'+':''}${esc(a.change)}</span></div>
      <div class="bars"><div><i style="width:${Math.abs(b)/mx*100}%;background:#9fc3e4"></i><em>${esc(a.baseline)}</em></div><div><i style="width:${Math.abs(c)/mx*100}%;background:${c<0?'#d9534f':'#d98262'}"></i><em>${esc(a.current)}</em></div></div>
      <details><summary class="sub">evidence</summary><div class="sub">threshold ${esc(a.threshold)}</div><div class="sub">${(a.evidence_txn_ids||[]).map(esc).join('<br>')}</div><div class="sub">policies: ${(a.contributing_policies||[]).map(esc).join('; ')||'–'}</div></details></div>`; }).join('');
  return al.map(a => `<div class="card alert"><b>${esc(a.type.replace(/_/g,' '))}</b> · ${esc(a.name||a.entity)}<div class="kv"><span>${esc(a.metric)}</span><span>${esc(a.baseline)} → ${esc(a.current)}</span><span>change</span><span>${esc(a.change)}</span><span>threshold</span><span>${esc(a.threshold)}</span></div>
    ${compact?'':`<div class="sub">evidence: ${(a.evidence_txn_ids||[]).map(esc).join(', ')}</div><div class="sub">contributing: ${(a.contributing_policies||[]).map(esc).join('; ')||'–'}</div>`}</div>`).join('');
}
function parseIdentity(md){
  const grab = k => { const m = (md||'').match(new RegExp('\\*\\*'+k+':\\*\\*\\s*([^\\n]+)')); return m ? m[1] : ''; };
  return {personality: grab('Personality'), goals: grab('Goals'), household: grab('Household')};
}
function modeBadge(meta){
  const mode = (meta||{}).mode;
  if (mode==='crewai') return '<span class="badge b-crewai">CrewAI</span>';
  if (mode) return `<span class="badge b-test">${mode==='test-mode'?'test-mode rule, not AI':esc(mode)}</span>`;
  return '';
}
function citizenPanel(c){
  const b = baseline(c); const idn = parseIdentity(c.identity_md); const m = metrics();
  const bal = (m.weekly_balance||{})[c.id];
  const decs = decisions(c); const mems = memories(c); const cons = connections(c);
  const graphCons = ((world.graph)||[]).filter(e => e.source===c.name);
  const savOk = (c.savings_contrib ?? 0) >= (b.weekly_savings ?? 0);
  const wb = (bal==null ? null : (0.5*(bal>=0) + 0.25*savOk + 0.25*(!c.needs_assistance)));
  const evs = events().filter(e => e.actor===c.id || (e.text||'').includes(c.name));
  const tokens = decs.reduce((s,d)=> s + (((d.decision||{})._meta||{}).token_usage||{}).total_tokens||0, 0);
  return `<div class="portrait">${portrait(c.id)}
   <div><h2>${esc(c.name)}</h2><div class="sub">${esc(b.occupation||'')} · ${esc(c.neighborhood||b.neighborhood||'')}${b.age?' · '+b.age:''}</div>
   <div style="margin-top:6px"><span class="pill on">${esc(evidence(c).status)}</span></div>
   <button id="btn-follow" style="margin-top:8px">${followId===c.id?'Unfollow':'Follow'}</button></div></div>
  ${activityCard(c)}
  ${alertsFor(c.id).map(a=>`<div class="card alert"><b>Monitor: ${esc(a.type.replace(/_/g,' '))}</b> · ${esc(a.metric)} ${esc(a.baseline)} → ${esc(a.current)} (threshold ${esc(a.threshold)})</div>`).join('')}
  ${idn.personality?`<h3>Personality</h3><div>${esc(idn.personality)}</div>`:''}
  ${idn.goals?`<h3>Goals</h3><div>${esc(idn.goals)}</div>`:''}
  <h3>Weekly budget (modeled)</h3><div class="card kv">
   <span>Income</span><span>${money(c.weekly_income)}</span><span>Fixed expenses</span><span>${money(c.fixed)}</span>
   <span>Muni trips</span><span>${esc(c.trips)}</span><span>Café spend</span><span>${money(c.cafe_spend)}</span>
   <span>Savings contribution</span><span>${money(c.savings_contrib)} <span class="mut">(baseline ${money(b.weekly_savings)})</span></span>
   <span>Savings balance</span><span>${money(c.savings_balance)}</span><span>Weekly balance</span><span style="color:${bal<0?'#b33':'inherit'}">${money(bal)}</span></div>
  <h3>Simulated well-being</h3><div class="card">${wb==null?'–':wb.toFixed(2)}<div class="formula">0.5·[balance ≥ 0] + 0.25·[savings contrib ≥ baseline] + 0.25·[no assistance] = 0.5·${bal>=0?1:0} + 0.25·${savOk?1:0} + 0.25·${c.needs_assistance?0:1}</div></div>
  <h3>Recent decisions</h3>${decs.slice().reverse().map(d => { const dd = d.decision||{}; const tu = (dd._meta||{}).token_usage; return `<div class="card"><b>W${d.period}</b> ${esc((dd.action||'').replace(/_/g,' '))} ${modeBadge(dd._meta)} ${d.status==='rejected'?'<span class="badge b-rej">rejected</span>':''}
     <div class="reason">“${esc(dd.reasoning||'')}”</div>${d.reason?`<div class="dec">${esc(d.reason)}</div>`:''}<button data-txn="${esc(d.txn_id)}">Inspect evidence ↗</button><div class="sub">${tu?`tokens ${tu.total_tokens} (prompt ${tu.prompt_tokens}, completion ${tu.completion_tokens})`:''} · ${esc(d.txn_id)}</div></div>`; }).join('') || '<div class="mut">none recorded</div>'}
  <div class="sub">Total tokens across decisions: ${tokens}</div>
  <h3>Policy impacts & events</h3>${evs.map(e=>`<div class="card"><span class="badge k-${esc(e.kind)}" style="color:#fff">${esc(e.kind)}</span> W${e.period} ${esc(e.text)}</div>`).join('')||'<div class="mut">none</div>'}
  <h3>Relationships</h3>${(cons.length||graphCons.length) ? [...cons.map(x=>typeof x==='string'?x:`${x.rel||x.type||''} ${x.target||x.name||JSON.stringify(x)}`), ...graphCons.map(e=>`${e.rel} ${e.target}`)].map(t=>`<div>• ${esc(t)}</div>`).join('') : `<div class="mut">No graph edges in this run's data${b.employer?` · employer: ${esc(b.employer)}`:''}</div>`}
  <h3>Memories</h3>${mems.map(t=>`<div class="card">${esc(t)}</div>`).join('')||'<div class="mut">none</div>'}`;
}
function cafePanel(){
  const biz = world.business || {}; const bb = bizBaseline(); const m = metrics();
  const emps = citizens().filter(c => baseline(c).employer==='fogline');
  const custs = citizens().filter(c => (c.cafe_spend||0) > 0 || ((world.graph)||[]).some(e => e.source===c.name && e.rel==='SPENDS_AT'));
  const bev = events().filter(e => e.actor==='fogline' || e.actor==='Fogline Café');
  const batt = ((world.attempts)||[]).filter(a => a.actor==='fogline');
  const press = ((monitor&&monitor.alerts)||[]).filter(a => a.type==='business_pressure');
  return `<h2>Fogline Café</h2><div class="sub">${esc(biz.neighborhood||bb.neighborhood||'')} · one modeled café</div>
  ${press.map(a=>`<div class="card alert"><b>Business pressure</b> · ${esc(a.metric)} ${esc(a.baseline)} → ${esc(a.current)} (threshold ${esc(a.threshold)})</div>`).join('')}
  ${pricingMode?window.RipplePricingLive.panel(world):''}<div id="fogline-pricing"></div><div id="pricing-live-launch"></div>
  <h3>Weekly (modeled)</h3><div class="card kv"><span>Revenue before</span><span>${money(bb.weekly_revenue)}</span><span>Revenue now</span><span>${money(biz.revenue)}</span>
  <span>Change</span><span>${money(m.business_revenue_change, true)}</span><span>Labor</span><span>${money(bb.weekly_labor_cost)} → ${money(biz.labor)}</span><span>Other costs</span><span>${money(biz.other_costs)}</span></div>
  <h3>Employees</h3>${emps.map(c=>`<div class="card"><a href="#" data-cz="${c.id}">${esc(c.name)}</a> · ${esc(baseline(c).occupation||'')} · ${esc(evidence(c).status)}</div>`).join('')||'<div class="mut">none</div>'}
  <h3>Customers</h3><div>${custs.map(c=>`<a href="#" data-cz="${c.id}">${esc(firstName(c))}</a> (${money(c.cafe_spend)}/wk)`).join(' · ')||'<span class="mut">none</span>'}</div>
  <h3>Business events</h3>${bev.map(e=>`<div class="card">W${e.period} ${esc(e.text)}<div class="sub">${esc(e.txn_id)}</div></div>`).join('')||'<div class="mut">none</div>'}
  <div class="sub">Decision attempts by fogline: ${batt.length}</div>
  <h3>Policies affecting it</h3>${events().filter(e=>e.kind==='policy').map(e=>`<div>• ${esc(e.text)}</div>`).join('')}`;
}
function muniPanel(){
  const pol = world.policy || {}; const m = metrics(); const lib = (world.policies||[]).find(p => p.id && p.id.includes('muni'));
  const ts = m.household_transit_spend_weekly || {};
  return `<h2>Muni Station</h2><div class="sub">Clipper adult single ride</div>
  <div class="card kv"><span>Fare</span><span>${pol.fare_old!=null?`$${(+pol.fare_old).toFixed(2)} → $${(+pol.fare_new).toFixed(2)}`:'–'}</span>
  <span>Household transit spend / wk (modeled)</span><span>${money(ts.before)} → ${money(ts.after)}</span><span>Citizens who changed transport</span><span>${esc(m.citizens_changed_transport ?? '–')}</span></div>
  <div class="card">${esc(pol.summary||'')}</div>
  ${lib?`<div class="card"><b>${esc(lib.title)}</b> <span class="badge b-${esc(lib.kind)}">${esc(lib.kind)}</span><div class="sub">${esc(lib.status_text||'')}</div>${(lib.sources||[]).map(u=>`<div><a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a></div>`).join('')}</div>`:''}
  <h3>Modeled weekly travel</h3><div>${citizens().map(c=>`${esc(c.name)}: ${esc(c.trips)} trips/week`).join(' · ')||'<span class="mut">No trip data</span>'}</div><div class="sub">Weekly plans do not establish physical locations.</div>`;
}
function vaultPanel(){ return `<h2>Durable Memory Vault</h2><div class="vaultArt"></div><div class="sub">Committed ledger + Diagrid workflow state</div>` + recoveryHtml(); }
function recoveryHtml(){
  if(pricingMode)return window.RipplePricingLive.recovery(world);
  const m = metrics(); const at = world.attempts || [];
  const pids = [...new Set(at.map(a => a.pid))];
  const counts = {}; at.filter(a=>a.outcome==='started').forEach(a => { const k = `P${a.period} ${a.actor} ${a.activity}`; counts[k] = (counts[k]||0)+1; });
  const multi = Object.entries(counts).filter(([k,v]) => v > 1);
  const recon = at.filter(a => a.outcome==='reconciled');
  const rej = events().filter(e => e.kind==='rejected');
  const txns = new Set(); citizens().forEach(c => decisions(c).forEach(d => txns.add(d.txn_id)));
  const byPid = []; at.forEach(a => { let g = byPid[byPid.length-1]; if (!g || g.pid !== a.pid) byPid.push(g = {pid:a.pid, items:[]}); g.items.push(a); });
  const ledger = []; const seenT = new Set();
  citizens().forEach(c => decisions(c).forEach(d => { if (!seenT.has(d.txn_id)) { seenT.add(d.txn_id); ledger.push({txn:d.txn_id, actor:d.actor||c.id, status:d.status, period:d.period}); } }));
  events().forEach(e => { if (e.txn_id && !seenT.has(e.txn_id) && e.kind!=='report') { seenT.add(e.txn_id); ledger.push({txn:e.txn_id, actor:e.actor, status:e.kind==='rejected'?'rejected':e.kind, period:e.period}); } });
  ledger.sort((a,b) => (a.period||0)-(b.period||0));
  const checkpoints = `<h3>Checkpoints · attempts by worker process</h3>${byPid.map((g,i)=>`<div class="card"><b>pid ${esc(g.pid)}</b> ${i>0?'<span class="badge b-test">after restart</span>':byPid.length>1?'<span class="badge b-hypothetical">before crash</span>':''}<div class="chips">${g.items.map(a=>`<span class="chip o-${esc(a.outcome)}" title="P${a.period} ${esc(a.actor)} ${esc(a.activity)}: ${esc(a.outcome)}">P${esc(a.period)} ${esc(String(a.actor).replace('policy:',''))}</span>`).join('')}</div></div>`).join('') || '<div class="mut">no attempts recorded</div>'}
  <div class="sub"><span class="chip o-started">started</span> <span class="chip o-completed">completed</span> <span class="chip o-reconciled">reconciled</span></div>
  <h3>Committed entries (from world data)</h3><table><tr><th>W</th><th>txn_id</th><th>actor</th><th>status</th></tr>${ledger.map(l=>`<tr><td>${esc(l.period)}</td><td style="word-break:break-all">${esc(l.txn)}</td><td>${esc(l.actor)}</td><td>${esc(l.status)}</td></tr>`).join('')}</table>`;
  return `<div class="card kv"><span>Diagrid instance id</span><span>${esc(world.id||SIM)}</span><span>Workflow status</span><span>${esc(world.workflow_status||'–')}</span>
  <span>simulation_phase</span><span>${esc(world.simulation_phase)}</span><span>recovered</span><span>${esc(String(!!world.recovered))}</span>
  <span>Worker pids seen</span><span>${pids.map(esc).join(', ')||'–'}</span><span>Ledger entries</span><span>${esc(world.ledger_count ?? '–')}</span>
  <span>Transactions applied / rejected</span><span>${esc(m.transactions_applied)} / ${esc(m.transactions_rejected)}</span><span>Unique citizen txns</span><span>${txns.size}</span>
  <span>duplicate_effects</span><span>${esc(m.duplicate_effects)}</span><span>reconciliation ok</span><span>${esc((m.reconciliation||{}).ok)}</span></div>
  <h3>Activities with &gt;1 attempt</h3>${multi.map(([k,v])=>`<div>• ${esc(k)}: ${v} attempts</div>`).join('')||'<div class="mut">none</div>'}
  <h3>Reconciled attempts</h3>${recon.map(a=>`<div>• P${a.period} ${esc(a.actor)} ${esc(a.activity)} (pid ${esc(a.pid)})</div>`).join('')||'<div class="mut">none</div>'}
  <h3>Rejected proposals</h3>${rej.map(e=>`<div class="card">W${e.period} ${esc(e.text)}</div>`).join('')||'<div class="mut">none</div>'}${checkpoints}`;
}
function aptPanel(){ return `<h2>Residential Apartments</h2><div class="sub">Each modeled citizen has a home unit</div>` + citizens().map(c=>`<div class="card"><a href="#" data-cz="${c.id}">${esc(c.name)}</a> · ${esc(c.neighborhood||'')} · ${esc(evidence(c).status)} · balance ${money((metrics().weekly_balance||{})[c.id])}</div>`).join(''); }
function decoPanel(id){ return `<h2>${esc((R[id]||{}).label||id)}</h2><div class="card">Decorative · future expansion. This facility is not modeled in the simulation; no data is shown for it.</div>`; }
function eventPanel(e){ return `<h2>${esc(e.kind)} · Week ${esc(e.period)}</h2><div class="card">${esc(e.text)}</div><div class="kv card"><span>actor</span><span>${esc(e.actor)}</span><span>txn</span><span style="word-break:break-all">${esc(e.txn_id)}</span></div>${transactionDetails(e.txn_id)}${e.kind==='impact'?`<h3>Ripple</h3>${storyHtml(rippleStory())}`:''}${cz(e.actor)?`<button data-cz="${e.actor}">Open ${esc(cz(e.actor).name)}</button>`:''}`; }

function cityPanel(){
  if(pricingMode)return '<h2>City Hall</h2><div class="card">'+esc(world.policy?.summary||'Waiting for seed')+'</div><p>Starting policies are immutable for this run.</p><button id="pricingCafe">Open Fogline Pricing Lab</button>';
  const lib = (world.policies && world.policies.length) ? world.policies : [];
  const groups = {stress:'Stress tests', actual:'Actual SF policy', hypothetical:'Hypothetical amendments'};
  const pre = (labOpts && labOpts.presets) || {};
  const lab = labOpts ? Object.keys(groups).map(g => `<div class="sub" style="margin-top:6px"><b>${groups[g]}</b></div>` + Object.entries(pre).filter(([k,v])=>v.category===g).map(([k,v]) => `<label class="card" style="display:block;cursor:pointer"><input type="radio" name="labp" value="${esc(k)}" ${k===preset?"checked":""}> ${esc(v.title)} ${g==='actual'?'<span class="badge b-approved">ACTUAL</span>':'<span class="badge b-hypothetical">HYPOTHETICAL</span>'}${g==='stress'?' <span class="badge b-rej">STRESS TEST</span>':''}</label>`).join('')).join('')
    + `<label class="sub"><input type="checkbox" id="labcrash" ${crashArmed?"checked":""}> Developer test · interrupt worker after Priya commits</label>${labOpts.note?`<div class="sub">${esc(labOpts.note)}</div>`:''}` : '<div class="mut">Policy Lab options not available.</div>';
  const pr = cityState.proposal;
  return `<h2>City Hall</h2><div class="sub">Policies, monitor and human approval. History is never rewritten; approved changes run as new branches from the same baseline.</div>
  ${cityState.msg?`<div class="card">${cityState.msg}</div>`:''}
  <h3>Policy Lab · ${recorded?'read-only preview':'live'}</h3>
  <div id="launchStatus" role="status"></div>
  ${recorded?'<a id="openLab" class="launch" href="/">Switch to Live to run →</a>':'<button id="btn-labrun" class="launch" disabled>Run Simulation</button>'}
  ${lab}
  ${recorded?'':`
  <h3>Society Health Monitor</h3>${monitorHtml(false)}
  <button class="pri" id="btn-recommend">Ask the Policymaker</button>
  ${pr ? proposalHtml(pr) : ''}
  <h3>Propose a policy</h3><textarea id="proptext" placeholder="e.g. Give low-income riders a $10/week transit credit"></textarea><button id="btn-propose">Propose</button>
  `}
  <h3>Policy library</h3>${lib.map(p=>`<div class="card"><b>${esc(p.title)}</b> <span class="badge b-${esc(p.kind)}">${esc(p.kind)}</span><div class="sub">${esc(p.status_text||'')}</div>${(p.sources||[]).map(u=>`<div><a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//,'').slice(0,60))}</a></div>`).join('')}</div>`).join('')||'<div class="mut">Library unavailable.</div>'}`;
}
function proposalHtml(p){
  const params = p.parameters || {};
  const mode = p.mode || (p._meta||{}).mode;
  const skip = new Set(['parameters','_meta','mode']);
  return `<div class="card" style="border:2px solid var(--lav)"><b>Proposal</b> ${mode? (mode==='test-mode'?'<span class="badge b-test">test-mode rule, not AI</span>':`<span class="badge b-crewai">${esc(mode)}</span>`):''} <span class="badge b-hypothetical">NOT APPLIED</span>
   ${Object.entries(p).filter(([k])=>!skip.has(k)).map(([k,v])=>`<div class="sub"><b>${esc(k)}:</b> ${esc(typeof v==='object'?JSON.stringify(v):v)}</div>`).join('')}
   ${Object.keys(params).length?`<div class="sub" style="margin-top:4px"><b>Edit parameters</b></div>`+Object.entries(params).map(([k,v])=>`<label class="sub" style="display:block">${esc(k)} <input class="pedit" data-k="${esc(k)}" type="${typeof v==='number'?'number':'text'}" step="any" value="${esc(v)}" style="width:90px"></label>`).join(''):''}
   ${cityState.rec&&cityState.rec.requires_human_approval?'<div class="sub">Requires human approval.</div>':''}
   <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap"><button class="ok" id="btn-approve-branch">Approve · run intervention as new branch</button><button id="btn-approve">Approve only</button><button class="no" id="btn-reject">Reject</button></div>
   ${cityState.branch?`<div class="card">${cityState.branch}</div>`:''}
   <div class="sub">Approvals never mutate this run; a branch starts from the same baseline.</div></div>`;
}
function bindPanel(){
  if($('#pricingCafe'))$('#pricingCafe').onclick=()=>select({type:'room',id:'cafe'});
  if(window.RipplePricingLab&&$('#fogline-pricing'))window.RipplePricingLab.mount($('#fogline-pricing'));
  if($('#pricing-live-launch'))window.RipplePricingLive.mount($('#pricing-live-launch'));
  document.querySelectorAll('#panel [data-txn]').forEach(a=>a.onclick=()=>showEvidence(a.dataset.txn));
  document.querySelectorAll('#panel [data-cz]').forEach(a => a.onclick = e => { e.preventDefault(); select({type:'citizen', id:a.dataset.cz}); });
  const f = $('#btn-follow'); if (f) f.onclick = () => { const id = selected.id; followId = followId===id ? '' : id; $('#follow').value = followId; if (!followId) fit(); renderWorld(); renderPanel(); };
  const sc = $('#storycard'); if (sc) sc.onclick = () => { pulseRoom('cafe'); drawRipple(); };
  const bp = $('#btn-propose'); if (bp) bp.onclick = async () => { const t = $('#proptext').value.trim(); if (!t) return; cityState.msg = 'Asking the policymaker…'; cityState.branch=null; renderPanel(); const r = await api('POST','/api/policy/propose',{text:t}); cityState.proposal = r && r.proposal; cityState.rec = null; cityState.msg = r ? '' : 'Proposal failed (see Observatory).'; renderPanel(); };
  const br = $('#btn-recommend'); if (br) br.onclick = async () => { cityState.msg = 'Monitor → Policymaker…'; cityState.branch=null; renderPanel(); const r = await api('POST', `/api/monitor/${encodeURIComponent(SIM)}/recommend`, {}); cityState.rec = r; cityState.proposal = r && r.proposal; cityState.msg = r ? '' : 'Recommendation failed.'; renderPanel(); };
  const edits = () => { const o = {}; document.querySelectorAll('.pedit').forEach(i => { const v = i.type==='number' ? parseFloat(i.value) : i.value; if (String((cityState.proposal.parameters||{})[i.dataset.k]) !== String(v)) o[i.dataset.k] = v; }); return o; };
  const doApprove = async (approved, branch) => { const r = await api('POST','/api/policy/approve',{sim:SIM, proposal:cityState.proposal, approved, start_branch:!!branch, edits:edits()}); if (!r) { cityState.branch = 'Approval request failed.'; renderPanel(); return; } cityState.branch = esc(r.note || (approved?'Approved':'Rejected')) + (r.branch_id ? `<div>Branch <b>${esc(r.branch_id)}</b> ${r.branch_started?'started':'<span class="dec">not started (worker offline?)</span>'} <button id="btn-gobranch" data-b="${esc(r.branch_id)}">View branch</button></div>` : ''); renderPanel(); };
  const a1 = $('#btn-approve-branch'); if (a1) a1.onclick = () => doApprove(true, true);
  const a2 = $('#btn-approve'); if (a2) a2.onclick = () => doApprove(true, false);
  const a3 = $('#btn-reject'); if (a3) a3.onclick = () => doApprove(false, false);
  const gb = $('#btn-gobranch'); if (gb) gb.onclick = () => switchSim(gb.dataset.b);
  document.querySelectorAll('[name=labp]').forEach(el=>el.onchange=()=>{
    preset=el.value;
    if (!pendingRun) launchNote='';
    updateLaunch();
  });
  if ($('#labcrash')) $('#labcrash').onchange=e=>crashArmed=e.target.checked;
  if ($('#btn-labrun')) $('#btn-labrun').onclick=launch;
  updateLaunch();
}

function updateLaunch(){
  const wp=$('#worker-pill');
  wp.textContent=workerOnline===null?'Checking worker…':workerOnline?'Worker online':'Worker offline';
  wp.className='pill '+(workerOnline?'on':'off');
  if(pricingMode){wp.textContent=workerOnline?'Pricing worker online':'Pricing worker offline';return;}
  const status=$('#launchStatus');
  if (!status) return;
  const target=new URL($('#liveMode').href);
  target.searchParams.set('lab',preset);
  $('#liveMode').href=target.href;
  if(snapshotId && $('#btn-labrun')){
    $('#btn-labrun').disabled=true;
    status.textContent='Recorded preview · worker offline. Live controls reconnect automatically on port 5002.';
    return;
  }
  if(recorded){
    $('#openLab').href=target.href;
    status.textContent='Recorded results stay unchanged. Switch modes to launch the selected scenario.';
    return;
  }
  const choice=labOpts?.presets?.[preset];
  const busy=pendingRun || ['running','interrupted'].includes(phase()) ||
    (world?.exists && phase()==='starting');
  $('#btn-labrun').disabled=!!(sending || busy || !workerOnline || !choice);
  status.textContent=launchNote || (sending?'Requesting a new workflow…':!workerOnline?
    'Start the Diagrid worker on port 5002. This page reconnects automatically.':
    busy?'Waiting for the current workflow.':choice?choice.title:'Select a scenario below.');
}

function newInstanceId(name){
  const bytes=crypto.getRandomValues(new Uint8Array(16));
  return 'ripple-'+name+'-'+Array.from(bytes,n=>n.toString(16).padStart(2,'0')).join('');
}

async function launch(){
  if(readOnly() || sending || pendingRun || !workerOnline || $('#btn-labrun').disabled) return;
  const id=newInstanceId(preset);
  const body={id,lab:preset};
  if(crashArmed) body.crash_citizen='priya';
  sending=true; launchNote=''; updateLaunch();
  try {
    const response=await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const result=await response.json();
    if(response.ok && result.id===id && result.started===true){
      launchNote='Worker accepted '+id+'. Waiting for workflow data.';
    } else if(result.started===false || (response.status>=400 && response.status<500)){
      launchNote='Not started. '+(result.note || result.detail || 'Check the policy selection.');
      return;
    } else {
      throw new Error('Unconfirmed launch');
    }
  } catch {
    launchNote='Start unconfirmed. Checking '+id+'. Do not retry until you check Diagrid.';
  } finally {
    sending=false;
    updateLaunch();
  }
  pendingRun=id;
  crashArmed=false;
  store('ripple.lastLive',id);
  selected={type:'room',id:'cityhall'};
  followId=''; positions={}; cityState={proposal:null,rec:null,branch:null,msg:''};
  switchSim(id);
  renderTop(); renderTimeline(); renderPanel();
  $('#people').replaceChildren(); $('#bubbles').replaceChildren(); $('#nameplates').replaceChildren();
  updateLaunch();

}

/* ---------- modals ---------- */
function openModal(html){ $('#mbody').innerHTML = html; $('#modal').hidden = false; }
$('#mclose').onclick = () => $('#modal').hidden = true;
$('#modal').onclick = e => { if (e.target.id==='modal') $('#modal').hidden = true; };
$('#s-wb-wrap').onclick = () => { if (!world) return; const wb = (world.pulse||{}).wellbeing_index; if (!wb) return; const yes = v => v ? '<span style="color:#2f6b41">✓</span>' : '<span style="color:#b33">✗</span>';
  openModal(`<h2>Simulated well-being</h2><div class="card kv"><span>Per person (each citizen counts equally)</span><span>${wb.before!=null?(+wb.before).toFixed(2)+' → ':''}${(+wb.value).toFixed(2)}</span>${wb.cohort_weighted?`<span>cohort-weighted (dominated by 40-person customer cohorts)</span><span>${(+wb.cohort_weighted.before).toFixed(2)} → ${(+wb.cohort_weighted.value).toFixed(2)}</span>`:''}</div><div class="formula">${esc(wb.formula)}</div>${wb.components?`<h3>Components</h3><table><tr><th>citizen</th><th>solvent (0.5)</th><th>saving as before (0.25)</th><th>no assistance (0.25)</th></tr>${wb.components.map(c=>`<tr><td>${esc((cz(c.citizen)||{}).name||c.citizen)}</td><td>${yes(c.solvent)}</td><td>${yes(c.saving_as_before)}</td><td>${yes(c.no_assistance)}</td></tr>`).join('')}</table>`:''}<p class="sub">Limitations: ${esc(wb.limitations||'')}</p>`); };
$('#btn-rec').onclick = () => { if (world) openModal('<h2>Recovery evidence</h2>' + recoveryHtml()); };
$('#btn-obs').onclick = async () => {
  if (!world) return;
  if(pricingMode){openModal(window.RipplePricingLive.observatory(world));return;}
  devstatus = await api('GET','/api/devstatus');
  const at = world.attempts || [];
  const rows = citizens().flatMap(c => decisions(c).map(d => ({c, d})));
  openModal(`<h2>Observatory</h2><div class="card"><b>Nasiko Policy Advisor · recorded usage</b>
  <p>ripple-impact 1.0.0 · gemini-4-hydrogen · 5.7K tokens · $0.0337</p>
  <div class="sub">One reported advisor request comparing both saved experiments. No workflow started or policy applied.</div></div>
  <h3>Diagrid simulation worker</h3><div class="sub">The attempts and decision tokens below come from the selected simulation. Worker traces were not exported to Nasiko in these experiments.</div>
  <h3>Activity attempts</h3><table><tr><th>period</th><th>actor</th><th>activity</th><th>pid</th><th>outcome</th></tr>${at.map(a=>`<tr><td>${esc(a.period)}</td><td>${esc(a.actor)}</td><td>${esc(a.activity)}</td><td>${esc(a.pid)}</td><td>${esc(a.outcome)}</td></tr>`).join('')}</table>
  <h3>Token usage per decision</h3><table><tr><th>txn</th><th>mode</th><th>model</th><th>status</th><th>tokens</th></tr>${rows.map(({c,d})=>{ const mt=(d.decision||{})._meta||{}; const tu=mt.token_usage||{}; return `<tr><td>${esc(d.txn_id)}</td><td>${modeBadge(mt)}</td><td>${esc(mt.model||'')}</td><td>${esc(d.status)}</td><td>${esc(tu.total_tokens??'–')}</td></tr>`; }).join('')}</table>
  <details><summary>Dev status</summary>${devstatus ? `<div class="sub">updated ${esc(devstatus.updated)}</div>` + (devstatus.modules||[]).map(m=>`<div>• <b>${esc(m.name)}</b> · ${esc(m.state)} · ${esc(m.note||'')}</div>`).join('') : 'unavailable'}</details>
  <details><summary>Dev: crash worker</summary><button class="no" id="btn-crash">Kill worker (local dev)</button></details>`);
  if(readOnly()){ $('#btn-crash').closest('details').remove(); return; }
  const bc = $('#btn-crash'); if (bc) bc.onclick = async () => { if (!confirm('Kill the worker process? (local dev only)')) return; const r = await api('POST','/api/crash',{}); bc.insertAdjacentHTML('afterend', `<div class="sub">${esc(r?r.note:'request failed')}</div>`); };
};

/* ---------- polling ---------- */
async function api(method, url, body){
  if (readOnly() && method !== "GET") return null;
  try {
    const r = await fetch(url, {method, headers: body?{'Content-Type':'application/json'}:{}, body: body?JSON.stringify(body):undefined});
    if (!r.ok) return null; return await r.json();
  } catch(e) { return null; }
}
let lastSig = '';
async function pollWorld(){
  if(pricingMode){const seq=++worldRequest,sim=SIM;let d=await api('GET','/api/pricing/world/'+encodeURIComponent(sim));if(seq!==worldRequest||sim!==SIM)return;if(!d)d=world?.exists?{...world,worker_online:false,simulation_phase:'interrupted'}:{id:sim,exists:false,worker_online:false,simulation_phase:'starting'};world=d;workerOnline=d.worker_online===true;monitor=null;renderTop();renderWorld();renderTimeline();processNewEvents();const sig=JSON.stringify([d.ledger_count,d.attempts?.length,d.workflow_status,d.worker_online,selected]);if(sig!==lastSig){lastSig=sig;renderPanel();}return;}
  const seq=++worldRequest, sim = SIM; let d = await api('GET', `/api/world/${encodeURIComponent(sim)}`);
  if (sim !== SIM || seq!==worldRequest) return;
  const previousSnapshot = snapshotId;
  if(d && typeof d.worker_online==='boolean') workerOnline=d.worker_online;
  let nextSnapshot='';
  if (!d || (!d.exists && !d.worker_online)){
    if (world?.exists && !snapshotId && world.id===sim){
      // Never replace an active run with another experiment on a disconnect.
      d={...world,worker_online:false,simulation_phase:phase()==='completed'?'completed':'interrupted'};
    } else if (!pendingRun) {
      const id=saved.includes(sim)?sim:'ripple-stress-1400';
      const snapshot=await savedWorld(id);
      if (sim!==SIM || seq!==worldRequest) return;
      if(snapshot){ nextSnapshot=id; d=snapshot; }
    }
  }
  if (!d) d={id:sim,exists:false,worker_online:false};
  snapshotId=nextSnapshot;
  if (previousSnapshot!==snapshotId){
    if(snapshotId) $('#recordMode').href='/?recorded&sim='+snapshotId;
    monitor=null; firstLoad=true; seenEvents.clear(); positions={}; document.querySelectorAll('#people .cz').forEach(g=>{stopTravel(g);g.remove();});
    if ($('#panel').contains(document.activeElement)) document.activeElement.blur();
    if ($('#modal') && !$('#modal').hidden) $('#modal').hidden=true;
    lastSig='';
  }
  if (!d.exists || snapshotId || !d.worker_online) monitor=null;
  if (pendingRun===sim && !d.exists && d.worker_online){
    const check=await api('GET','/api/status/'+encodeURIComponent(sim));
    if(sim!==SIM) return;
    if(check?.status==='FAILED'){
      pendingRun=''; launchNote='Workflow failed before city data was available. Check the worker logs.';
      d.simulation_phase='failed';
    }
  }
  if (pendingRun===sim && d.exists && ['running','completed','failed'].includes(d.simulation_phase)){
    pendingRun=''; launchNote='';
  }
  world = d;
  try {
    renderTop(); renderWorld(); renderTimeline(); processNewEvents();
    const sig = JSON.stringify([snapshotId,d.exists,d.worker_online,d.events && d.events.length, d.citizens && d.citizens.map(c=>c.activity), d.simulation_phase, d.metrics && d.metrics.periods_completed, selected]);
    if (sig !== lastSig) { lastSig = sig; renderPanel(); }
  } catch(e) { console.error(e); }
}
async function pollWorker(){ const d = await api('GET',pricingMode?'/api/pricing/worker':'/api/worker'); workerOnline = d?.online===true; updateLaunch(); }
async function pollMonitor(){ if(readOnly() || !world?.exists || !workerOnline){monitor=null;return;} const sim=SIM; const d = await api('GET', `/api/monitor/${encodeURIComponent(sim)}`); if(sim!==SIM || readOnly() || !workerOnline) return; monitor = d; if (world) { renderWorld(); } }
async function loadLab(){ if(!pricingMode)labOpts = await api('GET','/api/lab/options'); }
// re-render panel when monitor arrives
const _pm = pollMonitor;
$('#home').onclick = () => { followId=''; $('#follow').value=''; fit(); select({type:'overview'}); };
$('#policy').onclick = () => select({type:'room',id:'cityhall'});
$('#vaultLink').onclick = () => select({type:'room',id:'vault'});
pollWorker();
setInterval(pollWorker,recorded?5000:1500);
if (recorded) {
  Promise.all([savedWorld(SIM),loadLab()]).then(([data])=>{
    if (!data) {
      $('#panel').innerHTML = '<h2>Snapshot unavailable</h2><a href="/records">Browse recorded experiments</a>';
      return;
    }
    world = data;
    renderTop(); renderWorld(); renderTimeline(); renderPanel();
  });
} else {
async function refreshWorld(){
  try { await pollWorld(); } finally { setTimeout(refreshWorld,1500); }
}
 setInterval(async ()=>{ const before = JSON.stringify(monitor); await _pm(); if (JSON.stringify(monitor)!==before) renderPanel(); }, 5000);
loadLab().then(()=>{ if (selected.id==='cityhall') renderPanel(); });
refreshWorld().then(()=>pollMonitor()).then(()=>renderPanel());
}
window.__ripple = {select, get world(){return world;}, get monitor(){return monitor;}, drawRipple};
})();
