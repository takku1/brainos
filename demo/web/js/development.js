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
  return tbl(["window","kept","stage / waiting reason","tried (op · target · result)","spawned","retired","flops"],
    ws.map(w=>[
      [w.window],
      [w.kept?tag(w.kept.join(" "),"ok"):(w.refused?tag("refused","warn"):"none"),""],
      [esc(w.stage||"unreported")+(w.refused?`<br>${esc(w.refused)}`:"")],
      [(w.tried||[]).map(t=>`${esc(t[0])} ${esc(t[1])} → ${t[2]===true?"<b style='color:var(--mint)'>kept</b>":t[2]===false?"rejected":esc(t[2])}`).join("<br>")||"–"],
      [esc((w.spawned||[]).join(", "))||"–"],
      [esc((w.retired||[]).join(", "))||"–"],
      [fmt(w.flops)]]));
}

function developmentDecision(d){
  const decision=d.decision||{},needs=decision.needs||[],observations=d.needs||[];
  const last=(d.windows||[]).slice(-1)[0]||{};
  const loss=value=>value==null||!Number.isFinite(+value)?"not measured":(+value).toFixed(4);
  let html="<h3>NEEDS AND COMPARATIVE OUTCOMES</h3>";
  if(last.refused)html+=`<p class="note">${esc(last.stage||"unreported stage")}: ${esc(last.refused)}. An incomplete evaluation does not establish absence of useful opportunities.</p>`;
  if(observations.length)html+=tbl(["observed need","context","state","waiting reason"],observations.slice(-8).reverse().map(n=>[
    [esc(n.target)],[esc(n.context)],[esc(n.status)],[esc(n.reason||"not blocked")]]));
  if(needs.length)html+=needs.slice(0,12).map(n=>`<p class="note"><b>${esc(n.kind)} · ${esc(n.target)}</b><br>Competing explanations: ${(n.hypotheses||[]).map(h=>`${esc(h.id)} (${esc(h.status)})`).join(", ")||"unknown"}</p>`).join("");
  const opportunities=decision.opportunities||[];
  const diagnosis=decision.diagnosis;
  if(diagnosis)html+=`<p class="note">Diagnostic scope: ${esc(diagnosis.kind||"none")} ${esc((diagnosis.targets||[]).join(", "))} · ${esc(diagnosis.status)}. Other conditions remain unmeasured in this window.</p>`;
  if(opportunities.length)html+=tbl(["opportunity","target","state / reason","control loss","candidate loss","attempted FLOPs","lifetime net value"],opportunities.slice(-16).map(o=>{
    const result=o.outcome||{};
    return [[esc(o.operation)],[esc(o.target)],[esc(o.status)+(o.reason?`<br>${esc(o.reason)}`:"")],
      [loss(result.control_loss)],[loss(result.candidate_loss)],
      [result.compute_flops==null?"not measured":fmt(result.compute_flops)],
      [o.net_value==null?"unknown":esc(o.net_value)]];
  }));
  if(!observations.length&&!needs.length&&!opportunities.length)html+=`<p class="note">${last.refused?"Diagnosis incomplete; developmental need remains unmeasured.":"No committed need or opportunity records are available for this window."}</p>`;
  return html;
}

function developmentComparison(d){
  const decision=d.decision||{},c=decision.comparison;
  if(!c)return "";
  const loss=v=>v==null?"unknown":Number(v).toFixed(4);
  const arms=(decision.opportunities||[]).filter(o=>o.ceiling_flops!=null);
  const confirmation=c.confirmation;
  return `<h3>MATCHED DEVELOPMENTAL ALTERNATIVES</h3>
    <p class="note">Same acquisition ceiling: ${esc(c.ceiling_flops)} native compute units per arm. Actual expenditure can differ. Screening selects a candidate; an independent probe confirms improvement. Cost conversion and horizon are declared policy assumptions.</p>`+
    tbl(["alternative","state / reason","actual / ceiling","screen loss","projected execution","maintenance","promotion"],arms.map(o=>[
      [esc(o.operation)],[esc(o.status)+" "+esc(o.reason||"")],
      [esc(o.actual_flops)+" / "+esc(o.ceiling_flops)],[loss(o.selection_loss)],
      [esc(o.cost_future?.execution_flops??"unknown")],
      [esc(o.cost_future?.maintenance_units??"unknown")],
      [esc(o.cost_future?.promotion_flops??"unknown")]]))+
    `<p class="note">Selected: ${esc(c.selected??"none")}. ${confirmation?`Confirmation: control ${loss(confirmation.control_loss)}, candidate ${loss(confirmation.candidate_loss)}; ${confirmation.accepted?"accepted":"continuation retained"}; cost penalty ${loss(confirmation.cost_penalty)}.`:esc(c.reason||"Confirmation unavailable.")}</p>`;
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
  const last=(d.windows||[]).slice(-1)[0]||{};
  const pressures=(d.pressures||[]).map(p=>tag(p[0]+" · "+p[1],p[0]==="interference"||p[0]==="saturation"?"warn":"")).join(" ")||`<span class="note" style="margin:0">${last.refused?"diagnosis incomplete":"none above threshold"}</span>`;
  el.innerHTML=`<h2>MEASURED DEVELOPMENT <span class="note" style="margin:0">src ForestDevelopment · general DevelopmentLoop over the live forest</span></h2>
  <div class="kv"><span>cadence · cell cap</span><b>every ${d.every} cycles · ≤ ${d.max_cells} cells</b></div>
  <div class="kv"><span>compute charged (development)</span><b>${fmt(d.flops_charged)}</b></div>
  <div class="kv"><span>overrun not funded</span><b style="color:${d.flops_unfunded?C.amber:C.mint}">${fmt(d.flops_unfunded)}</b></div>
  <div class="kv"><span>diagnostic observations last window</span><b>${pressures}</b></div>
  <p class="note">Core diagnosis proposes competing explanations and bounded interventions. Trials compare held-out loss with a trained continuation and record attempted work. Loss improvement alone does not establish full-cost lifetime value. Promotion uses the existing governed structure owner.</p>
  <div class="devgrid">
    <div style="grid-column:1/-1">${developmentDecision(d)}${developmentComparison(d)}</div>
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
