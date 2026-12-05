"use strict";
// Operator controls (all go through /api/control).
// Controls
function commandMessage(message,state){const el=$("commandStatus");if(!el)return;el.hidden=false;el.dataset.state=state;el.textContent=message;}
async function ctl(op,args={}){
  commandMessage(`Submitting ${op.replaceAll("_"," ")}…`,"pending");
  let response,body;
  try{
    response=await fetch("/api/control",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...args,op})});
    body=await response.json();
  }catch(error){commandMessage("Command outcome unavailable. Inspect the run before retrying; the request is not automatically resubmitted.","error");return {ok:false,error:String(error),outcome:"unknown"};}
  if(!body||typeof body!=="object"){commandMessage("Command response was invalid; inspect the run before retrying.","error");return {ok:false,outcome:"unknown"};}
  if(!response.ok||body.ok!==true){commandMessage(`Request error: ${body.error||"server did not confirm the command"}`,"error");return {ok:false,error:body.error};}
  commandMessage(`${op.replaceAll("_"," ")} confirmed at cycle ${body.cycle}.`,"ok");
  try{
    const fresh=await fetch("/api/snapshot");
    if(!fresh.ok)throw new Error("snapshot unavailable");
    await onSnap(await fresh.json());
  }catch(error){commandMessage("Command confirmed; the refreshed view is unavailable. Wait for the stream before retrying.","error");}
  return body;
}
async function guardedButton(button,operation){if(button.disabled)return;button.disabled=true;button.dataset.busy="true";try{return await operation();}finally{button.dataset.busy="false";button.disabled=false;}}
$("bPause").onclick=e=>guardedButton(e.currentTarget,()=>ctl(S.snap&&S.snap.running?"pause":"resume",{}));
$("bStep").onclick=e=>guardedButton(e.currentTarget,()=>ctl("step",{}));
$("bSpeed").oninput=e=>{$("speedv").textContent=e.target.value+"×";};
$("bSpeed").onchange=e=>ctl("speed",{v:+e.target.value});
$("bRegime").onchange=e=>ctl("pin",{regime:e.target.value||null});
let ENVS=[];
function syncSelectors(s){
  const rg=$("bRegime"),config=s.config||{},declared=s.controls&&s.controls.environments;
  const contexts=[...new Set((s.schedule||[]).filter(r=>typeof r==="string"))];
  if(document.activeElement!==rg){rg.innerHTML=`<option value="">auto</option>`+contexts.map(r=>`<option value="${esc(r)}">${esc(r)}</option>`).join("");rg.value=s.pinned||"";}
  ENVS=(Array.isArray(declared)?declared:[config.env||s.env]).filter(v=>typeof v==="string"&&v);
  const selector=$("bEnv"),signature=JSON.stringify(ENVS);
  if(selector.dataset.options!==signature){const previous=selector.value;selector.innerHTML=ENVS.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join("");selector.value=ENVS.includes(previous)?previous:(config.env||s.env);selector.dataset.options=signature;}
  selector.title=Array.isArray(declared)?"Registered simulation profiles from this backend":"Older process: only its current profile is advertised";
  if(document.activeElement!==$("bEdge"))$("bEdge").value=config.edge_mode||"learned";
  if(document.activeElement!==$("bGrow"))$("bGrow").checked=!!config.growth;
}
$("bTop").onclick=()=>ctl("topup",{flops:1000000});
function pushSun(){ctl("sunlight",{on:$("bSun").checked,income:+$("bIncome").value||0,cap:+$("bCap").value||0});}
$("bSun").onchange=pushSun;$("bIncome").onchange=pushSun;$("bCap").onchange=pushSun;
$("bSave").onclick=async()=>{const n=prompt("checkpoint name:","manual");if(n)await ctl("save",{name:n});};
$("bRestore").onclick=async()=>{const r=await(await fetch("/api/checkpoints")).json();const n=prompt("restore which? available: "+(r.join(", ")||"none"),"manual");if(n)await ctl("restore",{name:n});};
$("bReplay").onclick=async()=>{const n=prompt("re-execute how many recorded cycles?",""+(S.snap?S.snap.cycle:0));if(n!=null)await ctl("replay",{cycles:+n});};
$("bFresh").onclick=async()=>{if(confirm("Start a fresh population?"))await ctl("fresh",{env:$("bEnv").value,edge_mode:$("bEdge").value,growth:$("bGrow").checked});};
