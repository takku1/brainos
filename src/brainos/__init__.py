"""BrainOS 2.0: trusted kernel + developmental ecology in one package.

Layout (docs/current/57-package-organization.md):
- brainos.kernel: contracts, store, authority, resources, development,
  governance
- brainos.ecology: cell, medium, scheduler, lifecycle, nets, edges,
  gating, topology, valuation, complement, seasons, controls, forest,
  structure
- brainos.cognition: goal0_seq (governed cognitive loop; FROZEN bytes),
  epistemic (research as a service), development, regulation,
  reliability
- brainos.kernel: + proposals (proposal lifecycle, doc 82)
- brainos.ecology: + organization, operational, interoception
- brainos.capabilities: skills (versioned executable skills, doc 82)
  NOTE: flat alias 'development' resolves to kernel.development (the
  spending protocol), shadowing cognition.development (trial
  pressures); new code imports canonical paths.
- brainos.app: runtime (composition root)
- brainos.experiments: exp1a/1b/1bc/1br/1e/1f, exp_goal0*, goal0 (deprecated)

Historical flat names (brainos.forest, brainos.store, ...) resolve
through one alias finder below instead of 31 shim files: `import
brainos.forest` returns the canonical module OBJECT (identity is
preserved, so `brainos.forest is brainos.ecology.forest` and class
identity such as Refused holds), and `python -m brainos.<flat>` runs
the canonical module as __main__. New code imports canonical paths.
"""
import importlib
import importlib.abc
import importlib.util
import sys

_ALIASES = {
    "authority": "kernel.authority",
    "cell": "ecology.cell",
    "complement": "ecology.complement",
    "contracts": "kernel.contracts",
    "controls": "ecology.controls",
    "development": "kernel.development",
    "edges": "ecology.edges",
    "exp1a": "experiments.exp1a",
    "exp1b": "experiments.exp1b",
    "exp1bc": "experiments.exp1bc",
    "exp1br": "experiments.exp1br",
    "exp1e": "experiments.exp1e",
    "exp1f": "experiments.exp1f",
    "exp_goal0": "experiments.exp_goal0",
    "exp_goal0_science": "experiments.exp_goal0_science",
    "exp_goal0_seq": "experiments.exp_goal0_seq",
    "forest": "ecology.forest",
    "gating": "ecology.gating",
    "goal0": "experiments.goal0",
    "goal0_seq": "cognition.goal0_seq",
    "lifecycle": "ecology.lifecycle",
    "medium": "ecology.medium",
    "nets": "ecology.nets",
    "proposals": "kernel.proposals",
    "resources": "kernel.resources",
    "runtime": "app.runtime",
    "scheduler": "ecology.scheduler",
    "seasons": "ecology.seasons",
    "store": "kernel.store",
    "structure": "ecology.structure",
    "topology": "ecology.topology",
    "valuation": "ecology.valuation",
}


class _FlatAliasFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Resolve brainos.<flat> to brainos.<subpackage>.<module>."""

    _saved = {}

    def _canonical(self, fullname):
        return "%s.%s" % (__name__, _ALIASES[fullname.rpartition(".")[2]])

    def find_spec(self, fullname, path=None, target=None):
        head, _, tail = fullname.rpartition(".")
        if head == __name__ and tail in _ALIASES:
            return importlib.util.spec_from_loader(fullname, self,
                                                   origin="alias")
        return None

    def create_module(self, spec):
        mod = importlib.import_module(self._canonical(spec.name))
        self._saved[spec.name] = mod.__spec__
        return mod

    def exec_module(self, module):
        # The import system stamps the alias spec onto the module;
        # restore the canonical spec so the module stays one object
        # with one identity (reload, pickling, introspection).
        for name, spec in list(self._saved.items()):
            if module.__spec__ is not None and module.__spec__.name == name:
                module.__spec__ = spec
                del self._saved[name]

    def get_code(self, fullname):
        """`python -m brainos.<flat>`: run the canonical module."""
        src = ("import runpy\n"
               "runpy.run_module(%r, run_name='__main__', alter_sys=True)\n"
               % self._canonical(fullname))
        return compile(src, "<brainos-alias>", "exec")

    def is_package(self, fullname):
        return False


if not any(isinstance(f, _FlatAliasFinder) for f in sys.meta_path):
    sys.meta_path.append(_FlatAliasFinder())

from .app.runtime import Runtime  # noqa: E402

__all__ = ["Runtime"]
