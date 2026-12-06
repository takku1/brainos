"use strict";
// View chrome and tab switching.
// One registry: a view is a nav button (data-v), a <div id="{v}panel">,
// and a renderer here. Renderers are looked up at call time, so view
// modules may load after this file.
const VIEWS=[...document.querySelectorAll("#views button[data-v]")].map(b=>b.dataset.v);
const RENDER={overview:()=>renderOverview(),work:()=>renderWork(),health:()=>renderHealth(),intent:()=>renderIntent(),
  development:()=>renderDevelopment(),forest:()=>renderForestPanel(),
  circuit:()=>renderCircuitPanel(),cell:()=>renderCellPanel(),
  science:()=>renderScience(),telemetry:()=>renderTelemetry(),
  cyber:()=>renderCyber()};
function renderActiveTab(){const r=RENDER[S.view];if(r)r();}

function setViewChrome(){
  document.body.dataset.view=S.view;
  $("viewq").textContent=VIEWQ[S.view]||"";
  const specialization=S.view==="forest"&&S.forestMode==="spec";
  const canvasView=["forest","circuit","cell"].includes(S.view);
  const hasCanvas=canvasView&&!specialization;
  $("canvaswrap").style.display=canvasView?"flex":"none";
  $("graph").style.display=hasCanvas?"block":"none";
  if(hasCanvas)sizeCanvas();
  const lg=$("legend");
  lg.innerHTML=specialization?"Rows = tasks · columns = cells · lower error is better · highlighted = lowest measured error in that row · — = unmeasured":(LEGENDS[S.view]||"");lg.style.display=(specialization||LEGENDS[S.view])?"block":"none";
  const sb=$("subbar");
  if(S.view==="forest"){
    sb.innerHTML=`View mode: <button id="fmLin" class="${S.forestMode==="lineage"?"on":""}">Lineage & Lifecycle</button><button id="fmSpec" class="${S.forestMode==="spec"?"on":""}">Functional Specialization</button><span class="note" style="margin:0 0 0 8px">Structural organization only (message traffic lives in CIRCUIT).</span>`;
    $("fmLin").onclick=()=>{S.forestMode="lineage";setViewChrome();renderActiveTab();};
    $("fmSpec").onclick=()=>{S.forestMode="spec";setViewChrome();renderActiveTab();};
  }else if(S.view==="circuit"){
    sb.innerHTML=`<span>${S.sel?`Filtered to <b>${esc(S.sel.toUpperCase())}</b> neighborhood <button id="clrSel">Show all</button>`:"Click a cell to isolate its connections, or an edge to inspect economics."}</span>`;
    if($("clrSel"))$("clrSel").onclick=()=>{S.sel=null;setViewChrome();renderInspector();};
  }else if(S.view==="cell"){
    const nets=(S.snap&&S.snap.nets)||[];
    sb.innerHTML=`Cell: `+nets.map(n=>`<button class="${S.sel===n.id?"on":""}" data-pick="${esc(n.id)}">${esc(n.id.toUpperCase())}</button>`).join("")+`<button id="bNextSample" style="margin-left:auto">Next sample (#${S.cellSample})</button>`;
    sb.querySelectorAll("[data-pick]").forEach(b=>b.onclick=()=>{S.sel=b.dataset.pick;S.selEdge=null;fetchDetail(S.sel);fetchHistory(S.sel);setViewChrome();renderActiveTab();renderInspector();});
    if($("bNextSample"))$("bNextSample").onclick=()=>{S.cellSample++;setViewChrome();};
  }else sb.innerHTML="";
  VIEWS.forEach(v=>{
    const el=$(v+"panel");if(el)el.style.display=(S.view===v?"block":"none");
  });
}

function switchTab(v){
  document.querySelectorAll("#views button[data-v]").forEach(x=>x.classList.toggle("on",x.dataset.v===v));
  S.view=v;
  document.querySelectorAll("#views button[data-v]").forEach(x=>x.setAttribute("aria-pressed",String(x.dataset.v===v)));
  if(v==="cell"&&!S.sel&&S.snap&&S.snap.nets.length){S.sel=S.snap.nets[0].id;fetchDetail(S.sel);fetchHistory(S.sel);}
  setViewChrome();
  if(v==="telemetry")fetchTelemetry().then(renderActiveTab);
  else renderActiveTab();
  renderInspector();
}
document.querySelectorAll("#views button[data-v]").forEach(b=>b.onclick=()=>switchTab(b.dataset.v));
setViewChrome();



