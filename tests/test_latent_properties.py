"""SVD invariants across small dense, rectangular and deficient matrices."""
import copy
import math
import sys
import unittest
from pathlib import Path

from hypothesis import example, given, settings
from hypothesis import strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from brainos.ecology.latent import orthogonality_error, svd


@st.composite
def matrices(draw):
    rows = draw(st.integers(1, 8))
    cols = draw(st.integers(1, 8))
    row = st.lists(st.integers(-5, 5).map(float), min_size=cols, max_size=cols)
    return draw(st.lists(row, min_size=rows, max_size=rows))


class SvdPropertiesTest(unittest.TestCase):
    @settings(max_examples=80, deadline=None, derandomize=True)
    @given(matrices())
    @example([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    @example([[1.0, 2.0, 3.0], [2.0, 4.0, 6.0]])
    def test_reconstruction_energy_orthogonality_and_input_ownership(self, matrix):
        before = copy.deepcopy(matrix)
        u, singular, vt = svd(matrix)
        self.assertEqual(matrix, before)
        self.assertEqual(singular, sorted(singular, reverse=True))
        for i, row in enumerate(matrix):
            for j, expected in enumerate(row):
                actual = sum(u[i][k] * s * vt[k][j]
                             for k, s in enumerate(singular))
                self.assertAlmostEqual(actual, expected, delta=1e-8)
        energy = sum(x * x for row in matrix for x in row)
        self.assertTrue(math.isclose(sum(s * s for s in singular), energy,
                                     rel_tol=1e-10, abs_tol=1e-10))
        self.assertLess(orthogonality_error(u), 1e-8)
        self.assertLess(orthogonality_error(vt), 1e-8)
        # Mutating a returned factor must not mutate the caller's matrix.
        u[0][0] += 1.0
        vt[0][0] += 1.0
        self.assertEqual(matrix, before)


if __name__ == "__main__":
    unittest.main()
