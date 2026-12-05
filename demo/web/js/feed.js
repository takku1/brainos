"use strict";
// Developmental event stream and timeline.
// ---------------- Event Stream & Timeline ----------------
function humanize(r){const k=r.kind||"";
  if(k==="promoted")return `${(r.net||"").toUpperCase()} checkpoint promoted Δ+${(+r.before-(+r.after)).toFixed(4)}`;
  if(k==="held")return `${(r.net||"").toUpperCase()} candidate rejected`;
  if(k==="edge-promoted")return `${r.edge} gate passed`;
  if(k==="edge-dormant")return `${r.edge} dormant (${r.verdict||"gate failed"})`;
  if(k==="edge-retired")return `${r.edge} RETIRED after ${r.streak} dormant verdicts`;
  if(k==="slot-skipped-budget")return `${(r.net||"").toUpperCase()} slot skipped (budget)`;
  if(k==="edge-divergent"||k==="slot-divergent")return `${r.edge||r.net} DIVERGED (rolled back)`;
  if(k==="organism-regulation")return `SELF-REG [${r.condition}] ${r.action}: ${r.detail}`;
  if(k.startsWith("operator-devop-"))return `devop: ${k.slice(15)} ${r.node||r.campaign||""}`;
  if(k.startsWith("operator-")&&k!=="operator-sunlight")return `operator: ${k.slice(9)}`;
  if(["cell-dormant","cell-woken","cell-retired","cell-added","cell-removed"].includes(k))return `${k} ${(r.cell||r.net||"").toUpperCase()}`;
  return null;}
function renderFeed(s){const f=$("feed"),decOnly=$("bDec")&&$("bDec").checked,items=[];
  const run=s.run&&s.run.id||"legacy";
  if(S.feedRun!==run){S.feedRun=run;S.feedSeen.clear();f.innerHTML="";}
  function unseen(key){if(S.feedSeen.has(key))return false;S.feedSeen.add(key);while(S.feedSeen.size>1024)S.feedSeen.delete(S.feedSeen.values().next().value);return true;}
  s={...s,edges:decOnly?[]:s.edges.filter(e=>e.delta>0&&unseen(`edge:${s.cycle}:${e.id}`))};
  if(!decOnly)s.edges.forEach(e=>{if(e.delta>0)items.push({t:"",op:false,cons:e.source+"→"+e.target,txt:`${e.source.toUpperCase()} → ${e.target.toUpperCase()} · ${fmt(e.delta)} msgs`});});
  s.events.forEach(r=>{const h=humanize(r),key=r.seq!=null?`event:${r.seq}`:`event:${JSON.stringify(r)}`;if(h&&unseen(key))items.push({t:"c"+(r.cycle??"?"),op:(r.kind||"").startsWith("operator-"),txt:esc(h)});});
  items.reverse().slice(0,30).forEach(it=>{const li=document.createElement("li");if(it.op)li.className="op";li.innerHTML=`<span class="t">${it.t}</span>${it.txt}`;f.prepend(li);});
  while(f.children.length>100)f.lastChild.remove();}

const tl=$("timeline"),tlx=tl.getContext("2d");
function rngAB([a,b]){if(!isFinite(a)||!isFinite(b))return "–";const f=v=>v>=1000?(v/1000).toFixed(1)+"k":(+v).toFixed(3);return f(a)+"…"+f(b);}
function drawTimeline(){const s=S.snap;if(!s||!s.history.length)return;
  const r=tl.getBoundingClientRect();tl.width=(r.width||700)*devicePixelRatio;tl.height=176*devicePixelRatio;
  tlx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);tlx.clearRect(0,0,r.width||700,176);
  const H=s.history,pad=6,W=r.width||700,n1=Math.max(1,H.length-1);
  const lanes=[{label:"mse",series:[[h=>h.avg_mse,C.teal]]},{label:"edges+promoted",series:[[h=>h.active,C.lav],[h=>h.promoted_n||0,C.amber]]},{label:"msgs+trained",series:[[h=>h.deliveries,C.mint],[h=>h.trained_n||0,C.amber]]}];
  if(H.some(h=>h.intent_avail!=null))lanes.push({label:"availability (intent)",series:[[h=>h.intent_avail,"#ffffff"]]});
  const lh=(176-6)/lanes.length;
  lanes.forEach((L,li)=>{const y0=4+li*lh,vals=[];L.series.forEach(([fn])=>H.forEach(h=>{const v=fn(h);if(isFinite(v))vals.push(v);}));
    const lo=Math.min(...vals,0),hi=Math.max(...vals,1e-9),X=i=>pad+(W-2*pad)*i/n1,Y=v=>y0+lh-6-(lh-14)*(v-lo)/Math.max(1e-9,hi-lo);
    L.series.forEach(([fn,col],fi)=>{tlx.strokeStyle=col;tlx.lineWidth=1.5;tlx.setLineDash(fi?[3,3]:[]);tlx.beginPath();let started=false;H.forEach((h,i)=>{const v=fn(h);if(!isFinite(v))return;const x=X(i),y=Y(v);if(!started){tlx.moveTo(x,y);started=true;}else tlx.lineTo(x,y);});tlx.stroke();tlx.setLineDash([]);});
    tlx.fillStyle=C.muted;tlx.font="10px sans-serif";tlx.fillText(L.label+" ["+rngAB([lo,hi])+"]",8,y0+11);});
  tlx.fillStyle=C.muted;tlx.fillText("cyc "+H[0].cycle+"–"+H[H.length-1].cycle+" · n="+H.length,8,172);}

