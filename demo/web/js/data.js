"use strict";
// Snapshot intake, telemetry fetch, header and history scrubber.
let TCache=null;
let FrameworkRequestMessage="",FrameworkRequestBusy=false;
async function fetchTelemetry(){
  try{
    TCache=await(await fetch("/api/telemetry")).json();
    if(TCache.goal0_cached)TCache.goal0=await(await fetch("/api/goal0")).json();
  }catch(e){}
}

async function onSnap(snap,delivery="http"){
  if(!snap||!Array.isArray(snap.nets)||!Array.isArray(snap.edges)||!Array.isArray(snap.trained)||!Array.isArray(snap.history))throw new Error("Snapshot is missing required owner fields");
  const previous=S.snap,newSeq=snap.frame&&snap.frame.journal_seq,oldSeq=previous&&previous.frame&&previous.frame.journal_seq;
  if(previous&&snap.run&&previous.run&&snap.run.id===previous.run.id&&typeof newSeq==="number"&&typeof oldSeq==="number"&&newSeq<oldSeq)return false;
  S.snap=snap;S.receivedAt=Date.now();S.delivery=delivery;ensureNodes(snap);
  for(const id of ["bPause","bStep"]){const button=$(id);if(button&&button.dataset.busy!=="true")button.disabled=false;}
  if(S.sel&&!snap.nets.some(n=>n.id===S.sel))S.sel=null;
  if(!S.sel&&S.view==="cell"&&snap.nets.length){S.sel=snap.nets[0].id;fetchDetail(S.sel);}
  snap.trained.forEach(id=>S.pulse[id]=1);
  snap.edges.forEach(e=>{if(e.delta>0)for(let k=0;k<Math.min(3,1+(e.delta/2000|0));k++)S.parts.push({e:e.id,t:-k*0.25});});
  updateHeader(snap);updateScrubber(snap);renderFeed(snap);syncSelectors(snap);drawTimeline();
  if(S.liveMode){renderActiveTab();renderInspector();}
  if(typeof updateConnection==="function")updateConnection();
  return true;
}

