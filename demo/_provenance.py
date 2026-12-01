"""Import provenance: prove experiment runners load the repo's own src.

BrainOS is pip-installed editable from this repo, so a stray
checkout (a candidate directory, a thermal copy) can silently load
the wrong engine while running the right experiment. Every runner
calls assert_brainos_origin() right after setting up sys.path: the
loaded brainos package must live under this checkout's src/.
"""
from pathlib import Path


def assert_brainos_origin(expected_src):
    import brainos
    actual = Path(brainos.__file__).resolve()
    expected = Path(expected_src).resolve()
    if actual != expected / "brainos" / "__init__.py" \
            and expected not in actual.parents:
        raise RuntimeError(
            "brainos loaded from %s, not this checkout (%s); "
            "refusing to run a mixed provenance experiment"
            % (actual, expected))
    return actual
