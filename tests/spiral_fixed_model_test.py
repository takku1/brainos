"""Standalone test of the FIXED general spiral model.

Kept separate from feedback_model_test.py, spiral_model_test.py and
spiral_general_model_test.py, which are unchanged.

Fixed model:

    R    = sqrt(a^T G a)
    P    = Pmax*kappa*R / (Pmax(1-rho) + kappa*R)                  (p = 1)
    rho' = alpha*P*(1 - rho^m) - lambda*rho
    a'   = (P/R) a - delta a + Omega(a, rho) a,    (P/R)a := 0 at R = 0
    Omega = G^{-1} S(a, rho),   S^T = -S,   S locally Lipschitz

    a in R^n (n >= 2), G = G^T > 0, kappa, alpha, lambda, Pmax, delta > 0, kappa > delta, m >= 1

Fixes versus the submitted version:
  1. "G Omega - Omega G != 0" replaced by G-skew Omega (Omega^T G + G Omega = 0, i.e. Omega = G^-1 S).
     Rotation then never changes R, and G = I is allowed again.
  2. p >= 1 tightened to p = 1, so the spiral grows outward from any small start.
  3. D = delta*I. With G-skew Omega, R then obeys the closed law R' = P - delta*R exactly,
     and the spiral condition holds automatically: eigenvalues of G^-1 S are +/- i*w/sqrt(det G).
     (A general D needs the extra condition that G^-1 S - D has complex eigenvalues.)
  4. kappa > delta added: it makes the bottom of the spiral open outward at rho = 0.
  5. m is a design choice: m = 1 gives a smooth horn, m >= ~4 (for these parameters) adds the tipping jump.
  6. P in [0, Pmax) dropped as an assumption: it follows from rho in [0,1).
"""
import numpy as np
from scipy.integrate import solve_ivp

ok = lambda c: "PASS" if c else "FAIL"
K2 = np.array([[0.0, -1.0], [1.0, 0.0]])
PAR = dict(kap=1.0, delta=0.97, alp=0.3, lam=0.25, Pmax=10.0)
G = np.array([[2.0, 0.6], [0.6, 0.8]])  # anisotropic on purpose


def rhs_factory(G, S, m=1, **pp):
    p = {**PAR, **pp}
    Ginv = np.linalg.inv(G)

    def rhs(t, y):
        rho, a = y[0], y[1:]
        R = np.sqrt(max(a @ G @ a, 0.0))
        P = p["Pmax"] * p["kap"] * R / (p["Pmax"] * (1 - rho) + p["kap"] * R)
        growth = (P / R) * a if R > 0 else np.zeros_like(a)
        return np.concatenate([[p["alp"] * P * (1 - rho ** m) - p["lam"] * rho],
                               growth - p["delta"] * a + Ginv @ S(a, rho) @ a])
    return rhs


def run(rhs, y0, T=40.0, N=20001):
    t = np.linspace(0, T, N)
    s = solve_ivp(rhs, [0, T], y0, t_eval=t, method="LSODA", rtol=1e-10, atol=1e-12)
    return s.t, s.y


Rof = lambda Y, G: np.sqrt(np.einsum("in,ij,jn->n", Y, G, Y))
S_const = lambda a, rho: 3.0 * K2
S_state = lambda a, rho: (3.0 + 2.0 * rho + 0.2 * np.tanh(a @ a)) * K2  # state-dependent rate

print("== F1 rotation leaves R untouched, for anisotropic G and state-dependent S ==")
for name, S in [("constant S", S_const), ("state-dependent S", S_state)]:
    _, y0 = run(rhs_factory(G, lambda a, r: 0 * K2), [0, .05, .03])
    _, y1 = run(rhs_factory(G, S), [0, .05, .03])
    d = np.abs(Rof(y0[1:], G) - Rof(y1[1:], G)).max() / Rof(y0[1:], G).max()
    print(f"  {name:18s}: max relative change in R from rotation = {d:.1e} -> {ok(d < 1e-6)}")

print("== F2 (R, rho) is a closed planar system: R' = P - delta*R ==")
t, y = run(rhs_factory(G, S_const), [0, .05, .03])


def planar(t, z):
    rho, R = z
    P = PAR["Pmax"] * PAR["kap"] * R / (PAR["Pmax"] * (1 - rho) + PAR["kap"] * R)
    return [PAR["alp"] * P * (1 - rho) - PAR["lam"] * rho, P - PAR["delta"] * R]


R0 = Rof(np.array([[.05], [.03]]), G)[0]
z = solve_ivp(planar, [0, 40], [0, R0], t_eval=t, rtol=1e-10, atol=1e-12).y
d = max(np.abs(z[0] - y[0]).max(), np.abs(z[1] - Rof(y[1:], G)).max())
print(f"  full 3D vs planar (rho, R): max difference = {d:.1e} -> {ok(d < 1e-5)}")

print("== F3 always a spiral, opening outward at the bottom ==")
w = 3.0
ev = np.linalg.eigvals(np.linalg.inv(G) @ (w * K2))
print(f"  eigenvalues of G^-1 S: {np.round(ev, 4)}, predicted +/- i*{w / np.sqrt(np.linalg.det(G)):.4f}")
for rho in [0.0, 0.3, 0.6]:
    sig = PAR["kap"] / (1 - rho) - PAR["delta"]
    turn = 2 * np.pi * np.sqrt(np.linalg.det(G)) / w
    print(f"  rho={rho}: growth rate {sig:.3f}, radius factor per turn {np.exp(sig * turn):.3f}")
print(f"  kappa > delta, so the factor is above 1 even at rho = 0 -> {ok(PAR['kap'] > PAR['delta'])}")

print("== F4 invariance and boundedness, 20 random anisotropic G and state-dependent S ==")
rng = np.random.default_rng(2)
worst, inv_ok = 0.0, True
for _ in range(20):
    M = rng.normal(size=(2, 2)); Gr = M @ M.T + 0.3 * np.eye(2)
    Sr = lambda a, r, w0=rng.uniform(1, 5), s=rng.uniform(0, 3): (w0 + s * r) * K2
    t, y = run(rhs_factory(Gr, Sr, m=20), np.concatenate([[rng.uniform(0, .9)], rng.normal(size=2)]), T=60)
    inv_ok &= y[0].min() >= 0 and y[0].max() < 1
    worst = max(worst, Rof(y[1:], Gr).max())
bound = PAR["Pmax"] / PAR["delta"]
print(f"  rho in [0,1): {ok(inv_ok)};  max R = {worst:.2f} vs analytic ceiling max(R0, Pmax/delta) = {bound:.2f}")

print("== F5 the climb: smooth horn (m = 1) vs coil-then-jump (m = 20) ==")
for m in [1, 20]:
    t, y = run(rhs_factory(G, S_const, m=m), [0, .05, .03], T=40)
    R = Rof(y[1:], G)
    i = np.argmax(np.diff(y[0]) / np.diff(t))
    print(f"  m={m:2d}: R {R[0]:.3f} -> {R[-1]:.3f}, rho -> {y[0, -1]:.3f}, steepest rho' = {np.diff(y[0])[i] / np.diff(t)[i]:.3f} at rho = {y[0, i]:.3f}")
