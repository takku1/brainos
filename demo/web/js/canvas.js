"use strict";
// Forest / circuit / cell canvas drawing and picking.
function drawGrid(W,H){ctx.strokeStyle="#263647";ctx.lineWidth=0.5;ctx.globalAlpha=0.35;ctx.beginPath();for(let x=0;x<W;x+=24){ctx.moveTo(x,0);ctx.lineTo(x,H);}for(let y=0;y<H;y+=20){ctx.moveTo(0,y);ctx.lineTo(W,y);}ctx.stroke();ctx.globalAlpha=1;}
function tickLayout(){
  const s=S.snap;if(!s)return;const W=cv.getBoundingClientRect().width||800,H=340,ids=s.nets.map(n=>n.id);
  for(let i=0;i<ids.length;i++)for(let j=i+1;j<ids.length;j++){const a=S.pos[ids[i]],b=S.pos[ids[j]];if(!a||!b)continue;let dx=a.x-b.x,dy=a.y-b.y,d=Math.hypot(dx,dy)||1;const f=Math.min(4,700/(d*d));S.vel[ids[i]].x+=dx/d*f;S.vel[ids[i]].y+=dy/d*f;S.vel[ids[j]].x-=dx/d*f;S.vel[ids[j]].y-=dy/d*f;}
  s.edges.filter(e=>e.state==="active").forEach(e=>{const a=S.pos[e.source],b=S.pos[e.target];if(!a||!b)return;const rest=135;let dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1;const f=(d-rest)*0.004;S.vel[e.source].x+=dx/d*f*9;S.vel[e.source].y+=dy/d*f*9;S.vel[e.target].x-=dx/d*f*9;S.vel[e.target].y-=dy/d*f*9;});
  ids.forEach(id=>{const p=S.pos[id],v=S.vel[id];if(!p||!v)return;v.x+=(W/2-p.x)*0.002;v.y+=(H/2-p.y)*0.002;v.x*=0.85;v.y*=0.85;p.x=Math.max(40,Math.min(W-40,p.x+v.x));p.y=Math.max(36,Math.min(H-36,p.y+v.y));});
}
function drawArrow(x1,y1,x2,y2,r2,col,lw,alpha){
  const dx=x2-x1,dy=y2-y1,d=Math.hypot(dx,dy)||1,ux=dx/d,uy=dy/d;
  const ex=x2-ux*(r2+4),ey=y2-uy*(r2+4);
  ctx.save();ctx.strokeStyle=col;ctx.fillStyle=col;ctx.globalAlpha=alpha;ctx.lineWidth=lw;
  ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(ex,ey);ctx.stroke();
  const hl=7;ctx.beginPath();ctx.moveTo(ex,ey);ctx.lineTo(ex-hl*ux+4*uy,ey-hl*uy-4*ux);ctx.lineTo(ex-hl*ux-4*uy,ey-hl*uy+4*ux);ctx.closePath();ctx.fill();ctx.restore();
}

