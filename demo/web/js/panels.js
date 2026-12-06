"use strict";
// Tab renderers (one per view).
// ---------------- Tab Renderers ----------------
function renderHealth(){
  const el=$("healthpanel"),s=S.snap,h=s&&s.health;
  if(!h){el.innerHTML=`<h2>HEALTH</h2>`+((s&&s.cycle>2)?`<p class="note"><b>Disconnected from HEALTH block:</b> running server (cycle ${s.cycle}) is older than this page. Restart <code>demo/observatory_server.py</code>.</p>`:`<p class="note">Waiting for first cycles (diagnosis needs telemetry).</p>`);return;}
  const reg=h.regulation||{},conds=reg.conditions||[],diag77=reg.disagreement||{};
  const sp=h.spend||{},sh=sp.share||{},per=sp.per_cycle||{},b=h.budget||{},met=h.metabolism||{};
  const chg=met.charged||{},mtr=met.metered||{},sig=h.signals||{},fh=h.functional_health||[];
  const condRows=conds.length?conds.map(c=>[
    [`<b>${esc(c.title)}</b><br><span class="note">${esc(c.evidence)}</span>`,""],
    [tag(c.severity,c.severity==="high"?"crit":c.severity==="medium"?"warn":"info"),""],
    [c.external_detected?tag("external","info"):"no",""],
    [c.organism_recognized?tag("recognized","ok"):tag("not recognized","warn"),""],
    [c.duration+"c","num"],
    [esc((c.proposed||[]).map(p=>p.op).join(", ")||"–"),""],
    [esc(c.selected||"–")+(c.developmental_needs&&c.developmental_needs.length?`<br><span class="note">Development: ${c.developmental_needs.map(n=>esc(n.target)+" / "+esc(n.context)+": "+esc(n.status)+(n.reason?" ("+esc(n.reason)+")":"")).join("<br>")}</span>`:""),""],
    [esc(c.outcome||"not measured"),""]
  ]):[[[`<i>No conditions detected in this window</i>`,""],["",""],["",""],["",""],["",""],["",""],["",""],["",""]]];
  const fhRows=fh.map(r=>[
    [esc(r.label),""],
    [tag(r.status,r.status==="crit"?"crit":r.status==="warn"?"warn":r.status==="not_measured"?"":"ok"),""],
    [esc(r.evidence),""]
  ]);
  const L=(h.learning||[]).map(g=>{const ch=g.change;const arr=ch==null?"–":(ch<-0.05?"improving ":ch>0.05?"worse ":"flat ")+(ch*100).toFixed(0)+"%";return [[esc(g.regime),""],[g.early==null?"–":g.early.toFixed(3),"num"],[g.late==null?"–":g.late.toFixed(3),"num"],[arr,"",ch==null?"":(ch<-0.05?"color:var(--teal)":ch>0.05?"color:var(--amber)":"")]];});
  const rows=[["training","cell_train","var(--teal)"],["communication","edge_total","var(--amber)"],["development","development","var(--blue)"],["measurement","measured","var(--lav)"]].map(([lab,k,c])=>`<div style="display:flex;gap:8px;align-items:center;margin:4px 0"><span style="width:110px">${lab}</span>${bar(sh[k],c)}<span style="width:140px;text-align:right">${pct(sh[k])} · ${fmt(per[k])}/c</span></div>`).join("");
  const hist=h.history||[];
  const chartW=520,chartH=90;
  let svgHist="";
  if(hist.length>=2){
    const maxV=Math.max(1,...hist.map(x=>Math.max(x.income||0,(x.train||0)+(x.comm||0)+(x.meas||0))));
    const pts=(fn)=>hist.map((x,i)=>`${(i/(hist.length-1))*chartW},${chartH-6-(fn(x)/maxV)*(chartH-12)}`).join(" ");
    svgHist=`<svg viewBox="0 0 ${chartW} ${chartH}" style="width:100%;height:95px;background:#0c1420;border:1px solid #1f3042;border-radius:4px;margin-top:6px">
      <polyline fill="none" stroke="#8498ad" stroke-dasharray="3,3" stroke-width="1" points="${pts(x=>x.income||0)}"/>
      <polyline fill="none" stroke="#5bd4bc" stroke-width="1.6" points="${pts(x=>x.train||0)}"/>
      <polyline fill="none" stroke="#e5b76c" stroke-width="1.6" points="${pts(x=>x.comm||0)}"/>
      <polyline fill="none" stroke="#b49af5" stroke-width="1.2" points="${pts(x=>x.reserves_frac*maxV)}"/>
    </svg><p class="note">Trajectory (last ${hist.length}c): dashed grey = income · teal = train · amber = comm · lavender = reserve %.</p>`;
  }
  el.innerHTML=`<h2>ORGANISM SELF-RECOGNITION vs EXTERNAL DIAGNOSTICS ${tag("LIVE","ok")}</h2>
  <p class="note">Window: ${h.window} cycles (${h.cycles&&h.cycles.length===2?h.cycles[0]+"–"+h.cycles[1]:"no cycles recorded yet"}). External telemetry vs BrainOS's own internal Regulator (doc 77).</p>
  <div style="display:flex;gap:10px;align-items:center;margin:6px 0;font-size:12px;flex-wrap:wrap">
    <label><input id="hAutoReg" type="checkbox" ${reg.auto_regulate?"checked":""}> Organism auto-regulation active</label>
    <span>effective comm share: <b>${reg.effective_comm_share==null?"unlimited":pct(reg.effective_comm_share)}</b>${reg.organism_comm_share!=null?" (organism throttled to "+pct(reg.organism_comm_share)+")":""}</span>
    <span>disagreement (doc 77): <b>${esc(diag77.diagnosis||"unmeasured")}</b>${diag77.selected?" → "+esc(diag77.selected):""}</span>
  </div>
  ${tbl(["Condition & Evidence","Severity","External","Organism","Dur","Proposed","Selected / Deferred","Outcome"],condRows)}
  <div class="grid2">
    <div class="card"><h3>Resource Metabolism (Charged vs Metered)</h3>
      ${rows}
      <div class="kv"><span>income vs training-budget burn/c</span><b>${fmt(sp.income)} in · ${fmt(sp.training_budget_per_cycle)} out</b></div>
      <div class="kv"><span>reserves · runway</span><b>${fmt(b.reserves)} / ${fmt(b.cap)} (${pct(b.fraction)}) · ${b.runway_cycles==null?"sustainable":b.runway_cycles.toFixed(0)+"c"}</b></div>
      <div class="kv"><span>charged ledger (authoritative)</span><b>${fmt(chg.training_budget_flops)} / ${fmt(chg.capacity_issued)} · ${chg.audit_balanced?"balanced ✓":"–"}</b></div>
      <div class="kv"><span>metered work (train+edge+meas)</span><b>${fmt(mtr.cell_train_total)} + ${fmt(mtr.edge_total)} + ${fmt(mtr.measured_eval_total)}</b></div>
      <div style="display:flex;gap:6px;align-items:center;font-size:11px;margin-top:6px">comm share <input id="hComm" type="number" min="0" max="1" step="0.05" value="${sp.comm_share==null?"":sp.comm_share}" style="width:65px" placeholder="none"> sci every <input id="hSci" type="number" min="1" step="1" value="${sp.science_every}" style="width:55px"> <button id="hApply">apply</button></div>
      ${svgHist}
    </div>
    <div class="card"><h3>Regulatory Condition Signals (Measured)</h3>
      <div class="kv"><span>computational pressure (burn/inc)</span><b>${sig.computational_pressure??"–"}</b></div>
      <div class="kv"><span>learning demand (stuck share)</span><b>${sig.learning_demand??"–"}</b></div>
      <div class="kv"><span>uncertainty (unmeasured cells)</span><b>${sig.uncertainty??"–"}</b></div>
      <div class="kv"><span>env instability (regime switches)</span><b>${sig.environmental_instability??"–"}</b></div>
      <div class="kv"><span>comm congestion (share / skipped)</span><b>${pct(sig.comm_congestion&&sig.comm_congestion.comm_share)} / ${fmt(sig.comm_congestion&&sig.comm_congestion.comm_skipped)}</b></div>
      <div class="kv"><span>developmental churn (+/- cells)</span><b>${sig.developmental_pressure??0}</b></div>
      <div class="kv"><span>competition (HHI / starving)</span><b>${sig.resource_competition&&sig.resource_competition.concentration_hhi!=null?sig.resource_competition.concentration_hhi.toFixed(3):"–"} / ${sig.resource_competition&&sig.resource_competition.starving_cells||0}</b></div>
      <div class="kv"><span>stability (divergences / waste)</span><b>${sig.stability&&sig.stability.divergences||0} / ${fmt(sig.stability&&sig.stability.div_waste_flops)}</b></div>
    </div>
  </div>
  <h2>FUNCTIONAL HEALTH MATRIX (10 systemic checks)</h2>
  ${tbl(["Condition","Status","Measured Evidence"],fhRows)}
  <h2>CAMPAIGN LEARNING (early vs late window MSE)</h2>
  ${L.length?tbl(["Campaign","Early","Late","Trend"],L):`<p class="note">Waiting for samples.</p>`}`;
  $("hApply").onclick=()=>{const v=$("hComm").value;ctl("economics",{comm_share:v===""?null:+v,science_every:+$("hSci").value||5});};
  $("hAutoReg").onchange=e=>ctl("auto_regulate",{on:e.target.checked});
}

