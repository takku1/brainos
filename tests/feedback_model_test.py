"""Standalone test of the original and 'refined' recursive-adaptation models."""
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

rng = np.random.default_rng(0)
ok = lambda c: "PASS" if c else "FAIL"

def gnorm(a, G):
    return np.sqrt(max(a @ G @ a, 0.0))

# ---------------- Original model ----------------
def orig_rhs(t, y, kap, alp, lam, p, b, D, G):
    rho, a = y[0], y[1:]
    P = kap * gnorm(a, G) ** p / (1 - rho)
    return np.concatenate([[alp * P - lam * rho], P * b - D @ a])

print("== T1 original, fixed drive X=kappa*|a|^p: fold at alpha*X = lambda/4 ==")
lam, alp = 1.0, 1.0
for X in [0.24, 0.26]:
    f = lambda t, r: [alp * X / (1 - r[0]) - lam * r[0]]
    hit = lambda t, r: r[0] - 0.999; hit.terminal = True
    s = solve_ivp(f, [0, 200], [0.0], events=hit, rtol=1e-10, atol=1e-12)
    print(f"  alpha*X={X}: final rho={s.y[0,-1]:.4f}, hit rho=0.999 at t={s.t_events[0][0] if s.t_events[0].size else None}")
print("  theory: equilibria exist iff alpha*X <= lambda/4 = 0.25")

print("== T2 original full system: finite-time escape; is a finite at the hit? ==")
n = 3
M = rng.normal(size=(n, n)); G = M @ M.T + n * np.eye(n)
D = np.diag([0.5, 0.7, 0.9]); b = np.array([1.0, 0.5, 0.2])
hit = lambda t, y, *a: y[0] - 0.9999; hit.terminal = True
s = solve_ivp(orig_rhs, [0, 100], [0.1, 0.5, 0.5, 0.5], args=(0.5, 1.0, 0.3, 1.5, b, D, G),
              events=hit, method="LSODA", rtol=1e-9, atol=1e-12)
print(f"  rho hits 0.9999 at t={s.t[-1]:.4f}; ||a||_G there = {gnorm(s.y[1:,-1], G):.4f} (finite) -> {ok(s.status==1)}")

# ---------------- Refined model ----------------
def P_ref(A, rho, kap, Pmax, p):
    X = kap * A ** p
    den = Pmax * (1 - rho) + X
    return 0.0 if den == 0 else Pmax * X / den

def ref_rhs(t, y, kap, alp, lam, mu, p, q, Pmax, F, D, G, m=None):
    rho, a = y[0], y[1:]
    A = gnorm(a, G)
    P = P_ref(A, rho, kap, Pmax, p)
    gate = (1 - rho) if m is None else (1 - rho ** m)
    return np.concatenate([[alp * P * gate - lam * rho], P * F(a) - D @ a - mu * A ** q * a])

print("== T3 regularized P properties ==")
Pmax = 10.0
for X, rho in [(1e-3, 0.0), (1e-3, 0.5), (1e-3, 0.99), (5.0, 0.5)]:
    Pr = Pmax * X / (Pmax * (1 - rho) + X); Po = X / (1 - rho)
    print(f"  X={X:g} rho={rho}: regularized={Pr:.5g} original={Po:.5g} rel.err={(Po-Pr)/Po:.2%}")
print("  note: 'low excitation' approximation needs X << Pmax*(1-rho), so it fails as rho->1 even for tiny X")
print("  note: at a=0, rho=1 the formula is 0/0 (boundary only; not reached from inside)")

print("== T4 refined: invariance of rho in [0,1), a>=0, boundedness (random SPD G, bounded F) ==")
viol = 0; maxA = 0
for trial in range(40):
    n = 3
    M = rng.normal(size=(n, n)); G = M @ M.T + 0.5 * np.eye(n)
    D = np.diag(rng.uniform(0.1, 1.0, n))
    W = rng.uniform(0, 2, (n, n))
    F = lambda a, W=W: 1.5 * (1 + np.tanh(W @ a - 1.0))     # nonneg, bounded by 3
    y0 = np.concatenate([[rng.uniform(0, 0.99)], rng.uniform(0, 3, n)])
    pars = (rng.uniform(.5, 3), rng.uniform(.5, 5), rng.uniform(.1, 1), 0.0 if trial % 2 else 0.2,
            rng.uniform(0.5, 3), 1.0, Pmax, F, D, G)
    s = solve_ivp(ref_rhs, [0, 200], y0, args=pars, method="LSODA", rtol=1e-8, atol=1e-10)
    rho, a = s.y[0], s.y[1:]
    viol += (rho.min() < -1e-9) or (rho.max() >= 1) or (a.min() < -1e-9)
    maxA = max(maxA, np.abs(a).max())