function drawForest(W,H,s){
  ensureNodes(s);S.pos=S.populationPos;
  const dv=s.devops||{};
  // Lineage & Lifecycle tree layout
  const layout=populationColumns(s),cols=layout.columns;
  const maxD=Math.max(0,...Object.keys(cols).map(Number));
  Object.entries(cols).forEach(([d,arr])=>{
    const x=maxD===0?(W-160)/2:60+Math.max(100,W-240)*(Number(d)/maxD);
    arr.forEach((n,idx)=>{const y=45+(H-90)*((idx+0.5)/arr.length);S.pos[n.id]={x,y};});
  });
  // Lineage edges
  s.nets.forEach(n=>{
    const c=S.pos[n.id],p=S.pos[layout.parents[n.id]];if(!p)return;
    ctx.save();if(n.parent!==layout.parents[n.id])ctx.setLineDash([3,4]);
    drawArrow(p.x,p.y,c.x,c.y,18,C.teal,1.6,0.75);ctx.restore();
  });
  s.nets.forEach(n=>{
    const p=S.pos[n.id],col=specColor(n.gains),r=16;
    ctx.fillStyle=col;ctx.globalAlpha=0.2;ctx.beginPath();ctx.arc(p.x,p.y,r,0,7);ctx.fill();ctx.globalAlpha=1;
    ctx.strokeStyle=col;ctx.lineWidth=S.sel===n.id?2.5:1.3;ctx.beginPath();ctx.arc(p.x,p.y,r,0,7);ctx.stroke();
    ctx.fillStyle=C.hi;ctx.font="10px sans-serif";ctx.textAlign="center";
    ctx.fillText(n.id.toUpperCase(),p.x,p.y+3);
    ctx.fillStyle=C.muted;ctx.font="9px sans-serif";
    ctx.fillText(n.lineage_reason?n.lineage_reason.split(":")[0]:("c"+(n.born??0)+" · "+n.params+"p"),p.x,p.y+r+12);
  });
  // Dormant & Retired columns on right
  const susp=dv.suspended||[],ret=dv.retired||[];
  ctx.fillStyle=C.muted;ctx.font="10px sans-serif";ctx.textAlign="left";
  ctx.fillText("DORMANT ("+susp.length+")",W-150,24);
  susp.forEach((id,i)=>{const x=W-110,y=46+i*38;ctx.save();ctx.setLineDash([3,3]);ctx.strokeStyle=C.amber;ctx.beginPath();ctx.arc(x,y,13,0,7);ctx.stroke();ctx.restore();ctx.fillStyle=C.amber;ctx.fillText(String(id).toUpperCase(),x+18,y+4);});
  ctx.fillStyle=C.muted;ctx.fillText("RETIRED ("+ret.length+")",W-150,H-70);
  ret.slice(0,4).forEach((id,i)=>{ctx.fillStyle="#5f7185";ctx.fillText(String(id).toUpperCase(),W-150+(i%2)*60,H-50+Math.floor(i/2)*16);});
}

