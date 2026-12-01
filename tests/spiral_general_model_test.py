"""Standalone test of the GENERAL spiral formulation (G-norm, matrix D, state-dependent Omega).

Kept separate from feedback_model_test.py and spiral_model_test.py, which are unchanged.

    R    = sqrt(a^T G a)
    P    = Pmax*kappa*R^p / (Pmax(1-rho) + kappa*R^p)
    rho' = alpha*P*(1 - rho^m) - lambda*rho
    a'   = (P/R) a - D a + Omega(a, rho) a,     Omega^T = -Omega,  (P/R)a := 0 at R = 0
"""
import numpy as np
from scipy.integrate import solve_ivp

ok = lambda c: "PASS" if c else "FAIL"
K = np.array([[0.0, -1.0], [1.0, 0.0]])


def make_rhs(G, D, Omega, kap=1.0, alp=0.3, lam=0.25, Pmax=10.0, m=1, p=1.0):
    def rhs(t, y):
        rho, a = y[0], y[1:]
        R = np.sqrt(max(a @ G @ a, 0.0))
        X = kap * R ** p
        den = Pmax * (1 - rho) + X
        P = Pmax * X / den if den > 0 else 0.0
        growth = (P / R) * a if R > 0 else np.zeros_like(a)
        return np.concatenate([[alp * P * (1 - rho ** m) - lam * rho], growth - D @ a + Omega(a, rho) @ a])
    return rhs


def run(rhs, y0, T=40.0, N=20001):
    t = np.linspace(0, T, N)
    s = solve_ivp(rhs, [0, T], y0, t_eval=t, method="LSODA", rtol=1e-10, atol=1e-12)
    return s.t, s.y


def G_norm(a, G):
    return np.sqrt(np.einsum("in,ij,jn->n", a, G, a))


G_iso, G_aniso = np.eye(2), np.array([[2.0, 0.6], [0.6, 0.8]])
D_iso = 0.97 * np.eye(2)
rot = lambda w: (lambda a, rho: w * K)

print("== V1 does the rotation change R? (the G Omega - Omega G condition) ==")
# d(R^2)/dt picks up a^T G Omega a = 1/2 a^T (G Omega - Omega G) a, which is zero only if they commute.
for name, G, Om in [("G = I, Omega = wK", G_iso, rot(3.0)),
                    ("G anisotropic, Omega = wK (Euclidean-skew)", G_aniso, rot(3.0)),
                    ("G anisotropic, Omega = w G^-1 K (G-skew)", G_aniso, lambda a, r: 3.0 * np.linalg.solve(G_aniso, K))]:
    _, y0 = run(make_rhs(G, D_iso, lambda a, r: 0 * K), [0, .05, .03])
    _, y1 = run(make_rhs(G, D_iso, Om), [0, .05, .03])
    d = np.abs(G_norm(y0[1:], G) - G_norm(y1[1:], G)).max() / G_norm(y0[1:], G).max()
    print(f"  {name:45s}: max relative change in R from adding rotation = {d:.2e}")
print("  -> the stated requirement G Omega - Omega G != 0 forces the rotation to push R around (a wobble),")
print("     and it forbids G = I. Use G-skew Omega (Omega^T G + G Omega = 0) to keep rotation and growth separate.")

print("== V2 boundedness without any mu term ==")
# Euclidean: d|a|^2/dt = 2(P/R)|a|^2 - 2 a^T D a (Omega drops out because it is Euclidean-skew); P/R ~ Pmax/R for large R.
rng = np.random.default_rng(1)
worst = 0
for _ in range(20):
    M = rng.normal(size=(2, 2)); G = M @ M.T + 0.3 * np.eye(2)
    N = rng.normal(size=(2, 2)); D = N @ N.T * 0.3 + 0.2 * np.eye(2)
    Om = lambda a, r, w=rng.uniform(1, 5), s=rng.uniform(0, 2): (w + s * r + 0.1 * np.tanh(a @ a)) * K
    t, y = run(make_rhs(G, D, Om, m=20), np.concatenate([[rng.uniform(0, .9)], rng.normal(size=2)]), T=60)
    worst = max(worst, np.abs(y[1:]).max())
    assert y[0].min() >= 0 and y[0].max() < 1
print(f"  20 random G, D, state-dependent Omega: rho stayed in [0,1), max |a_i| = {worst:.2f} -> {ok(worst < 1e3)}")

print("== V3 anisotropic D can kill the spiral ==")
# Near a = 0 with p = 1: a' ~ (c I - D + wK) a. For D = diag(d1, d2): complex eigenvalues iff w > |d1 - d2| / 2.
for w in [0.2, 0.6]:
    J = 1.0 * np.eye(2) - np.diag([0.5, 1.5]) + w * K
    ev = np.linalg.eigvals(J)
    print(f"  D = diag(0.5, 1.5), w = {w}: eigenvalues {np.round(ev, 3)} -> {'spiral' if abs(ev.imag).max() > 0 else 'NO spiral'} (threshold w > 0.5)")

print("== V4 p = 1 versus p = 2 at the bottom of the spiral ==")
for p, R0 in [(1.0, 0.05), (2.0, 0.05), (2.0, 1.5)]:
    t, y = run(make_rhs(G_iso, D_iso, rot(3.0), p=p), [0, R0, 0], T=40)
    Rt = G_norm(y[1:], G_iso)
    print(f"  p={p}, start R={R0}: R(5)={Rt[np.searchsorted(t, 5)]:.3f}, R(40)={Rt[-1]:.3f}, rho(40)={y[0, -1]:.3f}")
print("  -> p = 1 spirals outward from any small start; p > 1 spirals INWARD to zero unless it starts past an ignition radius")

print("== V5 m >= 1 allows m = 1, which has no tipping point ==")
for m in [1, 20]:
    t, y = run(make_rhs(G_iso, D_iso, rot(3.0), m=m), [0, .05, 0], T=40)
    print(f"  m={m:2d}: max d(rho)/dt = {np.max(np.diff(y[0]) / np.diff(t)):.3f}, final rho = {y[0, -1]:.3f}")
print("  -> smooth climb for m = 1, sudden jump for m = 20; the fold needs m above a parameter-dependent threshold")
