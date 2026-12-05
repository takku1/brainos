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
