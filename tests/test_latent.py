"""brainos.ecology.latent: closed-form latent key alignment (doc 105).

Math properties first (exact recovery, orthogonality, composition),
then a small end-to-end run of the Plato's Key fixture on TinyNet
cells checking only the direction of the controls, never a threshold
from the engineering run."""
import json
import math
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from brainos.ecology import latent as L  # noqa: E402
from brainos.ecology.latent import (compose, fit_hub, fit_ridge,  # noqa: E402
                                    fit_rotation, mknn, orthogonality_error,
                                    random_rotation, svd)


def rand_mat(rng, r, c):
    return [[rng.gauss(0, 1) for _ in range(c)] for _ in range(r)]


def rand_orth(rng, r, c):
    U, _, Vt = svd(rand_mat(rng, r, c))
    return L._matmul(U, Vt)


def close(a, b, tol=1e-8):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


class SvdTest(unittest.TestCase):
    def test_reconstructs_square_tall_wide_and_rank_deficient(self):
        rng = random.Random(1)
        cases = [rand_mat(rng, 6, 6), rand_mat(rng, 9, 4), rand_mat(rng, 3, 8)]
        low = L._matmul(rand_mat(rng, 7, 2), rand_mat(rng, 2, 5))  # rank 2
        cases.append(low)
        for M in cases:
            U, S, Vt = svd(M)
            self.assertEqual(S, sorted(S, reverse=True))
            R = L._matmul([[u * s for u, s in zip(row, S)] for row in U], Vt)
            for a, b in zip(R, M):
                self.assertTrue(close(a, b, 1e-9))
            self.assertLess(orthogonality_error(U), 1e-9)
            self.assertLess(orthogonality_error(Vt), 1e-9)


class RotationTest(unittest.TestCase):
    def test_recovers_known_rotation_scale_and_shift(self):
        rng = random.Random(2)
        d = 6
        R = rand_orth(rng, d, d)
        ZA = rand_mat(rng, 40, d)
        shift = [rng.gauss(0, 1) for _ in range(d)]
        ZB = [[2.5 * v + s for v, s in zip(L._matvec(R, z), shift)] for z in ZA]
        m = fit_rotation(ZA, ZB)
        self.assertAlmostEqual(m.scale, 2.5, places=9)
        self.assertLess(orthogonality_error(m.W), 1e-9)
        for z, zb in zip(ZA, ZB):
            self.assertTrue(close(m.apply(z), zb, 1e-8))

    def test_reflection_is_allowed(self):
        rng = random.Random(3)
        ZA = rand_mat(rng, 20, 3)
        ZB = [[-z[0], z[1], z[2]] for z in ZA]
        m = fit_rotation(ZA, ZB, scale=False)
        for z, zb in zip(ZA, ZB):
            self.assertTrue(close(m.apply(z), zb, 1e-9))

    def test_different_widths_semi_orthogonal(self):
        rng = random.Random(4)
        P = rand_orth(rng, 9, 5)              # embed 5 -> 9
        ZA = rand_mat(rng, 30, 5)
        ZB = [L._matvec(P, z) for z in ZA]
        up = fit_rotation(ZA, ZB)
        down = fit_rotation(ZB, ZA)
        self.assertEqual((up.d_in, up.d_out, down.d_in, down.d_out), (5, 9, 9, 5))
        self.assertLess(orthogonality_error(up.W), 1e-9)
        for z, zb in zip(ZA, ZB):
            self.assertTrue(close(up.apply(z), zb, 1e-8))
            self.assertTrue(close(down.apply(zb), z, 1e-8))

    def test_wrong_width_refused(self):
        rng = random.Random(5)
        m = fit_rotation(rand_mat(rng, 10, 3), rand_mat(rng, 10, 4))
        with self.assertRaises(ValueError):
            m.apply([0.0] * 4)
        with self.assertRaises(ValueError):
            fit_rotation(rand_mat(rng, 10, 3), rand_mat(rng, 9, 3))

    def test_record_is_json_and_digest_names_fit_data(self):
        rng = random.Random(6)
        ZA, ZB = rand_mat(rng, 12, 3), rand_mat(rng, 12, 3)
        a, b = fit_rotation(ZA, ZB), fit_rotation(ZA, ZB)
        self.assertEqual(a.fit_digest, b.fit_digest)
        ZB2 = [list(r) for r in ZB]
        ZB2[0][0] += 1e-3
        self.assertNotEqual(a.fit_digest, fit_rotation(ZA, ZB2).fit_digest)
        rec = json.loads(json.dumps(a.record()))
        self.assertEqual(rec["kind"], "rotation")
        self.assertGreater(rec["fit_flops"], 0)
        self.assertNotIn("W", rec)


