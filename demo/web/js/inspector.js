"use strict";
// Persistent context inspector.
// ---------------- Persistent Context Inspector ----------------
async function fetchHistory(id){try{const r=await fetch("/api/history/"+encodeURIComponent(id));const h=await r.json();if(S.sel===id||S.selEdge===id){S.hist={id,items:h};renderInspector();}}catch(e){S.hist=null;}}
async function fetchDetail(id){try{const r=await fetch("/api/net/"+id);S.detail=await r.json();}catch(e){S.detail=null;}renderInspector();if(S.view==="cell")renderCellPanel();}
function histHtml(id){if(!S.hist||S.hist.id!==id||!S.hist.items.length)return `<p class="note">no journaled history yet for this entity.</p>`;return `<ul style="list-style:none;font-size:11px;max-height:140px;overflow:auto">`+S.hist.items.slice(-12).map(r=>{const h=humanize(r);return h?`<li><span style="color:var(--muted)">c${r.cycle??"?"}</span> ${h}</li>`:"";}).join("")+`</ul>`;}

function renderInspector(){
  const s=S.snap,el=$("insp");if(!s){el.innerHTML="";return;}
  if(S.selProp){
    const p=S.selProp;
    el.innerHTML=`<h2>PROPOSAL / INTENTION</h2>
    <div class="kv"><span>action</span><b>${esc(p.action)}</b></div>
    <div class="kv"><span>originator</span><b>${esc(p.originator)}</b></div>
    <div class="kv"><span>status</span><b>${esc(p.status)}</b></div>
    <div class="kv"><span>trigger</span><b>${esc(p.trigger)}</b></div>
    <div class="kv"><span>intended outcome</span><b>${esc(p.intended_outcome)}</b></div>
    <div class="kv"><span>cost / benefit</span><b>${p.cost!=null?fmt(p.cost):"unknown"} / ${esc(p.benefit??"unknown")}</b></div>
    <div class="kv"><span>uncertainty</span><b>${esc(p.uncertainty??"unknown")}</b></div>
    <p class="note"><b>Reason:</b> ${esc(p.reason)}</p>`;return;
  }
  if(S.selEdge){
    const e=s.edges.find(x=>x.id===S.selEdge);if(!e){el.innerHTML="";return;}
    const ev=e.evidence||{};
    el.innerHTML=`<h2>EDGE ${esc(e.source.toUpperCase())} → ${esc(e.target.toUpperCase())}</h2>
    <div class="kv"><span>state · born</span><b>${esc(e.state)} · c${e.born??0}</b></div>
    <div class="kv"><span>removal Δ MSE</span><b>${e.removal_delta==null?"not measured":(e.removal_delta>=0?"+":"")+e.removal_delta.toFixed(5)}</b></div>
    <div class="kv"><span>Δ per Mflop</span><b>${e.delta_per_mflop==null?"–":e.delta_per_mflop.toExponential(2)}</b></div>
    <div class="kv"><span>deliveries · cost</span><b>${fmt(e.sends)} (+${fmt(e.delta)}) · ${fmt(e.flops)}</b></div>
    <div class="kv"><span>weight w · streak · divs</span><b>${e.w.toFixed(4)} · ${e.streak||0}/3 · ${e.divs||0}</b></div>
    <h3>Promotion Evidence (1B-R)</h3>
    <div class="kv"><span>true / shuffled / base</span><b>${ev.true!=null?ev.true.toFixed(4):"–"} / ${ev.shuffled!=null?ev.shuffled.toFixed(4):"–"} / ${ev.baseline!=null?ev.baseline.toFixed(4):"–"}</b></div>
    <h3>Entity History</h3>${histHtml(e.id)}`;return;
  }
  if(S.sel){
    const n=s.nets.find(x=>x.id===S.sel);if(!n){el.innerHTML="";return;}
    const op=n.operational||{},cr=n.cell_runtime||{};
    el.innerHTML=`<h2>CELL ${esc(n.id.toUpperCase())}</h2>
    <div class="kv"><span>status · MSE</span><b>${esc(n.status)} · ${n.mse!=null?n.mse.toFixed(4):"not measured"}</b></div>
    <div class="kv"><span>objective</span><b>${esc(op.objective||"–")}</b></div>
    <div class="kv"><span>action now</span><b>${esc((op.action&&op.action.description)||"–")}</b></div>
    <div class="kv"><span>contribution</span><b>${esc((op.contribution&&op.contribution.detail)||"not measured")}</b></div>
    <div class="kv"><span>lift · Thompson ρ</span><b>${(n.lift||0)>=0?"+":""}${(n.lift||0).toFixed(4)} · ${n.rho!=null?n.rho.toExponential(2):"–"}</b></div>
    <div class="kv"><span>runtime ticks · gain · drops</span><b>${cr.ticks??"–"} · ${cr.gain!=null?cr.gain.toFixed(2):"–"} · ${cr.dropped??0}</b></div>
    <div class="kv"><span>slots · skips · idle</span><b>${n.slots} · ${n.skips} · ${n.idle_cycles}c</b></div>
    <h3>Learned Input Mask</h3><div class="bars">${n.gains.map((g,k)=>`<div><span style="width:24px">x${k}</span><div class="bar" style="width:${(g*90)|0}px"></div><span>${g.toFixed(2)}</span></div>`).join("")}</div>
    <h3>Entity History</h3>${histHtml(n.id)}`;return;
  }
  const rt=s.runtime||{},caps=s.capabilities||[];
  el.innerHTML=`<h2>ORGANISM OVERVIEW</h2>
  <div class="kv"><span>cells · active edges</span><b>${s.nets.length} · ${s.metrics.active_edges}</b></div>
  <div class="kv"><span>runtime ticks · heap</span><b>${rt.scheduler_ticks_total??0} · ${rt.scheduler_heap_depth??0}</b></div>
  <div class="kv"><span>diversity · HHI</span><b>${s.metrics.diversity.toFixed(4)} · ${s.metrics.concentration.toFixed(3)}</b></div>
  <h3>Cross-Cutting Capabilities</h3>
  ${caps.map(c=>`<div class="kv"><span>${esc(c.kind)}: ${esc(c.name)}</span><b>${c.available?"avail":"locked"}</b></div>`).join("")}
  <h3>Not Wired Into Live Loop</h3>
  <p class="note">${esc((s.not_implemented||[]).join(" · "))}</p>`;
}

