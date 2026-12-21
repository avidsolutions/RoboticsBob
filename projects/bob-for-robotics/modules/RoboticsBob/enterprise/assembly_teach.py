"""Self-contained virtual teaching pendant. All fixture data is generated locally."""

from __future__ import annotations

import json

from rb import sim

from .assembly_vision import corrections


def page(spec, h):
    fiducials = []
    for pair in corrections(spec, h):
        target = sim.fk(spec, *pair["corrected_rad"])
        fiducials.append(
            {
                "raw": pair["raw_m"],
                "target": [round(v * 1000, 6) for v in target],
                "stage": "pick" if target[0] > 0.12 else "place",
            }
        )
    data = {"fiducials": fiducials, "a": spec["link1_mm"], "b": spec["link2_mm"]}
    return TEMPLATE.replace("__SCENE__", json.dumps(data, allow_nan=False))


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>RoboticsBob · Virtual teaching pendant</title>
<style>
*{box-sizing:border-box}body{max-width:1040px;padding:5vh 24px;margin:auto;color:#132a3e;background:#f5f6f4;font:16px/1.54 system-ui,sans-serif}
main{display:grid;grid-template-columns:5fr 4fr;gap:28px;align-items:center}
article{border-radius:16px;padding:22px;background:white;border:1px solid #dce0e2}
h1{font-size:30px;line-height:1.2;letter-spacing:-.03em;margin:8px 0 24px}h2{margin:0;font-size:19px}
.notice{letter-spacing:.11em;color:#075c58;font-size:.78rem;font-weight:bold}
svg{width:100%;display:block;cursor:crosshair;border-radius:8px;background:#132a3e}
svg:focus{outline:3px solid #208d80}
button{background:#08645c;color:white;border:0;border-radius:8px;font:inherit;font-weight:600;padding:9px 12px;margin:.2em .1em .2em 0;cursor:pointer}
button:disabled{background:#e3e9eb;color:#5d6c77;cursor:default}
#undo{background:white;border:1px solid #a7b4be;color:#132a3e}
#undo:disabled{opacity:.55}output{display:block;font-variant-numeric:tabular-nums;padding:10px 0;color:#075c58}
hr{border:0;border-top:1px solid #dae1e3;margin:20px 0}small{display:block;margin-top:16px}
@media(max-width:740px){main{grid-template-columns:1fr}body{padding:20px 14px}}
</style></head><body>
<header><div class="notice">ROBOTICSBOB · LOCAL SIMULATION</div><h1>Teach a moved camera</h1></header>
<main><section>
<svg id="map" tabindex="0" role="application" aria-label="Virtual table. Click to move the gripper, or use the arrow keys: 0.05 mm per press, 1 mm with Shift." viewBox="-10 -180 202 192">
<defs><pattern id="grid" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M0 10V0H10" stroke="#375064" fill="none" stroke-width=".3"/></pattern></defs>
<rect width="190" height="170" y="-170" fill="url(#grid)"/>
<g transform="scale(1,-1)" fill="none">
<path id="arm" stroke="#7394ab" stroke-linecap="round" stroke-linejoin="round" stroke-width="3"/>
<circle cx="0" cy="0" r="3.6" fill="#a9bbcc"/>
<circle id="raw" r="2.2" fill="#ffba79"/>
<circle id="ref" r="3.4" stroke="#66e7c3" stroke-width=".9"/>
<path id="cursor" d="M-4 0H4M0 -4V4" stroke="#fff" stroke-width=".62"/>
</g></svg>
<small>Each grid square is 10 mm. The orange dot is the shifted camera observation. The green ring marks a known reference on a virtual jig.</small>
</section><article>
<h2 id="step"></h2>
<p>Click the center of the green ring to move the white crosshair. Use the arrow keys for 0.05 mm steps, or hold Shift for 1 mm steps. Save each pair within 0.15 mm of the reference.</p>
<output id="offset" aria-live="polite" aria-label="Distance to the reference"></output>
<button id="record">Save pair</button><button id="undo">Undo last</button>
<hr><b>Export local labels</b>
<p>After all 12 pairs, download the camera corrections or the simulated joint demonstrations. Each saved pose uses the arm’s analytic inverse kinematics.</p>
<button id="cor">Corrections JSON</button><button id="csv">Waypoints CSV</button>
<small>No hardware connection. Reloading clears unsaved work. Follow the import steps in docs/assembly.md.</small>
</article></main>
<script>
"use strict";
const {fiducials,a,b}=__SCENE__;
const get=id=>document.getElementById(id);
const records=[];
let xy;
function joints([x,y]){
  const q=Math.acos((x*x+y*y-a*a-b*b)/(2*a*b));
  return [Math.atan2(y,x)-Math.atan2(b*Math.sin(q),a+b*Math.cos(q)),q];
}
function point(id,[x,y]){get(id).setAttribute("transform","translate("+x+" "+y+")")}
function draw(reset=false){
  const i=records.length, f=fiducials[i], done=!f;
  get("cor").disabled=get("csv").disabled=!done;
  get("undo").disabled=i===0;
  get("record").disabled=true;
  if(done){get("step").textContent="All 12 pairs saved"; get("offset").textContent="Ready for local export.";return}
  get("step").textContent="Pair "+(i+1)+" / 12 · "+f.stage;
  const raw=f.raw.map(v=>v*1000);
  if(reset)xy=raw;
  point("raw",raw);point("ref",f.target);point("cursor",xy);
  const [q]=joints(xy);
  get("arm").setAttribute("d","M0 0L"+(a*Math.cos(q))+" "+(a*Math.sin(q))+"L"+xy.join(" "));
  const dx=f.target[0]-xy[0],dy=f.target[1]-xy[1];
  get("offset").textContent="Move X "+dx.toFixed(2)+" mm · Y "+dy.toFixed(2)+" mm";
  get("record").disabled=Math.hypot(dx,dy)>.15;
}
function move(x,y){
  if(records.length<12 && x>=70 && x<=165 && y>=15 && y<=165 && Math.hypot(x,y)<a+b){
    xy=[x,y];draw();
  }
}
get("map").onclick=event=>{
  const m=get("map");m.focus();
  const p=new DOMPoint(event.clientX,event.clientY).matrixTransform(m.getScreenCTM().inverse());
  move(p.x,-p.y);
};
get("map").onkeydown=e=>{
  const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key];
  if(d){e.preventDefault();const step=e.shiftKey?1:.05;move(xy[0]+step*d[0],xy[1]+step*d[1])}
};
get("record").onclick=()=>{
  if(get("record").disabled)return;
  const {raw}=fiducials[records.length];
  records.push({raw_m:raw,corrected_rad:joints(xy),source:"operator"});draw(true);
};
get("undo").onclick=()=>{records.pop();draw(true)};
function save(name,payload,type){
  if(records.length!==12)return;
  const a=document.createElement("a"); a.download=name;
  a.href=URL.createObjectURL(new Blob([payload],{type})); a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
get("cor").onclick=()=>save("corrections.json",JSON.stringify(records,null,2),"application/json");
get("csv").onclick=()=>{
  const rows=records.map((r,i)=>[fiducials[i].stage,...fiducials[i].target.map(v=>v/1000),...r.corrected_rad].join(","));
  save("waypoints.csv",["stage,x_m,y_m,shoulder_rad,elbow_rad",...rows].join("\\n")+"\\n","text/csv");
};
draw(true);
</script></body></html>"""
