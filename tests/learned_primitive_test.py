"""Test of the proposed learned computational primitive. Separate from all earlier scripts.

    R    = ||z||
    P    = c g R / (1 - rho + R),               g = g_theta(z, rho, x) in [0, 1]
    rho' = alpha P (1 - rho^m) - lambda rho
    z'   = (c g/(1 - rho + R) - delta) z + Omega z,   Omega = (A - A^T)/2,  A = A_theta(z, rho, x)
    claim: R' = P - delta R

Toy learned parts (random weights) stand in for g_theta and A_theta.
"""
import numpy as np
from scipy.integrate import solve_ivp

ok = lambda cond: "PASS" if cond else "FAIL"
rng = np.random.default_rng(7)
n, dx = 4, 3
sigm = lambda u: 1 / (1 + np.exp(-u))


def make(c=2.0, alpha=1.0, lam=0.5, delta=1.0, m=1, dir_dep=True, scale=1.0):
    Wg = rng.normal(size=n) * scale
    Wx, ug, bg = rng.normal(size=dx), rng.normal(), rng.normal()
    A0, Ax = rng.normal(size=(n, n)), rng.normal(size=(dx, n, n)) * 0.3

    def g(z, rho, x):
        R = np.linalg.norm(z)
        dirpart = Wg @ z / (R + 1e-12) if dir_dep else 0.0
        return sigm(dirpart + Wx @ x + ug * rho + bg)

    def Om(z, rho, x):
        A = A0 + np.tensordot(x, Ax, 1) * (1 + rho) + 0.1 * np.outer(z, z) @ A0
        return (A - A.T) / 2

    def rhs(t, y, x):
        z, rho = y[:n], y[n]
        R = np.linalg.norm(z)
        gg = g(z, rho, x)
        d = 1 - rho + R
        P = c * gg * R / d
        return np.concatenate([(c * gg / d - delta) * z + Om(z, rho, x) @ z, [alpha * P * (1 - rho ** m) - lam * rho]])

    return dict(g=g, Om=Om, rhs=rhs, c=c, alpha=alpha, lam=lam, delta=delta, m=m)


def run(M, z0, rho0, x, T=30.0):
    t = np.linspace(0, T, 3001)
    s = solve_ivp(M["rhs"], [0, T], np.concatenate([z0, [rho0]]), args=(x,), t_eval=t, rtol=1e-10, atol=1e-12, method="LSODA")
    return s.t, s.y


print("== L1 radial law R' = P - delta R holds for learned, state- and input-dependent g and Omega ==")
M = make()
x = rng.normal(size=dx)
t, y = run(M, rng.normal(size=n) * 0.3, 0.1, x)
R = np.linalg.norm(y[:n], axis=0)
P = np.array([M["c"] * M["g"](y[:n, i], y[n, i], x) * R[i] / (1 - y[n, i] + R[i]) for i in range(len(t))])
dR = np.gradient(R, t, edge_order=2)
err = np.abs(dR - (P - M["delta"] * R))[5:-5].max()
print(f"  max |dR/dt - (P - delta R)| along a trajectory = {err:.1e} -> {ok(err < 1e-4)}")

print("== L2 does rotation matter? Same (R, rho), different direction ==")
for dir_dep in [False, True]:
    M = make(dir_dep=dir_dep, scale=3.0)
    u = rng.normal(size=n); u /= np.linalg.norm(u)
    v = rng.normal(size=n); v /= np.linalg.norm(v)
    _, ya = run(M, 0.3 * u, 0.2, x)
    _, yb = run(M, 0.3 * v, 0.2, x)
    diff = np.abs(np.linalg.norm(ya[:n], axis=0) - np.linalg.norm(yb[:n], axis=0)).max()
    print(f"  g depends on direction: {dir_dep!s:5s} -> max difference in R(t) = {diff:.2e}")
print("  -> if g ignores direction, (R, rho) is closed and Omega is cosmetic; a direction-aware g makes it matter")

print("== L3 bounds for random learned parts: rho in [0,1), R <= max(R0, c/delta) ==")
bad = 0
for _ in range(30):
    M = make(c=rng.uniform(.5, 5), alpha=rng.uniform(.1, 5), lam=rng.uniform(.1, 2), delta=rng.uniform(.2, 2), m=int(rng.integers(1, 20)), scale=2.0)
    z0 = rng.normal(size=n) * rng.uniform(.1, 3)
    _, y = run(M, z0, rng.uniform(0, .99), rng.normal(size=dx), T=40)
    Rm = np.linalg.norm(y[:n], axis=0).max()
    bad += not (y[n].min() >= -1e-9 and y[n].max() < 1 and Rm <= max(np.linalg.norm(z0), M["c"] / M["delta"]) * (1 + 1e-6))
