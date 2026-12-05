"""Exercise the shipped JavaScript without adding a browser dependency."""
from pathlib import Path
import shutil
import subprocess
import unittest


class WorkbenchJavaScriptTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is required for JavaScript behavior checks')
    def test_javascript_behavior(self):
        result = subprocess.run(
            [shutil.which('node'), '--test', str(Path(__file__).with_name('observatory_workbench_ui.cjs'))],
            capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
