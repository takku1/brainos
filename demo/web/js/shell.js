"use strict";
// View questions, legends, canvas sizing, node layout.
const VIEWQ={
  overview:"Current purpose, committed work, evidence and resource scope. Missing provenance stays visible.",
  work:"Explicit intention records and activity attempts, separated from proposals and recent outcomes.",
  health:"HEALTH · Is the organism functioning sustainably? Separates external diagnostics from BrainOS self-recognition & regulatory action.",
  intent:"Goal candidates and legacy allocation diagnostics. These projections are not proof of adopted commitments or endogenous motivation.",
  development:"DEVELOPMENT · How does it decide its own structure? Measured pressures per window, budget-matched trials, kept changes, and who now owns each campaign.",
  forest:"FOREST · How is its intelligence organizing itself? Population lifecycle, lineage structure, specialization, and developmental trials.",
  circuit:"CIRCUIT · How does information flow and become useful? Directed flow, Medium signals, and measured edge economics.",
  cell:"CELL · What does an individual cognitive unit understand and do? Local worldview, internal network, competence, pressure, contribution.",
  discovery:"DISCOVERY · What distinctions has it learned to make without labels? Concepts per source, how they were formed, and an operator-side check against hidden truth.",
  science:"SCIENCE · Are its developmental mechanisms actually effective? Experimental hypothesis registry separated from live probe instruments.",
  telemetry:"TELEMETRY · Is the underlying computational machinery functioning correctly? Runtime, governance, storage, diagnostics, coverage.",
  cyber:"Simulation diagnostics: estate, scenario labels and predefined actions. This is not evidence of real incident detection or discovered domain breadth."
};
const LEGENDS={
  forest:`FOREST · node colour = learned input focus (<i style="background:var(--teal)"></i>g1 <i style="background:var(--blue)"></i>g2 <i style="background:var(--lav)"></i>balanced <i style="background:var(--amber)"></i>unfocused) · arrows = lineage (parent/need → child) · dashed ring = dormant/suspended · faded = retired`,
  circuit:`CIRCUIT · directed flow (arrow = sender → target) · edge colour = measured value (<i style="background:var(--mint)"></i>helpful Δ>0 <i style="background:var(--amber)"></i>Δ≤0 wasteful <i style="background:var(--lav)"></i>unmeasured active · grey dashed = dormant/retired) · dot = msg delivered`,
  cell:`CELL NETWORK · left = inputs (brightness = learned gain) · middle = hidden units (colour = activation sign) · right = output · lines = real weights (teal +, lavender -)`
};

const cv=$("graph"),ctx=cv.getContext("2d");
function populationColumns(snap){
  const nets=snap.nets||[],ids=new Set(nets.map(n=>n.id)),history={};
  (snap.lineage||[]).forEach(r=>history[r.child]=r.parent);
  const parents={},depth={},columns={};
  nets.forEach(n=>{let p=n.parent??history[n.id],seen=new Set([n.id]);
    while(p&&!ids.has(p)&&!seen.has(p)){seen.add(p);p=history[p];}
    parents[n.id]=p&&ids.has(p)&&!seen.has(p)?p:null;
  });
  function level(id,seen=new Set()){
    if(depth[id]!=null)return depth[id];
    if(seen.has(id))return 0;
    seen.add(id);return depth[id]=parents[id]?level(parents[id],seen)+1:0;
  }
  nets.forEach(n=>{const d=level(n.id);(columns[d]=columns[d]||[]).push(n);});
  return {parents,columns};
}
function graphHeight(){
  if(S.view!=="forest"||S.forestMode!=="lineage"||!S.snap)return 340;
  const rows=Math.max(1,...Object.values(populationColumns(S.snap).columns).map(c=>c.length));
  return Math.max(340,rows*58+90);
}
function sizeCanvas(){const h=graphHeight();cv.style.height=h+"px";const r=cv.getBoundingClientRect();
  const w=Math.round((r.width||800)*devicePixelRatio),height=Math.round(h*devicePixelRatio);
  if(cv.width!==w)cv.width=w;if(cv.height!==height)cv.height=height;
  ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);}
if(typeof addEventListener==="function")addEventListener("resize",sizeCanvas);
sizeCanvas();

function ensureNodes(snap){
  const W=cv.getBoundingClientRect().width||800,H=340;
  S.populationPos=S.populationPos||{};S.circuitPos=S.circuitPos||{};S.circuitVel=S.circuitVel||{};
  const ids=new Set((snap.nets||[]).map(n=>n.id));
  for(const map of [S.populationPos,S.circuitPos,S.circuitVel])for(const id of Object.keys(map))if(!ids.has(id))delete map[id];
  (snap.nets||[]).forEach((n,i)=>{
    if(!S.circuitPos[n.id]){
      const a=2*Math.PI*i/Math.max(1,snap.nets.length)-Math.PI/2;
      S.circuitPos[n.id]={x:W/2+150*Math.cos(a),y:H/2+95*Math.sin(a)};
      S.pulse[n.id]=0;
    }
    if(!S.circuitVel[n.id])S.circuitVel[n.id]={x:0,y:0};
    if(!S.populationPos[n.id])S.populationPos[n.id]={...S.circuitPos[n.id]};
  });
  S.pos=S.view==="circuit"?S.circuitPos:S.populationPos;S.vel=S.circuitVel;
}

