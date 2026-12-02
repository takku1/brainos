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

async function onSnap(snap){
  S.snap=snap;ensureNodes(snap);
  if(S.sel&&!snap.nets.some(n=>n.id===S.sel))S.sel=null;
  if(!S.sel&&S.view==="cell"&&snap.nets.length){S.sel=snap.nets[0].id;fetchDetail(S.sel);}
  snap.trained.forEach(id=>S.pulse[id]=1);
  snap.edges.forEach(e=>{if(e.delta>0)for(let k=0;k<Math.min(3,1+(e.delta/2000|0));k++)S.parts.push({e:e.id,t:-k*0.25});});
  updateHeader(snap);updateScrubber(snap);renderFeed(snap);syncSelectors(snap);drawTimeline();
  if(S.liveMode){renderActiveTab();renderInspector();}
}

function updateHeader(s){
  $("hdrEnv").textContent="/ "+String(s.env||"").toUpperCase()+" · "+s.arm+" ("+((s.config&&s.config.edge_mode)||"")+")";
  $("runstate").textContent=s.running?("running · "+s.speed+"×"):"paused";
  $("rundot").className="dot"+(s.running?"":" paused");
  const elap=s.elapsed_s!=null?(s.elapsed_s<60?s.elapsed_s.toFixed(0)+"s":(s.elapsed_s/60).toFixed(1)+"m"):"–";
  $("mCycle").textContent="c"+String(s.cycle).padStart(2,"0")+" · "+elap;
  const dv=s.devops||{};
  const devN=(s.nets||[]).filter(n=>n.slots<3||(n.born!=null&&s.cycle-n.born<=5)).length;
  $("mPop").textContent=`${(s.nets||[]).length} / ${(dv.suspended||[]).length} / ${devN} / ${(dv.retired||[]).length}`;
  $("mSeason").textContent=(s.pinned?s.pinned+" (pin)":s.regime);
  const R=s.resources||{};
  $("mRes").textContent=fmt(R.reserves)+" / "+fmt(R.reserve_cap);
  const b=R.burn||{};
  const chg=(b.cell_train||0)+(b.edge_total||0);
  $("mInc").textContent=(R.sun_on?fmt(R.income):"off")+" · "+fmt(chg);
  const iv=s.intent_view||{};
  const props=iv.proposals||[];
  const actN=props.filter(p=>["committed","executing","proposed"].includes(p.status)).length;
  const blkN=props.filter(p=>["blocked","waiting-authority","waiting-resources"].includes(p.status)).length;
  $("mAct").textContent=`${actN} act / ${blkN} blk`;
  if(s.intent&&s.intent.availability!=null)$("mOut").textContent=(s.intent.availability*100).toFixed(1)+"% avail";
  else if(s.cyber&&s.cyber.detection_score!=null)$("mOut").textContent="det "+s.cyber.detection_score.toFixed(2);
  else $("mOut").textContent="mse "+(isFinite(s.metrics&&s.metrics.avg_mse)?s.metrics.avg_mse.toFixed(3):"–");
  const warns=((s.health&&s.health.findings)||[]).length;
  $("mWarn").querySelector("b").textContent=String(warns);
  $("mWarn").style.borderColor=warns?"var(--amber)":"var(--line)";
  const F=s.freeze,fb=$("freeze");
  if(F&&F.frozen){fb.style.display="block";fb.textContent=`⚠ DEVELOPMENTALLY FROZEN — ${F.cycles_since_learning} cycles since any net trained, while ${fmt(s.metrics.deliveries)} msgs/cycle flow.`;}
  else fb.style.display="none";
  const fl=s.fault,fb2=$("fault");
  if(fl){fb2.style.display="block";fb2.textContent=`⚠ ENGINE FAULT @ cycle ${fl.cycle} — ${fl.message} (streak ${fl.streak})`;}
  else fb2.style.display="none";
  if(R.burn){
    const L=R.lifetime_metered||{};
    $("rFlow").innerHTML=`income <b>${fmt(R.income)}</b> → reserves <b>${fmt(R.reserves)}</b> / ${fmt(R.reserve_cap)} · cycle burn: train <b>${fmt(b.cell_train)}</b> + edge <b>${fmt(b.edge_total)}</b> + dev <b>${fmt(b.development)}</b> + meas <b>${fmt(b.measured)}</b> · charged <b>${fmt(R.lifetime_charged_train)}</b> / issued ${fmt(R.lifetime_capacity_issued)} · metered (${fmt(L.cell_train)}+${fmt(L.edge_total)}+${fmt(L.development)}+${fmt(L.measured)}) · ledger <b style="color:${R.audit&&R.audit.balanced===true?C.mint:R.audit&&R.audit.balanced===false?C.red:C.muted}">${R.audit&&R.audit.balanced===true?"balanced ✓":R.audit&&R.audit.balanced===false?"IMBALANCED":"–"}</b>`;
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
$("mWarn").onclick=()=>switchTab("health");