function renderIntent(){
  const s=S.snap,el=$("intentpanel");if(!s){el.innerHTML="";return;}
  const iv=s.intent_view||{},I=s.intent;
  const hRows=(iv.hierarchy||[]).map(h=>[[tag(h.level,"info"),""],[`<b>${esc(h.title)}</b>`,""],[tag(h.status,h.status==="active"?"ok":"warn"),""],[esc(h.source),""]]);
  const props=iv.proposals||[];
  const graph=iv.objective_graph||{},goals=graph.nodes||[];
  const goalRows=goals.map(g=>[[esc(g.id)+" / r"+g.revision,""],[esc(g.desired),""],[esc(g.state),""],[esc((g.participants||[]).join(", ")),""],[esc(g.criteria),""],[esc(g.originator),""],[esc(JSON.stringify(g.evidence)),""]]);
  const edgeRows=(graph.relations||[]).map(r=>[[esc(r.source)+" / r"+r.source_revision,""],[esc(r.relation),""],[esc(r.target)+" / r"+r.target_revision,""],[r.current?"current":"requires reconsideration",""],[esc(r.reason),""]]);
  const objectiveHtml=goals.length?`<h2>COMMITTED OBJECTIVES</h2>${tbl(["Identity / revision","Desired outcome","State","Participants","Resolution criterion","Origin","Evidence"],goalRows)}<h3>Objective relationships</h3>${tbl(["Source","Relation","Target","Validity","Reason"],edgeRows)}<details><summary>Objective revision history</summary><pre>${esc(JSON.stringify(graph.revisions||[],null,2))}</pre></details>`:"";
  const stTag=st=>tag(st,["committed","completed","executing"].includes(st)?"ok":["blocked","failed"].includes(st)?"crit":["waiting-authority","waiting-resources"].includes(st)?"warn":"info");
  const pRows=props.length?props.map(p=>[
    [esc(p.originator),""],[esc(p.action),""],[esc(p.trigger),""],[esc(p.intended_outcome),""],
    [p.cost!=null?fmt(p.cost):"unknown","num"],[esc(p.benefit??"unknown"),""],[esc(p.uncertainty??"unknown"),""],
    [stTag(p.status),""],[esc(p.reason),""]
  ]):[[[`<i>No candidate proposals recorded yet</i>`,""],["",""],["",""],["",""],["",""],["",""],["",""],["",""],["",""]]];
  const pAttrs=props.map(p=>`class="clickrow" data-prop="${esc(p.id)}"`);
  const ops=(s.nets||[]).map(n=>n.operational).filter(Boolean);
  const oRows=ops.map(o=>[
    [`<b>${esc(o.cell.toUpperCase())}</b>`,""],
    [esc(o.objective||"–"),""],
    [o.intent?esc(o.intent):`<span style="color:var(--lav)">none (scheduler)</span>`,""],
    [esc((o.action&&o.action.description)||"–"),""],
    [esc((o.action&&o.action.selected_by)||"–"),""],
    [esc(o.contribution?(o.contribution.state+(o.contribution.detail?": "+o.contribution.detail:"")):"–"),""]
  ]);
  const rec=iv.recruitment||{};
  let liveIntentHtml="";
  if(I){
    const av=I.availability,ok=av!=null&&av>=I.target;
    const cells=s.nets.map(n=>`<div><span style="width:34px">${esc(n.id.toUpperCase())}</span><div class="bar" style="width:${((n.intent_contrib||0)*280)|0}px"></div><span>${n.selects} selects${n.intent_contrib==null?" · link unknown":""}</span></div>`).join("");
    liveIntentHtml=`<div class="card" style="margin-bottom:8px"><h3>Live Service Objective — ${esc(I.objective)}</h3>
      <div class="kv"><span>availability vs target (≥99%)</span><b>${av!=null?(av*100).toFixed(1)+"%":"–"} (${av==null?"–":ok?"ACHIEVED ✓":"DEFICIT "+I.deficit_pp.toFixed(1)+" pp"})</b></div>
      <div class="kv"><span>p95 latency · blocked ticks</span><b>${I.p95_latency_ms!=null?I.p95_latency_ms.toFixed(0)+"ms":"–"} · ${I.blocked} / ${I.ticks}</b></div>
      <div class="kv"><span>unexecuted reference (EWMA 1.15×)</span><b>${I.reference.availability!=null?(I.reference.availability*100).toFixed(1)+"%":"–"}</b></div>
      <div class="bars" style="margin-top:6px">${cells}</div></div>`;
  }
  el.innerHTML=`<h2>PURPOSE → OBJECTIVE HIERARCHY</h2>
  ${tbl(["Level","Description","State","Source"],hRows)}
  ${objectiveHtml}
  ${liveIntentHtml}
  <h2>COMPETING INTENTIONS & ACTION ECONOMY ${tag(iv.self_selected_count+" self-selected","info")}</h2>
  <p class="note">All candidate actions evaluated by BrainOS (Regulator, CreationController, DevOps, TaskLearner, IntentService). Click any row to inspect.</p>
  ${tbl(["Originator","Action","Trigger","Intended Outcome","Cost","Benefit","Uncertainty","Status","Selection / Rejection Reason"],pRows,pAttrs)}
  <div class="card"><h3>Capability Recruitment</h3>
    <div class="kv"><span>cells (active / dormant / retired)</span><b>${rec.cells_active??0} / ${rec.cells_dormant??0} / ${rec.cells_retired??0}</b></div>
    <div class="kv"><span>connectors · models · budget</span><b>${esc((rec.connectors||[]).join(", ")||"none")} · ${esc((rec.models||[]).join(", "))} · ${esc(rec.budget_id||"–")}</b></div>
    <div class="kv"><span>available workflows (${(rec.workflows||[]).length})</span><b>${esc((rec.workflows||[]).slice(0,8).join(", ")||"none (seasons/intent)")}</b></div>
  </div>
  <h2>PER-CELL OPERATIONAL RECORD (doc 72)</h2>
  ${tbl(["Cell","Objective","Self-Intent","Current Action","Selected By","Measured Contribution"],oRows)}`;
  el.querySelectorAll("[data-prop]").forEach(tr=>{tr.onclick=()=>{S.selProp=props.find(x=>x.id===tr.dataset.prop)||null;S.sel=null;S.selEdge=null;renderInspector();};});
}