print(f"  violations={viol}/40 -> {ok(viol==0)};  max |a_i| seen={maxA:.2f} (half the runs had mu=0)")
print("  bound without mu: a_i <= max(a_i(0), Pmax*sup F_i/delta_i) because P<=Pmax -> mu term not needed")

print("== T5 refined, fixed drive: does a saddle-node survive in the rho equation? ==")
lam, alp = 1.0, 5.0
def g(rho, X, m=None):
    P = Pmax * X / (Pmax * (1 - rho) + X)
    gate = (1 - rho) if m is None else (1 - rho ** m)
    return alp * P * gate - lam * rho
grid = np.linspace(0, 0.999999, 20001)
maxroots = 0
for X in np.logspace(-3, 3, 400):
    v = g(grid, X); maxroots = max(maxroots, int(np.sum(np.sign(v[1:]) != np.sign(v[:-1]))))
dg = np.diff(g(grid, 1.0))
print(f"  max # equilibria over X in [1e-3,1e3] = {maxroots};  g strictly decreasing: {bool(np.all(dg<0))}")
print("  -> (1-rho) factor cancels the 1/(1-rho) amplification: no fold, unique global attractor")

print("== T6 proposed fix: rho' = alpha*P*(1 - rho^m) - lambda*rho (m=20) ==")
counts = []
for X in np.logspace(-3, 1, 400):
    v = g(grid, X, m=20); counts.append(int(np.sum(np.sign(v[1:]) != np.sign(v[:-1]))))
counts = np.array(counts); Xs = np.logspace(-3, 1, 400)
tri = Xs[counts == 3]
print(f"  equilibria counts seen: {sorted(set(counts))}; bistable window X in [{tri.min():.4f}, {tri.max():.4f}]" if tri.size else f"  counts {set(counts)}")
print(f"  at rho=1: rho' = -lambda = {g(1.0, 1.0, m=20):.3f} -> invariance kept")
# hysteresis demo
def settle(X, r0, m=20):
    s = solve_ivp(lambda t, r: [g(r[0], X, m)], [0, 500], [r0], rtol=1e-10, atol=1e-12); return s.y[0, -1]
Xmid = np.sqrt(tri.min() * tri.max()) if tri.size else 0.1
print(f"  X={Xmid:.4f}: from rho0=0 -> {settle(Xmid, 0.0):.4f}; from rho0=0.99 -> {settle(Xmid, 0.99):.4f} (two attractors)")

print("== T7 refined full scalar system: criticality via the a-loop instead ==")
kap, alp, lam, mu, delta, q = 1.0, 1.0, 1.0, 0.1, 1.0, 1.0
for p in [2.0, 1.0]:
    hi_lo = []
    for bval in [0.5, 1.5, 3.0]:
        Fc = lambda a, bval=bval: np.array([bval])
        args = (kap, alp, lam, mu, p, q, Pmax, Fc, np.array([[delta]]), np.array([[1.0]]))
        ends = [solve_ivp(ref_rhs, [0, 400], [0.0, a0], args=args, method="LSODA", rtol=1e-9, atol=1e-12).y[1, -1]
                for a0 in (0.05, 5.0)]
        hi_lo.append((bval, round(ends[0], 4), round(ends[1], 4)))
    print(f"  p={p}: (b, a_end from a0=0.05, a_end from a0=5) = {hi_lo}")

print("== T8 p<1: non-uniqueness at a=0 ==")
p = 0.5; c = 1.0
print(f"  a'=c*a^p, a(0)=0 has a=0 AND a(t)=((1-p)c t)^(1/(1-p)) = {((1-p)*c*1.0)**(1/(1-p)):.3f} at t=1 -> need p>=1 for uniqueness")
