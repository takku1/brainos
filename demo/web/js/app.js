"use strict";
// Start the live stream last: every renderer is defined by now.
// SSE connection
let es=null,StreamState="connecting",PollBusy=false;
function updateConnection(){
  const el=$("connection"),text=$("connectionText"),time=$("frameTime");if(!el||!text||!time)return;
  const s=S.snap,age=S.receivedAt?Math.max(0,(Date.now()-S.receivedAt)/1000):null;
  const stale=!!s&&s.running&&age>Math.max(15,3/Math.max(0.1,s.speed||1));
  el.dataset.state=stale?"stale":StreamState;
  if(stale)text.textContent="State is stale · waiting for a newer frame";
  else if(StreamState==="connected")text.textContent=s&&!s.running?"Connected · run paused":"Connected · live state stream";
  else if(StreamState==="polling")text.textContent="HTTP update mode · stream not available";
  else if(s)text.textContent="Stream reconnecting · last reported state retained";
  else text.textContent="Connecting to the run · no state received yet";
  time.textContent=s?`${s.frame&&s.frame.source==="committed-cycle"?"Committed":"Reported"} c${s.cycle} · received ${age<2?"now":Math.floor(age)+"s ago"}`:"No frame received";
}
async function pollSnapshot(){
  if(PollBusy)return;PollBusy=true;
  const controller=typeof AbortController!=="undefined"?new AbortController():null;
  const timer=controller?setTimeout(()=>controller.abort(),12000):null;
  try{
    const response=await fetch("/api/snapshot",controller?{signal:controller.signal}:{});
    if(!response.ok)throw new Error("snapshot request refused");
    await onSnap(await response.json(),"http");
    if(!es)StreamState="polling";
  }catch(error){if(!es)StreamState="disconnected";}
  finally{if(timer!==null)clearTimeout(timer);PollBusy=false;updateConnection();}
}
for(const id of ["bPause","bStep"]){if($(id))$(id).disabled=true;}
if(typeof EventSource!=="undefined"){
  es=new EventSource("/api/stream");
  es.onopen=()=>{StreamState="connected";updateConnection();};
  es.onmessage=async ev=>{try{const m=JSON.parse(ev.data);if(m.type==="snapshot")await onSnap(m.snapshot,"stream");}catch(error){StreamState="disconnected";$("connectionText").textContent="Invalid state frame · previous state retained";}};
  es.onerror=()=>{StreamState="disconnected";$("rundot").className="dot down";updateConnection();};
}
pollSnapshot();
setInterval(()=>{updateConnection();if(StreamState!=="connected")pollSnapshot();},5000);