function specializationHTML(s){
  const nets=s.nets||[],comp=(s.science&&s.science.competence)||{};
  const tasks=[...new Set([...(s.schedule||[]),...Object.values(comp).flatMap(row=>Object.keys(row))])];
  const measured=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0;
  const rows=tasks.map(task=>{
    const values=nets.map(n=>(comp[n.id]||{})[task]).filter(measured);
    const best=values.length?Math.min(...values):null;
    const label=(s.context_labels||{})[task];
    return `<tr><th scope="row">${esc(label||task)}${label?`<div class="note">${esc(task)}</div>`:""}</th>`+nets.map(n=>{
      const v=(comp[n.id]||{})[task],known=measured(v),lowest=known&&v===best;
      return `<td class="num"${lowest?' style="color:var(--mint);background:#20362d"':''}>${known?v.toFixed(3):'<span class="note">—</span>'}${lowest?' ★':''}</td>`;
    }).join("")+`</tr>`;
  }).join("");
  const roles=nets.map(n=>`<tr><td><a href="#" data-cell="${esc(n.id)}">${esc(n.id.toUpperCase())}</a></td><td>${n.functional_role?esc(n.functional_role.description):'No evidence-backed responsibility reported'}</td><td>${n.functional_role?esc(n.functional_role.status||'reported'): 'Unqualified'}</td></tr>`).join("");
  return `<h2>FUNCTIONAL SPECIALIZATION · MEASURED TASK PROFILES</h2>
    <p class="note">Compare each cell across tasks. Lower held-probe MSE is better; ★ marks the lowest measured error for that task, including ties. A relative lead does not establish qualified competence. Similar columns indicate similar measured profiles.</p>
    <p class="note">Last science refresh: ${s.science_cycle==null?'not reported':'cycle '+esc(s.science_cycle)}. Entries retain each task's last measurement and can predate subsequent learning. — means unmeasured, not failure. Errors across different tasks may have different scales.</p>
    ${nets.length&&tasks.length?`<div style="overflow-x:auto"><table><thead><tr><th scope="col">Task / context</th>${nets.map(n=>`<th scope="col"><a href="#" data-cell="${esc(n.id)}">${esc(n.id.toUpperCase())}</a></th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`:'<p class="note">No task profiles available yet.</p>'}
    <h3>Evidence-backed responsibilities</h3><p class="note">Descriptions come from retained research or measured role evidence. Training ownership alone does not assign a specialist name.</p>
    <table><tr><th>Cell</th><th>Responsibility</th><th>Evidence status</th></tr>${roles}</table>`;
}

function renderForestPanel(){
  const s=S.snap,el=$("forestpanel");if(!s){el.innerHTML="";return;}
  if(S.forestMode==="spec"){
    el.innerHTML=specializationHTML(s);
    el.querySelectorAll("[data-cell]").forEach(link=>{link.onclick=ev=>{ev.preventDefault();S.sel=link.dataset.cell;S.selEdge=null;S.selProp=null;fetchDetail(S.sel);fetchHistory(S.sel);renderInspector();};});
    return;
  }
  const dv=s.devops||{},lin=s.lineage||[],cr=s.creations||{};
  const popRows=(s.nets||[]).map(n=>[
    [`<b>${esc(n.id.toUpperCase())}</b>`,""],
    [esc(cellLineage(s,n).origin),""],
    [cellLineage(s,n).born!=null?"c"+cellLineage(s,n).born:"not recorded","num"],
    [esc(n.status),""],
    [n.cell_runtime?String(n.cell_runtime.ticks):"–","num"],
    [n.params+" (h="+n.hidden+")","num"],
    [n.mse!=null?n.mse.toFixed(4):"not measured","num"]
  ]);
  const popAttrs=(s.nets||[]).map(n=>`class="clickrow" data-cell="${esc(n.id)}"`);
  const opsRows=(dv.ops||[]).slice().reverse().slice(0,12).map(o=>[
    [esc(o.op),""],[esc(o.node||o.campaign||(o.proposal&&o.proposal.curriculum)||"–"),""],
    [esc(o.outcome||"applied"),""],[esc(JSON.stringify(o.evidence||{}).slice(0,110)),""]
  ]);
  const propRows=(cr.proposals||[]).slice().reverse().slice(0,8).map(p=>[
    ["c"+p.cycle,"num"],[esc(p.need&&p.need.campaign)," "],[p.agreed+"/"+p.quorum,"num"],
    [p.spawned?tag("spawned "+p.spawned.toUpperCase(),"ok"):tag("rejected","warn"),""]
  ]);
  el.innerHTML=`<h2>POPULATION STRUCTURE & LIFECYCLE</h2>
  <div class="kv"><span>active · dormant · retired · archived pruned</span><b>${s.nets.length} · ${(dv.suspended||[]).length} · ${(dv.retired||[]).length} · ${(dv.archived_pruned||[]).length}</b></div>
  <div class="kv"><span>adaptive population cap</span><b>${s.population_cap?`${s.population_cap.current} (ceiling ${s.population_cap.ceiling})`:s.nets.length+" (fixed)"}</b></div>
  ${tbl(["Cell","Origin","Born","Status","RT Ticks","Params","Held-Probe MSE"],popRows,popAttrs)}
  <h2>DEVELOPMENTAL OPERATIONS & TRIALS</h2>
  ${dv.ops?tbl(["Operation","Target","Outcome","Evidence"],opsRows):`<p class="note">Developmental operations active in cyber/divide mode.</p>`}
  ${propRows.length?`<h3>Creation Proposals (Need → Quorum → Blank Spawn)</h3>${tbl(["Cycle","Need","Quorum","Result"],propRows)}`:""}
  ${lin.length?`<h3>Lineage Record</h3><p class="note">${lin.map(r=>`${r.parent?esc(r.parent.toUpperCase())+" → ":"created → "}<b>${esc(r.child.toUpperCase())}</b> @c${r.born} (${esc(r.reason)})`).join(" · ")}</p>`:""}`;
  el.querySelectorAll("[data-cell]").forEach(tr=>{tr.onclick=()=>{S.sel=tr.dataset.cell;S.selEdge=null;S.selProp=null;fetchDetail(S.sel);fetchHistory(S.sel);renderInspector();};});
}

function renderCircuitPanel(){
  const s=S.snap,el=$("circuitpanel");if(!s){el.innerHTML="";return;}
  const edges=s.edges||[],med=(s.runtime&&s.runtime.medium)||{};
  const active=edges.filter(e=>e.state==="active");
  const helpful=active.filter(e=>e.removal_delta!=null&&e.removal_delta>1e-6).length;
  const zero=active.filter(e=>e.removal_delta!=null&&e.removal_delta<=1e-6).length;
  const unmeas=active.filter(e=>e.removal_delta==null).length;
  const eRows=edges.map(e=>[
    [`<b>${esc(e.source.toUpperCase())} → ${esc(e.target.toUpperCase())}</b>`,""],
    [tag(e.state,e.state==="active"?"ok":e.state==="dormant"?"warn":""),""],
    [e.joint?"bilinear":"affine",""],
    [`${fmt(e.sends)} (+${fmt(e.delta)})`,"num"],
    [fmt(e.flops),"num"],
    [e.removal_delta==null?`<span class="note">not measured</span>`:(e.removal_delta>=0?"+":"")+e.removal_delta.toFixed(5),"num",e.removal_delta!=null&&e.removal_delta<=0?"color:var(--amber)":"color:var(--mint)"],
    [e.delta_per_mflop==null?"–":e.delta_per_mflop.toExponential(2),"num"],
    [String(e.divs||0),"num"],
    [esc(e.verdict?e.verdict.verdict:"–"),""]
  ]);
  const eAttrs=edges.map(e=>`class="clickrow" data-edge="${esc(e.id)}"`);
  el.innerHTML=`<h2>RELATIONSHIP ECONOMICS (existence ≠ usefulness)</h2>
  <div class="kv"><span>active edges: helpful / non-positive / unmeasured</span><b>${active.length} total · <span style="color:var(--mint)">${helpful} helpful</span> · <span style="color:var(--amber)">${zero} ≤0</span> · ${unmeas} unmeasured</b></div>
  <div class="kv"><span>deliveries this cycle · skipped under comm cap</span><b>${fmt(s.metrics&&s.metrics.deliveries)} · ${fmt(s.health&&s.health.spend&&s.health.spend.comm_skipped)}</b></div>
  <div class="kv"><span>Medium semantic topics</span><b>${esc(Object.entries(med.topics||{}).slice(0,6).map(([k,v])=>k+"="+(typeof v==="object"?JSON.stringify(v):v)).join(" · ")||"–")}</b></div>
  ${edges.length?tbl(["Edge","State","Adapter","Deliveries","Cost","Removal Δ MSE","Δ / Mflop","Divs","Last Verdict"],eRows,eAttrs):`<p class="note">No edges yet (dynamic discovery proposes pairs per cycle).</p>`}`;
  el.querySelectorAll("[data-edge]").forEach(tr=>{tr.onclick=()=>{S.selEdge=tr.dataset.edge;S.sel=null;S.selProp=null;fetchHistory(S.selEdge);renderInspector();};});
}

function renderCellPanel(){
  const s=S.snap,el=$("cellpanel");if(!s){el.innerHTML="";return;}
  if(!S.sel&&s.nets.length){S.sel=s.nets[0].id;fetchDetail(S.sel);}
  const n=s.nets.find(x=>x.id===S.sel);
  if(!n){el.innerHTML=`<p class="note">Select a cell above to inspect.</p>`;return;}
  const d=(S.detail&&S.detail.id===n.id)?S.detail:null;
  const op=n.operational||{},cr=n.cell_runtime||{};
  const inE=s.edges.filter(e=>e.target===n.id),outE=s.edges.filter(e=>e.source===n.id);
  const compHist=(d&&d.regime_history)?Object.entries(d.regime_history).map(([r,v])=>`<div class="kv"><span>${esc(r)}</span><b>${v!=null?v.toFixed(4):"not visited"}</b></div>`).join(""):`<p class="note">Loading detail…</p>`;
  const pts=((d&&d.mse_points)||[]).filter(p=>p.mse!=null);
  let spark="";
  if(pts.length>=2){
    const maxM=Math.max(0.05,...pts.map(p=>p.mse));
    const poly=pts.map((p,i)=>`${(i/(pts.length-1))*240},${46-(p.mse/maxM)*40}`).join(" ");
    spark=`<svg viewBox="0 0 240 50" style="width:100%;height:50px;background:#0c1420;border:1px solid #1f3042;border-radius:4px;margin-top:4px"><polyline fill="none" stroke="#5bd4bc" stroke-width="1.5" points="${poly}"/></svg>`;
  }
  el.innerHTML=`<div class="grid2">
    <div class="card"><h3>1. Identity & Lineage</h3>
      <div class="kv"><span>cell ID · born</span><b>${esc(n.id.toUpperCase())} · ${cellLineage(s,n).born!=null?'cycle '+esc(cellLineage(s,n).born):'birth not recorded'}</b></div>
      <div class="kv"><span>origin / parentage</span><b>${esc(cellLineage(s,n).origin)}</b></div>
      <div class="kv"><span>lifecycle · status</span><b>active · ${esc(n.status)}</b></div>
      <div class="kv"><span>architecture · flops share</span><b>${(n.architecture?.widths || [4, n.hidden, 1]).join(" / ")} (${n.params}p; ${n.architecture?.residual_blocks || 0} residual; ${n.architecture?.internal_branches || 0} branch paths) · ${pct(n.flops_share)}</b></div>
      <div class="kv"><span>runtime ticks · inbox · drops</span><b>${cr.ticks??"–"} · ${cr.inbox_len??0} · ${cr.dropped??0}</b></div>
    </div>
    <div class="card"><h3>2. Local Worldview</h3>
      <div class="kv"><span>direct input gains</span><b>${n.gains.map((g,k)=>"x"+k+":"+g.toFixed(2)).join(" ")}</b></div>
      <div class="kv"><span>active peer inputs (${inE.filter(e=>e.state==="active").length})</span><b>${esc(inE.filter(e=>e.state==="active").map(e=>e.source.toUpperCase()).join(", ")||"none")}</b></div>
      <div class="kv"><span>Medium gain / pressure</span><b>${cr.gain!=null?cr.gain.toFixed(2):"–"} / ${cr.pressure??0}</b></div>
      <p class="note"><b>Unavailable to this cell:</b> ${esc((n.unavailable||[]).join("; "))}.</p>
    </div>
    <div class="card"><h3>3. Current Cognition</h3>
      <div class="kv"><span>purpose</span><b>${esc(op.purpose||"–")}</b></div>
      <div class="kv"><span>objective</span><b>${esc(op.objective||"–")}</b></div>
      <div class="kv"><span>self-selected intent</span><b>${op.intent?esc(op.intent):"none (scheduler-driven)"}</b></div>
      <div class="kv"><span>action now</span><b>${esc((op.action&&op.action.description)||n.status)}</b></div>
      <div class="kv"><span>selector · slot basis</span><b>${esc((op.action&&op.action.selected_by)||"scheduler")} · ${esc(n.slot_basis)}</b></div>
    </div>
    <div class="card"><h3>4. Acquired Competence</h3>
      <div class="kv"><span>held-probe MSE · experience</span><b>${n.mse!=null?n.mse.toFixed(4):"not measured"} · ${fmt(n.experience)}</b></div>
      <div class="kv"><span>slots · skips · idle</span><b>${n.slots} · ${n.skips} · ${n.idle_cycles}c</b></div>
      ${compHist}${spark}
    </div>
    <div class="card"><h3>5. Developmental Pressure</h3>
      <div class="kv"><span>consultation lift</span><b>${n.lift>=0?"+":""}${(n.lift||0).toFixed(4)}</b></div>
      <div class="kv"><span>Thompson ρ</span><b>${n.rho!=null?n.rho.toExponential(2):"–"}</b></div>
      <div class="kv"><span>input focus spread</span><b>${(Math.max(...n.gains)-Math.min(...n.gains)).toFixed(3)}</b></div>
      <div class="kv"><span>Δweights (last cycle)</span><b>${d&&d.param_delta?d.param_delta.w.toExponential(2):"–"}</b></div>
    </div>
    <div class="card"><h3>6. Contribution</h3>
      <div class="kv"><span>marginal / lead basis</span><b>${esc((op.contribution&&op.contribution.detail)||"not measured")}</b></div>
      <div class="kv"><span>instrument state</span><b>${esc((op.contribution&&op.contribution.state)||"not measured")}</b></div>
      <div class="kv"><span>msgs out / in (cycle)</span><b>${fmt(n.out_msgs)} / ${fmt(n.in_msgs)}</b></div>
      <div class="kv"><span>outgoing edges</span><b>${esc(outE.map(e=>e.target.toUpperCase()+":"+e.state).join(", ")||"none")}</b></div>
    </div>
  </div>`;
}

function renderScience(){
  const s=S.snap,el=$("sciencepanel");if(!s){el.innerHTML="";return;}
  const reg=s.science_registry||[];
  const matTag=m=>tag(m,m==="live-wired"?"ok":m==="experimental-negative"?"warn":m==="probe-available"?"info":"");
  const regRows=reg.map(r=>[
    [esc(r.category),""],[`<b>${esc(r.mechanism)}</b><br><span class="note">${esc(r.doc)}</span>`,""],
    [esc(r.controls),""],[matTag(r.maturity),""],[esc(r.verdict),""],[esc(r.result+" "+r.limitation),""]
  ]);
  const g0=s.goal0_summary||(TCache&&TCache.goal0);
  const g0Rows=g0?Object.keys(g0.arms_agg||{}).map(a=>{const v=g0.arms_agg[a];return [[esc(a),""],[v.appropriate_mean.toFixed(3),"num"],[v.explanation_accuracy.toFixed(3),"num"],[v.availability_full_mean.toFixed(3),"num"],[v.spend_mean.toFixed(0),"num"],[String(v.blocked_ticks_total),"num"]];}):null;
  const sc=s.science,defs=s.science_defs||{};
  let liveHtml=`<p class="note">Waiting for first completed validation probe.</p>`;
  if(sc&&Object.keys(sc).length){
    const comp=sc.competence||{},regs=Object.keys(comp[Object.keys(comp)[0]]||{});
    const hrows=Object.keys(comp).map(nid=>[[`<b>${esc(nid.toUpperCase())}</b>`,""],...regs.map(r=>{const v=comp[nid][r];return [v==null?"–":v.toFixed(3),"num"];})]);
    const eu=sc.edge_utility||{};
    const erows=Object.keys(eu).length?Object.keys(eu).sort().map(id=>[[esc(id),""],[(eu[id].delta>=0?"+":"")+eu[id].delta.toFixed(5),"num",eu[id].delta<=0?"color:var(--amber)":""],[fmt(eu[id].sends),"num"],[fmt(eu[id].flops),"num"],[eu[id].flops?(eu[id].delta/(eu[id].flops/1e6)).toExponential(2):"–","num"]]):[[[`<i>no active edges</i>`,""],["",""],["",""],["",""],["",""]]];
    const d=k=>defs[k]?`<details><summary>${esc(k)}</summary>${esc(defs[k])}</details>`:"";
    liveHtml=`<p class="note">Live probe at cycle ${s.science_cycle??"–"} (not a multi-seed controlled experiment).</p>
    <div class="grid2">
      <div class="card"><h3>Collective Validation</h3>
        <div class="kv"><span>label-blind deploy (1 net)</span><b>${fmt(sc.collective.deploy)} MSE</b></div>
        <div class="kv"><span>label-blind deploy (per-season)</span><b>${fmt(sc.collective.deploy_ctx)} MSE</b></div>
        <div class="kv"><span>best solo net</span><b>${fmt(sc.collective.best_solo)} MSE</b></div>
        <div class="kv"><span>complementarity index</span><b>${(+sc.collective.complementarity).toFixed(3)}</b></div>
        <div class="kv"><span>oracle bound (diagnostic only)</span><b>${fmt(sc.collective.oracle_bound_diagnostic)} MSE</b></div>
        ${d("deploy")}${d("complementarity")}${d("oracle_bound_diagnostic")}
      </div>
      <div class="card"><h3>Error Structure & Productivity</h3>
        <div class="kv"><span>mean signed-residual r</span><b>${(+sc.correlations.mean_signed).toFixed(3)}</b></div>
        <div class="kv"><span>mean squared-error r</span><b>${(+sc.correlations.mean_sq).toFixed(3)}</b></div>
        <div class="kv"><span>cumulative gain / flop</span><b>${(+sc.econ.cumulative_gain_per_flop).toExponential(2)}</b></div>
        ${d("mean_signed")}${d("gain_per_flop")}
      </div>
    </div>
    <h3>Competence Matrix (Net × Season MSE)</h3>${tbl(["Net",...regs],hrows)}
    <h3>Edge Removal Utility</h3>${tbl(["Edge","Removal Δ MSE","Sends","Cost","Δ / Mflop"],erows)}`;
  }
  el.innerHTML=`<h2>EXPERIMENTAL HYPOTHESIS REGISTRY & MATURITY MATRIX ${tag("FROZEN PROTOCOLS","info")}</h2>
  <p class="note">Distinguishes theoretical proposals, controlled experimental verdicts (positive and negative), core-implemented mechanisms, and live-wired behavior.</p>
  ${tbl(["Category","Mechanism & Doc","Controls","Maturity","Verdict","Measured Result & Limitation"],regRows)}
  <h2>ON-DEMAND GOVERNED PROBE — GOAL-0 SEQUENTIAL (doc 49)</h2>
  <p class="note">Status: <b>${esc(s.goal0_status||"idle")}</b> · <button id="bRunG0">Run Goal-0 probe</button> (temp store, synthetic seeds 500s, never touches live DB or sealed seeds).</p>
  ${g0?`<div class="kv"><span>calibration sha / audit</span><b>${esc(g0.calibration_sha256.slice(0,16))}… / ${g0.budget_audit_balanced}</b></div>${tbl(["Arm","Appropriate","Explain Acc","Avail","Spend","Blocked"],g0Rows)}`:""}
  <h2>LIVE RUN SCIENTIFIC INSTRUMENTS ${tag("LIVE PROBE","ok")}</h2>${liveHtml}`;
  if($("bRunG0"))$("bRunG0").onclick=()=>ctl("goal0_run",{}).then(()=>fetchTelemetry().then(renderScience));
}

function renderTelemetry(){
  const el=$("telemetrypanel"),s=S.snap;
  if(!TCache)fetchTelemetry();
  const T=(s&&s.telemetry)||(TCache&&TCache.summary)||{};
  const last=T.latest||{},K=last.kernel||{},rt=(s&&s.runtime)||{},cov=(s&&s.coverage)||(TCache&&TCache.coverage)||[];
  const diags=T.diagnostics||[];
  const drows=diags.length?diags.map(d=>[[tag(d.severity,d.severity==="crit"?"crit":d.severity==="warn"?"warn":"info"),""],[esc(d.code),""],[esc(d.message),""],[esc(JSON.stringify(d.evidence||{}).slice(0,120)),""]]):[[[`<i>no active diagnostics</i>`,""],["",""],["",""],["",""]]];
  const covTag=st=>tag(st,st==="live"?"ok":st==="probe"?"info":"warn");
  const covrows=cov.map(c=>[[esc(c.module),""],[covTag(c.status),""],[esc(c.detail),""],[esc(c.telemetry),""]]);
  const sm=K.step_ms||{};
  el.innerHTML=`<h2>RUNTIME & EXECUTION SUBSTRATE</h2>
  <div class="grid2">
    <div class="card"><h3>Runtime & Scheduler</h3>
      <div class="kv"><span>step latency (last / p50 / p95)</span><b>${sm.last??"–"} / ${sm.p50??"–"} / ${sm.p95??"–"} ms</b></div>
      <div class="kv"><span>scheduler cells / heap / ticks</span><b>${rt.scheduler_cells??"–"} / ${rt.scheduler_heap_depth??"–"} / ${rt.scheduler_ticks_total??"–"}</b></div>
      <div class="kv"><span>inbox drops · tick budget spent</span><b>${rt.scheduler_dropped_total??0} · ${rt.tick_budget_spent??0}</b></div>
      <div class="kv"><span>telemetry ring (dropped)</span><b>${T.records||0} / ${T.capacity||600} (${T.dropped||0}) · c${T.first_cycle??"–"}..${T.last_cycle??"–"}</b></div>
    </div>
    <div class="card"><h3>Governance, Accounting & Storage</h3>
      <div class="kv"><span>audit balanced · effects pending/tot</span><b>${K.audit_balanced??"–"} · ${K.effects_pending??"–"} / ${K.effects_total??"–"}</b></div>
      <div class="kv"><span>permits (act / rev / exp)</span><b>${K.permits_active??"–"} / ${K.permits_revoked??"–"} / ${K.permits_expired??"–"}</b></div>
      <div class="kv"><span>holdings (live / terminal)</span><b>${K.holdings_live??"–"} / ${K.holdings_terminal??"–"} <button id="bReclaimNow" style="padding:1px 6px;font-size:10px">Reclaim</button></b></div>
      <div class="kv"><span>DB size · journal events · ckpts</span><b>${fmt(K.db_bytes)}B · ${K.journal_events??"–"} · ${K.ckpt_count??0} (${fmt(K.ckpt_bytes)}B)</b></div>
    </div>
  </div>
  <div class="kv"><span>store records by kind</span><b>${kvList(K.store_records)}</b></div>
  <div class="kv"><span>diagnostic occurrences (window)</span><b>${kvList(T.diag_counts)}</b></div>
  <div class="kv"><span>event kinds (window, top 12)</span><b>${kvList(T.event_kind_totals,false,12)}</b></div>
  <h2>DIAGNOSTICS (latest cycle)</h2>
  ${tbl(["Severity","Code","Finding","Evidence"],drows)}
  <p class="note">Export: <a href="/api/telemetry/export?format=jsonl">JSONL</a> · <a href="/api/telemetry/export?format=csv">CSV</a> · <a href="/api/telemetry/export?format=json">JSON</a> · <a href="/api/telemetry/history?limit=600">history</a> · <a href="/api/diagnostics">diagnostics</a></p>
  <h2>FRAMEWORK SERVICES</h2>
  <div class="grid2"><div class="card"><h3>Paid validation research</h3>
    <div class="kv"><span>queued / completed / coalesced</span><b>${s?.framework?.research?.queued??0} / ${s?.framework?.research?.completed??0} / ${s?.framework?.research?.coalesced??0}</b></div>
    <p class="note">Bounded exploratory measurements. Benefit is unknown; validation observations are not independently verified knowledge.</p>
    <button id="bFrameworkResearch" ${FrameworkRequestBusy||!s||!S.liveMode?'disabled':''}>${FrameworkRequestBusy?'Queuing...':'Request validation research'}</button>
    <p id="frameworkRequestStatus" class="note" role="status" aria-live="polite">${esc(FrameworkRequestMessage||s?.framework?.research?.blocked||'Queued work executes on the next step or while running.')}</p>
  </div><div class="card"><h3>Contracts and diagnostic signals</h3>
    <div class="kv"><span>registered skills / executed tasks</span><b>${s?.framework?.skills?.registered??0} / ${s?.framework?.skills?.executed??0}</b></div>
    <div class="kv"><span>simulated outcomes scored</span><b>${s?.framework?.reliability?.verified_events??0}</b></div>
    <div class="kv"><span>filtered reserve gap (FLOPs)</span><b>${Number(s?.framework?.interoception?.filtered_gap_flops??0).toFixed(1)}</b></div>
    <div class="kv"><span>latest analysis job</span><b>${esc((s?.framework?.activities?.recent||[]).at(-1)?.status||'none yet')}</b></div>
    <p class="note">Reliability and pressure are diagnostic; they do not silently change routing or prices. <a href="/api/framework" target="_blank" rel="noopener">Inspect service data</a></p>
  </div></div>
  <h2>SRC MODULE INTEGRATION COVERAGE (Honest Map)</h2>
  ${tbl(["Module","Status","Detail","Telemetry Source"],covrows)}`;
  if($("bFrameworkResearch"))$("bFrameworkResearch").onclick=async()=>{
    FrameworkRequestBusy=true;FrameworkRequestMessage="Queuing validation research...";renderTelemetry();
    try{
      const response=await fetch("/api/control",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({op:"research_request",regime:S.snap.regime})});
      const body=await response.json();if(!response.ok)throw new Error(body.error||"Request refused");
      FrameworkRequestMessage=body.result?.status==="coalesced"?"Already queued: merged with the pending request for this evidence.":"Queued. Step or resume to run the measurement.";
      const current=await(await fetch("/api/snapshot")).json();await onSnap(current);
    }catch(error){FrameworkRequestMessage="Request refused: "+error.message;}
    finally{FrameworkRequestBusy=false;if(S.view==="telemetry")renderTelemetry();}
  };
  if($("bReclaimNow"))$("bReclaimNow").onclick=()=>ctl("reclaim",{}).then(()=>fetchTelemetry().then(renderTelemetry));
}

function renderCyber(){
  const el=$("cyberpanel"),s=S.snap,C=s&&s.cyber;
  if(!C){el.innerHTML=`<h2>CYBER ECOSYSTEM — CYBER SOC</h2><p class="note">No cyber population running. Switch <b>new pop</b> env to <b>cyber</b> and click <b>Fresh pop</b>.</p>`;return;}
  const est=C.estate||{},te=C.task_economics||{};
  const aRows=(est.assets||[]).map(a=>[[`<b>${esc(a.id)}</b>`,""],[esc(a.service),""],[esc(a.signal),""],[esc((a.exposed_by||[]).join(", ")),""],[esc(a.connector),""]]);
  const srows=C.sensors.map(x=>[
    [`<b>${esc(x.id.toUpperCase())}</b>`,""],
    [x.formed_identity?esc(x.formed_identity.description):"blank",""],
    [esc(x.goal||""),""],[esc((x.intent||[]).join("; ")),""],
    [esc(x.contribution?x.contribution.detail:"not measured"),""],
    [x.detection==null?"–":x.detection.toFixed(3),"num"],
    [x.mse==null?"–":(+x.mse).toFixed(3),"num"],
    [esc(x.status),""],[(x.intel_in||0)+"/"+(x.intel_out||0),"num"]
  ]);
  const sAttrs=C.sensors.map(x=>`class="clickrow" data-cell="${esc(x.id)}"`);
  const frows=C.soc_faults.length?C.soc_faults.map(f=>[[tag(f.severity,f.severity==="crit"?"crit":"warn"),""],[esc(f.code),""],[esc(f.message),""]]):[[[`<i>no SOC faults</i>`,""],["",""],["",""]]];
  el.innerHTML=`<h2>CYBER ECOSYSTEM — SIMULATED ESTATE & EXTERNAL OUTCOME ${tag("SIMULATED","info")}</h2>
  <p class="note">${esc(C.scenario)} · ${esc(est.ground_truth_note||"")}</p>
  <div class="grid2">
    <div class="card"><h3>Operational Effectiveness</h3>
      <div class="kv"><span>campaign / tactic</span><b>${esc(C.regime)} — ${esc(C.tactic)}</b></div>
      <div class="kv"><span>threat level (sev ${C.severity}/5)</span><b>${esc(C.threat_level.toUpperCase())}</b></div>
      <div class="kv"><span>detection clarity (primary)</span><b>${C.detection_score==null?"unknown":C.detection_score.toFixed(3)} (MSE ${C.detection_error_mse==null?"–":(+C.detection_error_mse).toFixed(3)})</b></div>
      <div class="kv"><span>est. incidents / contained / missed</span><b>${C.est_incidents_per_cycle} / ${C.est_contained} / ${C.est_compromised}</b></div>
      <div class="kv"><span>false-positive pressure · intel links</span><b>${C.false_positive_pressure??"–"} · ${C.corroboration_links??"–"}</b></div>
    </div>
    <div class="card"><h3>Response & Task Economics</h3>
      <div class="kv"><span>task attempts / success rate</span><b>${te.attempts??0} / ${te.success_rate!=null?pct(te.success_rate):"not measured"}</b></div>
      <div class="kv"><span>recent blocked tasks · earned high-risk</span><b>${te.recent_blocked??0} · ${esc((te.capabilities_earned||[]).join(", ")||"none yet")}</b></div>
      <div class="kv"><span>response budget · audit</span><b>${fmt(C.budget&&C.budget.reserves)} · ${C.budget&&C.budget.audit_balanced}</b></div>
      <div class="kv"><span>unmeasured campaign blind spots</span><b>${esc((est.blind_spots||[]).join(", ")||"none")}</b></div>
      <p class="note"><b>Playbook:</b> ${esc(C.response_actions.join(" · "))}</p>
    </div>
  </div>
  <h3>Simulated Estate Surface</h3>
  ${tbl(["Asset","Service","Signal Family","Exposed By","Connector"],aRows)}
  <h2>EMERGENT CYBERSECURITY KNOWLEDGE & SENSORS</h2>
  <p class="note">Lineage & structural DevOps live in the <b>FOREST</b> tab. Click a sensor row to inspect it.</p>
  ${tbl(["Sensor","Formed Identity (Observed)","Objective","Actions Now","Contribution","Detection","MSE","Status","Intel In/Out"],srows,sAttrs)}
  <h2>PROTECTIVE TASKS (Simulated Connector Boundary)</h2>
  ${s.tasks?tbl(["Task","Risk","Conn","Unlocked","Attempts","Success","Skill","Reward EMA"],Object.keys(s.tasks.tasks).map(t=>{const v=s.tasks.tasks[t];return [[esc(t),""],[esc(v.risk),""],[esc(v.connector_kind),""],[v.unlocked?tag("yes","ok"):tag("locked","warn"),""],[String(v.attempts),"num"],[String(v.successes),"num"],[String(v.skill),"num"],[String(v.reward_ema),"num"]];})):""}
  <h2>SOC FAULTS</h2>${tbl(["Severity","Code","Finding"],frows)}`;
  el.querySelectorAll("[data-cell]").forEach(tr=>{tr.onclick=()=>{S.sel=tr.dataset.cell;S.selEdge=null;S.selProp=null;fetchDetail(S.sel);fetchHistory(S.sel);renderInspector();};});
}

