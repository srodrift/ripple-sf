/* Only committed pricing ledger data is rendered as autonomous results. */
(function(root){
const safe=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const usd=n=>Number.isFinite(n)?(n<0?'−':'')+'$'+(Math.abs(n)/100).toFixed(2):'—';
let pending='',sending=false;
function panel(w){
 const p=w?.pricing;if(!p)return '<h3>Autonomous pricing experiment</h3><div class="card">Waiting for this run’s committed seed. No previous experiment is substituted.</div>';
 const d=p.document,r=d.weeks.at(-1);
 return '<h3>Autonomous pricing experiment</h3><div class="card"><b>'+safe(w.workflow_status)+' · '+d.weeks.length+'/6 settled weeks</b><div class="sub">'+safe(p.id)+' · '+safe(d.stage)+'</div><div class="kv"><span>Posted price</span><span>'+usd(d.economy.price)+'</span><span>Cash reserve</span><span>'+usd(d.economy.cash)+'</span><span>Last settled revenue</span><span>'+usd(r?.revenue)+'</span><span>Last settled profit</span><span>'+usd(r?.margin)+'</span><span>Planned Maya / Tomás hours</span><span>'+d.economy.maya_hours+' / '+d.economy.tomas_hours+'</span><span>Ledger replay</span><span>'+String(p.reconciliation.ok)+'</span></div>'+(d.economy.closed?'<p>Closure rule triggered.</p>':'')+'<p class="sub">Fixed $4,400 background revenue while open. Current budgets are plans; revenue is last settled.</p>'+(w.workflow_status==='COMPLETED'&&p.reconciliation.ok?'<a href="/api/pricing/export/'+encodeURIComponent(p.id)+'">Export completed evidence</a>':'')+'</div><h3>Settled weeks</h3>'+d.weeks.map(x=>'<div class="card"><b>Week '+x.week+'</b> · '+usd(x.revenue)+' revenue · '+usd(x.margin)+' profit<div class="sub">'+x.units+' purchases · '+usd(x.cash)+' cash</div></div>').join('')+'<h3>Committed transactions</h3>'+p.ledger.slice(-8).reverse().map(t=>'<button class="pl-transaction" data-txn="'+safe(t.txn_id)+'">W'+t.period+' · '+safe(t.actor)+' · '+safe(t.kind)+' ↗</button>').join('');
}
function txn(w,id){const t=w?.pricing?.ledger?.find(t=>t.txn_id===id);return t?'<h3>Committed transaction</h3><div class="card"><b>'+safe(t.kind)+' · '+safe(t.decision?._meta?.mode||'recorded')+'</b><div class="sub txn-ref">'+safe(t.txn_id)+'</div><p>'+safe(t.decision?.reasoning||'')+'</p><pre class="txn-ref">'+safe(JSON.stringify(t.effects,null,2))+'</pre></div>':null}
function recovery(w){const p=w?.pricing;if(!p)return '<p>No committed ledger yet.</p>';return '<div class="card kv"><span>Workflow ID</span><span>'+safe(p.id)+'</span><span>Diagrid status</span><span>'+safe(w.workflow_status)+'</span><span>Replay reconciliation</span><span>'+safe(p.reconciliation.ok)+'</span><span>Unique / total entries</span><span>'+p.reconciliation.unique_transaction_ids+' / '+p.reconciliation.ledger_entries+'</span></div><h3>Committed strategies</h3>'+p.ledger.filter(t=>t.kind==='strategy').map(t=>'<div class="card">'+safe(t.decision.action)+' · '+usd(t.effects.price_before)+' → '+usd(t.effects.price_after)+'<div class="sub txn-ref">'+safe(t.txn_id)+'</div></div>').join('')+'<h3>Worker attempts</h3>'+p.attempts.map(a=>'<div class="sub">W'+a.period+' '+safe(a.actor)+' · '+safe(a.activity)+' · PID '+a.pid+' · '+safe(a.outcome)+'</div>').join('')+'<p class="sub">A retry alone does not prove deliberate worker interruption.</p>'}
function observatory(w){return '<h2>Pricing Observatory</h2><p class="sub">Actual committed decisions only; no new Nasiko deployment is implied.</p>'+((w?.pricing?.ledger||[]).map(t=>'<div class="card"><b>W'+t.period+' '+safe(t.actor)+' · '+safe(t.kind)+'</b><div class="sub">'+safe(t.decision?._meta?.mode||'')+' · '+safe(t.decision?._meta?.model||'')+' · tokens '+safe(t.decision?._meta?.token_usage?.total_tokens??'not recorded')+'</div><div class="sub txn-ref">'+safe(t.txn_id)+'</div></div>').join('')||'<p>No decisions committed yet.</p>')}
function mount(el){
 if(!el)return;el.innerHTML='<h3>Autonomous experiment</h3><p class="sub">Real CrewAI calls in a separate Diagrid workflow. The café selects its own strategy. Controlled price and discount inputs do not force its choices.</p><button disabled>Checking pricing worker…</button><div class="sub pl-start-note" role="status"></div>';
 const btn=el.querySelector('button'),note=el.querySelector('.pl-start-note');
 const pendingNote=()=>{note.innerHTML='Inspect <a href="/?pricing='+encodeURIComponent(pending)+'">'+safe(pending)+'</a>. Do not retry an unconfirmed start.'};
 if(pending)pendingNote();
 fetch('/api/pricing/worker',{cache:'no-store'}).then(r=>r.json()).then(h=>{if(!btn.isConnected)return;btn.disabled=sending||!!pending||!h.model_configured;btn.textContent=h.model_configured?'Run autonomous six-week experiment':'Pricing worker not configured (port 5003)'}).catch(()=>{btn.textContent='Pricing worker unavailable'});
 btn.onclick=async()=>{
  if(sending||pending)return;const config=root.RipplePricingLab.getConfig();if(!config)return;
  if(!confirm('Start an isolated six-week run with real model calls? Usage costs may apply.'))return;
  sending=true;btn.disabled=true;pending='pricing-v2-'+Array.from(crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('');
  const id=pending;note.textContent='Requesting '+id;
  try{const r=await fetch('/api/pricing/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,config})});const d=await r.json();if(r.ok&&d.id===id&&d.started===true){location.href='/?pricing='+encodeURIComponent(id);return}if(r.status>=500)throw Error('Unconfirmed');pending='';sending=false;btn.disabled=false;note.textContent=typeof d.detail==='string'?d.detail:'Run rejected'}catch{sending=false;pendingNote()}
 };
}
root.RipplePricingLive={panel,txn,recovery,observatory,mount};
})(window);
