/* Fogline controlled lab. Server owns economic calculations. */
(function(root){
 const money=n=>Number.isFinite(n)?(n<0?'−':'')+'$'+(Math.abs(n)/100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'—';
 const safe=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const titles={maintain:'Maintain prices',increase:'Increase prices',discount:'Targeted discount'};
 const names={daniel:'Daniel',priya:'Priya',leo:'Leo',ruth:'Ruth'};
 const defaults={fare:500,wage:2500,increase:5,discount:15,target:'leo',cash:300000};
 let config={...defaults},profiles={},data=null,selected='maintain',week=1,request=0,loading=false,error='';
 let host=null;
 function setup(cents){if(!host||!host.isConnected)return;
  host.innerHTML='<h3>Fogline Pricing Lab</h3><div class="card pricing-lab"><div class="pl-mode">CONTROLLED EVALUATION · NO AGENT CALLS</div><p>Change the economic environment, then compare three strategies from the same opening state. All results are calculated by the Python engine.</p><div class="pl-controls"><label>Muni fare ($)<input id="pl-fare" type="number" min="0" max="6" step=".05" value="'+(config.fare/100).toFixed(2)+'"></label><label>Minimum wage ($/hr)<input id="pl-wage" type="number" min="19.61" max="30" step=".01" value="'+(config.wage/100).toFixed(2)+'"></label><label>Price increase (%)<input id="pl-increase" type="number" min="1" max="5" step="1" value="'+config.increase+'"></label><label>Discount (%)<input id="pl-discount" type="number" min="1" max="25" step="1" value="'+config.discount+'"></label><label>Discount cohort<select id="pl-target">'+Object.keys(names).map(id=>'<option value="'+id+'" '+(config.target===id?'selected':'')+'>'+names[id]+'</option>').join('')+'</select></label><label>Opening reserve ($)<input id="pl-cash" type="number" min=".01" max="100000" step=".01" value="'+(config.cash/100).toFixed(2)+'"></label></div><details class="pl-profiles"><summary>Customer assumptions</summary><p class="sub">Elasticity is configurable, not inferred from income. Loyalty governs gradual return after lapsing.</p>'+Object.keys(names).map(id=>{const p=profiles[id]||data?.profiles?.find(x=>x.id===id)||{elasticity:{daniel:80,priya:150,leo:210,ruth:110}[id],loyalty:{daniel:65,priya:75,leo:35,ruth:70}[id]};return '<div class="pl-profile"><b>'+names[id]+'</b><label>Elasticity (%)<input type="number" min="0" max="500" step="1" data-elasticity="'+id+'" value="'+p.elasticity+'"></label><label>Loyalty (0–100)<input type="number" min="0" max="100" step="1" data-loyalty="'+id+'" value="'+p.loyalty+'"></label></div>'}).join('')+'</details><div class="pl-actions"><button class="pri" id="pl-run">Compare strategies</button><button id="pl-reset">Reset assumptions</button></div><div id="pl-results"></div></div>';
  host.querySelector('#pl-run').onclick=()=>{if(!readInputs())return;run()};
  host.querySelector('#pl-reset').onclick=()=>{config={...defaults};profiles={};data=null;week=1;selected='maintain';setup();run()};
  draw();
 }
 function readInputs(){
  const get=k=>host.querySelector('#pl-'+k);
  for(const el of host.querySelectorAll('input[type=number]')){if(!el.checkValidity()||el.value===''){el.reportValidity();return false}}
  config={fare:Math.round(+get('fare').value*100),wage:Math.round(+get('wage').value*100),increase:+get('increase').value,discount:+get('discount').value,target:get('target').value,cash:Math.round(+get('cash').value*100)};
  profiles=Object.fromEntries(Object.keys(names).map(id=>[id,{elasticity:+host.querySelector('[data-elasticity="'+id+'"]').value,loyalty:+host.querySelector('[data-loyalty="'+id+'"]').value}]));
  return true;
 }
 async function run(){
  const token=++request;loading=true;error='';draw();
  try{
   const q=new URLSearchParams({...config,profiles:JSON.stringify(profiles)});
   const response=await fetch('/api/pricing/evaluate?'+q,{cache:'no-store'});
   const result=await response.json();
   if(!response.ok||result.mode!=='controlled'||!result.baseline||!result.strategies)throw Error(typeof result.detail==='string'?result.detail:'Evaluation unavailable');
   if(token!==request)return;data=result;week=1;
  }catch(e){if(token===request){data=null;error=e.message||'Evaluation unavailable';}}
  finally{if(token===request){loading=false;draw()}}
 }
 const summary=(v)=>v?.length?v.at(-1):null;
 function draw(){
  if(!host?.isConnected)return;const out=host.querySelector('#pl-results');if(!out)return;
  const runButton=host.querySelector('#pl-run');runButton.disabled=loading;runButton.textContent=loading?'Calculating…':'Compare strategies';
  if(error){out.innerHTML='<p role="alert" class="pl-error">'+safe(error)+'</p>';return}
  if(loading){out.innerHTML='<p role="status">Calculating identical starting conditions…</p>';return}
  if(!data){out.innerHTML='<p class="sub">Run a controlled evaluation.</p>';return}
  const all=data.strategies,base=data.baseline,rows=all[selected]||[],row=rows.find(r=>r.week===week);
  out.innerHTML='<div class="pl-note">Fixed background revenue: '+money(base.background_revenue)+' per operating week. Background customers are not price-sensitive in this model.</div><h3>Identical opening conditions</h3><div class="pl-grid"><div>Weekly revenue<b>'+money(base.revenue)+'</b></div><div>Operating profit<b>'+money(base.margin)+'</b></div><div>Modeled purchases<b>'+base.units+'</b></div><div>Opening reserve<b>'+money(data.opening_cash)+'</b></div></div><h3>Six-week comparison</h3><div class="pl-strategies">'+Object.entries(titles).map(([id,title])=>{const r=summary(all[id]);return '<button type="button" data-strategy="'+id+'" aria-pressed="'+(selected===id)+'"><strong>'+title+'</strong><small>'+ (r?(r.closed?'Closed W'+r.week:'Open through W'+r.week)+' · '+money(r.cash)+' cash':'No data')+'</small></button>'}).join('')+'</div><div class="pl-weeks">'+Array.from({length:6},(_,i)=>'<button data-week="'+(i+1)+'" aria-pressed="'+(week===i+1)+'">W'+(i+1)+'</button>').join('')+'</div>'+(!row?'<div class="pl-note">No operating results for this week. The café closed in week '+(summary(rows)?.week||'—')+'. Post-closure liabilities are not modeled.</div>':renderRow(base,row))+'<p class="sub">Controlled, reproducible assumptions only. No new autonomous decision, transaction, crash or sponsor execution is implied. Modeled participation represents cohorts, not observed unique people.</p>';
  out.querySelectorAll('[data-strategy]').forEach(b=>b.onclick=()=>{selected=b.dataset.strategy;draw()});
  out.querySelectorAll('[data-week]').forEach(b=>b.onclick=()=>{week=+b.dataset.week;draw()});
 }
 function renderRow(b,r){
  const line=(name,old,now,format=money)=>'<div>'+safe(name)+'<b>'+format(old)+' → '+format(now)+'</b></div>';
  return '<h3>'+safe(titles[selected])+' · Week '+r.week+'</h3><div class="pl-grid">'+line('Coffee price',b.price,r.price)+line('Revenue',b.revenue,r.revenue)+line('Operating profit',b.margin,r.margin)+line('Modeled purchases',b.units,r.units,String)+line('Participating cohort',b.active_cohort_weight,r.active_cohort_weight,String)+line('Payroll',b.labor,r.labor)+line('Maya hours',b.maya_hours,r.maya_hours,String)+line('Tomás hours',b.tomas_hours,r.tomas_hours,String)+'</div><div class="pl-note">'+(r.closed?'Closure threshold reached: ':'Cash reserve: ')+money(r.cash)+'</div><h3>Operating statement</h3><div class="kv card"><span>Modeled sales</span><span>'+money(r.modeled_revenue)+'</span><span>Background revenue</span><span>'+money(r.background_revenue)+'</span><span>Fixed/background costs</span><span>'+money(r.fixed_cost)+'</span><span>Modeled variable costs</span><span>'+money(r.variable_cost)+'</span><span>Labor</span><span>'+money(r.labor)+'</span><span>Operating profit</span><span>'+money(r.margin)+'</span></div><h3>Customer decisions · deterministic</h3>'+r.customers.map(c=>'<div class="pl-customer"><b>'+safe(names[c.id]||c.id)+' · '+c.cohort+' people represented</b><div>'+c.baseline_units+' → '+c.units+' purchases/person · '+money(c.baseline_spend)+' → '+money(c.spend)+'</div><div class="pl-track"><i style="width:'+Math.max(0,Math.min(100,c.units/Math.max(1,c.baseline_units)*100))+'%"></i></div><small>'+safe(c.reason)+' · effective price '+money(c.price)+'</small><small>Transit '+money(c.baseline_transit_cost)+' → '+money(c.transit_cost)+' · budget after essentials & savings '+money(c.available)+'</small><small>Remaining after coffee '+money(c.baseline_remaining)+' → '+money(c.remaining)+' · affordability cap '+c.affordability_cap+' units · elasticity '+(c.elasticity/100).toFixed(2)+' · loyalty '+c.loyalty+'/100</small>'+(c.units===0?'<small>Illustrative substitution preference: '+safe(c.substitution_preference)+'. Missed weeks: '+c.missed_weeks+'</small>':'')+'</div>').join('')+'<h3>Employment & household income</h3><div class="kv card"><span>Maya income</span><span>'+money(b.maya_income)+' → '+money(r.maya_income)+'</span><span>Tomás income</span><span>'+money(b.tomas_income)+' → '+money(r.tomas_income)+'</span></div><div class="sub">Pricing-only controlled strategies hold staffing hours constant; wages reflect the chosen policy.</div>';
 }
 function mount(el){if(!el)return;host=el;setup();if(!data&&!loading)run();}
 root.RipplePricingLab={mount,getConfig:()=>host?.isConnected&&readInputs()?{fare:config.fare,wage:config.wage,cash:config.cash,profiles,recovery_test:false}:null};
})(window);
