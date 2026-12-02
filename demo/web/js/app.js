"use strict";
// Start the live stream last: every renderer is defined by now.
// SSE connection
let es=null;
if(typeof EventSource!=="undefined"){
  es=new EventSource("/api/stream");
  es.onmessage=ev=>{const m=JSON.parse(ev.data);if(m.type==="snapshot")onSnap(m.snapshot);};
  es.onerror=()=>{$("runstate").textContent="disconnected";$("rundot").className="dot down";};
}

