"""Historical flat names resolve through one alias finder (no shim
files): same module object, same class identity, canonical spec kept,
and `python -m brainos.<flat>` still runs."""
import importlib
import subprocess
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import brainos  # noqa: E402


class FlatAliasTest(unittest.TestCase):
    def test_every_alias_is_the_canonical_object(self):
        for flat, canon in brainos._ALIASES.items():
            a = importlib.import_module("brainos." + flat)
            c = importlib.import_module("brainos." + canon)
            self.assertIs(a, c, flat)
            self.assertEqual(c.__spec__.name, "brainos." + canon)

    def test_class_identity_and_from_imports(self):
        from brainos.contracts import Refused
        from brainos.kernel.contracts import Refused as Canon
        self.assertIs(Refused, Canon)
        from brainos import gating
        from brainos.ecology import gating as g2
        self.assertIs(gating, g2)

    def test_no_shim_files_remain(self):
        flat = [p.stem for p in (SRC / "brainos").glob("*.py")
                if p.stem != "__init__"]
        self.assertEqual(flat, [])

    def test_python_m_runs_through_alias(self):
        r = subprocess.run([sys.executable, "-m", "brainos.seasons"],
                           cwd=str(SRC), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
