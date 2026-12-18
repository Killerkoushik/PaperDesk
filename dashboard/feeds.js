let feedData=null, scene='Healthy', metric='Midpoint', checking=false, selectedDay=12;
const utcTime=t=>new Date(t).toISOString().slice(11,19);
const scenarioNames=['Healthy','Stale','Outage','Crossed book','Clock drift','Late quote','Shallow depth','Recovered'];
const reasons={'valid':'Passed book and clock checks','timeout':'No response from collector','crossed':'Best bid meets or exceeds the best ask','clock uncertainty exceeds limit':'Clock uncertainty exceeded 250 ms','clock or stale book':'Quote exceeded the 10-second age limit'};
function feedInfo(){
 detail('Synthetic feed rehearsal','A fixed virtual clock drives three generated INR order books. All costs use an illustrative tariff. These records cannot qualify a strategy or trigger orders.',[
 ['Source','Local fixture'],['Archive',feedData?.raw_hash.slice(0,16)??'Unavailable'],['Tables',feedData?.table_hash.slice(0,16)??'Unavailable'],['Live collection','Disabled']])
}
async function loadFeed(){
 if(tab!=='Feeds'||checking||!FIXTURE_TOKEN)return;
 checking=true;
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),3000);
 let data=null;
 try{
  const r=await fetch('/fixtures',{headers:{'X-Desk-Token':FIXTURE_TOKEN},cache:'no-store',signal:controller.signal});
  if(!r.ok)throw Error();
  const json=await r.json();
  if(json.source==='synthetic'&&json.mode==='fixture'&&json.eligible===false)data=json
 }catch{}finally{checking=false;clearTimeout(timeout)}
 const changed=feedData?.table_hash!==data?.table_hash||!data;
 feedData=data;
 if(changed&&tab==='Feeds')renderFeed()
}
function feedChart(d){
 const points=d.history,idx=metric==='Midpoint'?1:2,values=points.map(a=>a[idx]).filter(v=>v!==null);
 const min=Math.min(...values),max=Math.max(...values),height=max-min||1;
 const y=v=>174-148*(v-min)/height;
 const path=points.map((a,i)=>a[idx]===null?'':((i&&points[i-1][idx]!==null?'L':'M')+(i*10+6)+' '+y(a[idx]))).join(' ');
 return `<div class="feedplot"><div class="axis"><span>${money(max,0)}</span><span>${money(min,0)}</span></div>
 <svg viewBox="0 0 602 200" preserveAspectRatio="none" role="img" aria-label="${metric} during the last 60 minutes">
 ${[26,63,100,137,174].map(h=>`<path d="M0 ${h}H602" stroke="#26303d"/>`).join('')}
 ${points.map((a,i)=>a[1]===null?`<rect x="${1+i*10}" width="10" height="200" fill="#ff657c" opacity=".15"/>`:'').join('')}
 <path d="${path}" fill="none" stroke="#4ae4b2" stroke-width="2" vector-effect="non-scaling-stroke"/></svg></div>
 <div class="feedaxis">${[0,15,30,45,59].map(i=>utcTime(feedData.start+points[i][0]*60000).slice(0,5)).map(t=>`<span>${t}</span>`).join('')}</div>`
}
function coverageGrid(){
 const count=feedData.coverage[pair][selectedDay];
 return `<section class="panel coverage">${title('chart','November coverage','<small>30 complete UTC days · 95% minimum</small>')}
 ${pairs.map(p=>`<div class="tiles"><b>${symbol(p)}</b>${feedData.coverage[p].map((n,i)=>`<button data-market="${p}" data-cell="${i}" aria-label="${p} November ${i+1}, ${n} valid slots" title="${n} / 1,440" class="${n<1368?'miss':n===1368?'edge':''} ${pair===p&&selectedDay===i?'chosen':''}">${i+1}</button>`).join('')}</div>`).join('')}
 <div class="row"><span>${pair} · ${selectedDay+1} Nov · ${count.toLocaleString('en-IN')} / 1,440 valid · ${1440-count} missed</span><b class="${count<1368?'red':'green'}">${(count/14.4).toFixed(2)}% · ${count<1368?'Below minimum':'Meets minimum'}</b></div></section>`
}
function depthView(d){
 if(!d.bids)return '<div class="quiet">Depth and costs withheld until a valid book arrives.</div>';
 return `<div class="ladder"><div>Bid qty</div><div>Bid ₹</div><div>Ask ₹</div><div>Ask qty</div>
 ${d.bids.map(([bp,bq],i)=>`<span>${bq.toFixed(8).replace(/0+$/,'')}</span><b class="green">${bp.toLocaleString('en-IN')}</b><b class="red">${d.asks[i][0].toLocaleString('en-IN')}</b><span>${d.asks[i][1].toFixed(8).replace(/0+$/,'')}</span>`).join('')}</div>
 <h3>Round-trip cost <small>· illustrative fees</small></h3>
 ${Object.entries(d.costs).map(([k,v])=>stat(money(+k,0),v===null?'<span class="red">Insufficient depth</span>':(100*v).toFixed(3)+'%')).join('')}`
}
function renderFeed(){
 const root=$('#main');
 if(!feedData){root.innerHTML='<section class="panel quiet" role="status">'+(checking?'Checking fixture…':'OFFLINE · Fixture unavailable. No live data.')+'</section>';return}
 const frame=feedData.scenes[scene],d=frame.markets[pair];
 root.innerHTML=`<div class="row feedhead"><div><h2>Feed rehearsal</h2><small>1 Dec 2026 · ${utcTime(frame.as_of)} UTC · Virtual clock</small></div>
 <label>Simulate <select id="scene">${scenarioNames.map(s=>`<option ${s===scene?'selected':''}>${s}</option>`).join('')}</select></label></div>
 <div class="grid"><section class="panel"><div class="markets">${pairs.map(p=>{
 const a=frame.markets[p];
 return `<button class="market ${pair===p?'selected':''}" data-pair="${p}">${coin(p)}<span><b>${p}</b><span class="quote">${a.mid?money(a.mid,0):'—'}</span></span>
 <span class="pill ${a.state==='fresh'?'green':a.state==='stale'?'amber':'red'}">${a.state.toUpperCase()}</span></button>`
 }).join('')}</div>
 ${title('chart',pair+' · 60 min','<div class="segment">'+['Midpoint','Spread'].map(m=>`<button data-metric="${m}" class="${m===metric?'active':''}">${m}</button>`).join('')+'</div>')}
 ${feedChart(d)}
 <div class="row reading"><span>${reasons[d.reason]}</span><small>Last valid receipt ${utcTime(d.received)} UTC · ${d.age_ms/1000}s ago</small></div>
 <div class="row reading"><small>Last valid clock bound ±${d.uncertainty} ms</small><small>Red bands mark rejected or missing samples</small></div>
 </section><section class="panel depth">${title('log','Order book',d.spread?'<small>Spread '+money(d.spread,0)+'</small>':'')} ${depthView(d)}</section></div>
 ${coverageGrid()}`;
 $('#scene').onchange=e=>{scene=e.target.value;renderFeed();$('#scene').focus()};
 root.onclick=e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.metric){metric=b.dataset.metric;renderFeed()}
  if(b.dataset.cell!==undefined){pair=b.dataset.market;selectedDay=+b.dataset.cell;renderFeed()}
 }
}
