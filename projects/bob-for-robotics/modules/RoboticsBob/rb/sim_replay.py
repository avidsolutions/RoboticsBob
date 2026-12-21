"""Standalone, read-only playback. Browser receives measurements and no model code."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def replay(out: Path, trajectory: dict, report: dict) -> None:
    with (out / "telemetry.csv").open(newline="") as src:
        samples = csv.DictReader(src)
        keys = (
            "time_s",
            "shoulder",
            "elbow",
            "lift",
            "gripper",
            "tcp_x",
            "tcp_y",
            "cube_x",
            "cube_y",
            "cube_z",
            "cube_yaw",
        )
        rows = [
            [
                s["phase"],
                *(float(s[k]) for k in keys),
                *(float(s["target_" + k]) for k in keys[1:5]),
            ]
            for s in samples
        ]
    spec = trajectory["spec"]
    payload = dict(
        rows=rows,
        place=trajectory["place"],
        obstacle=trajectory["obstacle"],
        link1=spec["link1_mm"],
        link2=spec["link2_mm"],
        mass=spec["payload_g"],
        result=report,
    )
    safe = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    with (out / "replay.html").open("x", encoding="utf-8") as page:
        page.write(_PAGE.replace("__FRAMES__", safe))


_PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PicoSCARA · Pick and place</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f3f6;color:#112d40;font:16px/1.4 -apple-system,BlinkMacSystemFont,Arial,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1140px;margin:auto;padding:26px 24px}header,.row,.buttons,.legend{display:flex;gap:14px;align-items:center;justify-content:space-between}
header{flex-wrap:wrap;margin-bottom:20px}h1,h2,p{margin:0}h1{font-size:clamp(26px,4.5vw,39px);letter-spacing:-1.4px;line-height:1.2}h2{font-size:17px}
.eyebrow{font-size:11px;letter-spacing:2px;font-weight:700;color:#116562;margin-bottom:6px}.sub,footer{font-size:14px;color:#456277;margin-top:6px}
#status{padding:9px 14px;color:#065948;background:#d3f0e7;font-size:14px;font-weight:700;border-radius:5px}#status.failed{background:#ffe5dc;color:#963315}
.board{display:grid;grid-template-columns:1.2fr 1fr;background:#fff;border-radius:14px;overflow:hidden;box-shadow:0 5px 18px #1435510c}
.scene{background:#102c40;color:#fff;display:flex;flex-direction:column;padding:20px;gap:10px}
.scene .sub{color:#b1cbde}.legend{justify-content:flex-start;color:#dfeef9;gap:18px;flex-wrap:wrap;font-size:13px}.legend i{display:inline-block;background:var(--c);width:10px;height:10px;border-radius:2px;margin-right:6px}
#view{width:100%;height:clamp(300px,37vw,416px);margin:auto}#stage{text-transform:capitalize;font-size:17px;font-weight:700;color:#6ae8c0}
.detail{padding:22px 25px;display:flex;flex-direction:column;justify-content:space-between;gap:16px;min-width:0}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:7px 2px;border-bottom:1px solid #e5ebee;text-align:right}th{color:#547084;font-size:12px}td:first-child,th:first-child{text-align:left}
svg{display:block;width:100%;overflow:visible}#chart{margin-top:9px}.metrics{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}
.metrics b{display:block;font-size:clamp(16px,2vw,22px)}small{display:block;font-size:12px;color:#456277}
.playback{background:#fff;border-radius:12px;padding:16px 20px;margin-top:15px}button,select{border:1px solid #d0dce4;background:white;color:#183e58;border-radius:6px;font:inherit;cursor:pointer;padding:8px}
button:hover,select:hover{background:#edf5fa}#play{background:#0b5c9a;color:#fff;font-weight:600;min-width:84px}#play:hover{background:#104e80}
input{accent-color:#146eab;width:100%;min-width:50px;cursor:pointer}#time{white-space:nowrap;font-size:14px}
#phases{display:flex;gap:5px;margin-top:14px;flex-wrap:wrap}#phases button{font-size:13px;text-transform:capitalize;padding:6px;flex:1;border:0;background:#ebf0f4}
#phases button:hover{background:#d4e7ef}#phases [aria-current=true]{background:#caece3;color:#0c5546;font-weight:700}
footer{margin-top:15px;font-size:13px}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #c0521b;outline-offset:2px}
@media(max-width:820px){main{padding:16px}.board{grid-template-columns:1fr}.scene,.detail{padding:16px}#view{height:310px}.buttons{gap:8px;flex-wrap:wrap}input{order:5}.playback{padding:13px}.detail{gap:12px}#chart{max-height:152px}#phases button{min-width:21%}}
</style></head><body>
<main>
<header><div><p class="eyebrow">ROBOTICSBOB · DYNAMICS REPLAY</p><h1>PicoSCARA pick and place</h1><p class="sub" id="spec"></p></div><div id="status"></div></header>
<div class="board">
<section class="scene">
<div class="row"><div><h2>Top view</h2><p class="sub">20 mm grid · +X right · +Y up</p></div><span id="stage"></span></div>
<svg id="view" role="img" aria-label="Measured arm, cube and gripper pose in the horizontal plane">
<defs><pattern id="grid" patternUnits="userSpaceOnUse" width="20" height="20"><path d="M20 0H0V20" stroke="#345166" fill="none" stroke-width=".5"/></pattern></defs>
<rect id="floor" fill="url(#grid)"/>
<g transform="scale(1 -1)">
<rect x="-40" y="-40" width="80" height="80" rx="4" fill="#1f4057" stroke="#577489"/>
<path d="M-32 -32h64v64h-64Z" fill="none" stroke="#7c99aa" stroke-width="3" stroke-dasharray="0 64" stroke-linecap="round"/>
<g stroke-linecap="round"><line id="l1" stroke="#2e82b9" stroke-width="40"/><line id="l2" stroke="#9fc1d8" stroke-width="40"/>
<line id="s1" stroke="#549ed0" stroke-width="21"/><line id="s2" stroke="#cee1ec" stroke-width="21"/></g>
<circle r="13" fill="#17394e" stroke="#6796b4" stroke-width="2"/><circle r="3.5" fill="#b3d0e2"/>
<circle id="pivot" r="13" fill="#17394e" stroke="#6796b4" stroke-width="2"/>
<polyline id="trace" fill="none" stroke="#4cf3c1" stroke-width="1.9" stroke-dasharray="2 2"/>
<circle id="destination" r="15" fill="#123045" fill-opacity=".5" stroke="white" stroke-width="1.2" stroke-dasharray="3 2"/>
<rect id="barrier" width="10" height="10" fill="#fa7865" visibility="hidden"/>
<g id="tool"><rect x="-14" y="-26" width="28" height="52" rx="3" fill="#102c40" fill-opacity=".7"/>
<rect id="left" x="-8" width="16" height="6" fill="#ffbb50"/><rect id="right" x="-8" width="16" height="6" fill="#ffbb50"/></g>
<rect id="block" x="-10" y="-10" width="20" height="20" rx=".75" fill="#4af0bc" stroke="#0f6150" stroke-width=".7"/>
</g></svg>
<div class="legend"><span><i style="--c:#4af0bc"></i>Cube</span><span><i style="--c:#ffbb50"></i>Jaws</span><span>◌ Destination</span><span id="blocker"></span></div>
</section>
<section class="detail">
<div><div class="row"><h2>Joint positions</h2><small>50 Hz samples</small></div>
<table><thead><tr><th>Axis</th><th>Command</th><th>Measured</th></tr></thead><tbody id="joints"></tbody></table></div>
<div><div class="row"><h2>Cube lift</h2><b id="height"></b></div>
<svg id="chart" viewBox="0 0 390 115" role="img" aria-label="Lift above the rest height over elapsed simulation time">
<g font-size="11" fill="#48667a"><text x="0" y="13">40</text><text x="0" y="65">15</text><text x="8" y="96">0</text><text x="24" y="113">0 s</text><text x="388" y="113" text-anchor="end" id="end"/></g>
<path d="M24 10H386M24 62H386M24 93H386" stroke="#d3e0e6" fill="none"/>
<path d="M24 43.2H386" stroke="#6b7f8c" stroke-dasharray="4 4"/>
<polyline id="profile" fill="none" stroke="#07866f" stroke-width="2.6" stroke-linejoin="round"/>
<line id="cursor" y1="4" y2="96" stroke="#102c40" stroke-width="1.2"/><circle id="point" r="4" fill="#102c40"/>
</svg></div>
<div><h2>Trial results</h2><div class="metrics">
<div><small>Peak lift</small><b id="lift"></b><small>Min 24 mm</small></div>
<div><small>Final XY error</small><b id="error"></b><small>Max 3 mm</small></div>
<div><small>Contact faults</small><b id="faults"></b><small>Required 0</small></div>
</div></div>
</section></div>
<section class="playback" aria-label="Replay controls">
<div class="buttons"><button id="play" type="button">Play</button>
<input id="seek" aria-label="Frame" type="range" min="0" value="0" step="1">
<span id="time"></span><select id="speed" aria-label="Playback rate"><option value=".25">0.25×</option><option value=".5">0.5×</option><option selected value="1">1×</option><option value="2">2×</option></select></div>
<div id="phases" role="group" aria-label="Jump to phase"></div></section>
<footer>Simulation only. The cutaway shows measured jaw and cube motion. The dashed line marks minimum lift during transfer. Replay has no equipment connection.</footer>
<noscript>Open this local file in a JavaScript-enabled browser or read telemetry.csv.</noscript></main>
<script>
'use strict';
const data=__FRAMES__, rows=data.rows, last=rows.length-1, dur=rows[last][1], result=data.result;
const by=id=>document.getElementById(id), text=(id,v)=>by(id).textContent=v;
function attr(id,obj){for(const [k,v] of Object.entries(obj)) by(id).setAttribute(k,v)}
const deg=180/Math.PI, x=t=>24+t/dur*362, z=h=>93-h*2.075;
const mm=v=>(1000*v).toFixed(2)+' mm';
text('status',result.success?'Simulation passed':'Stopped · '+result.reason);
if(!result.success)by('status').classList.add('failed');
text('spec',result.engine+'   ·   '+data.link1+' + '+data.link2+' mm links   ·   '+data.mass+' g cube');
text('lift',mm(result.peak_lift_m));text('error',(1000*result.final_error_m).toFixed(3)+' mm');text('faults',result.unexpected_contacts);
text('end',dur.toFixed(2)+' s');attr('seek',{max:last});
const path=[], profile=[], xs=[-40,40,1000*data.place[0]], ys=[-40,40,1000*data.place[1]];
const buttons=new Map();
rows.forEach(([phase,t,a,b,h,g,u,v,c,d,k],i)=>{
  path.push(1000*c+','+1000*d);profile.push(x(t)+','+z(1000*k-10));
  xs.push(1000*c,data.link1*Math.cos(a),1000*u);ys.push(1000*d,data.link1*Math.sin(a),1000*v);
  if(!buttons.has(phase)){
    let btn=document.createElement('button');btn.textContent=phase;btn.onclick=()=>{stop();show(i)};
    by('phases').append(btn);buttons.set(phase,btn);
  }
});
const frame={x:Math.min(...xs)-32,y:-Math.max(...ys)-32,width:Math.max(...xs)-Math.min(...xs)+64,height:Math.max(...ys)-Math.min(...ys)+64};
attr('view',{viewBox:Object.values(frame).join(' ')});attr('floor',frame);
attr('destination',{cx:data.place[0]*1000,cy:data.place[1]*1000});
if(data.obstacle){attr('barrier',{x:data.obstacle[0]*1000-5,y:data.obstacle[1]*1000-5,visibility:'visible'});text('blocker','■ Obstacle')}
attr('profile',{points:profile.join(' ')});
for(const joint of ['Shoulder','Elbow','Lift','Jaw gap']){
  const r=by('joints').insertRow();r.insertCell().textContent=joint;r.insertCell();r.insertCell();
}
let idx=0, handle=null, stamp=0, clock=0;
function show(i){
  idx=i;by('seek').value=i;
  let [phase,t,a,b,h,g,u,v,c,d,k,yaw]=rows[i],px=data.link1*Math.cos(a),py=data.link1*Math.sin(a);
  for(const id of ['l1','s1'])attr(id,{x2:px,y2:py});
  for(const id of ['l2','s2'])attr(id,{x1:px,y1:py,x2:u*1000,y2:v*1000});
  attr('pivot',{cx:px,cy:py});attr('tool',{transform:'translate('+u*1000+' '+v*1000+') rotate('+(a+b)*deg+')'});
  attr('left',{y:g*500});attr('right',{y:-6-g*500});
  attr('block',{transform:'translate('+c*1000+' '+d*1000+') rotate('+yaw*deg+')'});
  attr('trace',{points:path.slice(0,i+1).join(' ')});
  attr('cursor',{x1:x(t),x2:x(t)});attr('point',{cx:x(t),cy:z(k*1000-10)});
  text('height',mm(Math.max(0,k-.01)));text('time',t.toFixed(2)+' / '+dur.toFixed(2)+' s');text('stage',phase);
  by('seek').setAttribute('aria-valuetext',t.toFixed(2)+' of '+dur.toFixed(2)+' seconds, '+phase);
  for(let j=0;j<4;j++){
    const r=by('joints').rows[j],fmt=j<2?v=>v.toFixed(3)+' rad':mm;
    r.cells[1].textContent=fmt(rows[i][12+j]);r.cells[2].textContent=fmt(rows[i][2+j]);
  }
  for(const [key,btn] of buttons)btn.setAttribute('aria-current',key===phase);
}
function stop(){cancelAnimationFrame(handle);handle=null;text('play','Play')}
function tick(now){
  clock+=(now-stamp)*Number(by('speed').value)/1000;stamp=now;
  let k=idx;while(k<last && rows[k+1][1]<=clock)k++;
  if(idx!==k)show(k);if(k===last)stop();else handle=requestAnimationFrame(tick)
}
by('play').onclick=()=>{
  if(handle!==null){stop();return}
  if(idx===last)show(0);clock=rows[idx][1];stamp=performance.now();text('play','Pause');
  handle=requestAnimationFrame(tick);
};
by('seek').oninput=e=>{stop();show(Number(e.target.value))};
show(0);
</script></body></html>
"""
