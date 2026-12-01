"""Mechanics tests for the spiral cell (doc 88, Phase 1). Skipped when torch is not installed,
so the stdlib-only BrainOS suite is unaffected. Run: .venv/Scripts/python -m unittest tests.test_spiral_cell
"""
import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

HAS_TORCH = importlib.util.find_spec("torch") is not None
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if HAS_TORCH:
    import torch
    from spiral.cell import SpiralCell, SpiralState, cayley_dense, cayley_woodbury, skew_from_uv

    CUDA = torch.cuda.is_available()


def rand_cell(seed=0, **kw):
    torch.manual_seed(seed)
    cell = SpiralCell(n=kw.pop("n", 16), d_in=kw.pop("d_in", 5), **kw)
    with torch.no_grad():  # spread the physical constants so tests cover varied regimes
        for p in cell.raw.values():
            p.add_(torch.randn(()) * 0.8)
    return cell


def rand_state(B, n, seed=1, scale=1.0):
    g = torch.Generator().manual_seed(seed)
    z = torch.randn(B, n, generator=g) * scale
    rho = torch.rand(B, generator=g) * 0.99
    return SpiralState(z=z, rho=rho)


@unittest.skipUnless(HAS_TORCH, "torch not installed")
class TestRotation(unittest.TestCase):
    def test_cayley_orthogonal_dense_and_woodbury(self):
        torch.manual_seed(0)
        B, n, r = 3, 12, 3
        U, V = torch.randn(B, n, r, dtype=torch.float64), torch.randn(B, n, r, dtype=torch.float64)
        for h in [1e-3, 0.5, 5.0, 1e3]:
            I = torch.eye(n, dtype=torch.float64).expand(B, n, n)
            for f in (lambda z: cayley_dense(skew_from_uv(U, V), z, h), lambda z: cayley_woodbury(U, V, z, h)):
                C = torch.stack([f(I[:, :, j]) for j in range(n)], dim=-1)  # columns C e_j
                err = (C.transpose(1, 2) @ C - I).abs().max().item()
                self.assertLess(err, 1e-9, f"h={h}")

    def test_woodbury_matches_dense(self):
        """float64: exact to 1e-10. float32: rounding grows with cond(I - h Omega/2), so the
        tolerance is cond * 1e-6 (measured 3.9e-5 at h=20, cond 5.3e2)."""
        torch.manual_seed(1)
        B, n, r = 8, 32, 4
        U, V, z = torch.randn(B, n, r), torch.randn(B, n, r), torch.randn(B, n)
        for dt in (torch.float64, torch.float32):
            for h in [0.1, 1.0, 20.0]:
                Ud, Vd, zd = U.to(dt), V.to(dt), z.to(dt)
                a = cayley_dense(skew_from_uv(Ud, Vd), zd, h)
                b = cayley_woodbury(Ud, Vd, zd, h)
                err = ((a - b).norm(dim=-1) / zd.norm(dim=-1)).max().item()
                cond = torch.linalg.cond(torch.eye(n, dtype=torch.float64) - h / 2 * skew_from_uv(U, V).double()).max().item()
                self.assertLess(err, 1e-10 if dt == torch.float64 else cond * 1e-6, f"{dt} h={h}")

    def test_cell_dense_vs_woodbury_same_parameters(self):
        cell = rand_cell(2, n=20, rank=3)
        st, x = rand_state(6, 20), torch.randn(6, 5)
        cell.solver = "dense"; a, _ = cell(x, st, h=2.0)
        cell.solver = "woodbury"; b, _ = cell(x, st, h=2.0)
        self.assertLess((a.z - b.z).abs().max().item(), 1e-5)


