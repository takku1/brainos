"use strict";
// Shared state, palette and HTML/number helpers.
const $=id=>document.getElementById(id);
const C={teal:"#a5c8a6",lav:"#b7b7c6",blue:"#a8bcca",amber:"#d9b77e",mint:"#c6e2b9",red:"#e5a19a",muted:"#96a59d"};
const S={snap:null,view:"overview",forestMode:"lineage",sel:null,selEdge:null,selProp:null,
  pos:{},vel:{},populationPos:{},circuitPos:{},circuitVel:{},pulse:{},parts:[],detail:null,hist:null,feedSeen:new Set(),consAgg:null,
  liveMode:true,histCycle:null,histData:null,cellSample:0};

function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));}
function fmt(n){if(n==null||!isFinite(n))return "–";if(Math.abs(n)>=1e6)return (n/1e6).toFixed(1)+"M";if(Math.abs(n)>=1e3)return (n/1e3).toFixed(1)+"k";return (+n).toFixed(3);}
function fmtInt(n){if(n==null||!isFinite(n))return "–";if(Math.abs(n)>=1e6)return (n/1e6).toFixed(1)+"M";if(Math.abs(n)>=1e4)return (n/1e3).toFixed(1)+"k";return String(Math.round(n));}
function pct(v){return v==null||!isFinite(v)?"–":(v*100).toFixed(0)+"%";}
function tag(txt,cls){return `<span class="tag ${cls||""}">${esc(txt)}</span>`;}
function specColor(g){if(!g||!g.length)return C.amber;const g1=(g[0]||0)+(g[1]||0),g2=(g[2]||0)+(g[3]||0),m=Math.max(...g);if(m<0.55)return C.amber;if(g1-g2>0.15)return C.teal;if(g2-g1>0.15)return C.blue;return C.lav;}
function cellLineage(s,n){
  const record=(s.lineage||[]).find(r=>r.child===n.id);
  const parent=record?record.parent:n.parent,born=record?record.born:n.born;
  const reason=record?record.reason:n.lineage_reason;
  return {parent,born,reason,origin:parent?String(parent).toUpperCase():(reason||(born===0?"initial cell":"not recorded"))};
}
function tbl(headers,rows,rowAttrs){return `<table><tr>${headers.map(h=>`<th>${esc(h)}</th>`).join("")}</tr>`+rows.map((r,i)=>`<tr${rowAttrs&&rowAttrs[i]?` ${rowAttrs[i]}`:""}>${r.map(c=>`<td${c[1]?` class="${c[1]}"`:""}${c[2]?` style="${c[2]}"`:""}>${c[0]}</td>`).join("")}</tr>`).join("")+`</table>`;}
function bar(frac,color){return `<div style="height:9px;background:#192534;border-radius:2px;flex:1"><div style="height:9px;width:${Math.max(0,Math.min(100,(frac||0)*100))}%;background:${color};border-radius:2px"></div></div>`;}
function kvList(o,f,top){const e=Object.entries(o||{}).sort((a,b)=>b[1]-a[1]).slice(0,top||99);return e.length?e.map(([k,v])=>esc(k)+" "+(f?fmt(v):esc(v))).join(" · "):"–";}