print(f"  violations in 30 random models: {bad} -> {ok(bad == 0)}")

print("== L4 m is redundant: with constant gain, the tipping point is set by c*g/delta, not m ==")
r = np.linspace(1e-6, 1 - 1e-9, 200001)
most = 0
for _ in range(3000):
    G, b, l, m = rng.uniform(1, 3), rng.uniform(.05, 10), rng.uniform(.05, 5), rng.integers(1, 40)
    f = b * (G - 1 + r) * (1 - r ** m) - G * l * r  # rings: G = c g/delta, b = alpha c g/delta, l = lambda/delta
    most = max(most, int(np.sum(np.sign(f[1:]) != np.sign(f[:-1]))))
print(f"  c*g/delta >= 1: most rings over 3000 draws (m up to 40) = {most} -> {ok(most <= 1)} (one ring, no fold, any m)")
print("  c*g/delta < 1: origin stable, fold of rings exists even at m = 1 (see spiral_minimal_model_test.py M3)")

print("== L5 the input x switches regimes through g ==")
M = make(c=1.0, alpha=1.0, lam=0.2, delta=1.0, dir_dep=False)
fates = {}
for label, xv in [("x drives g high", 4.0), ("x drives g low", -4.0)]:
    xx = np.full(dx, xv) * np.sign(np.array([1.0] * dx))
    Wsign = np.sign(sum(M["g"](np.ones(n), 0.0, np.eye(dx)[k] * 5) - M["g"](np.ones(n), 0.0, -np.eye(dx)[k] * 5) for k in range(dx)))
    xx = xx * Wsign if Wsign != 0 else xx
    out = []
    for R0, rho0 in [(0.05, 0.0), (1.5, 0.8)]:
        _, y = run(M, np.ones(n) / 2 * R0, rho0, xx, T=80)
        out.append(round(float(np.linalg.norm(y[:n, -1])), 3))
    fates[label] = out
print(f"  final R from (small start, large start): {fates}")
print("  -> the same weights switch between 'on' (a ring) and 'off' (decay to zero) by input alone")

print("== L6 discrete cell: naive Euler vs structure-preserving step, large steps ==")


def cayley(Om, h):
    I = np.eye(len(Om))
    return np.linalg.solve(I - h * Om / 2, I + h * Om / 2)


def step_sp(M, z, rho, x, h):
    R = np.linalg.norm(z); gg = M["g"](z, rho, x); d = 1 - rho + R
    k = M["alpha"] * M["c"] * gg * R / d * (1 - rho ** M["m"]) / max(1 - rho, 1e-300)
    rs = k / (k + M["lam"])
    rho_n = rs + (rho - rs) * np.exp(-(k + M["lam"]) * h)
    z_n = (1 + h * M["c"] * gg / d) / (1 + h * M["delta"]) * (cayley(M["Om"](z, rho, x), h) @ z)
    return z_n, rho_n


def step_euler(M, z, rho, x, h):
    dy = M["rhs"](0, np.concatenate([z, [rho]]), x)
    return z + h * dy[:n], rho + h * dy[n]


for name, stepf in [("Euler", step_euler), ("structure-preserving", step_sp)]:
    bad = 0
    with np.errstate(all="ignore"):
        for _ in range(200):
            M = make(c=rng.uniform(.5, 5), alpha=rng.uniform(.1, 5), lam=rng.uniform(.1, 2), delta=rng.uniform(.2, 2), m=int(rng.integers(1, 20)), scale=2.0)
            z, rho, x, h = rng.normal(size=n), rng.uniform(0, .99), rng.normal(size=dx), rng.uniform(.5, 20)
            R0 = np.linalg.norm(z)
            for _ in range(40):
                z, rho = stepf(M, z, rho, x, h)
                if not (np.all(np.isfinite(z)) and 0 <= rho < 1 and np.linalg.norm(z) <= max(R0, M["c"] / M["delta"]) * (1 + 1e-9)):
                    bad += 1; break
    print(f"  {name:22s}: broke rho in [0,1) or the radius bound in {bad}/200 random models (h from 0.5 to 20)")
M = make()
x = rng.normal(size=dx)
z0, rho0 = rng.normal(size=n) * 0.3, 0.1
_, yref = run(M, z0, rho0, x, T=5.0)
errs = []
for h in [0.02, 0.01, 0.005]:
    z, rho = z0.copy(), rho0
    for _ in range(int(round(5 / h))):
        z, rho = step_sp(M, z, rho, x, h)
    errs.append(np.linalg.norm(z - yref[:n, -1]) + abs(rho - yref[n, -1]))
print(f"  accuracy vs ODE at t=5: errors {['%.2e' % e for e in errs]}, observed order {np.log2(errs[-2] / errs[-1]):.2f} (first order expected)")
