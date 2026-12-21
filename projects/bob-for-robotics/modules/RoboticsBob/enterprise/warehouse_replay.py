"""Local, seekable replay of data captured after each validated simulation step."""

from pathlib import Path

from rb.common import canonical


def render(path: Path, data: dict):
    body = canonical(data).decode("ascii").replace("<", r"\u003c")
    path.write_text(TEMPLATE.replace("__SHIFT__", body), encoding="utf-8")


TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>RoboticsBob · Warehouse replay</title>
<style>
:root{color-scheme:dark;--ink:#f2f5fa;--soft:#afc3d4;--teal:#64edcd;--blue:#79bfff;--line:#2b4153;--card:#0e2030}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#081621;font:15px/1.46 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1340px;margin:auto;padding:28px 4vw}header,.row,.controls,.foot{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.row{justify-content:space-between}h1,h2,h3,p{margin:0}h1{font-size:clamp(26px,3.6vw,42px);letter-spacing:-.04em;font-weight:650}
h2{font-size:18px;font-weight:600;letter-spacing:-.02em}h3,.eyebrow{font-size:11px;letter-spacing:.13em;font-weight:700;text-transform:uppercase;color:var(--teal)}
small,.muted,footer{font-size:13px;color:var(--soft)}.chooser{display:flex;gap:4px;flex-wrap:wrap;background:#112737;padding:5px;border-radius:12px}
button,select{font:inherit;font-weight:530;font-size:14px;border:1px solid var(--line);background:#102737;color:var(--ink);border-radius:8px;padding:8px 13px;cursor:pointer}
button:hover,select:hover{border-color:var(--teal)}button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--teal)}
button[aria-pressed=true],#play{background:var(--teal);color:#082025;border-color:var(--teal);font-weight:700}
#play{min-width:83px}.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:15px;margin:24px 0 15px}
.card,.stats>div{border:1px solid var(--line);border-radius:13px;background:var(--card);min-width:0;padding:16px 19px}
.stats strong{display:block;font-size:clamp(25px,3.4vw,38px);line-height:1.28;letter-spacing:-.04em}.stats div:first-child strong{color:var(--teal)}
.grid{display:grid;grid-template-columns:minmax(0,2.35fr) minmax(262px,1fr);gap:15px}
canvas{display:block;width:100%;aspect-ratio:1.76;margin:10px auto;border-radius:8px;background:#081722}
.legend{display:flex;gap:8px 16px;flex-wrap:wrap;margin:6px 0 16px;font-size:13px;color:var(--soft)}
.legend span:before{content:'';display:inline-block;width:.66em;height:.66em;border-radius:50%;margin-right:6px;background:var(--c)}
.controls{padding-top:12px;border-top:1px solid var(--line);gap:10px}input{accent-color:var(--teal);flex:1;min-width:95px;cursor:pointer}
#time{font:600 15px ui-monospace,monospace;color:var(--teal)}
#incidents{display:grid;gap:4px;margin-top:12px}
#incidents button{text-align:left;display:flex;align-items:center;gap:12px;font-size:13px;padding:7px 8px;border-color:transparent;background:transparent;line-height:1.28}
#incidents button:hover{border-color:var(--line)}#incidents button.selected{background:#173c44;color:var(--teal)}
#incidents time{font:12px ui-monospace,monospace;color:var(--soft)}
#focus{margin-top:14px;padding:12px 14px;border-left:3px solid var(--teal);background:#142d40;font-size:14px}
#robot{padding:5px 8px}#readout{color:var(--blue);font-size:13px}
#fleet{margin-top:12px;font-size:14px}#fleet summary{cursor:pointer}#fleet summary:focus-visible{outline:2px solid var(--teal);outline-offset:3px}
table{border-collapse:collapse;width:100%;font-size:14px;margin-top:12px}th,td{padding:9px 8px;border-top:1px solid var(--line);text-align:right}
th{color:var(--soft);font-weight:500}td:first-child,th:first-child{text-align:left}td:last-child{color:var(--teal)}
#compare{margin-top:15px}footer{padding:16px 0}
@media(max-width:960px){.grid{grid-template-columns:1fr}#incidents{grid-template-columns:repeat(2,minmax(0,1fr))}.stats{gap:8px}.stats>div{padding:12px}}
@media(max-width:580px){main{padding:18px 12px}.stats{grid-template-columns:repeat(2,minmax(0,1fr));margin:16px 0 10px}.card{padding:13px}.controls input{order:4;flex-basis:100%}.chooser button{padding:7px 9px}.row{gap:8px}#incidents button{gap:6px;display:grid;align-content:start;padding:6px}td,th{padding:8px 3px;font-size:12px}.legend{gap:6px 11px}.muted,.legend{font-size:12px}}
</style></head>
<body><main>
<header><div><div class="eyebrow">RoboticsBob &nbsp; / &nbsp; Simulated operations</div>
<h1>Warehouse replay</h1>
<p class="muted" id="subtitle"></p></div>
<div class="chooser" role="group" aria-label="Dispatch policy"><button id="baseline" aria-pressed="false">Fixed nearest</button><button id="adaptive" aria-pressed="true">Congestion-aware</button></div>
</header>
<section class="stats" aria-label="Current shift totals">
<div><small>WMS verified</small><strong id="confirmed"></strong></div>
<div><small>Physical deliveries</small><strong id="delivered"></strong></div>
<div><small>Awaiting dispatch</small><strong id="ready"></strong></div>
<div><small>Busy robots</small><strong id="busy"></strong></div>
</section>
<div class="grid">
<section class="card">
<div class="row"><h2>Facility traffic</h2><div class="foot"><select id="robot" aria-label="Follow a robot"></select><span id="readout"></span></div></div>
<canvas width="1408" height="800" id="floor" role="img" aria-label="Five warehouse zones with one-way aisles, storage, chargers, pack stations and mobile robots. Every robot's state is listed as text below the map."></canvas>
<div class="legend"><span style="--c:#7794ad">Parking</span><span style="--c:#85c3ff">Picking</span><span style="--c:#64edcd">Loaded</span><span style="--c:#f9c85e">Charging trip</span><span style="--c:#ff858c">Link down</span></div>
<details id="fleet"><summary>Robot states as text</summary><table><thead><tr><th scope="col">Robot</th><th scope="col">State</th><th scope="col">Battery</th></tr></thead><tbody id="robots"></tbody></table></details>
<div class="controls"><button id="play">Play</button><output id="time" for="seek" aria-label="Shift clock"></output><input id="seek" aria-label="Shift time" type="range" min="0" step="1">
<select id="speed" aria-label="Playback speed"><option value="6">60×</option><option value="18" selected>180×</option><option value="60">600×</option><option value="120">1,200×</option></select></div>
</section>
<aside class="card" aria-labelledby="disruptions"><h2 id="disruptions">Disruptions</h2><p class="muted">Jump to the first affected interval.</p>
<div id="incidents"></div>
<div id="focus" aria-live="polite"></div></aside>
</div>
<section class="card" id="compare"><div class="row"><h2>End of shift</h2><small>Same orders and disruptions for both policies</small></div>
<table><thead><tr><th>Measure</th><th>Fixed</th><th>Adaptive</th></tr></thead><tbody id="results"></tbody></table>
</section>
<footer>Recorded 10-second steps. Circles carry up to 12 kg and squares up to 25 kg. Lane positions are discrete.
Costs include illustrative penalties of $7.50 per late order and $15 per unverified order. All outcomes are simulated.
The replay cannot issue robot commands.</footer>
</main>
<script>
'use strict';
const data=__SHIFT__;
const $=id=>document.getElementById(id),summary=data.summary, map=data.map;
const styles=['#7794ad','#85c3ff','#64edcd','#f9c85e','#ff858c'],states=['Parking','Picking','Loaded','Charging trip','Offline'];
const context=$('floor').getContext('2d'), count=data.fleet.length;
const last=data.adaptive.totals.length-1;
const labels={
 link_loss:['Robot offline','AMR-04 holds its cell. An unpicked ticket can be reassigned after the connection drops.'],
 conveyor_outage:['Conveyor down','Station C-03 stops accepting loads. Adaptive dispatch redirects traffic to open stations.'],
 urgent_wave:['60 express orders','An express batch joins the queue with a 28-minute, 20-second shipping window.'],
 stock_mismatch:['Misplaced inventory','Order 0997 enters the system. At pickup a shelf discrepancy triggers a count and a corrected location.'],
 cutoff_change:['Earlier cutoff','The carrier moves the deadline forward for 36 existing orders. The due time changes for both policies.'],
 packing_outage:['Pack station down','Packing at C-01 stops. Fixed dispatch waits for the station to reopen.'],
 charger_outage:['Charger unavailable','Q-02 stops charging. Adaptive dispatch releases its reservations.'],
 damage_hold:['Damaged package','Order 1000 enters the queue. A failed seal check after delivery will block its shipping credit.'],
 congestion:['Slow aisle','Traffic on the eastbound lane in zone 3 slows to one step every 40 seconds.'],
 wms_offline:['WMS unreachable','Shipping acknowledgments go into a retry queue until the warehouse system recovers.'],
 duplicate_receipt:['Duplicate receipt','Order 0998 enters the queue. The station will send its shipping receipt twice. Only the first counts.'],
 scan_mismatch:['Incorrect scan','Order 0999 enters the queue. An incorrect packing scan requires a verified rescan.']
};
const n=x=>String(x).padStart(2,'0');
function clock(t){const sec=t*summary.tick_s;return n(Math.floor(sec/3600))+':'+n(Math.floor(sec/60)%60)+':'+n(sec%60)}
let policy='adaptive',tick=880, running=false, previous=0, elapsed=0;
$('subtitle').textContent='Seed '+summary.seed+'   ·   '+count+' robots   ·   1,000 orders   ·   Eight hours';
for(const key of ['adaptive','baseline']){
  data[key].frames=Uint8Array.from(atob(data[key].frames),x=>x.charCodeAt(0));
  $(key).onclick=()=>{policy=key;for(const p of ['baseline','adaptive'])$(p).setAttribute('aria-pressed',p===key);paint()};
}
for(const [i,profile] of data.fleet.entries())$('robot').add(new Option('AMR-'+n(i+1)+' · '+profile,i));
$('robot').value=3;$('robot').onchange=paint;
for(const [start,end,type] of data.incidents){
 const b=document.createElement('button'),t=document.createElement('time');
 t.textContent=clock(start); b.append(t,labels[type][0]);
 b.onclick=()=>{pause();tick=start;paint()};$('incidents').append(b)
}
const point=p=>[80+(p%map.width)*41,26+Math.floor(p/map.width)*37];
function box(p,w,h,c){const [x,y]=point(p);context.fillStyle=c;context.fillRect(x-w/2,y-h/2,w,h)}
function text(s,x,y,c,size=20){context.font='600 '+size+'px system-ui';context.textAlign='center';context.textBaseline='middle';context.fillStyle=c;context.fillText(s,x,y)}
function paint(){
 const run=data[policy],v=run.frames;
 const [physical,verified,ready]=run.totals[tick];
 $('delivered').textContent=physical;$('confirmed').textContent=verified;$('ready').textContent=ready;
 $('seek').value=tick;$('time').textContent=clock(tick+1);$('seek').setAttribute('aria-valuetext',clock(tick+1));
 let selected=-1;const active=new Set();
 data.incidents.forEach(([a,b,key],i)=>{if(a<=tick)selected=i;if(a<=tick&&tick<b)active.add(key)});
 Array.from($('incidents').children).forEach((e,i)=>e.classList.toggle('selected',i===selected));
 const focus=selected<0?'The shift starts with 30 open tickets. Select a disruption to inspect the response.':labels[data.incidents[selected][2]][1];
 if($('focus').textContent!==focus)$('focus').textContent=focus;
 context.clearRect(0,0,1408,800);
 for(const p of map.roads)box(p,39,35,'#173044');
 for(const p of map.pads)box(p,27,24,'#203545');
 for(const p of map.stock){box(p,34,30,'#476178');box(p,26,4,'#203549')}
 if(active.has('congestion'))for(const p of map.slow)box(p,39,35,'#75422e');
 for(let z=0;z<5;z++){
   const dock=map.docks[z],charge=map.chargers[z], y=point(dock)[1];
   text('0'+(z+1),50,y,'#a0bad1',28);
   const closed=(z===0&&active.has('packing_outage'))||(z===2&&active.has('conveyor_outage'));
   const down=z===1&&active.has('charger_outage');
   for(const [p,err,code] of [[dock,closed,'C'],[charge,down,'Q']]){
      box(p,38,33,err?'#f68d92':code==='C'?'#9bc2b8':'#edc575');
      text(err?'×':code+(z+1),point(p)[0],y,'#142333',18);
   }
   for(let x=180;x<1330;x+=205){text('→',x,y-37,'#628197',25);text('←',x,y+37,'#628197',25)}
 }
 let busy=0;
 for(let i=0;i<count;i++){
   const index=(tick*count+i)*4, [x,y]=point(v[index]+v[index+1]*map.width), s=v[index+2];
   if(s===1||s===2)busy++;
   if(i===Number($('robot').value)){
     context.strokeStyle='#fff';context.lineWidth=3;context.beginPath();context.arc(x,y,23,0,Math.PI*2);context.stroke();
     $('readout').textContent=states[s]+' · '+v[index+3]+'%'
   }
   context.fillStyle=styles[s];context.beginPath();
   if(data.fleet[i]==='crate')context.rect(x-16,y-16,32,32);else context.arc(x,y,17,0,Math.PI*2);
   context.fill();text(i+1,x,y,'#051c2b',18)
 }
 $('busy').textContent=busy+' / '+count;
 if(!running)roster();
}
function roster(){
 if(!$('fleet').open)return;
 const v=data[policy].frames;
 for(let i=0;i<count;i++){
   const index=(tick*count+i)*4,row=$('robots').rows[i]||$('robots').insertRow();
   while(row.cells.length<3)row.insertCell();
   [$('robot').options[i].text,states[v[index+2]],v[index+3]+'%'].forEach((c,j)=>{if(row.cells[j].textContent!==c)row.cells[j].textContent=c});
 }
}
function pause(){running=false;$('play').textContent='Play';roster()}
function step(t){
 if(!running)return;
 elapsed+=Math.min(t-previous,200)*Number($('speed').value)/1000;previous=t;
 const dt=Math.floor(elapsed);elapsed-=dt;
 if(dt){tick=Math.min(last,tick+dt);paint()}
 if(tick>=last)pause();else requestAnimationFrame(step)
}
$('play').onclick=()=>{if(running){pause();return}if(tick===last)tick=0;previous=performance.now();running=true;$('play').textContent='Pause';requestAnimationFrame(step)};
$('fleet').ontoggle=roster;$('seek').max=last;$('seek').oninput=()=>{pause();tick=Number($('seek').value);paint()};
for(const [key,name,digits] of [
 ['verified','WMS verified',0],['late_per_1000','Verified after cutoff',0],['missed_per_1000','Late or unverified',0],
 ['p95_wait_s','95th percentile dispatch wait (s)',0],['throughput_per_hour','Verified orders per hour',2],
 ['utilization_pct','Fleet utilization (%)',1],['mean_recovery_s','Mean recovery (s)',1],
 ['energy_kwh','Fleet energy (kWh)',2],['operating_cost_usd','Operating cost before penalties ($)',2],
 ['cost_per_verified_usd','Cost per verified order ($)',3]]){
 const row=$('results').insertRow();row.insertCell().textContent=name;
 for(const m of [summary.baseline_metrics,summary.metrics])row.insertCell().textContent=m[key]?.toFixed(digits)??'—';
}
paint();
</script></body></html>
"""