class ComposeRidgeHubTest(unittest.TestCase):
    def test_compose_equals_sequential_application(self):
        rng = random.Random(7)
        ZA, ZB, ZC = rand_mat(rng, 25, 4), rand_mat(rng, 25, 6), rand_mat(rng, 25, 5)
        ab, bc = fit_rotation(ZA, ZB), fit_rotation(ZB, ZC)
        ac = compose(ab, bc)
        for z in ZA[:5]:
            self.assertTrue(close(ac.apply(z), bc.apply(ab.apply(z)), 1e-9))
        with self.assertRaises(ValueError):
            compose(ab, ab)

    def test_ridge_recovers_linear_map(self):
        rng = random.Random(8)
        W = rand_mat(rng, 3, 4)
        ZA = rand_mat(rng, 60, 4)
        ZB = [L._matvec(W, z) for z in ZA]
        m = fit_ridge(ZA, ZB, lam=1e-10)
        for z, zb in zip(ZA[:5], ZB[:5]):
            self.assertTrue(close(m.apply(z), zb, 1e-6))

    def test_hub_round_trip_for_rotated_copies(self):
        rng = random.Random(9)
        base = rand_mat(rng, 30, 4)
        spaces = {}
        for name, d in (("a", 4), ("b", 6), ("c", 5)):
            P = rand_orth(rng, d, 4)
            spaces[name] = [[1.7 * v for v in L._matvec(P, z)] for z in base]
        hub = fit_hub(spaces, 4)
        for a in spaces:
            for c in spaces:
                via = compose(hub[a][0], hub[c][1])
                for i in range(5):
                    self.assertTrue(close(via.apply(spaces[a][i]),
                                          spaces[c][i], 1e-6), (a, c))

    def test_random_control_is_orthogonal_but_unaligned(self):
        rng = random.Random(10)
        ZA = rand_mat(rng, 30, 5)
        R = rand_orth(rng, 5, 5)
        ZB = [L._matvec(R, z) for z in ZA]
        m = random_rotation(ZA, ZB, random.Random(0))
        self.assertLess(orthogonality_error(m.W), 1e-9)
        err = sum(math.dist(m.apply(z), zb) for z, zb in zip(ZA, ZB))
        self.assertGreater(err, 1.0)

    def test_mknn_invariant_to_rotation_and_low_for_noise(self):
        rng = random.Random(11)
        ZA = rand_mat(rng, 40, 5)
        R = rand_orth(rng, 5, 5)
        self.assertEqual(mknn(ZA, [L._matvec(R, z) for z in ZA], 5), 1.0)
        self.assertLess(mknn(ZA, rand_mat(rng, 40, 5), 5), 0.4)

    def test_module_is_kernel_free(self):
        src = (ROOT / "src" / "brainos" / "ecology" / "latent.py").read_text()
        imports = [ln for ln in src.splitlines()
                   if ln.startswith(("import ", "from "))]
        self.assertEqual(imports, ["import math",
                                   "from ..kernel.contracts import digest"])


class FixtureSmokeTest(unittest.TestCase):
    """Directional checks on one small seed; the fixture's real numbers
    live in results/platos-key/ and doc 105."""

    @classmethod
    def setUpClass(cls):
        import platos_key_fixture as F
        cls.F = F
        cls.result = F.run_seed(801, n_subjects=60, epochs=80, ks=(2, 8))
        cls.s = F.summarize([cls.result])

    def test_rotation_beats_controls(self):
        s = self.s
        self.assertGreater(s["rotation"], s["random"])
        self.assertGreater(s["rotation"], s["shuffled"])
        self.assertGreater(s["rotation"], s["mean_key"])

    def test_chain_close_to_direct(self):
        for c in self.result["chains"]:
            self.assertGreaterEqual(c["chain"], c["direct"] - 0.2)

    def test_deterministic(self):
        again = self.F.run_seed(801, n_subjects=60, epochs=80, ks=(2, 8))
        self.assertEqual(json.dumps(again, sort_keys=True),
                         json.dumps(self.result, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
