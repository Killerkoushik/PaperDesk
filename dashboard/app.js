const $=s=>document.querySelector(s), pairs=Object.keys(DATA.markets), names=['Breakout','Trend','Mean reversion'], dayMS=86400000;
const icons={
News:'M5 4h16v15H5z M5 8H2v11h3 M8 8h10 M8 12h4 M14 12h4 M8 15h4 M14 15h4',
Feeds:'M2 12h5l3-9 4 18 3-9h5',Monitor:'M3 3h18v14H3z M8 21h8 M12 17v4 M6 11l3-3 3 4 5-6',
Research:'M9 3h6 M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3 M8 14h8',
Ledger:'M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h3',
pulse:'M2 12h5l3-9 4 18 3-9h5',chart:'M5 3v18 M2 8h6v7H2z M13 1v18 M10 5h6v7h-6z M21 7v14 M19 12h4v6h-4z',
wallet:'M20 8V5H5a2 2 0 0 0 0 4h16v11H5a2 2 0 0 1-2-2V7 M21 13h-5v3h5',
agents:'M4 7h16v13H4z M12 3v4 M9 12v3 M15 12v3 M1 11v5 M23 11v5',
risk:'M12 2l9 4v6q-1 7-9 10-8-3-9-10V6z M8 12l3 3 5-6',
expand:'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',
shrink:'M9 3v6H3 M21 9h-6V3 M15 21v-6h6 M3 15h6v6',
play:'M6 3l14 9-14 9z',pause:'M6 4h4v16H6z M14 4h4v16h-4z',next:'M5 5l10 7-10 7z M19 5v14',
prev:'M19 5L9 12l10 7z M5 5v14',reset:'M3 3v6h6 M3 9a9 9 0 1 1 0 7',
close:'M5 5l14 14 M19 5L5 19',log:'M3 5h18 M3 11h13 M3 17h16',arrow:'M5 12h14 M14 7l5 5-5 5'};
const icon=k=>`<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`;
const money=(x,n=2)=>'₹'+Number(x).toLocaleString('en-IN',{minimumFractionDigits:n,maximumFractionDigits:n}),
sign=x=>x<0?'−':x>0?'+':'',color=x=>x<0?'red':'green',signed=x=>sign(x)+money(Math.abs(x)),
pct=x=>sign(x)+Math.abs(x*100).toFixed(2)+'%',
date=(day,year=false)=>new Date(DATA.start+day*dayMS).toLocaleDateString('en-GB',{timeZone:'UTC',day:'2-digit',month:'short',...(year?{year:'numeric'}:{})}),
symbol=p=>p.split('/')[0], fmt=x=>x.toFixed(2);
const coin=p=>`<span class="coin" style="background:${['#f99c25','#607bda','#06090f'][pairs.indexOf(p)]}"><svg viewBox="0 0 24 24" aria-hidden="true">${[
'<text x="12" y="20" text-anchor="middle" transform="rotate(12 12 12)" fill="white" font-family="DejaVu Sans" font-size="21" font-weight="bold">₿</text>',
'<path fill="#fff" d="M12 0 5 12l7 4 7-4z M5 14l7 10 7-10-7 4z"/><path fill="#b1c6ff" d="M12 0v16l7-4z M12 18v6l7-10z"/>',
'<path fill="#5ff2bf" d="M5 3h17l-3 4H2z"/><path fill="#63bdfc" d="M2 10h17l3 4H5z"/><path fill="#ba79ff" d="M5 17h17l-3 4H2z"/>'
][pairs.indexOf(p)]}</svg></span>`;
const bots=['#72ceff','#bb94ff','#53edd7','#ffbc63','#ff829e','#79e9a7','#809aff','#e29afa'];
function bot(i){
 const c=bots[i], id='b'+i,eyes=['M32 38v6 M48 38v6','M29 43q3-7 6 0 M45 43q3-7 6 0','M31 39l4 3-4 3 M49 39l-4 3 4 3','M31 37v7 M49 37v7','M29 39l6 3 M51 39l-6 3','M30 40h5 M46 38v6','M31 38v5 M49 38v5','M30 41h4 M32 39v4 M46 41h4 M48 39v4'][i];
 return `<svg class="bot" aria-hidden="true" viewBox="0 0 80 78"><defs>
 <radialGradient id="${id}" cx=".35" cy=".22" r=".82"><stop stop-color="white"/><stop offset=".3" stop-color="${c}"/><stop offset=".68" stop-color="${c}"/><stop offset="1" stop-color="${c}" stop-opacity=".38"/></radialGradient>
 <linearGradient id="v${i}" x2="0" y2="1"><stop stop-color="#344053"/><stop offset=".36" stop-color="#101725"/><stop offset="1" stop-color="#060c15"/></linearGradient></defs>
 <ellipse cx="40" cy="71" rx="17" ry="2.2" fill="${c}" opacity=".14"/>
 <g class="head"><g transform="rotate(${[-7,5,-4,8,-6,5,-8,6][i]} 40 41)" fill="url(#${id})">
 ${i%3===0?`<path d="M40 23V12" stroke="${c}" stroke-width="2"/><circle cx="40" cy="10" r="4"/>`:i%3===1?'<path d="M17 32 Q10 0 33 23L50 24Q71 3 63 34z"/>':'<path d="M30 25 Q22 6 42 18Q52 7 53 21z"/>'}
 <rect x="9" y="33" width="62" height="18" rx="8"/><rect x="15" y="18" width="50" height="45" rx="${[21,18,24,16][i%4]}" fill="#142037"/>
 <rect x="15" y="18" width="50" height="45" rx="${[21,18,24,16][i%4]}"/>
 <rect x="20" y="28" width="40" height="25" rx="12" fill="url(#v${i})" stroke="${c}" stroke-width="1.2"/>
 <path d="${eyes}" stroke="${c}" stroke-width="3.5" stroke-linecap="round" fill="none" style="filter:drop-shadow(0px 0px 2px ${c})"/>
 <path d="M26 25q9-6 22-3" stroke="#fff" stroke-width="2" opacity=".45" fill="none" stroke-linecap="round"/>
 </g></g></svg>`;
}
let tab='Monitor', pair=pairs[1],period=90,rule=2,day=DATA.edges.at(-1),timer=null,speed=2,big=false,local=null;
const end=day, mas=new Set([7,21]), current=()=>DATA.rules[rule], rows=p=>DATA.markets[p].slice(0,121+day);
function option(items,key){return items.map((s,i)=>`<option value="${i}" ${i===key?'selected':''}>${s}</option>`).join('')}
const picker=()=>`<select id="rule" aria-label="Reference strategy">${option(names,rule)}</select>`;
const title=(i,t,extra='')=>`<div class="title"><h2>${icon(i)}${t}</h2>${extra}</div>`;
const item=(label,value)=>`<div><small>${label}</small><b>${value}</b></div>`;
const stat=(a,b)=>`<div class="statrow"><span class="muted">${a}</span><b>${b}</b></div>`;
const iconButton=(id,title,ic=id)=>`<button id="${id}" aria-label="${title}" title="${title}" class="iconbtn">${icon(ic)}</button>`;
function setup(){
 $('#nav').innerHTML=['Monitor','Research','Ledger','Feeds','News'].map(t=>`<button data-tab="${t}">${icon(t)}${t}</button>`).join('');
 $('#service').innerHTML=icon('pulse');
 $('#transport').innerHTML=iconButton('reset','Rewind replay')+iconButton('prev','Previous day')+iconButton('play','Play replay')+iconButton('next','Next day')+
 `<span id="date"></span><input id="progress" aria-label="Replay day" type="range" min="0" max="${end}"><small id="dayLabel" class="mono"></small><select id="speed" aria-label="Replay speed">${[1,2,4,8].map(n=>`<option value="${n}" ${n===speed?'selected':''}>${n}×</option>`).join('')}</select>`;
 $('#progress').oninput=e=>jump(+e.target.value);
 $('#speed').onchange=e=>{speed=+e.target.value;if(timer){stop();play()}};
 $('#reset').onclick=()=>jump(0);$('#prev').onclick=()=>jump(day-1);$('#next').onclick=()=>jump(day+1);
 $('#play').onclick=()=>{if(timer){stop();render()}else play()};
 $('#source').onclick=()=>tab==='News'?detail('Fixture notices','Offline source records are replayed for research. The primary portfolio is isolated.',[]):tab==='Feeds'?(STREAM?streamInfo():feedInfo()):detail('Synthetic replay','Generated BTC, ETH and SOL prices from the saved v3.3 campaign. These are simulated INR levels, not exchange quotes. Each step advances one UTC day. The three validation windows start with ₹2,000 each. The equity line adds their P&L without compounding.',[['Data','review/synthetic-v33'],['Period',date(0,true)+' – '+date(end,true)],['Actual allocation','In cash'],['Mode','Read only']]);
 $('#service').onclick=showService;
 $('#dialog').onclick=e=>{if(e.target===$('#dialog')||e.target.closest('#close'))$('#dialog').close()};
 document.addEventListener('click',e=>{
  const el=e.target.closest('button');if(!el)return;
  const d=el.dataset;
  if(d.tab){if(FIXTURE_TOKEN&&tab!=='Feeds'){feedData=null;streamData=null}tab=d.tab;big=false;history.replaceState(null,'',tab==='Feeds'?'#feeds':tab==='News'?'#news':'#'+tab.toLowerCase());render()}
  if(d.pair){pair=d.pair;render()}
  if(d.period){period=+d.period;render()}
  if(d.ma){let k=+d.ma;mas.has(k)?mas.delete(k):mas.add(k);render()}
  if(el.id==='expand'){big=!big;render()}
  if(d.module)moduleInfo(+d.module);
  if(d.trade)tradeInfo(+d.trade);
  if(d.rule){rule=+d.rule;tab='Monitor';render()}
 });
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&big&&!$('#dialog').open){big=false;render()}});
 window.addEventListener('resize',charts);
 window.addEventListener('scroll',hideTip,true);
 tab=['Monitor','Research','Ledger','Feeds','News'].find(t=>'#'+t.toLowerCase()===location.hash)||(STREAM?'Feeds':'Monitor');
 render();clock();setInterval(clock,1000);
 if(FIXTURE_TOKEN){poll();setInterval(poll,3000);setInterval(STREAM?loadStream:loadFeed,3000)}
}
function clock(){$('#clock').textContent=new Date().toISOString().slice(11,19)+' UTC'}
async function poll(){
 try{const r=await fetch('/status',{headers:{'X-Desk-Token':FIXTURE_TOKEN},cache:'no-store'});local=await r.json()}catch{local=null}
 $('#service').classList.toggle('online',!!local);
 if($('#dialog').open&&$('#liveStatus'))showService()
}
function stop(){clearInterval(timer);timer=null}
function play(){if(day===end)day=0;timer=setInterval(()=>{day++;if(day>=end)stop();render()},1000/speed);render()}
function jump(v){stop();day=Math.min(end,Math.max(0,v));render()}
function detail(label,txt,stats,live=false){
 if(timer){stop();render()}
 $('#content').innerHTML=`<div class="row"><h2 ${live?'id="liveStatus"':''}>${label}</h2>${iconButton('close','Close')}</div><p>${txt}</p>`+stats.map(([a,b])=>stat(a,b)).join('');
 if(!$('#dialog').open)$('#dialog').showModal();
}
function showService(){
 const s=local?.books['2000'];
 detail('Local service',s?'Connected to the separate offline desk. This panel refreshes every three seconds. The main charts use the saved research campaign.':location.protocol==='file:'?'This standalone snapshot works offline. Run python3 -m dashboard to monitor the local desk socket.':'No desk socket is connected. Start the offline service with python3 -m desk serve in an initialized desk directory. Campaign playback works independently.',
 s?[['Service','Connected'],['Inputs processed',Number(local.cursor)+' / '+Number(local.total)],['Simulation equity',s.equity===null?'Unknown':money(s.equity)],['Cash',money(s.cash)],['Position',pairs.includes(s.position?.pair)?s.position.pair:'Flat'],['Manual halt',s.manual?'Yes':'No'],['Daily pause',s.daily?'Yes':'No'],['Retired',s.retired?'Yes':'No'],['Fees',money(s.fees)],['Closed trades',Number(s.closed)],['Protection gaps',s.gaps.length]]:[['Service','Disconnected'],['Mode','Campaign replay']],true)
}
function spark(p){
 const a=rows(p).slice(-28).map(x=>x.close),lo=Math.min(...a),d=Math.max(...a)-lo||1;
 const pts=a.map((v,i)=>[i*100/(a.length-1),31-(v-lo)*27/d].join(',')).join(' ');
 return `<svg class="spark ${color(a.at(-1)-a.at(-2))}" viewBox="0 0 100 36" preserveAspectRatio="none"><polyline points="${pts}" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linejoin="round"/></svg>`
}
function fillLegend(){
 const t=current().trades.find(v=>v.pair===pair&&(v.entry+1===day||v.exit===day));
 const msg=t?(t.exit===day?why(t)+' · '+signed(t.net):'Entry · '+money(t.buy)):'';
 return '<div class="fillLegend"><span><b class="green">B</b> Entry</span><span><b class="red">S</b> Exit</span><span class="eventNote">'+msg+'</span><span>Daily volume</span></div>'
}
function markets(){
 const v=rows(pair).at(-1);
 return `<section class="panel"><div class="markets">${pairs.map(p=>{
 const a=rows(p),b=a.at(-1),c=b.close/a.at(-2).close-1;
 return `<button data-pair="${p}" class="market ${pair===p?'selected':''}">${coin(p)}<span><b>${symbol(p)}<small> / INR</small></b><span class="quote">${money(b.close)} <span class="${color(c)}">${pct(c)}</span></span></span>${spark(p)}</button>`}).join('')}</div>
 <div class="title pricehead"><h2>${pair} <small>· 1D</small></h2><div class="group"><div class="legend">${[7,21].map((k,i)=>`<button data-ma="${k}" style="--key:${i?'#b092ff':'#ffc35a'}" class="${mas.has(k)?'':'off'}">MA ${k}</button>`).join('')}</div>
 <div class="segment">${[30,60,90].map(k=>`<button data-period="${k}" class="${period===k?'active':''}">${k}D</button>`).join('')}</div>${iconButton('expand',big?'Collapse chart':'Expand chart',big?'shrink':'expand')}</div></div>
 <div class="ohlc">${['open','high','low','close','volume'].map(k=>`<span>${k==='volume'?'Vol':k[0].toUpperCase()} <b class="${k==='volume'?'muted':color(v.close-v.open)}">${v[k].toFixed(k==='volume'?0:2)}</b></span>`).join('')}</div>
 <div class="chart"><canvas id="price" aria-label="Daily ${pair} candlesticks and volume"></canvas></div>${fillLegend()}</section>`
}
function trades(){return current().trades.filter(t=>t.exit<=day)}
function drawdown(){let peak=2000,dd=0;for(let x of current().equity.slice(0,day+1)){peak=Math.max(peak,x);dd=Math.max(dd,1-x/peak)}return dd}
function portfolio(){
 const v=current().equity[day],diff=v-2000,ts=trades();
 return `<section class="panel equity">${title('wallet','Portfolio',picker())}
 <div class="balance"><small>Simulated equity</small><div class="number">${money(v)}</div><div class="pnl ${color(diff)}">${signed(diff)} <span class="pill ${color(diff)}">${pct(diff/2000)}</span><small>Net P&L</small></div></div>
 <div class="chart"><canvas id="equity" aria-label="Cumulative simulated equity"></canvas></div>
 <div class="metrics">${item('Starting capital','₹2,000.00')+item('Max drawdown',fmt(100*drawdown())+'%')+item('Closed trades',ts.length)+item('Win rate',ts.length?fmt(100*ts.filter(t=>t.net>0).length/ts.length)+'%':'—')}</div></section>`
}
function modules(){
 const v=rows(pair).at(-1),r=current(),s=trades();
 return [
 ['Market',symbol(pair)+'/INR','Closed UTC candles provide the replay prices. The chart uses daily bars with trailing moving averages.',[['Last close',money(v.close)],['Volume',v.volume],['Replay date',date(day,true)]]],
 ['Regime',v.regime.replace('-',' · '),'Trend compares the close with its 50-day average. Volatility compares recent log returns with the trailing median.',[['Pair',pair],['Trend',v.regime.split('-')[0]],['Volatility',v.regime.split('-')[1]]]],
 ['Signals',names[rule],['Close above the previous 20 highs.','10-day average crosses above the 50-day average.','Close below the previous 20-day mean by more than two sample standard deviations.'][rule],[['Version',r.version.slice(0,12)],['Max hold','10 bars'],['Exit','Protective stop or timed close']]],
 ['Execution',s.length+' closed','Orders use the next open after a qualifying close. A stop can fill at a worse gap price. Each validation window closes remaining positions at its boundary.',[['Closed trades',s.length],['Trading friction',money(s.reduce((sum,t)=>sum+t.friction,0))]]],
 ['Risk','0.5% budget','Risk checks include transaction costs. An adverse price gap can exceed planned risk.',[['Entry risk','0.5%'],['Daily limit','1%'],['Peak limit','5%'],['Max position','20%']]],
 ['Sizing','Two-leg check','The affordability screen verifies a rounded entry and a sale at the modeled stop. The estimate includes fees, spread and impact.',[['Cost / stop cap','25%'],['Order sizes','₹50 – ₹800'],['Measurement period','30 days']]],
 ['Research',DATA.screens.length+' rules','The saved campaign ran the registered candidates through historical screens. These are final campaign results independent of the playback date.',[['Planning floor',DATA.horizon+' days'],['Finalist',DATA.winner||'None'],['Unused slots',200-DATA.screens.length]]],
 ['Ledger',day+' days','The historical view combines three separate two-month windows. The ledger tab lists completed simulated trades up to the replay cursor.',[['Book','₹2,000'],['Windows','3'],['Trading days shown',day]]]
 ]
}
function moduleInfo(i){const [n,_,txt,stats]=modules()[i];detail(n,txt,stats)}
function crew(){return `<section class="panel modules">${title('agents','Desk modules','<small class="hint">Select a module to inspect</small>')}<div class="crew">${modules().map(([n,t],i)=>`<button class="module" data-module="${i}" style="--tone:${bots[i]};--lag:-${i*.53}s">${bot(i)}<b>${n}</b><small>${t}</small></button>`).join('')}</div></section>`}
const why=t=>({boundary:'Window close',timed:'Time limit',stop:'Stop loss',delayed:'Delayed exit'}[t.reason]||t.reason);
function tradeInfo(i){
 let t=trades()[i];detail(t.pair+' · '+why(t),'Simulated long position in the '+names[rule].toLowerCase()+' replay. Friction is included in net P&L.',[['Entry',date(t.entry,true)],['Exit',date(t.exit,true)],['Quantity',t.qty],['Purchase',money(t.buy)],['Sale',money(t.sale)],['Risk budget used',money(t.risk)],['Friction',money(t.friction)],['Net P&L',signed(t.net)],['Return in R',fmt(t.net_r)+'R']])
}
function table(cols,list){return list.length?`<div class="scroller"><table><thead><tr>${cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>${list.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'<div class="empty">No completed trades at this replay date.</div>'}
function historyCard(full=false){
 const ts=trades();
 return `<section class="panel">${title('Ledger','Trade history',full?picker():`<button class="link" data-tab="Ledger">View all ${icon('arrow')}</button>`)}
 ${table(['Market','Closed',...(full?['Entry value','Sale value','Risk','Friction']:[]),'Exit','Net P&L'],ts.slice().reverse().slice(0,full?ts.length:5).map((t,i)=>[
 `<button class="trader" data-trade="${ts.length-1-i}">${coin(t.pair)}${symbol(t.pair)}</button>`,date(t.exit),...(full?[money(t.buy),money(t.sale),money(t.risk),money(t.friction)]:[]),why(t),`<button class="${color(t.net)}" style="margin-left:auto" data-trade="${ts.length-1-i}">${signed(t.net)}</button>`]))}</section>`
}
function risk(){
 const a=current().equity.slice(0,day+1),now=a.at(-1),peak=Math.max(...a);
 const open=current().trades.find(t=>t.entry<day&&t.exit>day);
 return `<section class="panel">${title('risk','Risk monitor',`<span class="pill">${open?symbol(open.pair)+' long':'In cash'}</span>`)}<div class="risk">
 ${[['Daily loss',Math.max(0,1-now/(a.at(-2)||now)),.01,'#f9bf62'],['Peak drawdown',1-now/peak,.05,'#a08aff'],['Planned entry risk',open?open.risk/current().equity[open.entry]:0,.005,'#49dfad']].map(([n,v,k,c])=>`<div class="row"><span>${n}</span><span class="mono">${(v*100).toFixed(2)}% <span class="muted">/ ${k*100}%</span></span></div><div class="rail"><span style="--tone:${c};width:${Math.min(100,100*v/k)}%"></span></div>`).join('')}
 <div class="row"><span class="muted">Position limit</span><span class="mono">20%</span></div></div></section>`
}
function activity(){
 let acts=[[0,7,'Started '+names[rule].toLowerCase()+' replay']];
 for(let i of DATA.edges.slice(1))if(i<=day)acts.push([i,6,'Window '+DATA.edges.indexOf(i)+' completed']);
 current().trades.forEach(t=>{
 if(t.entry<day)acts.push([t.entry,2,symbol(t.pair)+' long opened']);
 if(t.exit<=day)acts.push([t.exit,3,symbol(t.pair)+' closed · '+signed(t.net)])
 });
 acts.push([day,1,symbol(pair)+' · '+rows(pair).at(-1).regime.replace('-',' / ')]);
 return `<section class="panel">${title('log','Activity log','<small>UTC</small>')}${acts.sort((a,b)=>a[0]-b[0]).reverse().slice(0,6).map(([d,i,s])=>`<button class="activity" data-module="${i}"><time>${date(d)}</time><b style="color:${bots[i]}">${modules()[i][0]}</b><span>${s}</span></button>`).join('')}</section>`
}
function research(){
 const counts={};DATA.screens.forEach(x=>counts[x.reason]=(counts[x.reason]||0)+1);
 const labels={'base, benchmark or windows':'Base performance, benchmark or validation windows',missing:'Missing execution data stress',repriced:'Repriced trading costs',drop_best:'Best asset removed'};
 return `<div class="summary">${[['Registered candidates',DATA.screens.length+' / 200'],['Planning floor',DATA.horizon+' days'],['Campaign result',DATA.winner?'Finalist':'No finalist']].map(([n,v])=>`<section class="panel">${item(n,v)}</section>`).join('')}</div>
 <div class="stack"><section class="panel">${title('Research','Reference strategies','<small>Full validation period</small>')}${table(['Rule','Cycles','Invested','Net P&L','Net R','Max drawdown',''],DATA.rules.map(({validation:v},i)=>[names[i],v.cycles,fmt(v.invested*100)+'%',`<span class="${color(v.net)}">${signed(v.net)}</span>`,fmt(v.net_r)+'R',fmt(v.drawdown*100)+'%',`<button data-rule="${i}" class="link" style="margin-left:auto">Replay ${icon('arrow')}</button>`]))}</section>
 <div class="grid"><section class="panel">${title('chart','Joint power',picker())}${table(['Horizon','Est. cycles','7 days','14 days','28 days','Gate'],current().power.map(p=>[p.horizon+' days',fmt(p.expected),...[1,0,2].map(i=>fmt(p.checks[i].joint*100)+'%'),p.passed?'<span class="green">Pass</span>':'Below gate']))}
 <p class="pad muted">Planning estimates assume a 0.01% daily effect. They measure the chance of detecting that effect with at least 30 cycles. They are not a return forecast.</p></section>
 <section class="panel">${title('risk','Selection results')}<div class="risk">${Object.entries(counts).map(([k,n])=>`<div class="row">${labels[k]||k} <b>${n}</b></div><div class="rail"><span style="width:${100*n/DATA.screens.length}%"></span></div>`).join('')}</div></section></div>
 <section class="panel">${title('pulse','Synthetic capture coverage')}${table(['Market','Days','Minute samples','Coverage'],pairs.map(p=>[p,DATA.coverage[p].length,DATA.coverage[p].reduce((a,b)=>a+b),fmt(DATA.coverage[p].reduce((a,b)=>a+b)/432)+'%']))}</section></div>`
}
function render(){
 hideTip();
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));
 const feeds=tab==='Feeds';
 $('#main').onclick=null;
 $('#main').classList.toggle('news',tab==='News');
 $('#source').textContent=feeds&&STREAM?'Synthetic stream':feeds||tab==='News'?'Synthetic fixture':'Synthetic replay';
 $('#transport').style.display=feeds||tab==='Research'?'none':'flex';
 $('#main').classList.toggle('feed',feeds);
 if(tab==='News'){
  stop();$('#transport').style.display='none';renderNews();return
 }
 if(feeds){
  stop();
  if(STREAM){loadStream();renderStream();return}
  if(!FIXTURE_TOKEN){feedData=BUNDLE;renderFeed()}
  else if(!feedData){loadFeed();renderFeed()}
  else renderFeed();
  return
 }
 if(tab==='Research')stop();
 $('#progress').value=day;$('#progress').style.setProperty('--pct',100*day/end+'%');
 $('#date').textContent=date(day,true);$('#dayLabel').textContent='Day '+day+' / '+end;
 $('#prev').disabled=day===0;$('#next').disabled=day===end;
 $('#play').innerHTML=icon(timer?'pause':'play');$('#play').title=timer?'Pause replay':'Play replay';$('#play').setAttribute('aria-label',$('#play').title);
 $('#main').innerHTML=tab==='Monitor'?`<div class="grid ${big?'big':''}">${markets()}${portfolio()}</div>${crew()}<div class="bottom">${historyCard()}${risk()}${activity()}</div>`:tab==='Ledger'?`<div class="stack">${historyCard(true)}<div class="grid">${activity()}${risk()}</div></div>`:research();
 $('#rule').onchange=e=>{rule=+e.target.value;render()};
 charts()
}
function hideTip(){$('#tip').style.display='none'}
function chart(id,hover=null){
 const el=$('#'+id);if(!el||!el.clientWidth)return;
 const ctx=el.getContext('2d'),w=el.clientWidth,h=el.clientHeight,dpr=devicePixelRatio||1;
 el.width=w*dpr;el.height=h*dpr;ctx.scale(dpr,dpr);
 const price=id==='price',a=price?rows(pair):current().equity.slice(0,day+1);
 const n=price?period:a.length, data=a.slice(-n),W=w-(price?59:12),H=h-26;
 const lo=price?Math.min(...data.map(v=>v.low)):Math.min(...data),hi=price?Math.max(...data.map(v=>v.high)):Math.max(...data);
 const step=W/n, x=i=>(i+.5)*step, y=v=>12+(hi-v)/(hi-lo||1)*(H*(price?.76:1)-22);
 const line=(points,c,width=1,dash=[])=>{
 ctx.beginPath();ctx.setLineDash(dash);points.forEach(([X,Y])=>ctx.lineTo(X,Y));ctx.strokeStyle=c;ctx.lineWidth=width;ctx.stroke();ctx.setLineDash([])
 };
 const label=(s,X,Y,c='#8c9bae',align='left')=>{ctx.fillStyle=c;ctx.font='11px Consolas, monospace';ctx.textAlign=align;ctx.fillText(s,X,Y)};
 const count=w<490?4:6;
 for(let i=0;i<count;i++){
  const j=Math.round((n-1)*i/(count-1)),X=x(j);
  if(n<count&&i)break;
  if(price)line([[X,0],[X,H]],'#202732');
  label(date(day-n+1+j),i===0?2:i===count-1?W:X,h-6,undefined,i===0?'left':i===count-1?'right':'center')
 }
 if(price){
  for(let j=0;j<5;j++){
   let v=lo+(hi-lo)*j/4;
   line([[0,y(v)],[W,y(v)]],'#222a34');if(Math.abs(y(v)-y(data.at(-1).close))>15)label(fmt(v),W+6,y(v)+4)
  }
  const vol=Math.max(...data.map(v=>v.volume));
  data.forEach((b,i)=>{
   let c=b.close>=b.open?'#37daa0':'#ff6078',X=x(i),bw=Math.max(1.5,step*.69);
   line([[X,y(b.low)],[X,y(b.high)]],c+'bf',1);
   ctx.fillStyle=c;ctx.fillRect(X-bw/2,y(Math.max(b.open,b.close)),bw,Math.max(1.6,Math.abs(y(b.open)-y(b.close))));
   ctx.fillStyle=c+'65';ctx.fillRect(X-bw/2,H,bw,-(H*.18)*b.volume/vol)
  });
  for(let k of mas){
   line(data.map((b,i)=>[x(i),y(a.slice(a.length-n+i-k+1,a.length-n+i+1).reduce((s,v)=>s+v.close,0)/k)]),k===7?'#ffc35a':'#b092ff',1.65)
  }
  // Show completed replay events only, independently of future exits.
  const markers=[];
  for(const t of current().trades.filter(t=>t.pair===pair)){
    if(t.entry<day) markers.push([t.entry+1,'B','#46e8ad']);
    if(t.exit<=day) markers.push([t.exit,'S','#ff7d94']);
  }
  for(const [d,side,tone] of markers){
    const i=d-day+n-1;
    if(i<0||i>=n) continue;
    const Y=side==='B'?y(data[i].low)+9:y(data[i].high)-9;
    ctx.beginPath();ctx.arc(x(i),Y,7.5,0,2*Math.PI);ctx.fillStyle='#10161d';ctx.fill();
    ctx.strokeStyle=tone;ctx.lineWidth=1;ctx.stroke();
    label(side,x(i),Y+4,tone,'center')
  }
  const last=data.at(-1),c=last.close>=last.open?'#37daa0':'#ff6078';
  line([[0,y(last.close)],[W,y(last.close)]],c+'bc',1,[4,4]);
  ctx.fillStyle=c;ctx.beginPath();ctx.roundRect(W+2,y(last.close)-10,55,20,4);ctx.fill();label(fmt(last.close),W+29,y(last.close)+4,'#0d141b','center')
 }else{
  for(let j=0;j<4;j++)line([[0,10+j*(H-20)/3],[W,10+j*(H-20)/3]],'#242c39',1,[3,4]);
  const points=data.map((v,i)=>[x(i),y(v)]);
  line(points,'#7aabff',2);
  const gradient=ctx.createLinearGradient(0,0,0,H);gradient.addColorStop(0,'#518dff4d');gradient.addColorStop(1,'#518dff04');
  ctx.lineTo(x(n-1),H);ctx.lineTo(x(0),H);ctx.closePath();ctx.fillStyle=gradient;ctx.fill();
  for(const [r,c] of [[8,'#76acff33'],[3.8,'#84b3ff']]){
   ctx.beginPath();ctx.arc(...points.at(-1),r,0,Math.PI*2);ctx.fillStyle=c;ctx.fill()
  }
 }
 if(hover){
  const j=Math.min(n-1,Math.max(0,Math.floor(hover.offsetX/step))),v=data[j],tip=$('#tip');
  line([[x(j),0],[x(j),H]],'#8f9caf',1,[4,4]);
  tip.innerHTML=date(day-n+j+1,true)+'<br>'+(price?`O ${fmt(v.open)} · H ${fmt(v.high)}<br>L ${fmt(v.low)} · C ${fmt(v.close)}<br>Volume ${v.volume}`:'Equity '+money(v));
  tip.style.display='block';tip.style.left=Math.min(innerWidth-tip.offsetWidth-8,hover.clientX+12)+'px';tip.style.top=Math.max(8,hover.clientY-tip.offsetHeight-8)+'px'
 }
 el.onpointermove=e=>chart(id,e);el.onpointerleave=()=>{hideTip();chart(id)}
}
function charts(){chart('price');chart('equity')}
setup();

