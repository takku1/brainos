"use strict";
// The server projection is authoritative. The legacy adapter exists only for
// older running processes; it never invents owner records or active-job counts.
(function(root){
  const list=v=>Array.isArray(v)?v:[];
  const obj=v=>v&&typeof v==="object"&&!Array.isArray(v)?v:{};
  const known=v=>typeof v==="number"&&Number.isFinite(v);
  const count=v=>known(v)?v.toLocaleString("en-US"):"Not reported";
  function project(s){
    s=obj(s);
    const supplied=obj(s.observatory);
    if(supplied.schema===1&&["profile","mission","population","work","resources","evidence"].every(k=>supplied[k]&&typeof supplied[k]==="object"&&!Array.isArray(supplied[k])))return supplied;
    const rt=obj(s.runtime),R=obj(s.resources),F=obj(s.framework),research=obj(F.research);
    const cells=obj(rt.cells),ids=new Set(Object.keys(cells).length?Object.keys(cells):list(s.nets).map(n=>n.id));
    const med=obj(rt.medium),topics=obj(med.topics),gains=obj(med.gains),pressures=obj(med.pressures);
    const retained=[...new Set([...Object.keys(gains),...Object.keys(pressures),...Object.keys(topics).filter(k=>k.startsWith("cell:")).map(k=>k.slice(5))])].filter(id=>!ids.has(id)).sort();
    const findings=[],states=obj(obj(rt.lifecycle).states),config=obj(s.config);
    if(retained.length)findings.push({code:"retained-medium-identities",severity:"info",title:"Retained Medium identities",detail:`${retained.length} cached identities are outside the scheduled population.`});
    if(known(states.active)&&known(rt.scheduler_cells)&&states.active>rt.scheduler_cells)findings.push({code:"lifecycle-record-scope",severity:"info",title:"Stored records are not the current population",detail:`${count(states.active)} stored records are marked active; ${count(rt.scheduler_cells)} cells are scheduled here.`});
    const trained=new Set(list(s.trained));
    if(list(s.nets).some(n=>n.status==="learning"&&!trained.has(n.id)))findings.push({code:"poll-cycle-deltas",severity:"warning",title:"Older poll snapshot omitted cycle deltas",detail:"Learning status exists without matching trained IDs. Polling this older process can zero cycle burn; inspect committed stream frames instead."});
    const truth=obj(R.spend_truth),audit=obj(R.audit),held=obj(obj(audit.detail).flops).held;
    const pool={id:null,roles:["training"],status:"reported",capacity:{flops:truth.capacity_issued??null},available:{flops:R.reserves??null},spent:{flops:truth.charged_flops_train??null},held:{flops:held??null},balanced:audit.balanced??null};
    const mission=list(s.nets).map(n=>obj(n.operational).purpose).find(Boolean)||obj(s.intent).objective||null;
    return {schema:1,cycle:s.cycle,frame:s.frame||null,legacy_adapter:true,
      profile:{environment:s.env,mode:config.cyber_mode,development:s.development_mode,training_workers:config.training_workers,kind:"simulation",fixture:config.cyber_mode==="fixture",integration:obj(config.integration_profile)},
      mission:{description:mission,provenance:"Configured description; authorization reference not reported",purpose_reference:null},
      population:{scheduled:rt.scheduler_cells??list(s.nets).length,forest:list(s.nets).length,stored_states:states,retained_medium_ids:retained},
      work:{owner_reported:false,intentions:[],activities:[],jobs:[],job_states:{},recent_receipts:list(obj(F.activities).recent),execution_profile:[]},
      resources:{pools:[pool],metered_cycle:obj(R.burn),current_training_audit:audit,legacy_store_totals:{charged:R.lifetime_charged_train,capacity:R.lifetime_capacity_issued,scope:"Legacy aggregate across stored budgets; not current-pool capacity"}},
      evidence:{kind:"validation-observations",completed:research.completed,queued:research.queued,mode:research.mode,verification:research.verification,independent_knowledge_verification:false,external_research:"Not reported by this profile",semantic_assistance:"Not reported by this profile",recent:list(research.recent)},
      capabilities:list(s.capabilities),pressures:obj(obj(s.health).signals),findings,limits:list(s.not_implemented)};
  }
  function statusClass(value){return ["failed","unknown","invalidated"].includes(value)?"warn":["completed","verified"].includes(value)?"ok":"info";}
  function status(value){return tag(value||"not reported",statusClass(value));}
  function vector(values){return Object.entries(obj(values)).map(([unit,value])=>`${known(value)?fmtInt(value):"–"} <span class="unit">${esc(unit)}</span>`).join(" · ")||"–";}
  function empty(title,detail){return `<div class="empty-state"><strong>${esc(title)}</strong><p>${esc(detail)}</p></div>`;}
  function section(title,content,caption=""){return `<section class="wb-section"><div class="section-heading"><h2>${esc(title)}</h2>${caption?`<span>${esc(caption)}</span>`:""}</div>${content}</section>`;}
  function intentionTable(w){
    if(!w.owner_reported)return empty("Commitment owner not reported","This older process supplies recent analysis receipts, not a live intention registry. No commitments are inferred from action selection.");
    const rows=list(w.intentions);
    if(!rows.length)return empty("No intention records in this owner scope","A goal candidate, pressure or scheduled action alone does not establish a commitment.");
    return tbl(["Intention reference","Purpose reference / description","Resolution criterion","Record state"],rows.map(r=>[
      [`<code>${esc(r.id)}</code>`,""],[esc(r.purpose),""],[esc(r.resolution),""],[status(r.status),""]]));
  }
  function receipts(w){
    const rows=list(w.recent_receipts).slice(-8).reverse();
    if(!rows.length)return empty("No recent analysis receipts","A completed receipt will appear only after its actual operation finishes.");
    return tbl(["Job receipt","Outcome","Observed error"],rows.map(r=>[
      [`<code>${esc(r.job)}</code>`,""],[status(r.status),""],
      [known(obj(obj(r.result).value).observed_error)?obj(r.result).value.observed_error.toFixed(5):"–","num"]]));
  }
  function findings(w,s){
    const rows=[...list(w.findings),...list(obj(s.health).findings)];
    if(!rows.length)return `<p class="quiet-state">No findings reported by these instruments. This is not whole-system qualification.</p>`;
    return rows.map(r=>`<article class="finding ${["error","high"].includes(r.severity)?"danger":["warning","medium"].includes(r.severity)?"attention":""}"><span class="finding-marker" aria-hidden="true"></span><div><h3>${esc(r.title||r.code||"Diagnostic")}</h3><p>${esc(r.detail||r.evidence||r.why||r.reason||"")}</p></div></article>`).join("");
  }
  function pools(w){
    return tbl(["Current pool","Issued capacity","Available","Charged","Scope audit"],list(obj(w.resources).pools).map(p=>[
      [`<b>${esc(list(p.roles).join(" / "))}</b><small class="record-id">${esc(p.id||"Identity not reported by older process")}</small>`,""],
      [vector(p.capacity),"num"],[vector(p.available),"num"],[vector(p.spent),"num"],
      [p.balanced===true?tag("balanced","ok"):p.balanced===false?tag("imbalanced","crit"):"not reported",""]]));
  }
  function bindViews(el){
    el.querySelectorAll("[data-open-view]").forEach(button=>button.onclick=()=>switchTab(button.dataset.openView));
    el.querySelectorAll("[data-inspect-cell]").forEach(button=>button.onclick=()=>{
      S.sel=button.dataset.inspectCell;S.selEdge=null;fetchDetail(S.sel);fetchHistory(S.sel);switchTab("cell");
    });
  }
  function renderOverview(){
    const s=S.snap,el=$("overviewpanel");if(!el||!s)return;
    if(!S.liveMode){el.innerHTML=empty("Historical frame selected",`Cycle ${S.histCycle??"not reported"}. Intention and resource-owner snapshots are not retained in this history. Return to Live to inspect current owner records.`);return;}
    const w=project(s),W=obj(w.work),P=obj(w.population),E=obj(w.evidence),R=obj(w.resources),integration=obj(w.profile.integration);
    const active=(obj(W.job_states).running||0),pending=(obj(W.job_states).ready||0)+(obj(W.job_states).waiting||0);
    const pressureRows=Object.entries(obj(w.pressures)).filter(([,v])=>known(v)).slice(0,6);
    const pressureHtml=pressureRows.length?`<dl class="pressure-list">${pressureRows.map(([k,v])=>`<div><dt>${esc(k.replaceAll("_"," "))}</dt><dd>${v.toFixed(3)}</dd></div>`).join("")}</dl>`:empty("No pressure readings","Missing readings stay unknown; they are not treated as zero.");
    const cells=list(s.nets).map(n=>`<button class="cell-chip" data-inspect-cell="${esc(n.id)}"><span class="cell-status ${esc(n.status||"idle")}"></span><b>${esc(n.id)}</b><span>${esc(n.status||"not reported")}</span></button>`).join("");
    el.innerHTML=`<div class="wb-heading"><div><p class="eyebrow">Run / ${esc(w.profile.environment||"unreported")}</p><h2>System overview</h2><p class="wb-subtitle">What is committed, what is observed, and what remains unknown.</p></div><span class="profile-label">${esc(w.profile.mode||"simulation")} · simulation</span></div>
      ${integration.id?`<p class="boundary-note">Profile: ${esc(integration.id)} · research agenda: ${esc(obj(integration.agenda).policy||"unreported")} · ${esc(integration.qualification||"qualification unreported")}</p>`:""}
      <section class="mission-band"><div><p class="eyebrow">Configured purpose</p><h3>${esc(w.mission.description||"No purpose description reported")}</h3><p>${esc(w.mission.provenance)}</p></div><button class="text-button" data-open-view="work">Inspect commitments <span aria-hidden="true">↗</span></button></section>
      <dl class="wb-metrics"><div><dt>Scheduled participants</dt><dd>${count(P.scheduled)}</dd><small>${count(P.forest)} Forest cells</small></div><div><dt>Intention records</dt><dd>${W.owner_reported?count(list(W.intentions).length):"—"}</dd><small>${W.owner_reported?"Explicit owner records":"Owner state not reported"}</small></div><div><dt>Executing / pending jobs</dt><dd>${W.owner_reported?`${active} <span>/ ${pending}</span>`:"—"}</dd><small>Bounded activity jobs; not training slots</small></div><div><dt>Validation observations</dt><dd>${count(E.completed)}</dd><small>${known(E.queued)?E.queued:"–"} queued · not verified knowledge</small></div></dl>
      <div class="wb-columns"><div>${section("Intentions",intentionTable(W),"Records, not inferred motives")}${section("Recent completed work",receipts(W),"Validation-analysis receipts")}${section("Current resource scopes",pools(w),"Units are separate; no cross-pool sum")}</div><div>${section("Findings & provenance",findings(w,s))}${section("Observed pressures",pressureHtml,"Diagnostic signals")}${section("Population",`<div class="cell-chips">${cells||"No cells reported"}</div><p class="note">${list(P.retained_medium_ids).length} retained Medium identities are outside this population. Historical lifecycle totals are available in Runtime.</p>`)}</div></div>
      ${section("Evidence boundary",`<div class="evidence-boundary"><div><b>Local validation</b><p>${esc(E.mode||"Measurement observations")}</p></div><div><b>External research</b><p>${esc(E.external_research)}</p></div><div><b>Semantic assistance</b><p>${esc(E.semantic_assistance)}</p></div></div><p class="note">${esc(E.verification||"Independent knowledge verification is not claimed by this profile.")}</p>`)}
      <details class="scope-details"><summary>Scope, limitations and historical totals</summary><ul>${list(w.limits).map(text=>`<li>${esc(text)}</li>`).join("")}</ul><p>${esc(obj(R.legacy_store_totals).scope||"Historical totals use a different scope from current pools.")}</p><p>Legacy store-wide totals: charged ${fmtInt(obj(R.legacy_store_totals).charged)} · capacity ${fmtInt(obj(R.legacy_store_totals).capacity)}. These are not current available funds.</p><a href="/api/snapshot" target="_blank" rel="noopener">Read the full owner projection ↗</a></details>`;
    bindViews(el);
  }
  function renderWork(){
    const s=S.snap,el=$("workpanel");if(!el||!s)return;
    if(!S.liveMode){el.innerHTML=empty("Historical frame selected","Historical work-owner records are not available. Return to Live to inspect current intentions and jobs.");return;}
    const w=project(s),W=obj(w.work);
    const jobs=list(W.jobs),activities=list(W.activities);
    const jobTable=jobs.length?tbl(["Job","Operation","Activity","Status","Dependencies"],jobs.map(j=>[
      [`<code>${esc(j.id)}</code>`,""],[esc(j.operation),""],[esc(j.activity),""],[status(j.status),""],[esc(list(j.depends).join(", ")||"none"),""]])):empty(W.owner_reported?"No jobs in the active owner scope":"Live jobs not reported",W.owner_reported?"Recent reclaimed jobs remain visible as historical receipts below.":"This process predates the owner-backed work view. Recent receipts are not substituted for current jobs.");
    const activityTable=activities.length?tbl(["Attempt","Intention reference","State"],activities.map(a=>[
      [`<code>${esc(a.id)}</code>`,""],[esc(a.intention),""],[status(a.status),""]])):empty("No current attempt records","Activities may finish while their intentions persist. No attempt is invented from a simulation context.");
    el.innerHTML=`<div class="wb-heading"><div><p class="eyebrow">Purpose / commitments / execution</p><h2>Intentions & work</h2><p class="wb-subtitle">A pressure motivates consideration. An intention is an adopted commitment. An activity is an attempt.</p></div></div>
      <p class="boundary-note">Caller-created intention records do not prove endogenous goal formation. Goal candidates and scheduler action choices remain separate.</p>
      ${section("Intention records",intentionTable(W))}${section("Activity attempts",activityTable)}${section("Bounded jobs",jobTable)}${section("Retained analysis receipts",receipts(W),"Historical outcomes, not current job counts")}`;
    bindViews(el);
  }
  root.Workbench={project};root.renderOverview=renderOverview;root.renderWork=renderWork;
  if(typeof module!=="undefined"&&module.exports)module.exports={project};
})(globalThis);
