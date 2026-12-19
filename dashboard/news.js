let newsSilence=false,newsFilter='All',newsChoice=0;
function renderNews(){
 const root=$('#main');
 if(!NEWS_DATA||NEWS_DATA.source!=='synthetic'){
  root.innerHTML='<div class="panel quiet">News offline · fixture unavailable</div>';return
 }
 const d=NEWS_DATA,now=d.as_of+(newsSilence?2400000:0),veto=newsSilence?d.silent:d.veto;
 const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const stamp=t=>t==null?'Open':new Date(t).toISOString().slice(5,16).replace('T',' ');
 const flag=v=>v==='BLOCK'||v==='FAILED'?'red':v==='UNKNOWN'||v==='Review'?'amber':'green';
 const events=d.events.filter(e=>newsFilter==='All'||e.pair==='All'||e.pair===newsFilter);
 const studies=d.studies.filter(s=>newsFilter==='All'||s.pair===newsFilter);
 const s=studies[newsChoice]||studies[0];
 function trace(index){
  const raw=s.samples.map(x=>x?.[index]),v=raw.filter(Number.isFinite);
  if(!v.length)return '<small>No valid samples</small>';
  const lo=Math.min(...v),range=Math.max(...v)-lo||1;
  const path=raw.map((n,i)=>Number.isFinite(n)?((Number.isFinite(raw[i-1])?'L':'M')+(i*10)+' '+(60-53*(n-lo)/range)):'').join(' ');
  return `<svg width="100%" height="64" viewBox="0 0 480 64" preserveAspectRatio="none" aria-hidden="true"><path stroke="#536378" stroke-dasharray="4" d="M240 0V64"/><path fill="none" stroke="#4ae4b2" stroke-width="2" vector-effect="non-scaling-stroke" d="${path}"/></svg>`
 }
 root.innerHTML=`<style>
 .news .brief{padding:15px 18px;border-top:1px solid var(--line);overflow-wrap:anywhere}
 .news .brief summary{cursor:pointer;font-weight:600}
 .news .brief small{display:block;margin-top:6px}
 .news .brief b{font-size:13px}
 .news .panel{margin-bottom:13px}
 .news .grid{grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)}
 .news .segment{flex-wrap:wrap}
 .news .brief select{width:100%;margin:8px 0}
 .news .trace{display:flex;align-items:center;justify-content:space-between;font-size:11px;color:var(--muted)}
 @media(max-width:900px){.news .grid{grid-template-columns:minmax(0,1fr)}}
 </style>
 <div class="row feedhead"><div><h2>News rehearsal</h2><small>Synthetic · Experimental veto only · ${stamp(now)} UTC</small></div>
 <div class="segment">${['Snapshot','40 min silence'].map((v,i)=>`<button data-silence="${i}" class="${Boolean(i)===newsSilence?'active':''}">${v}</button>`).join('')}</div></div>
 <div class="markets">${pairs.map(p=>`<section class="panel brief"><div class="row"><b>${p}</b><span class="pill ${flag(veto[p].state)}">${esc(veto[p].state)}</span></div>
 <small>${esc(veto[p].reasons.join(', ')||'Required sources current')} ${veto[p].evidence.length?' · Until '+(veto[p].evidence[0].end?stamp(veto[p].evidence[0].end):'resolution'):''}</small>
 <small>24h sample · ${d.blocked_hours[p]} blocked · ${d.unknown_hours[p]} unknown</small></section>`).join('')}</div>
 <div class="grid"><div>
 <section class="panel">${title('log','Event register','<div class="segment">'+['All',...pairs].map((p,i)=>`<button data-newsfilter="${i}" class="${p===newsFilter?'active':''}">${p.split('/')[0]}</button>`).join('')+'</div>')}
 ${events.map(e=>`<details class="brief"><summary>${esc(e.title)}</summary>
 <small>${esc(e.pair)} · ${esc(e.kind)} · ${esc(e.severity)} · ${esc(e.status)}</small>
 <small>Effective ${stamp(e.start)} — ${stamp(e.end)} UTC · ${esc(e.basis)}</small>
 <small>First seen ${stamp(e.first)} UTC · ${esc(e.lead)}</small>
 ${e.evidence.map(k=>`<small>${esc(k.source)} · ${esc(k.action)} · ${esc(k.url)}</small>`).join('')}</details>`).map((v,i)=>v.replace('</summary>',`<small>T${events[i].tier} · ${esc(events[i].pair)} · ${esc(events[i].severity)} · ${esc(events[i].status)}</small></summary>`)).join('')}</section>
 </div><div>
 <section class="panel">${title('pulse','Source health')}
 ${d.feeds.map(f=>`<div class="brief"><div class="row"><b>T${f.tier} · ${esc(f.name)}${f.required?' *':''}</b><span class="${flag(f.state)}">${esc(f.state.replaceAll('_',' '))}</span></div>
 <small>Last success ${stamp(f.last_ok)} UTC · ${f.last_ok==null?'Unknown':Math.floor((now-f.last_ok)/60000)+' min ago'}${f.stale||(newsSilence&&f.required)?' · STALE':''}</small></div>`).join('')}
 <div class="brief"><small>* Required · Source addresses are inert fixtures.</small></div></section>
 <section class="panel">${title('chart','Event outcomes')}
 <div class="brief"><small>Snapshot · 24 hours before and after first report</small>
 ${s?`<select id="study" aria-label="Event study">${studies.map((item,i)=>`<option value="${i}" ${item===s?'selected':''}>${esc(item.kind)} · ${esc(item.pair)} · ${esc(item.status)}</option>`).join('')}</select>
 <small>${stamp(s.anchor)} UTC · ${s.controls.length} / 20 controls · ${s.missing} missing hours</small>
 ${s.return_pct!=null?stat('24h return',s.return_pct.toFixed(2)+'%'):''}
 ${s.median_pct!=null?stat('Matched median',s.median_pct.toFixed(2)+'%'):''}
 ${['Midpoint','Spread','Depth'].map((name,i)=>`<small>${name} · INR</small>${trace(i+1)}`).join('')}
 <div class="trace"><span>−24 h</span><span>Event</span><span>+24 h</span></div>`:'No confirmed events'}
 <small>Descriptive only. Matched windows use the same UTC hour and weekday or weekend group.</small></div></section>
 </div></div>`;
 root.querySelectorAll('[data-silence]').forEach(b=>b.onclick=()=>{newsSilence=b.dataset.silence==='1';renderNews()});
 root.querySelectorAll('[data-newsfilter]').forEach(b=>b.onclick=()=>{newsFilter=['All',...pairs][+b.dataset.newsfilter];newsChoice=0;renderNews()});
 if($('#study'))$('#study').onchange=e=>{newsChoice=+e.target.value;renderNews()}
}
