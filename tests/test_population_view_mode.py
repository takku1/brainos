"""Population mode controls must survive switching to the task-profile view."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PopulationViewModeTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node required for view-switch checks')
    def test_specialization_keeps_mode_controls_and_switches_back(self):
        script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const elements=new Map();
function element(id){
  if(!elements.has(id))elements.set(id,{style:{},dataset:{},innerHTML:'',textContent:'',querySelectorAll:()=>[]});
  return elements.get(id);
}
const context=vm.createContext({Set,Date,console,
  document:{body:{dataset:{}},getElementById:element,querySelectorAll:()=>[]},
  VIEWQ:{},LEGENDS:{},sizeCanvas:()=>{},renderForestPanel:()=>{},renderInspector:()=>{}});
vm.runInContext(fs.readFileSync('demo/web/js/core.js','utf8'),context);
vm.runInContext('S.view="forest";S.forestMode="lineage";',context);
vm.runInContext(fs.readFileSync('demo/web/js/views.js','utf8'),context);
for(let round=0;round<3;round++){
  element('fmSpec').onclick();
  assert.notEqual(element('canvaswrap').style.display,'none','mode selector parent must remain visible');
  assert.equal(element('graph').style.display,'none','specialization hides only the graph');
  assert.ok(element('subbar').innerHTML.includes('Lineage & Lifecycle'));
  assert.equal(element('legend').style.display,'block');
  element('fmLin').onclick();
  assert.equal(vm.runInContext('S.forestMode',context),'lineage');
  assert.equal(element('canvaswrap').style.display,'flex');
  assert.equal(element('graph').style.display,'block');
}
'''
        result = subprocess.run(['node', '-e', script], cwd=ROOT, capture_output=True,
                                text=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
