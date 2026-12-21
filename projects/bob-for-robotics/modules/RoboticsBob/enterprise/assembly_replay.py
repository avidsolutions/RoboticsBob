"""Side-by-side profiles projected from MuJoCo measurements in the socket frame."""

from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from rb.common import read, require

from .assembly_socket import PIN_MM, RIM_M, SLACK_MM


def projection(points, axis):
    hull = cv.convexHull(np.ascontiguousarray(points[:, [0, axis]], dtype=np.float32))
    return " ".join(f"{x:.4f},{y:.4f}" for x, y in hull.reshape(-1, 2))


def measured(folder):
    rows = []
    result = read(folder / "result.json")
    for frame in read(folder / "profile.json"):
        points = np.asarray(frame["corners_mm"])
        rows.append(
            [
                frame["ms"],
                frame["phase"],
                projection(points, 1),
                projection(points, 2),
                frame["axis_mm"],
                round(1000 * RIM_M - max(points[::2, 2]), 3),
            ]
        )
    require(rows and rows[-1][0] == result["steps"], "incomplete insertion profile")
    return {
        "frames": rows,
        "passed": result["success"],
        "contact": result["rim_contact"],
    }


def comparison(out: Path):
    data = {
        "runs": [measured(out / "fixed-connector"), measured(out / "connector")],
        "rx": PIN_MM[0] / 2 + SLACK_MM,
        "ry": PIN_MM[1] / 2 + SLACK_MM,
        "rim": RIM_M * 1000,
    }
    safe = json.dumps(data, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (out / "comparison.html").write_text(
        PAGE.replace("__DATA__", safe), encoding="utf-8"
    )


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>RoboticsBob · Connector alignment</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#edf2f4;color:#102a3b;font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1120px;padding:4vh 24px;margin:auto}h1{font-size:clamp(26px,4vw,42px);letter-spacing:-.045em;line-height:1.2;margin:8px 0}
p{color:#41596a;margin:4px 0 18px}.eyebrow{color:#11645e;font-weight:700;font-size:12px;letter-spacing:.15em}
#panels{display:grid;grid-template-columns:1fr 1fr;gap:16px}
section{background:white;border-radius:14px;overflow:hidden}
header,.controls,footer{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:16px 20px}
h2{font-size:17px;margin:0}header b{font-size:13px;background:#e0e9ec;color:#2a4557;padding:4px 10px;border-radius:8px}
header b.good{background:#d6f6ec;color:#075647}header b.bad{background:#ffe5d7;color:#9e3011}
svg{display:block;width:100%;background:#112c40}svg text{fill:#b8ccdb;font:12px system-ui,sans-serif}
footer{justify-content:space-around}small{display:block;color:#456277;font-size:13px}strong{font-size:20px}
.controls{margin:16px 0;flex-wrap:wrap}button{border:0;padding:9px 14px;border-radius:6px;color:white;background:#0c6159;cursor:pointer;font:inherit}
button#jump{color:#164353;background:#dfebef}input{min-width:90px;flex:1;accent-color:#0c6159}
output{width:70px}button:focus-visible,input:focus-visible{outline:3px solid #c0521b;outline-offset:2px}
@media(max-width:760px){#panels{grid-template-columns:1fr}main{padding:14px}.controls{position:sticky;bottom:8px;box-shadow:0 4px 16px #001b3522}input{order:4;flex-basis:100%}h2{font-size:15px}}
</style></head><body><main>
<div class="eyebrow">ROBOTICSBOB · MUJOCO REPLAY</div>
<h1>One socket, two approaches</h1>
<p>The fixture moved 2 mm along each table axis. Compare the fixed target with a target estimated from a camera marker after calibration.</p>
<div id="panels"></div>
<section class="controls" aria-label="Replay controls"><button id="play">Replay</button><button id="jump">First contact</button>
<input type="range" step="1" aria-label="Simulation time in milliseconds" id="slider"><output id="time" for="slider" aria-label="Simulation time"></output></section>
<small>The pin is projected from eight measured corners. Gray walls show the socket. Each run freezes at its last sample. Negative depth means the tip is above the rim. The section omits the carrier and gripper.</small>
</main><script>
"use strict";
const {runs,rx,ry,rim}=__DATA__;
const get=id=>document.getElementById(id), slider=get("slider");
function panel(i){
 const head=i===0?"Fixed target":"Learned registration";
 return `<section><header><h2>${head}</h2><b id="tag${i}"></b></header>
 <svg viewBox="0 0 480 298" role="img" aria-label="${head} pin projections from above and in section">
 <text x="20" y="26">PIN FOOTPRINT</text><text x="307" y="26">X–Z SECTION</text>
 <g transform="translate(135 160) scale(14 -14)">
 <path fill="#8aa4b8" fill-rule="evenodd" d="M-${rx+2} -${ry+2}h${2*rx+4}v${2*ry+4}h-${2*rx+4}ZM-${rx} -${ry}h${2*rx}v${2*ry}h-${2*rx}Z"/>
 <path stroke="#6a8ca1" stroke-width=".075" stroke-dasharray=".24 .2" d="M-8 0h16M0 -6.7v13.4"/>
 <polygon id="xy${i}" fill-opacity=".83" stroke-width=".09"/></g>
 <g transform="translate(370 268) scale(5.7 -5.7)">
 <path fill="#8aa4b8" d="M-${rx+2} 0v${rim}h2V0ZM${rx} 0v${rim}h2V0ZM-14 0h28v-1h-28Z"/>
 <path stroke="#8aa4b8" stroke-dasharray=".5 .5" stroke-width=".15" d="M-14 ${rim}h28"/>
 <polygon id="xz${i}" stroke-width=".18"/></g>
 </svg>
 <footer><div><small>Axis error</small><strong id="err${i}"></strong></div>
 <div><small>Tip depth</small><strong id="dep${i}"></strong></div></footer></section>`;
}
get("panels").innerHTML=panel(0)+panel(1);
const first=Math.min(...runs.map(r=>r.frames[0][0])), last=Math.max(...runs.map(r=>r.frames.at(-1)[0]));
slider.min=first;slider.max=last;
let playing=false,base=0,start=0,request;
function display(ms){
 slider.value=ms;
 get("time").textContent=(ms/1000).toFixed(3)+" s";
 slider.setAttribute("aria-valuetext",(ms/1000).toFixed(3)+" seconds");
 runs.forEach(({frames,passed,contact},i)=>{
  const [stamp,phase,xy,xz,error,depth]=frames.findLast(f=>f[0]<=ms)||frames[0];
  const stop=stamp===frames.at(-1)[0],tag=get("tag"+i);
  tag.textContent=stop?(passed?"Seated":contact?"Rim contact":"Stopped"):phase;
  tag.className=stop?(passed?"good":"bad"):"";
  for(const [axis,points] of [["xy",xy],["xz",xz]]){
   const shape=get(axis+i);
   shape.setAttribute("points",points);
   shape.setAttribute("fill",stop&&!passed?"#ff9866":"#48d3bb");
   shape.setAttribute("stroke",stop&&!passed?"#ffe7d5":"#b4f4e6");
  }
  get("err"+i).textContent=error.toFixed(3)+" mm";
  get("dep"+i).textContent=depth.toFixed(3)+" mm";
 });
}
function pause(){playing=false;cancelAnimationFrame(request);get("play").textContent=+slider.value>=last?"Replay":"Play"}
function tick(now){
 const ms=Math.min(last,Math.round(base+(now-start)*.5));
 display(ms);if(ms>=last)pause();else request=requestAnimationFrame(tick);
}
get("play").onclick=()=>{
 if(playing){pause();return}
 playing=true;get("play").textContent="Pause";
 base=+slider.value>=last?first:+slider.value;start=performance.now();request=requestAnimationFrame(tick);
};
get("jump").onclick=()=>{display(runs[0].frames.at(-1)[0]);pause()};
slider.oninput=()=>{pause();display(+slider.value)};
display(last);
</script></body></html>"""