function drawCircuit(W,H,s){
  ensureNodes(s);S.pos=S.circuitPos;S.vel=S.circuitVel;
  tickLayout();
  if(!s.edges.some(e=>e.state==="active")){ctx.fillStyle=C.muted;ctx.font="11px sans-serif";ctx.fillText("No active communication edges in this frame",16,22);}
  const vis=new Set();
  if(S.sel){vis.add(S.sel);s.edges.forEach(e=>{if(e.source===S.sel)vis.add(e.target);if(e.target===S.sel)vis.add(e.source);});}
  else s.nets.forEach(n=>vis.add(n.id));
  const maxC=Math.max(...s.edges.map(e=>e.contrib||0),1e-9);
  s.edges.forEach(e=>{
    delete e._x1;delete e._y1;delete e._x2;delete e._y2;
    if(!vis.has(e.source)||!vis.has(e.target))return;
    const a=S.pos[e.source],b=S.pos[e.target];if(!a||!b)return;
    e._x1=a.x;e._y1=a.y;e._x2=b.x;e._y2=b.y;
    if(e.state!=="active"){
      ctx.save();ctx.setLineDash([3,4]);ctx.strokeStyle="#526477";ctx.globalAlpha=0.45;ctx.lineWidth=1;
      ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();ctx.restore();return;
    }
    const d=e.removal_delta;
    const col=d==null?C.lav:(d>1e-6?C.mint:C.amber);
    const lw=1.2+2.6*((e.contrib||0)/maxC);
    drawArrow(a.x,a.y,b.x,b.y,17,col,lw,0.85);
    if(e.joint){const dx=b.x-a.x,dy=b.y-a.y,L=Math.hypot(dx,dy)||1,nx=-dy/L*4,ny=dx/L*4;ctx.save();ctx.strokeStyle=col;ctx.globalAlpha=0.55;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(a.x+nx,a.y+ny);ctx.lineTo(b.x+nx,b.y+ny);ctx.stroke();ctx.restore();}
  });
  const emap={};s.edges.forEach(e=>emap[e.id]=e);
  S.parts=S.parts.filter(p=>p.t<1.1);
  S.parts.forEach(p=>{p.t+=0.015;if(p.t<0)return;const e=emap[p.e];if(!e||e._x1==null||!vis.has(e.source)||!vis.has(e.target))return;
    const x=e._x1+(e._x2-e._x1)*p.t,y=e._y1+(e._y2-e._y1)*p.t;ctx.fillStyle=C.mint;ctx.beginPath();ctx.arc(x,y,2.5,0,7);ctx.fill();});
  const medG=((s.runtime&&s.runtime.medium&&s.runtime.medium.gains)||{});
  const maxL=Math.max(...s.nets.map(n=>Math.abs(n.lift||0)),1e-9);
  s.nets.forEach(n=>{
    if(!vis.has(n.id))return;const p=S.pos[n.id];if(!p)return;
    const col=specColor(n.gains);
    const r=12+10*(n.intent_contrib==null?(n.size_norm||0.3):n.intent_contrib),pu=S.pulse[n.id]||0;S.pulse[n.id]=pu*0.94;
    ctx.save();ctx.setLineDash([4,3]);ctx.strokeStyle=col;ctx.globalAlpha=0.35+0.4*(n.flops_share||0)*5;ctx.lineWidth=1+5*(n.flops_share||0);
    ctx.beginPath();ctx.arc(p.x,p.y,r+6,0,7);ctx.stroke();ctx.restore();
    ctx.fillStyle=col;ctx.globalAlpha=0.14+0.12*pu;ctx.beginPath();ctx.arc(p.x,p.y,r,0,7);ctx.fill();ctx.globalAlpha=1;
    ctx.strokeStyle=S.sel===n.id?C.mint:col;ctx.lineWidth=S.sel===n.id?2.5:1.2;ctx.beginPath();ctx.arc(p.x,p.y,r,0,7);ctx.stroke();
    if((n.lift||0)>0.02*maxL){ctx.save();ctx.strokeStyle=C.mint;ctx.globalAlpha=0.65*(n.lift/maxL);ctx.lineWidth=2;ctx.beginPath();ctx.arc(p.x,p.y,r+3.5,0,7);ctx.stroke();ctx.restore();}
    if(n.status==="starving"){ctx.save();ctx.setLineDash([2,3]);ctx.strokeStyle=C.amber;ctx.lineWidth=2;ctx.beginPath();ctx.arc(p.x,p.y,r+11,0,7);ctx.stroke();ctx.restore();}
    else if(n.status==="skipped-budget"){ctx.save();ctx.setLineDash([2,4]);ctx.strokeStyle=C.muted;ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(p.x,p.y,r+11,0,7);ctx.stroke();ctx.restore();}
    if(pu>0.05){ctx.globalAlpha=pu*0.7;ctx.fillStyle="#fff";ctx.beginPath();ctx.arc(p.x,p.y,r*0.45,0,7);ctx.fill();ctx.globalAlpha=1;}
    (n.gains||[]).forEach((g,k)=>{const a=-Math.PI/2+k*Math.PI/2,dx=Math.cos(a)*r*0.45,dy=Math.sin(a)*r*0.45;ctx.fillStyle=col;ctx.globalAlpha=0.35+0.65*g;ctx.beginPath();ctx.arc(p.x+dx,p.y+dy,2+g*1.8,0,7);ctx.fill();ctx.globalAlpha=1;});
    ctx.fillStyle=C.hi;ctx.font="10px sans-serif";ctx.textAlign="center";ctx.fillText(n.id.toUpperCase(),p.x,p.y+r+14);
    const g=medG[n.id];
    if(g!=null){ctx.fillStyle=C.muted;ctx.font="9px sans-serif";ctx.fillText("g="+g.toFixed(2),p.x,p.y+r+24);}
  });ctx.textAlign="left";
}

