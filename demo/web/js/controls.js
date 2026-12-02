"use strict";
// Operator controls (all go through /api/control).
// Controls
async function ctl(op,args){await fetch("/api/control",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({op,...args})});}
$("bPause").onclick=async e=>{const s=S.snap;await ctl(s&&s.running?"pause":"resume",{});e.target.textContent=s&&s.running?"Resume":"Pause";};
$("bStep").onclick=()=>ctl("step",{});
$("bSpeed").oninput=e=>{$("speedv").textContent=e.target.value+"×";ctl("speed",{v:+e.target.value});};
$("bRegime").onchange=e=>ctl("pin",{regime:e.target.value||null});
const ENVS=["cyber","seasons","redundant","product","overlap","nonlinear","irrelevant","intent"];
$("bEnv").innerHTML=ENVS.map(v=>`<option${v==="cyber"?" selected":""}>${v}</option>`).join("");
function syncSelectors(s){const rg=$("bRegime"),cur=rg.value;rg.innerHTML=`<option value="">auto</option>`+(s.schedule||[]).map(r=>`<option${r===cur?" selected":""}>${r}</option>`).join("");if(s.config){$("bEdge").value=s.config.edge_mode||"learned";if(document.activeElement!==$("bGrow"))$("bGrow").checked=!!s.config.growth;if(ENVS.includes(s.config.env))$("bEnv").value=s.config.env;}}
$("bTop").onclick=()=>ctl("topup",{flops:1000000});
function pushSun(){ctl("sunlight",{on:$("bSun").checked,income:+$("bIncome").value||0,cap:+$("bCap").value||0});}
$("bSun").onchange=pushSun;$("bIncome").onchange=pushSun;$("bCap").onchange=pushSun;
$("bSave").onclick=async()=>{const n=prompt("checkpoint name:","manual");if(n)await ctl("save",{name:n});};
$("bRestore").onclick=async()=>{const r=await(await fetch("/api/checkpoints")).json();const n=prompt("restore which? available: "+(r.join(", ")||"none"),"manual");if(n)await ctl("restore",{name:n});};
$("bReplay").onclick=async()=>{const n=prompt("re-execute how many recorded cycles?",""+(S.snap?S.snap.cycle:0));if(n!=null)await ctl("replay",{cycles:+n});};
$("bFresh").onclick=async()=>{if(confirm("Start a fresh population?"))await ctl("fresh",{env:$("bEnv").value,edge_mode:$("bEdge").value,growth:$("bGrow").checked});};
