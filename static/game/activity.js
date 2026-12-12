/* Economic evidence is not a physical location tracker. */
(function(root){
 const homes=['daniel','leo','maya','priya','ruth','tomas'];
 const names={home:'Own home',cafe:'Fogline Café (customer)',staff:'Fogline Café (staff)',muni:'Muni station'};
 function activity(c,w,readOnly=false,routines=true){
  const ds=c.decisions||[],applied=ds.filter(d=>d.status==='applied'&&d.txn_id),last=ds.at(-1),d=applied.at(-1);
  const events=w.events||[],a=(w.attempts||[]).filter(a=>a.actor===c.id&&['citizen_decide','pricing_purchase','pricing_budget'].includes(a.activity)).at(-1);
  const running=!readOnly&&w.worker_online===true&&w.simulation_phase==='running';
  const pending=running&&a?.outcome==='started'&&!ds.some(d=>d.period===a.period);
  const delta=d?.effects?.delta||{}, dd=d?.decision||{};
  const event=d?events.find(e=>e.txn_id===d.txn_id&&e.actor===c.id&&e.kind==='decision'):null;
  const employment=events.filter(e=>e.kind==='impact'&&e.actor==='fogline'&&typeof e.text==='string'&&e.text.includes(c.name)&&/cut .*hours/i.test(e.text)).at(-1);
  let location='home',source='Representative home anchor',reason='No physical trip recorded.',movement=null;
  for(const e of events){
   if(e.kind!=='movement'||e.actor!==c.id||!applied.some(t=>t.txn_id===e.txn_id&&t.period===e.period)||e.location_from!==location||!Object.hasOwn(names,e.location_to)||e.location_to===location||!e.reason)continue;
   location=e.location_to;movement=e;source='Committed movement event';reason=String(e.reason);
  }
  if(!movement&&routines&&running&&!pending&&d){
   if(c.employer==='fogline'&&c.weekly_hours>0&&!employment){location='staff';source='Representative work routine';reason='Illustrates remaining scheduled hours; not an observed shift.';}
   else if(c.cafe_spend>0&&!(delta.cafe_spend<0)){location='cafe';source='Representative café routine';reason='Illustrates planned café spending; not an observed visit.';}
   else if(c.trips>0&&!delta.trips&&!employment&&!(delta.cafe_spend<0)){location='muni';source='Representative transit routine';reason='Illustrates planned trips; not an observed journey.';}
  }
  let status=pending?(employment?'Reassessing budget':'Evaluating affordability'):last?.status==='rejected'?'Latest proposal rejected':employment&&(!d||employment.period>=d.period)?'Employment changed':delta.cafe_spend<0?'Reduced café spending':delta.trips<0?'Reduced Muni trips':d?'Decision committed':'Awaiting decision';
  if(!pending&&d?.kind==='purchase'){const p=d.effects.purchase;status=p.units===0?'Stopped café purchases':p.units<p.previous_units?'Reduced purchases':p.units>p.previous_units?'Increased purchases':'Continues purchasing';}else if(!pending&&d?.kind==='budget')status=d.effects.budget.needs_assistance?'Assistance requested':'Budget reassessed';
  const parts=[];for(const [k,v,p] of [['Muni',delta.trips,''],['café',delta.cafe_spend,'$'],['save',delta.savings_contrib,'$']])if(Number.isFinite(v)&&v!==0)parts.push(k+' '+(v>0?'+':'−')+p+Math.abs(v));
  return {homeIndex:homes.indexOf(c.id),location,destination:names[location],source,reason,status,pending,latest:d,last,event,movement,employment,bubble:d?(d.kind==='purchase'?d.effects.purchase.units+' purchases · $'+(d.effects.purchase.spend/100).toFixed(2):parts.join(' · ')||String(dd.action||'Decision committed').replaceAll('_',' ')):'',decisionReason:String(dd.reasoning||event?.text||'')};
 }
 function business(w,readOnly=false){
  const a=(w.attempts||[]).filter(x=>x.actor==='fogline'&&['business_respond','pricing_strategy'].includes(x.activity)).at(-1);
  const e=(w.events||[]).filter(x=>x.actor==='fogline'&&['decision','impact','report'].includes(x.kind)).at(-1);
  const pending=!readOnly&&w.worker_online===true&&w.simulation_phase==='running'&&a?.outcome==='started'&&(!e||e.period<a.period||Number(e.at)<Number(a.at));
  return {status:pending?'Evaluating strategy':e?'Recorded business event':'Awaiting decision',pending,event:e};
 }
 root.RippleActivity={activity,business,homes};
})(typeof window==='undefined'?globalThis:window);