function drawTopology(W,H,d,sm){
  const graph=d.network,nodes=graph.nodes||[],links=graph.links||[];
  const maxDepth=Math.max(1,...nodes.map(n=>n.depth)),groups=new Map(),layout=new Map();
  for(const n of nodes){if(!groups.has(n.depth))groups.set(n.depth,[]);groups.get(n.depth).push(n);}
  for(const n of nodes){
    const peers=groups.get(n.depth),lane=peers.indexOf(n),height=(H-110)/peers.length;
    const values=sm.activations?.[n.id]||n.values||[],count=values.length;
    const indices=Array.from({length:Math.min(12,count)},(_,k)=>Math.round(k*(count-1)/(Math.min(12,count)-1||1)));
    const x=45+(W-95)*n.depth/maxDepth,top=70+lane*height;
    layout.set(n.id,{x,top,values,points:indices.map((index,k)=>({index,x,y:top+18+(height-42)*(indices.length===1?.5:k/(indices.length-1))}))});
  }
  ctx.save();
  for(const edge of links){
    const a=layout.get(edge.source),b=layout.get(edge.target);if(!a||!b)continue;
    const mx=(edge.weights||[]).reduce((max,row)=>row.reduce((m,w)=>Math.max(m,Math.abs(w)),max),1e-9);
    for(const to of b.points)for(const from of a.points){
      if(edge.diagonal!=null&&from.index!==to.index)continue;
      const w=edge.diagonal??edge.weights?.[to.index]?.[from.index]??0;
      ctx.strokeStyle=edge.kind==="skip"?C.amber:(w>=0?C.teal:C.lav);
      ctx.globalAlpha=edge.kind==="skip"?.7:.12+.45*Math.min(1,Math.abs(w)/mx);
      ctx.lineWidth=edge.kind==="skip"?1.3:.6;ctx.setLineDash(edge.kind==="skip"?[4,3]:[]);
      ctx.beginPath();ctx.moveTo(from.x,from.y);
      if(edge.kind==="skip")ctx.quadraticCurveTo((from.x+to.x)/2,Math.min(from.y,to.y)-22,to.x,to.y);
      else ctx.lineTo(to.x,to.y);
      ctx.stroke();
    }
  }
  ctx.setLineDash([]);ctx.globalAlpha=1;ctx.textAlign="center";ctx.font="10px sans-serif";
  for(const n of nodes){
    const l=layout.get(n.id);ctx.fillStyle=C.txt;
    ctx.fillText(n.label,l.x,l.top-6);ctx.fillText(String(l.values.length)+" units",l.x,l.top+6);
    for(const p of l.points){
      const value=l.values[p.index]||0;ctx.fillStyle=value>=0?C.teal:C.lav;
      ctx.globalAlpha=.3+.7*Math.min(1,Math.abs(value));ctx.beginPath();ctx.arc(p.x,p.y,4,0,7);ctx.fill();
      if(n.id==="output"){ctx.globalAlpha=1;ctx.fillStyle=C.txt;ctx.fillText(Number(value).toFixed(3),p.x,p.y+18);}
    }
  }
  ctx.globalAlpha=1;ctx.textAlign="left";ctx.fillStyle=C.hi;ctx.font="12px sans-serif";
  ctx.fillText(d.id.toUpperCase()+" | "+d.params+" parameters | "+(d.architecture?.widths||[]).join(" / "),18,22);
  ctx.fillStyle=C.muted;ctx.font="10px sans-serif";
  ctx.fillText("Dotted amber: identity skip. Parallel paths share an input and sum. Up to 12 units shown per group.",18,H-14);
  ctx.restore();
}

