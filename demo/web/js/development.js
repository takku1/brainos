"use strict";
// DEVELOPMENT view: how the organism decides its own structure
// (src ForestDevelopment), plus the research-exchange panel shown
// under SCIENCE. Read-only renderers over the live snapshot.

function campaignsOf(s){return [...new Set(s.schedule||[])];}

function ownershipMatrix(s){
  const owners=(s.routing&&s.routing.owners)||{};
  const comp=(s.science&&s.science.competence)||{};
  const cells=(s.nets||[]).map(n=>n.id);
  const camps=campaignsOf(s);
  if(!cells.length||!camps.length)return `<p class="note">no campaigns or cells yet.</p>`;
  const head=`<tr><th>campaign</th>${cells.map(c=>`<th><a href="#" data-cell="${esc(c)}">${esc(c.toUpperCase())}</a></th>`).join("")}</tr>`;
  const rows=camps.map(k=>{
    const own=new Set(owners[k]||[]);
    const errs=cells.map(c=>(comp[c]||{})[k]).filter(v=>v!=null&&isFinite(v));
    const best=errs.length?Math.min(...errs):null;
    return `<tr><td>${esc(k)}${s.regime===k?` ${tag("now","")}`:""}</td>`+cells.map(c=>{
      const v=(comp[c]||{})[k];const isBest=best!=null&&v===best;
      return `<td><span class="own${own.has(c)?" on":""}" title="${own.has(c)?"owner":"not an owner"} · held-probe MSE">${v==null?"–":(+v).toFixed(3)}${isBest?" ★":""}</span></td>`;
    }).join("")+`</tr>`;
  }).join("");
  return `<table>${head}${rows}</table><p class="note">highlighted = current owner (trains on that campaign) · ★ = lowest held-probe error · from the router and the science competence block.</p>`;
}

function windowsTable(d){
  const ws=(d.windows||[]).slice().reverse();
  if(!ws.length)return `<p class="note">no development window has run yet (every ${d.every} cycles).</p>`;
  return tbl(["window","kept","tried (op · target · result)","spawned","retired","flops"],
    ws.map(w=>[
      [w.window],
      [w.kept?tag(w.kept.join(" "),"ok"):(w.refused?tag("refused","warn"):"none"),""],
      [(w.tried||[]).map(t=>`${esc(t[0])} ${esc(t[1])} → ${t[2]===true?"<b style='color:var(--mint)'>kept</b>":t[2]===false?"rejected":esc(t[2])}`).join("<br>")||"–"],
      [esc((w.spawned||[]).join(", "))||"–"],
      [esc((w.retired||[]).join(", "))||"–"],
      [fmt(w.flops)]]));
}

function lineageList(s){
  const L=(s.lineage||[]).slice(-12).reverse();
  if(!L.length)return `<p class="note">no structural births recorded.</p>`;
  return `<ul style="list-style:none;font-size:11px">`+L.map(r=>`<li>c${esc(r.born??"?")} · <b>${esc(String(r.child).toUpperCase())}</b> ← ${esc(r.parent?String(r.parent).toUpperCase():"—")} <span class="note" style="margin:0">${esc(r.reason||"")}</span></li>`).join("")+`</ul>`;
}

