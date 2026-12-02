"""G4 fixture (demo/communication_slice.py): deterministic, conserving,
complete overhead accounting, and lineage that never inflates B's
independent support beyond what was actually observed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "demo"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import communication_slice as C  # noqa: E402


class SliceTest(unittest.TestCase):
    def test_small_run(self):
        r1 = C.main(["--seeds", "2", "--first-seed", "7"])
        r2 = C.main(["--seeds", "2", "--first-seed", "7"])
        strip = lambda r: [(x["arm"], x["scenario"], x["seed"], x["spent"],
                            x["err_b"]) for x in r["rows"]]
        self.assertEqual(strip(r1), strip(r2))             # deterministic
        for row in r1["rows"]:
            self.assertTrue(row["audit_balanced"])
            self.assertEqual(sum(row["by"].values()), row["spent"])
            if row["arm"] == "exchange":
                # A's 20 samples are 20 observations of ONE source; B's
                # private observation adds one more of each.
                self.assertEqual(row["support_b"],
                                 {"observations": C.SAMPLES + 1,
                                  "sources": 2})
                self.assertEqual(row["queries"], C.SAMPLES)
            if row["arm"] == "independent":
                self.assertEqual(row["queries"], 2 * C.SAMPLES)


if __name__ == "__main__":
    unittest.main()