function drawCell(W,H){
  const d=S.detail;
  if(!S.sel){ctx.fillStyle=C.muted;ctx.font="12px sans-serif";ctx.fillText("Select a cell above to inspect its TinyNet.",20,30);return;}
  if(!d){ctx.fillStyle=C.muted;ctx.font="12px sans-serif";ctx.fillText("Loading "+S.sel.toUpperCase()+" …",20,30);return;}
  const sm=d.samples[S.cellSample%d.samples.length];
  if(d.network){drawTopology(W,H,d,sm);return;}
  const xs=70,xh=W/2,xo=W-110,top=48,bot=H-32;
  ctx.fillStyle=C.hi;ctx.font="12px sans-serif";
  ctx.fillText(d.id.toUpperCase()+" · "+d.params+" params · mse "+(isFinite(d.mse)?d.mse.toFixed(4):"–"),18,22);
  ctx.font="10px sans-serif";
  sm.x.forEach((v,k)=>{const y=top+(bot-top)*k/3;ctx.fillStyle=C.blue;ctx.globalAlpha=0.4+0.6*d.gains[k];ctx.beginPath();ctx.arc(xs,y,9,0,7);ctx.fill();ctx.globalAlpha=1;ctx.fillStyle=C.txt;ctx.fillText("x"+k+" "+v.toFixed(2)+" (g "+d.gains[k].toFixed(2)+")",xs+14,y+3);});
  d.w1.forEach((row,j)=>{const y=top+(bot-top)*j/(d.w1.length-1||1),a=sm.h[j],col=a>=0?C.teal:C.lav;ctx.fillStyle=col;ctx.globalAlpha=0.25+0.75*Math.min(1,Math.abs(a));ctx.beginPath();ctx.arc(xh,y,10,0,7);ctx.fill();ctx.globalAlpha=1;ctx.strokeStyle=col;ctx.beginPath();ctx.arc(xh,y,10,0,7);ctx.stroke();});
  ctx.fillStyle=C.amber;ctx.beginPath();ctx.arc(xo,(top+bot)/2,13,0,7);ctx.fill();
  ctx.fillStyle="#0c1420";ctx.textAlign="center";ctx.fillText(sm.y.toFixed(2),xo,(top+bot)/2+3);ctx.textAlign="left";
  const mx=Math.max(...d.w1.flat().map(Math.abs),1e-9);
  sm.x.forEach((v,k)=>{const y1=top+(bot-top)*k/3;d.w1.forEach((row,j)=>{const y2=top+(bot-top)*j/(d.w1.length-1||1),w=row[k];ctx.strokeStyle=w>=0?C.teal:C.lav;ctx.globalAlpha=0.1+0.5*Math.abs(w)/mx;ctx.lineWidth=0.5+1.5*Math.abs(w)/mx;ctx.beginPath();ctx.moveTo(xs,y1);ctx.lineTo(xh,y2);ctx.stroke();});});
  const m2=Math.max(...d.w2.map(Math.abs),1e-9);
  d.w2.forEach((w,j)=>{const y2=top+(bot-top)*j/(d.w1.length-1||1);ctx.strokeStyle=w>=0?C.teal:C.lav;ctx.globalAlpha=0.15+0.6*Math.abs(w)/m2;ctx.lineWidth=0.5+2*Math.abs(w)/m2;ctx.beginPath();ctx.moveTo(xh,y2);ctx.lineTo(xo,(top+bot)/2);ctx.stroke();});
  ctx.globalAlpha=1;
}

function draw(){
  if(typeof requestAnimationFrame==="function")requestAnimationFrame(draw);
  const s=S.snap;if(!s||!["forest","circuit","cell"].includes(S.view))return;
  if(S.view==="forest"&&S.forestMode==="spec")return;
  sizeCanvas();const W=cv.getBoundingClientRect().width||800,H=graphHeight();
  ctx.clearRect(0,0,W,H);drawGrid(W,H);
  if(S.view==="forest")drawForest(W,H,s);
  else if(S.view==="circuit")drawCircuit(W,H,s);
  else if(S.view==="cell")drawCell(W,H);
}
if(typeof requestAnimationFrame==="function")requestAnimationFrame(draw);

cv.addEventListener("click",ev=>{
  const s=S.snap;if(!s)return;
  const r=cv.getBoundingClientRect(),mx=ev.clientX-r.left,my=ev.clientY-r.top;
  let best=null,bd=26;
  s.nets.forEach(n=>{const p=S.pos[n.id];if(!p)return;const d=Math.hypot(p.x-mx,p.y-my);if(d<bd){bd=d;best=n.id;}});
  if(best){S.sel=best;S.selEdge=null;S.selProp=null;fetchDetail(best);fetchHistory(best);setViewChrome();renderActiveTab();renderInspector();return;}
  if(S.view==="circuit"){
    let be=null,bed=9;
    s.edges.forEach(e=>{if(e._x1==null)return;const dx=e._x2-e._x1,dy=e._y2-e._y1,L2=dx*dx+dy*dy||1;let t=((mx-e._x1)*dx+(my-e._y1)*dy)/L2;t=Math.max(0,Math.min(1,t));const d=Math.hypot(mx-(e._x1+dx*t),my-(e._y1+dy*t));if(d<bed){bed=d;be=e.id;}});
    S.selEdge=be;if(be){S.sel=null;S.selProp=null;fetchHistory(be);}renderInspector();
  }
});

