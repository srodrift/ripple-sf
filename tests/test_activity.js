const fs=require('node:fs');const path=require('node:path');require('../static/game/activity.js');
function runAssertions(E,w){
 let count=0;const assert=(v,msg)=>{if(!v)throw Error(msg);count++};
 const c=id=>w.citizens.find(x=>x.id===id),p=E.activity(c('priya'),w,true);
 assert(p.location==='home','recorded home anchor');
 assert(p.latest.status==='applied'&&p.event.txn_id===p.latest.txn_id,'ledger event link');
 const live={...w,simulation_phase:'running',worker_online:true};
 assert(E.activity(c('leo'),live,false,false).location==='home','routine disabled');
 assert(E.activity(c('leo'),{...live,worker_online:false}).location==='home','offline no routine');
 assert(new Set(w.citizens.map(x=>E.activity(x,w,true).homeIndex)).size===6,'unique home slots');
 const a={...c('priya'),decisions:[]};
 const pending={...live,attempts:[{actor:a.id,period:1,activity:'citizen_decide',outcome:'started'}]};
 assert(E.activity(a,pending).pending&&!E.activity(a,pending).bubble,'pending distinct from commit');
 const move={actor:'priya',period:p.latest.period,txn_id:p.latest.txn_id,kind:'movement',location_from:'home',location_to:'cafe',reason:'Explicit modeled visit'};
 assert(E.activity(c('priya'),{...w,events:[...w.events,move]},true).location==='cafe','explicit movement');
 assert(E.activity(c('priya'),{...w,events:[...w.events,{...move,location_to:'maya-home'}]},true).location==='home','no invented home visits');
 assert(E.activity(c('priya'),{...w,events:[...w.events,{...move,txn_id:'unknown'}]},true).location==='home','no uncommitted movement');
 assert(E.business(w,true).event,'business evidence');
 const rej={...p.latest,status:'rejected',txn_id:'rejected-proposal'};
 const result=E.activity({...c('priya'),decisions:[...c('priya').decisions,rej]},w,true);
 assert(result.last.status==='rejected'&&result.latest.status==='applied','rejected proposal distinct');
 return count;
}
for(const id of ['ripple-stress-1400','ripple-demo-1330']){const w=JSON.parse(fs.readFileSync(path.join(__dirname,'../evidence',id,'03-world.json'),'utf8'));console.log(id,runAssertions(globalThis.RippleActivity,w),'assertions passed');}
