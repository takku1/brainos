"use strict";
// JavaScript behavior tests with a small DOM fixture; no browser automation.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm"),path=require("node:path"),test=require("node:test");
const root=path.resolve(__dirname,"../demo/web/js");
function setup(){
  const elements=new Map();
  function element(id){if(!elements.has(id))elements.set(id,{innerHTML:"",textContent:"",hidden:true,dataset:{},value:"",children:[],get lastChild(){return {remove:()=>this.children.pop()};},querySelectorAll:()=>[],prepend(child){this.children.unshift(child);},getContext:()=>({})});return elements.get(id);}
  const context=vm.createContext({console,Set,Date,document:{getElementById:element,createElement:()=>({}),activeElement:null},module:{exports:{}},fetch:async()=>{throw Error("offline");}});
  for(const file of ["core.js","workbench.js"])vm.runInContext(fs.readFileSync(path.join(root,file),"utf8"),context,{filename:file});
  const run=code=>vm.runInContext(code,context);
  return {context,element,run,load:file=>vm.runInContext(fs.readFileSync(path.join(root,file),"utf8"),context,{filename:file})};
}
test("missing state remains unknown and malformed schema falls back",()=>{
  const {run}=setup();
  assert.equal(run("Workbench.project({}).work.owner_reported"),false);
  assert.equal(run("Workbench.project({observatory:{schema:1}}).mission.purpose_reference"),null);
});
test("legacy history is not counted as running work or current participants",()=>{
  const {run,context}=setup();
  context.sample={nets:[{id:"n0"}],runtime:{scheduler_cells:1,cells:{n0:{}},lifecycle:{states:{active:514}}},framework:{activities:{recent:Array(16).fill({status:"completed"})}}};
  assert.equal(run("Workbench.project(sample).population.scheduled"),1);
  assert.equal(run("Workbench.project(sample).work.jobs.length"),0);
  assert.equal(run("Workbench.project(sample).work.recent_receipts.length"),16);
  assert.equal(run("Workbench.project(sample).work.owner_reported"),false);
});
test("overview escapes observed content",()=>{
  const {run,element}=setup();
  run('S.snap={env:"<img src=x onerror=boom>",nets:[]};renderOverview();');
  assert.ok(element("overviewpanel").innerHTML.includes("&lt;img"));
  assert.ok(!element("overviewpanel").innerHTML.includes("<img"));
});

test("overview projects the declared profile and agenda without inventing qualification",()=>{
  const {run,element}=setup();
  run('S.snap={nets:[],config:{integration_profile:{id:"minimal-origin-v1",agenda:{policy:"<script>"},qualification:"O1-O4 unqualified"}}};renderOverview();');
  const html=element("overviewpanel").innerHTML;
  assert.ok(html.includes("minimal-origin-v1"));
  assert.ok(html.includes("O1-O4 unqualified"));
  assert.ok(html.includes("&lt;script&gt;"));
  assert.ok(!html.includes("<script>"));
});
test("history never displays current owner state as historical",()=>{
  const {run,element}=setup();
  run('S.snap={nets:[]};S.liveMode=false;S.histCycle=8;renderOverview();renderWork();');
  assert.ok(element("overviewpanel").innerHTML.includes("Historical frame selected"));
  assert.ok(!element("workpanel").innerHTML.includes("<table>"));
});
test("ambiguous command failures stay visible and are not retried",async()=>{
  const {run,element,load,context}=setup();let calls=0;
  context.fetch=async()=>{calls++;throw Error("offline");};
  load("controls.js");
  const result=await run('ctl("step")');
  assert.equal(result.outcome,"unknown");assert.equal(calls,1);
  assert.equal(element("commandStatus").hidden,false);
  assert.equal(element("commandStatus").dataset.state,"error");
});
test("repeated snapshot polling does not duplicate event or edge rows",()=>{
  const {run,element,load,context}=setup();load("feed.js");
  context.sample={cycle:1,run:{id:"a"},edges:[{id:"e",source:"n0",target:"n1",delta:1}],events:[{seq:1,cycle:1,kind:"held",net:"n0"}]};
  run("renderFeed(sample);renderFeed(sample);");
  assert.equal(element("feed").children.length,2);
  run('for(let seq=2;seq<1300;seq++)renderFeed({...sample,edges:[],events:[{seq,cycle:seq,kind:"held",net:"n0"}]});');
  assert.ok(run("S.feedSeen.size")<=1024);
});

