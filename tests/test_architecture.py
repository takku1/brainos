"""Architecture fitness checks: drift the docs alone cannot prevent.

Covers docs/ARCHITECTURE.md § Enforced checks. Pure AST and file reads;
nothing here imports or executes the modules it inspects.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import architecture as A  # noqa: E402

CLASSES = {"active-core", "optional-capability", "integration-candidate",
           "experimental-control", "rejected", "compatibility", "environment"}
KERNEL_FORBIDDEN = ("brainos.ecology", "brainos.cognition", "brainos.capabilities",
                    "brainos.app", "brainos.experiments")


def _imports(modules):
    return {name: A.imported_names(path, name) for name, path in modules.items()}


def _hits(names, prefixes):
    return sorted(n for n in names if any(n == p or n.startswith(p + ".") for p in prefixes))


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.inventory = A.load_inventory()

    def test_every_module_classified_exactly_once(self):
        for section, modules in (("src", A.src_modules()), ("demo", A.demo_modules())):
            entries = self.inventory[section]
            with self.subTest(section=section):
                self.assertEqual(sorted(set(modules) - set(entries)), [],
                                 "unclassified modules: add them to docs/inventory.toml")
                self.assertEqual(sorted(set(entries) - set(modules)), [],
                                 "stale inventory entries")
                self.assertEqual(sorted({c for c in entries.values()} - CLASSES), [])

    def test_environment_class_is_demo_only(self):
        self.assertNotIn("environment", set(self.inventory["src"].values()))

    def test_live_path_matches_classification(self):
        live_src, live_demo = A.reachability()
        src, demo = self.inventory["src"], self.inventory["demo"]
        self.assertEqual([m for m in live_src if src[m] == "rejected"], [])
        self.assertEqual([m for m in live_demo if demo[m] == "rejected"], [])
        # Promotion onto the live path is a classification decision, not a side effect.
        self.assertEqual(sorted(m for m in live_src if src[m] == "integration-candidate"), [],
                         "integration candidate now live: reclassify it in docs/inventory.toml")


class ImportBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.src = _imports(A.src_modules())

    def test_kernel_depends_on_no_higher_layer(self):
        for name, names in self.src.items():
            if name == "brainos.kernel" or name.startswith("brainos.kernel."):
                self.assertEqual(_hits(names, KERNEL_FORBIDDEN), [], name)

    def test_package_never_imports_demo_tests_tools_or_spiral(self):
        for name, names in self.src.items():
            self.assertEqual(_hits(names, ("demo", "tests", "tools", "spiral")), [], name)

    def test_package_is_stdlib_only(self):
        for name, names in self.src.items():
            third_party = sorted({n.split(".")[0] for n in names}
                                 - set(sys.stdlib_module_names) - {"brainos", "__future__"})
            self.assertEqual(third_party, [], name)

    def test_only_runners_import_runners(self):
        for name, names in self.src.items():
            if not name.startswith("brainos.experiments"):
                self.assertEqual(_hits(names, ("brainos.experiments",)), [], name)

    def test_nothing_imports_rejected_mechanisms(self):
        rejected = [m for m, c in A.load_inventory()["demo"].items() if c == "rejected"]
        for name, names in _imports(A.demo_modules()).items():
            hits = _hits({n.removeprefix("demo.") for n in names}, rejected)
            self.assertEqual([h for h in hits if h != name], [], name)


class FrozenEvidenceTest(unittest.TestCase):
    def test_frozen_code_unchanged(self):
        recorded, actual = A.read_frozen_manifest(), A.frozen_digests()
        self.assertEqual(sorted(set(actual) - set(recorded)), [],
                         "new frozen file: record it with tools/architecture.py freeze")
        changed = sorted(p for p in recorded if actual.get(p) != recorded[p])
        self.assertEqual(changed, [], "frozen evidence code changed or removed")


if __name__ == "__main__":
    unittest.main()