@unittest.skipUnless(HAS_TORCH, "torch not installed")
class TestInvariants(unittest.TestCase):
    def test_discrete_radial_identity(self):
        for seed in range(5):
            cell = rand_cell(seed, rank=4)
            st, x = rand_state(16, 16, seed), torch.randn(16, 5)
            h = [0.01, 0.3, 1.0, 7.0, 50.0][seed]
            nxt, aux = cell(x, st, h=h)
            delta = cell.consts()["delta"]
            lhs = nxt.z.norm(dim=-1) - st.z.norm(dim=-1)
            rhs = h * (aux["P"] - delta * aux["R"]) / (1 + h * delta)
            self.assertLess((lhs - rhs).abs().max().item(), 1e-4 * max(1.0, h))

    def test_rho_interval_extreme_steps(self):
        for seed in range(6):
            for m in (1, 4, 16):
                cell = rand_cell(seed, m=m)
                st = rand_state(64, 16, seed, scale=3.0)
                x = torch.randn(64, 5) * 3
                for h in [1e-4, 1e-1, 1.0, 10.0, 1e3]:
                    nxt, _ = cell(x, st, h=h)
                    self.assertTrue(bool((nxt.rho >= 0).all() and (nxt.rho < 1).all()), f"m={m} h={h}")

    def test_norm_bound_long_rollout(self):
        for seed, h in [(0, 0.5), (1, 5.0), (2, 20.0)]:
            cell = rand_cell(seed)
            st = rand_state(32, 16, seed, scale=2.0)
            k = cell.consts()
            bound = torch.maximum(st.z.norm(dim=-1), (k["c"] / k["delta"]).expand(32))
            g = torch.Generator().manual_seed(seed)
            with torch.no_grad():
                for _ in range(10_000):
                    st, _ = cell(torch.randn(32, 5, generator=g), st, h=h)
                    self.assertTrue(bool((st.z.norm(dim=-1) <= bound * (1 + 1e-4)).all()))
            self.assertTrue(bool(torch.isfinite(st.z).all() and (st.rho < 1).all()))

    def test_zero_state_absorbing_without_injection(self):
        cell = rand_cell(3)
        st = SpiralState(z=torch.zeros(4, 16), rho=torch.rand(4) * 0.5)
        for _ in range(50):
            st, _ = cell(torch.randn(4, 5) * 5, st, h=1.0)
        self.assertEqual(st.z.abs().max().item(), 0.0)
        self.assertTrue(bool((cell.init_state(4).z.norm(dim=-1) >= 0.05 - 1e-6).all()))

    def test_injection_activates_zero_and_keeps_modified_bound(self):
        cell = rand_cell(4, inject=True, beta=0.7)
        st = SpiralState(z=torch.zeros(8, 16), rho=torch.zeros(8))
        st1, _ = cell(torch.randn(8, 5), st, h=1.0)
        self.assertGreater(st1.z.norm(dim=-1).min().item(), 0.0)
        k = cell.consts()
        bound = max(0.0, ((k["c"] + 0.7) / k["delta"]).item())
        with torch.no_grad():
            for _ in range(3000):
                st, _ = cell(torch.randn(8, 5) * 4, st, h=3.0)
                self.assertLessEqual(st.z.norm(dim=-1).max().item(), bound * (1 + 1e-4))