function updateHeader(s){
  const w=typeof Workbench!=="undefined"?Workbench.project(s):null,W=w&&w.work;
  $("hdrEnv").textContent="/ "+String(s.env||"unreported")+" · "+((s.config&&s.config.cyber_mode)||"simulation");
  $("runstate").textContent=s.fault?"fault reported":s.running?("running · "+s.speed+"×"):"paused";
  $("rundot").className="dot"+(s.fault?" down":s.running?"":" paused");
  $("bPause").textContent=s.running?"Pause":"Resume";
  const elap=s.elapsed_s!=null?(s.elapsed_s<60?s.elapsed_s.toFixed(0)+"s":(s.elapsed_s/60).toFixed(1)+"m"):"–";
  $("mCycle").textContent="c"+String(s.cycle).padStart(2,"0")+" · "+elap;
  $("mPop").textContent=String((s.runtime&&s.runtime.scheduler_cells)??(s.nets||[]).length)+" cells";
  $("mSeason").textContent=(s.pinned?s.pinned+" (pin)":s.regime);
  const R=s.resources||{};
  $("mRes").textContent=fmt(R.reserves)+" / "+fmt(R.reserve_cap);
  const b=R.burn||{};
  $("mInc").textContent=R.sun_on?fmt(R.income)+" / cycle":"income off";
  $("mAct").textContent=W&&W.owner_reported?`${(W.intentions||[]).length} / ${(W.job_states&&W.job_states.running)||0} executing`:"owner not reported";
  const mse=s.metrics&&s.metrics.best_owner_mse,average=s.metrics&&s.metrics.avg_mse;
  if(s.intent&&typeof s.intent.availability==="number")$("mOut").textContent=(s.intent.availability*100).toFixed(1)+"% sim. availability";
  else if(typeof mse==="number"&&Number.isFinite(mse))$("mOut").textContent=mse.toFixed(4)+" owner MSE";
  else $("mOut").textContent=typeof average==="number"&&Number.isFinite(average)?average.toFixed(4)+" mean MSE":"not measured";
  const warns=((s.health&&s.health.findings)||[]).length+((w&&w.findings)||[]).length;
  $("mWarn").querySelector("b").textContent=String(warns);
  $("mWarn").style.borderColor=warns?"var(--amber)":"var(--line)";
  const F=s.freeze,fb=$("freeze");
  if(F&&F.frozen){fb.style.display="block";fb.textContent=`Training inactivity: ${F.cycles_since_learning} cycles since recorded training, with ${fmt(s.metrics.deliveries)} messages in this frame.`;}
  else fb.style.display="none";
  const fl=s.fault,fb2=$("fault");
  if(fl){fb2.style.display="block";fb2.textContent=`⚠ ENGINE FAULT @ cycle ${fl.cycle} — ${fl.message} (streak ${fl.streak})`;}
  else fb2.style.display="none";
  if(R.burn){
    const truth=R.spend_truth||{},cycleKnown=(s.frame&&s.frame.deltas_available===true)||(!s.frame&&s.trained.length>0);
    const cycleText=cycleKnown?`cycle metered work: train ${fmt(b.cell_train)} · edges ${fmt(b.edge_total)} · development ${fmt(b.development)} · measurement ${fmt(b.measured)}`:"Per-cycle deltas are not reported by this frame";
    $("rFlow").innerHTML=`current training pool: charged <b>${fmt(truth.charged_flops_train)}</b> / issued ${fmt(truth.capacity_issued)} · available <b>${fmt(R.reserves)}</b> · ${esc(cycleText)} · ledger <b style="color:${R.audit&&R.audit.balanced===true?C.mint:R.audit&&R.audit.balanced===false?C.red:C.muted}">${R.audit&&R.audit.balanced===true?"balanced":R.audit&&R.audit.balanced===false?"imbalanced":"not reported"}</b>`;
    if(document.activeElement!==$("bIncome"))$("bIncome").value=s.sun?s.sun.income:R.income;
    if(document.activeElement!==$("bCap"))$("bCap").value=s.sun?s.sun.cap:R.reserve_cap;
    if($("bSun").checked!==!!(s.sun?s.sun.on:R.sun_on))$("bSun").checked=!!(s.sun?s.sun.on:R.sun_on);
  }
}

function updateScrubber(s){
  const H=s.history||[],sc=$("hScrub");
  if(!H.length)return;
  sc.min=H[0].cycle;sc.max=H[H.length-1].cycle;
  if(S.liveMode){sc.value=H[H.length-1].cycle;$("hCycLbl").textContent="live (c"+s.cycle+")";}
}
$("bLive").onclick=()=>{S.liveMode=true;S.histCycle=null;S.histData=null;$("bLive").classList.add("on");$("hDelta").textContent="Showing live committed state";if(S.snap){updateScrubber(S.snap);renderActiveTab();}};
$("hScrub").oninput=async e=>{
  const c=+e.target.value;S.liveMode=false;S.histCycle=c;$("bLive").classList.remove("on");$("hCycLbl").textContent="c"+c;
  try{
    const d=await(await fetch("/api/cycle/"+c)).json();S.histData=d;
    const rec=d.record;const evN=(d.events||[]).length;
    $("hDelta").innerHTML=rec?`Historical c${rec.cycle} · regime <b>${esc(rec.regime)}</b> · avg MSE <b>${rec.avg_mse!=null?rec.avg_mse.toFixed(4):"–"}</b> · reserves <b>${fmt(rec.resources&&rec.resources.reserves)}</b> · ${evN} journal event(s)`:"No telemetry record in ring for c"+c;
    renderActiveTab();
  }catch(err){}
};
$("mWarn").onclick=()=>switchTab("overview");