test("development reports blocked diagnosis without inferring absence of need",()=>{
  const {run,element,load,context}=setup();context.RENDER={};load("development.js");
  run('S.snap={nets:[],schedule:[],development:{every:12,max_cells:8,flops_charged:10,flops_unfunded:0,windows:[{window:1,stage:"diagnosis",refused:"development reserve exhausted"}],needs:[{target:"n0",context:"<img src=x>",status:"blocked",reason:"development reserve exhausted"}]}};renderDevelopment();');
  const html=element("developmentpanel").innerHTML;
  assert.ok(html.includes("development reserve exhausted"));
  assert.ok(!html.includes("none above threshold"));
  assert.ok(html.includes("diagnosis"));
  assert.ok(html.includes("&lt;img"));
  assert.ok(!html.includes("<img"));
});

test("development separates candidate outcomes from unknown lifetime value",()=>{
  const {run,element,load,context}=setup();context.RENDER={};load("development.js");
  run('S.snap={nets:[],schedule:[],development:{every:12,max_cells:8,windows:[],decision:{stage:"complete",needs:[{kind:"saturation",target:"n0",hypotheses:[{id:"insufficient-training",status:"unresolved"},{id:"capacity-limit",status:"unresolved"}]}],opportunities:[{operation:"grow",target:"n0",status:"rejected",net_value:null,outcome:{control_loss:0,candidate_loss:0.3,compute_flops:50}}]}}};renderDevelopment();');
  const html=element("developmentpanel").innerHTML;
  assert.ok(html.includes("insufficient-training"));
  assert.ok(html.includes("capacity-limit"));
  assert.ok(html.includes("rejected"));
  assert.ok(html.includes("unknown"));
  assert.ok(html.includes("0.0000"));
});

test("development shows matched ceilings and independent confirmation safely",()=>{
  const {run,element,load,context}=setup();context.RENDER={};load("development.js");
  run('S.snap={nets:[],schedule:[],development:{windows:[],decision:{comparison:{ceiling_flops:4000,selected:"<script>",confirmation:{control_loss:1,candidate_loss:0.5,cost_penalty:0.1,accepted:true}},opportunities:[{operation:"branch",status:"adopted",actual_flops:3900,ceiling_flops:4000,selection_loss:0.4,cost_future:{execution_flops:10000,maintenance_units:200,promotion_flops:0}}]}}};renderDevelopment();');
  const html=element("developmentpanel").innerHTML;
  assert.ok(html.includes("MATCHED DEVELOPMENTAL ALTERNATIVES"));
  assert.ok(html.includes("3900 / 4000"));
  assert.ok(html.includes("Confirmation: control 1.0000, candidate 0.5000"));
  assert.ok(html.includes("&lt;script&gt;"));
  assert.ok(!html.includes("<script>"));
});

test("cell topology renders second layers, parallel paths and skip links",()=>{
  const {run,load,context}=setup();let labels=[],skips=0;
  context.cv={addEventListener:()=>{}};
  context.ctx=new Proxy({}, {get:(_,name)=>name==="fillText"?(text)=>labels.push(text):name==="quadraticCurveTo"?()=>skips++:()=>{},set:()=>true});
  load("canvas.js");
  run('S.sel="n0";S.cellSample=0;S.detail={id:"n0",params:80,architecture:{widths:[4,3,2,2,1]},samples:[{activations:{output:[0.7]}}],network:{nodes:[{id:"inputs",label:"masked inputs",depth:0,values:[0,0,0,0]},{id:"hidden-1",label:"hidden 1",depth:1,values:[0,0,0]},{id:"hidden-2",label:"hidden 2",depth:2,values:[0,0]},{id:"path-0",label:"tanh path 1",depth:3,values:[0,0]},{id:"path-1",label:"tanh path 2",depth:3,values:[0,0]},{id:"sum-0",label:"residual sum",depth:4,values:[0,0]},{id:"output",label:"output",depth:5,values:[0]}],links:[{source:"hidden-2",target:"sum-0",kind:"skip",diagonal:1}]}};drawCell(900,500);');
  assert.ok(labels.includes("hidden 2"));
  assert.ok(labels.includes("tanh path 1"));
  assert.ok(labels.includes("tanh path 2"));
  assert.ok(labels.includes("0.700"));
  assert.equal(skips,2);
});