@unittest.skipUnless(HAS_TORCH, "torch not installed")
class TestNumerics(unittest.TestCase):
    def test_batched_equals_individual(self):
        cell = rand_cell(5)
        st, x = rand_state(10, 16, 5), torch.randn(10, 5)
        full, _ = cell(x, st)
        for i in range(10):
            one, _ = cell(x[i:i + 1], SpiralState(st.z[i:i + 1], st.rho[i:i + 1]))
            self.assertLess((one.z[0] - full.z[i]).abs().max().item(), 1e-5)
            self.assertLess(abs(one.rho[0].item() - full.rho[i].item()), 1e-6)

    def test_finite_gradients_through_long_rollout(self):
        cell = rand_cell(6)
        st = cell.init_state(8)
        xs = torch.randn(300, 8, 5)
        for t in range(300):
            st, _ = cell(xs[t], st, h=1.0)
        (st.z.pow(2).sum() + st.rho.sum()).backward()
        for name, p in cell.named_parameters():
            if p.grad is not None:
                self.assertTrue(bool(torch.isfinite(p.grad).all()), name)

    def test_converges_to_continuous_system(self):
        """With x frozen, the cell approaches the ODE as h -> 0 (first order expected, U6)."""
        torch.set_default_dtype(torch.float64)
        try:
            cell = rand_cell(7, n=6, rank=2).double()
            x = torch.randn(1, 5, dtype=torch.float64)
            z0 = torch.randn(1, 6, dtype=torch.float64) * 0.5
            r0 = torch.tensor([0.3])

            def rhs(z, rho):
                k = cell.consts()
                R = z.norm(dim=-1)
                g = cell.gain(z, R, rho, x)
                q = k["c"] * g / (1 - rho + R)
                Om = skew_from_uv(*cell.uv(x, rho))
                dz = (q - k["delta"]).unsqueeze(-1) * z + (Om @ z.unsqueeze(-1)).squeeze(-1)
                drho = k["alpha"] * q * R * (1 - rho ** cell.m) - k["lam"] * rho
                return dz, drho

            T = 2.0
            z, rho = z0.clone(), r0.clone()
            hh = 1e-4
            with torch.no_grad():
                for _ in range(int(T / hh)):  # RK4 reference
                    a1 = rhs(z, rho); a2 = rhs(z + hh / 2 * a1[0], rho + hh / 2 * a1[1])
                    a3 = rhs(z + hh / 2 * a2[0], rho + hh / 2 * a2[1]); a4 = rhs(z + hh * a3[0], rho + hh * a3[1])
                    z = z + hh / 6 * (a1[0] + 2 * a2[0] + 2 * a3[0] + a4[0])
                    rho = rho + hh / 6 * (a1[1] + 2 * a2[1] + 2 * a3[1] + a4[1])
                errs = []
                for h in [0.02, 0.01, 0.005]:
                    st = SpiralState(z0.clone(), r0.clone())
                    for _ in range(int(round(T / h))):
                        st, _ = cell(x, st, h=h)
                    errs.append((st.z - z).norm().item() + (st.rho - rho).abs().item())
            order = torch.log2(torch.tensor(errs[1] / errs[2])).item()
            self.assertLess(errs[-1], errs[0])
            self.assertGreater(order, 0.8)
        finally:
            torch.set_default_dtype(torch.float32)

    @unittest.skipUnless(HAS_TORCH and CUDA, "CUDA not available")
    def test_cuda_matches_cpu_and_bf16_autocast_is_safe(self):
        cell = rand_cell(8, n=64, rank=8)
        st, x = rand_state(32, 64, 8), torch.randn(32, 5)
        cpu, _ = cell(x, st, h=2.0)
        cg = cell.cuda()
        gpu, _ = cg(x.cuda(), SpiralState(st.z.cuda(), st.rho.cuda()), h=2.0)
        self.assertLess((gpu.z.cpu() - cpu.z).abs().max().item(), 1e-4)
        s = SpiralState(st.z.cuda().bfloat16(), st.rho.cuda().bfloat16())
        with torch.autocast("cuda", dtype=torch.bfloat16):
            for _ in range(500):
                s, _ = cg(x.cuda(), s, h=5.0)
        self.assertEqual(s.z.dtype, torch.bfloat16)
        self.assertTrue(bool(torch.isfinite(s.z.float()).all()))
        self.assertEqual(s.rho.dtype, torch.float32)  # bf16 would round 0.999 up to 1.0
        self.assertTrue(bool((s.rho >= 0).all() and (s.rho < 1).all()))


@unittest.skipUnless(importlib.util.find_spec("scipy") is not None, "scipy not installed")
class TestReferenceRegression(unittest.TestCase):
    def test_reference_script_still_passes(self):
        out = subprocess.run([sys.executable, "-I", str(ROOT / "tests" / "learned_primitive_test.py")],
                             capture_output=True, text=True, timeout=900)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        self.assertNotIn("FAIL", out.stdout)
        self.assertEqual(out.stdout.count("PASS"), 3)  # L1, L3, L4 print PASS/FAIL; L2, L5, L6 report numbers


if __name__ == "__main__":
    unittest.main()
