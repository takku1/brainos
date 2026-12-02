"use strict";
// DISCOVERY view: the doc 99 learner running beside the forest. Shows
// which distinctions it has formed per source (and whether each was
// taught, induced or verified), how it spends its metered operations,
// and an operator-side check against hidden simulator truth.

function provTag(p){return tag(p||"?",p==="taught"?"info":p==="induced"?"ok":p==="verified"?"ok":"");}

function renderDiscovery(){
  const s=S.snap,el=$("discoverypanel");if(!s||!el)return;
  const d=s.concept_discovery;
  if(!d){el.innerHTML=`<h2>DISCOVERY</h2><p class="note">Concept discovery runs only in cyber runs.</p>`;return;}
  const x=d.external||{};
  const use=d.source_use||{};const useTot=Object.values(use).reduce((a,b)=>a+b,0)||1;
  const sources=(d.sources||Object.keys(d.concepts||{})).slice().sort();
  const rows=sources.map(src=>{
    const cs=(d.concepts||{})[src]||[];
    const kinds=new Set(cs.map(c=>c.provenance));
    return [[`<b>${esc(src)}</b>`],
      [cs.length?cs.map(c=>`<span style="white-space:nowrap">{${esc(c.members.join(","))}} ${provTag(c.provenance)}</span>`).join(" "):"<span class='note' style='margin:0'>no concept yet</span>"],
      [cs.length],
      [`<div style="display:flex;gap:6px;align-items:center">${bar((use[src]||0)/useTot,C.teal)}<span>${pct((use[src]||0)/useTot)}</span></div>`],
      [kinds.has("taught")&&kinds.size===1?"taught decomposition":cs.length>1?"distinctions formed":cs.length===1?"one undifferentiated concept":"–"]];
  });
  const changes=(d.changes||[]).slice().reverse().map(c=>`<div style="font-size:11px">${tag(c.op||"change","")} ${esc(c.scope||"")} · ${c.created&&c.created.length?"created "+esc(c.created.join(",")):""} ${c.retired&&c.retired.length?"retired "+esc(c.retired.join(",")):""} <span class="note" style="margin:0">held-out gain ${c.heldout_gain==null?"–":(+c.heldout_gain).toFixed(3)} · ${esc(c.samples??"")} samples</span></div>`).join("")||`<p class="note">no refinements yet.</p>`;
  el.innerHTML=`<h2>CONCEPT DISCOVERY <span class="note" style="margin:0">src cognition.concepts + acquisition · label-free Estate · every operation governed</span></h2>
  <div class="kv"><span>steps · world tick</span><b>${d.steps} · ${d.tick}</b></div>
  <div class="kv"><span>routes (supplied tasks · own inquiries)</span><b>${(d.routes||{}).task||0} · ${(d.routes||{}).inquiry||0}</b></div>
  <div class="kv"><span>net value per step (recent)</span><b>${d.net_per_step==null?"–":(+d.net_per_step).toFixed(2)}</b></div>
  <div class="kv"><span>operation units spent · available</span><b>${fmtInt(d.units&&d.units.spent)} · ${fmtInt(d.units&&d.units.available)} ${d.balanced===true?"<span style='color:var(--mint)'>balanced ✓</span>":d.balanced===false?"<span style='color:var(--red)'>IMBALANCED</span>":""}</b></div>
  ${d.refused?`<div class="kv"><span>last refusal</span><b style="color:var(--amber)">${esc(d.refused)}</b></div>`:""}
  <p class="note">The learner sees only operation receipts: which source reported which value, what it did, and how service changed. Each concept is a set of observed values it treats alike. <b>taught</b> = supplied by an operator task and still revisable; <b>induced</b> = formed by held-out split/merge with a complexity cost.</p>
  <h3 style="font-size:11px;letter-spacing:1px;color:var(--hi);margin:8px 0 4px">DISTINCTIONS BY SOURCE</h3>
  ${tbl(["source","concepts {values}","#","use (recent)","reading"],rows)}
  <div class="devgrid" style="margin-top:10px">
    <div><h3>RECENT REFINEMENTS</h3>${changes}</div>
    <div><h3>EXTERNAL CHECK (operator-side truth)</h3>
      <div class="kv"><span>informative source (hidden from learner)</span><b>${esc(x.useful_source||"–")}</b></div>
      <div class="kv"><span>ARI of its concepts vs hidden drivers</span><b>${x.ari==null?"–":(+x.ari).toFixed(2)}</b></div>
      <div class="kv"><span>scored recent queries</span><b>${x.scored??"–"}</b></div>
      <p class="note">Scored by the simulator-side evaluator; never passed to the learner, its port or the journal. When that source's concepts are taught, this measures retention of the supplied rule, not discovery (doc 100).</p></div>
  </div>`;
}
RENDER.discovery=renderDiscovery;
