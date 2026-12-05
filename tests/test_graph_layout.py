"""Graph geometry regressions without driving or replacing the browser UI."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SETUP = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const labels=[],context=new Proxy({}, {get:(o,k)=>k==='fillText'?(text)=>labels.push(text):()=>{},set:(o,k,v)=>(o[k]=v,true)});
const canvas={style:{},getContext:()=>context,getBoundingClientRect:()=>({width:800,height:parseFloat(canvas.style.height)||340}),addEventListener:()=>{}};
global.document={getElementById:()=>canvas};global.devicePixelRatio=1;
for(const file of ['core','shell','canvas'])vm.runInThisContext(fs.readFileSync('demo/web/js/'+file+'.js','utf8'));
S.snap={nets:Array.from({length:8},(_,i)=>({id:'n'+i,params:41,gains:[.5,.5,.5,.5],mse:.2})),edges:[],lineage:[],runtime:{}};
S.populationPos={};S.circuitPos={};S.circuitVel={};
S.snap.nets.forEach((n,i)=>{S.circuitPos[n.id]={x:100+i*70,y:100};S.circuitVel[n.id]={x:0,y:0}});
S.pos=S.circuitPos;S.vel=S.circuitVel;S.view='forest';
'''


@unittest.skipUnless(shutil.which('node'), 'Node required for graph geometry checks')
class GraphLayoutTest(unittest.TestCase):
    def run_js(self, source):
        result = subprocess.run(['node', '-e', SETUP + source], cwd=ROOT,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_population_drawing_does_not_overwrite_communication_positions(self):
        self.run_js('''
const before=JSON.stringify(S.circuitPos);
drawForest(800,340,S.snap);
assert.strictEqual(JSON.stringify(S.circuitPos),before,'Population polluted Communication coordinates');
''')

    def test_population_canvas_has_room_for_every_root_and_its_label(self):
        self.run_js('''
sizeCanvas();drawForest(800,typeof graphHeight==='function'?graphHeight():340,S.snap);
const ys=S.snap.nets.map(n=>S.pos[n.id].y).sort((a,b)=>a-b);
for(let i=1;i<ys.length;i++)assert(ys[i]-ys[i-1]>=50,'Population node labels overlap');
''')

    def test_zero_active_edges_are_explained_instead_of_fabricated(self):
        self.run_js('''
S.view='circuit';ensureNodes(S.snap);drawCircuit(800,340,S.snap);
assert(labels.some(text=>String(text).includes('No active communication edges')));
''')

    def test_profiles_compare_real_tasks_preserving_unknowns_and_ties(self):
        self.run_js(r'''
vm.runInThisContext(fs.readFileSync('demo/web/js/panels.js','utf8'));
S.snap.nets=S.snap.nets.slice(0,3);
S.snap.schedule=['context-0','acquired-abc'];S.snap.science_cycle=42;
S.snap.science={competence:{n0:{'context-0':0,'acquired-abc':null},n1:{'context-0':.2,'acquired-abc':.1},n2:{'context-0':0,'acquired-abc':Infinity}}};
S.snap.context_labels={'acquired-abc':'membership <rule>'};
S.snap.nets[0].functional_role={description:'Researcher <evidence>',status:'procedural only'};
const html=specializationHTML(S.snap);
assert(html.includes('0.000'));assert(html.includes('—'));assert(html.includes('cycle 42'));
assert.strictEqual((html.match(/ ★<\/td>/g)||[]).length,3,'ties or zero-valued errors lost');
assert(html.includes('membership &lt;rule&gt;'));assert(html.includes('Researcher &lt;evidence&gt;'));
assert(html.includes('Unqualified'));assert(!html.includes('Infinity'));assert(!html.includes('auth focus'));
''')

    def test_lineage_resolves_retired_intermediate_parents(self):
        self.run_js('''
S.snap.nets=[{id:'n0'},{id:'n3',parent:'n2'}];
S.snap.lineage=[{child:'n1',parent:'n0'},{child:'n2',parent:'n1'},{child:'n3',parent:'n2'}];
const layout=populationColumns(S.snap);
assert.strictEqual(layout.parents.n3,'n0');assert.strictEqual(layout.columns[1][0].id,'n3');
''')

    def test_identity_uses_durable_lineage_instead_of_founder_fallback(self):
        self.run_js('''
S.snap.lineage=[{child:'n154',parent:'n29',born:876,reason:'development:bud'}];
const identity=cellLineage(S.snap,{id:'n154',parent:null,born:null});
assert.strictEqual(identity.origin,'N29');assert.strictEqual(identity.born,876);
assert.strictEqual(cellLineage(S.snap,{id:'unknown'}).origin,'not recorded');
assert.strictEqual(cellLineage(S.snap,{id:'initial',born:0}).born,0);
vm.runInThisContext(fs.readFileSync('demo/web/js/panels.js','utf8'));
S.snap.nets=[{id:'n154',parent:null,born:null,gains:[.5,.5,.5,.5],params:41,hidden:6}];
S.sel='n154';renderCellPanel();
assert(canvas.innerHTML.includes('cycle 876'));assert(canvas.innerHTML.includes('N29'));
assert(!canvas.innerHTML.includes('founder'));assert(!canvas.innerHTML.includes('cycle 0'));
''')
