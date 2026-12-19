// Stream mode is explicit. A failed read never falls back to the saved replay.
let streamData=null, streamBusy=false, streamDay=29, streamMetric='Hourly';
const streamStamp=t=>Number.isFinite(t)?new Date(t).toISOString().slice(0,19).replace('T',' '):'Unknown';
const streamAge=t=>Number.isFinite(t)&&t>=0?Math.floor(t/1000)+'s':'Unknown';
const streamSafe=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
function streamInfo(){
 detail('Synthetic stream','This local SQLite projection is refreshed every three seconds. Generated books and illustrative fees are ineligible for trading.',[
  ['Feed',streamData?'Connected':'Offline'],['Source','Synthetic'],['Attempts',streamData?.attempts??'Unknown'],['Order access','Disabled']])
}
async function loadStream(){
 if(!STREAM||tab!=='Feeds'||streamBusy)return;
 streamBusy=true;
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),2500);
 try{
  const request=await fetch('/observed',{headers:{'X-Desk-Token':FIXTURE_TOKEN},cache:'no-store',signal:controller.signal});
  if(!request.ok)throw Error('API unavailable');
  const data=await request.json();
  if(data.source!=='synthetic'||data.eligible!==false||!pairs.every(p=>data.markets[p]))throw Error('Bad envelope');
  streamData=tab==='Feeds'?data:null;
 }catch{streamData=null}
 finally{streamBusy=false;clearTimeout(timeout)}
 if(tab==='Feeds')renderStream()
}
function streamPlot(d){
 const candles=streamMetric==='Hourly'||streamMetric==='Daily';
 const step=streamMetric==='Hourly'?3600000:dayMS;
 const points=candles?d[streamMetric.toLowerCase()]:d.history.map(([minute,mid,spread])=>({
  event:minute*60000,close:streamMetric==='Spread'?spread:mid
 }));
 const span=candles?step:60000;
 const length=streamMetric==='Hourly'?48:streamMetric==='Daily'?30:60;
 const end=Math.floor(streamData.as_of_utc/span)*span,start=end-(length-1)*span;
 const bars=new Map(points.filter(p=>p.close!==null&&p.event>=start).map(p=>[p.event,p]));
 if(!bars.size)return '<div class="quiet">No valid data in this window</div>';
 const hi=Math.max(...[...bars.values()].map(p=>p.high??p.close)),lo=Math.min(...[...bars.values()].map(p=>p.low??p.close));
 const width=600/length, y=v=>hi===lo?100:174-148*(v-lo)/(hi-lo);
 let svg='',prev=null;
 for(let i=0;i<length;i++){
  const x=(i+.5)*width,b=bars.get(start+i*span);
  if(!b){svg+=`<rect x="${x-width/2}" width="${width}" height="200" fill="#ff657c" opacity=".07"/>`;prev=null;continue}
  if(candles){
   const c=b.close>=b.open?'#4ae4b2':'#ff657c';
   svg+=`<g fill="${c}"><title>${streamStamp(b.event)} UTC · ${b.backfill?'Backfill':'Synthetic'} · O ${money(b.open)} H ${money(b.high)} L ${money(b.low)} C ${money(b.close)}</title>
   <path d="M${x} ${y(b.high)}V${y(b.low)}" stroke="${c}"/>
   <rect x="${x-width*.32}" y="${y(Math.max(b.open,b.close))}" width="${width*.64}" height="${Math.max(1,Math.abs(y(b.open)-y(b.close)))}"/></g>`
  }else{
   if(prev!==null)svg+=`<path d="M${x-width} ${prev}L${x} ${y(b.close)}" stroke="#4ae4b2" stroke-width="2"/>`;
   svg+=`<circle cx="${x}" cy="${y(b.close)}" r="2" fill="#4ae4b2"/>`;
   prev=y(b.close)
  }
 }
 return `<div class="feedplot"><div class="axis"><span>${money(hi,0)}</span><span>${money(lo,0)}</span></div>
  <svg viewBox="0 0 600 200" preserveAspectRatio="none" aria-label="${streamMetric} chart" role="img">
  ${[26,63,100,137,174].map(h=>`<path d="M0 ${h}H600" stroke="#26303d"/>`).join('')}${svg}</svg></div>
  <div class="feedaxis"><span>${streamStamp(start).slice(5,16)}</span><span>${streamStamp(end).slice(5,16)} UTC</span></div>
  <div class="reading muted">${bars.size} / ${length} periods available · Shaded gaps are missing${[...bars.values()].some(b=>b.backfill)?' · Includes synthetic backfill':''}</div>`
}
function streamGrid(){
 const day=i=>streamStamp(streamData.as_of_utc+(i-29)*dayMS).slice(0,10);
 const d=streamData.markets[pair],n=d.coverage[streamDay],due=streamDay===29?d.today_due:1440;
 return `<section class="panel coverage">${title('chart','Coverage · 30 UTC days','<small>95% minimum per complete day</small>')}
 ${pairs.map(p=>`<div class="tiles"><b>${symbol(p)}</b>${streamData.markets[p].coverage.map((v,i)=>`<button data-cell="${i}" data-market="${p}" title="${p} · ${day(i)} · ${v} valid" class="${i===29?'edge':v<1368?'miss':''} ${streamDay===i&&pair===p?'chosen':''}">${day(i).slice(-2)}</button>`).join('')}</div>`).join('')}
 <div class="row"><span>${pair} · ${day(streamDay)} · ${n} / ${due} valid · ${due-n} missing</span><b class="${streamDay===29?'blue':n<1368?'red':'green'}">${(n/due*100).toFixed(2)}% · ${streamDay===29?'Partial day':n<1368?'Below minimum':'Meets minimum'}</b></div></section>`
}
function renderStream(){
 const root=$('#main'),s=streamData;
 if(!s){root.innerHTML='<section class="panel quiet" role="status">'+(streamBusy?'Reading synthetic stream…':'OFFLINE · Stream unavailable. Quotes hidden.')+'</section>';return}
 const d=s.markets[pair],o=s.operations;
 const previous=document.activeElement;
 const keep=previous?.matches('#main button')?[...root.querySelectorAll('button')].indexOf(previous):-1;
 root.innerHTML=`<div class="row feedhead"><div><h2>Market stream</h2><small>${streamStamp(s.as_of_utc)} UTC · Local synthetic data</small></div>
 <span class="pill ${s.state==='fresh'?'green':'red'}">${s.state.toUpperCase()} · READ ONLY</span></div>
 <section class="panel telemetry">${item('Collector age',streamAge(s.heartbeat_ms===null?null:s.as_of_utc-s.heartbeat_ms))}
 ${item('Operations',streamSafe(o.state).toUpperCase())}${item('Free disk',o.free_percent==null?'Unknown':Number(o.free_percent).toFixed(1)+'%')}
 ${item('Alerts queued',streamSafe(o.pending??'—'))}${item('Restarts',streamSafe(o.restarts??'—'))}${item('Backup UTC',streamStamp(o.last_backup_ms))}</section>
 <div class="grid"><section class="panel"><div class="markets">${pairs.map(p=>{
 const a=s.markets[p];
 return `<button class="market ${pair===p?'selected':''}" data-pair="${p}">${coin(p)}<span><b>${p}</b><span class="quote">${a.mid?money(a.mid,0):'—'}</span></span>
 <span class="pill ${a.state==='fresh'?'green':a.state==='stale'?'amber':'red'}">${a.state.toUpperCase()}</span></button>`
 }).join('')}</div>
 ${title('chart',pair,'<div class="segment">'+['Hourly','Daily','Midpoint','Spread'].map(m=>`<button data-stream="${m}" class="${m===streamMetric?'active':''}">${m}</button>`).join('')+'</div>')}
 ${streamPlot(d)}
 <div class="row reading"><span>${streamSafe(d.quality).toUpperCase()} · ${streamSafe(d.reason)}</span><small>Last valid quote ${streamAge(d.age_ms)} · ${streamStamp(d.received)} UTC</small></div>
 <div class="row reading"><small>Clock bound ${d.uncertainty===null?'unknown':'±'+Number(d.uncertainty)+' ms'}</small><small>Status ${streamStamp(d.last_status)} UTC · ${d.missing_today} missing today</small></div>
 </section><section class="panel depth">${title('log','Order book',d.spread?'<small>Spread '+money(d.spread,0)+'</small>':'')}${depthView(d)}</section></div>
 ${streamGrid()}`;
 root.onclick=e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.stream){streamMetric=b.dataset.stream;renderStream()}
  if(b.dataset.cell!==undefined){pair=b.dataset.market;streamDay=+b.dataset.cell;renderStream()}
 };
 if(keep>=0)root.querySelectorAll('button')[keep]?.focus({preventScroll:true})
}