function renderDevelopment(){
  const s=S.snap,el=$("developmentpanel");if(!s||!el)return;
  const d=s.development;
  if(!d){
    el.innerHTML=`<h2>DEVELOPMENT</h2><p class="note">This run uses the <b>${esc(s.development_mode||"?")}</b> development arm. Measured development (src ForestDevelopment) is off; legacy DevOps operations appear in FOREST.</p>`+
      `<div class="devgrid"><div><h3>RESPONSIBILITIES</h3>${ownershipMatrix(s)}</div><div><h3>LINEAGE</h3>${lineageList(s)}</div></div>`;
    return;
  }
  const pressures=(d.pressures||[]).map(p=>tag(p[0]+" · "+p[1],p[0]==="interference"||p[0]==="saturation"?"warn":"")).join(" ")||`<span class="note" style="margin:0">none above threshold</span>`;
  el.innerHTML=`<h2>MEASURED DEVELOPMENT <span class="note" style="margin:0">src ForestDevelopment · general DevelopmentLoop over the live forest</span></h2>
  <div class="kv"><span>cadence · cell cap</span><b>every ${d.every} cycles · ≤ ${d.max_cells} cells</b></div>
  <div class="kv"><span>compute charged (development)</span><b>${fmt(d.flops_charged)}</b></div>
  <div class="kv"><span>overrun not funded</span><b style="color:${d.flops_unfunded?C.amber:C.mint}">${fmt(d.flops_unfunded)}</b></div>
  <div class="kv"><span>pressures measured last window</span><b>${pressures}</b></div>
  <p class="note">Each window mirrors the live cells, measures pressures (interference, redundancy, low value, saturation, divergence), trials the cheapest fitting operation against a budget-matched control, and keeps at most one change. Kept changes reach the forest only through the governed structure API.</p>
  <div class="devgrid">
    <div style="grid-column:1/-1"><h3>WHO OWNS WHAT</h3>${ownershipMatrix(s)}</div>
    <div style="grid-column:1/-1"><h3>WINDOWS (latest first)</h3>${windowsTable(d)}</div>
    <div><h3>LINEAGE</h3>${lineageList(s)}</div>
    <div><h3>ROUTING CHANGES</h3>${((s.routing&&s.routing.recent)||[]).slice(-8).reverse().map(r=>`<div style="font-size:11px">c${esc(r.cycle)} · ${tag(r.op,"")} ${esc(r.regime)}: ${esc((r.from||[]).join(","))} → <b>${esc((r.to||[]).join(","))}</b> <span class="note" style="margin:0">${esc(r.why||"")}</span></div>`).join("")||`<p class="note">no recent routing changes.</p>`}</div>
  </div>`;
  el.querySelectorAll("[data-cell]").forEach(a=>a.onclick=ev=>{ev.preventDefault();S.sel=a.dataset.cell;S.selEdge=null;fetchDetail(S.sel);fetchHistory(S.sel);renderInspector();});
}

// Research exchange (brainos.ecology.exchange via FrameworkServices):
// charged epistemic messages that cite their observations.
function exchangePanel(s){
  const x=s&&s.framework&&s.framework.research&&s.framework.research.exchange;
  if(!x)return "";
  const counts=Object.entries(x.messages||{}).map(([k,v])=>`${esc(k)} ${v}`).join(" · ")||"none";
  const recent=(x.recent||[]).slice(-8).reverse();
  return `<h2 style="margin-top:14px">RESEARCH EXCHANGE <span class="note" style="margin:0">charged messages citing observations</span></h2>
  <div class="kv"><span>messages by status</span><b>${counts}</b></div>
  <div class="kv"><span>charged</span><b>${fmt(x.charged)}</b></div>
  <div class="kv"><span>active</span><b>${(x.active||[]).length}</b></div>`+
  (recent.length?tbl(["cycle","key","to","obs","sources","age","status"],recent.map(r=>[
    [esc(r.cycle)],[esc(String(r.key||"").slice(0,28))],[esc(Array.isArray(r.to)?r.to.join(","):r.to)],
    [esc(Array.isArray(r.observations)?r.observations.length:r.observations)],
    [esc(Array.isArray(r.sources)?r.sources.join(","):r.sources)],
    [r.age_s==null?"–":(+r.age_s).toFixed(1)+"s"],[esc(r.status)]])):`<p class="note">no deliveries yet.</p>`);
}
RENDER.science=()=>{renderScience();const el=$("sciencepanel");if(el&&S.snap)el.insertAdjacentHTML("beforeend",exchangePanel(S.snap));};
