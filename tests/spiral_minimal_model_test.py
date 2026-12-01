"""Minimal and AI-ready form of the spiral feedback model, with tests.

Kept separate from the earlier scripts in tests/, which are unchanged.

MINIMAL FORM (dimensionless, time in units of 1/delta, z complex):

    z'   = ( g/(1 - rho + |z|) - 1 + i*w ) z
    rho' = b*|z|*(1 - rho)/(1 - rho + |z|) - l*rho

    parameters: g = kappa/delta (opening gain), b = alpha*Pmax/delta (drive), l = lambda/delta (relaxation),
                w = omega/delta (turn rate)

Why this is the whole model:
  * G is a choice of coordinates (z = G^{1/2} a), and kappa/Pmax and delta are scales of length and time.
  * Rotation never feeds back, so (|z|, rho) is a closed planar system. n > 2 adds nothing to the dynamics.
  * m is not needed. Rings satisfy b(g-1+rho)(1-rho^m) = g*l*rho. For g >= 1 the left side over rho is
    strictly decreasing, so there is exactly ONE ring for every m: no tipping point. For g < 1 the origin is
    stable and a fold of rings appears already at m = 1. So g, not m, is the tipping-point switch.

AI CELL (exponential integrator, one step of size h):

    d    = 1 - rho + |z|                 (always > 0)
    k    = b*|z|/d
    rho* = k/(k + l);  rho <- rho* + (rho - rho*) * exp(-(k + l) h)      # exact gate update
    z    <- z * (1 + h*g/d)/(1 + h) * exp(i*w*h)                           # positive radius, exact rotation

    The radius factor is a production/loss (Patankar) split of R' = g R/d - R. For any h > 0:
    rho stays in [0,1), |z| stays positive and under max(|z0|, g), rotation keeps |z| exactly, the ring is a
    fixed point and is approached monotonically (slope (1 + h(1-rho)/g)/(1 + h) in (0,1)).
    No division by |z| anywhere. (A first try, z <- z*exp(h(g/d - 1 + i w)), blew up for h around 4: see M5.)
"""
import numpy as np
import sympy as sp
from scipy.integrate import solve_ivp

ok = lambda c: "PASS" if c else "FAIL"


def minimal_rhs(t, y, g, b, l, w):
    x, yy, rho = y
    z = complex(x, yy)
    R = abs(z)
    d = 1 - rho + R
    dz = (g / d - 1 + 1j * w) * z
    return [dz.real, dz.imag, b * R * (1 - rho) / d - l * rho]


def cell(z, rho, h, g, b, l, w):
    R = np.abs(z)
    d = 1 - rho + R
    k = b * R / d
    rs = k / (k + l)
    rho_new = rs + (rho - rs) * np.exp(-(k + l) * h)
    return z * (1 + h * g / d) / (1 + h) * np.exp(1j * w * h), rho_new


def cell_exp(z, rho, h, g, b, l, w):  # first attempt, kept to document the failure
    R = np.abs(z)
    d = 1 - rho + R
    k = b * R / d
    rs = k / (k + l)
    return z * np.exp(h * (g / d - 1 + 1j * w)), rs + (rho - rs) * np.exp(-(k + l) * h)


print("== M1 symbolic identities ==")
R, rho, g_, c, m = sp.symbols("R rho g c m", positive=True)
P = c * R / (1 - rho + R)
print(f"  P/R = c/(1-rho+R): {sp.simplify(P / R - c / (1 - rho + R)) == 0}")
z_ = sp.symbols("x y", real=True)
w_ = sp.symbols("w", real=True)
x, y = z_
sig = sp.Symbol("sigma", real=True)
dx, dy = sig * x - w_ * y, sig * y + w_ * x  # z' = (sigma + i w) z
print(f"  d|z|^2/dt = 2 sigma |z|^2 (rotation drops out): {sp.simplify(2 * x * dx + 2 * y * dy - 2 * sig * (x**2 + y**2)) == 0}")
print(f"  (1-rho)(1+rho+...+rho^(m-1)) = 1-rho^m for m = 1..6: {all(sp.expand((1 - rho) * sum(rho**j for j in range(k)) - (1 - rho**k)) == 0 for k in range(1, 7))}")

print("== M2 exact equivalence with the fixed G-model (anisotropic G, Pmax, kappa, delta) ==")
Gm = np.array([[2.0, 0.6], [0.6, 0.8]])
K2 = np.array([[0.0, -1.0], [1.0, 0.0]])
kap, delta, alp, lam, Pmax, om = 1.0, 0.97, 0.3, 0.25, 10.0, 3.0


def fixed_rhs(t, y):
    r, a = y[0], y[1:]
    Ra = np.sqrt(a @ Gm @ a)
    P = Pmax * kap * Ra / (Pmax * (1 - r) + kap * Ra)
    return np.concatenate([[alp * P * (1 - r) - lam * r], (P / Ra - delta) * a + np.linalg.solve(Gm, om * K2) @ a])


T = 34.0
tt = np.linspace(0, T, 3401)
a0 = np.array([0.05, 0.03])
s1 = solve_ivp(fixed_rhs, [0, T], [0, *a0], t_eval=tt, rtol=1e-11, atol=1e-13, method="LSODA")
Rfix = np.sqrt(np.einsum("in,ij,jn->n", s1.y[1:], Gm, s1.y[1:]))
g, b, l = kap / delta, alp * Pmax / delta, lam / delta
w = om / np.sqrt(np.linalg.det(Gm)) / delta
R0 = kap / Pmax * np.sqrt(a0 @ Gm @ a0)
s2 = solve_ivp(minimal_rhs, [0, delta * T], [R0, 0, 0], args=(g, b, l, w), t_eval=delta * tt, rtol=1e-11, atol=1e-13, method="LSODA")
errR = np.abs(Pmax / kap * np.hypot(s2.y[0], s2.y[1]) - Rfix).max() / Rfix.max()
errRho = np.abs(s2.y[2] - s1.y[0]).max()
print(f"  7 parameters + G  ->  g={g:.4f}, b={b:.4f}, l={l:.4f}, w={w:.4f}")
print(f"  max relative error in R = {errR:.1e}, in rho = {errRho:.1e} -> {ok(errR < 1e-6 and errRho < 1e-6)}")

print("== M3 tipping point: g decides, m does not ==")
r = np.linspace(1e-6, 1 - 1e-9, 200001)


def rings(g, b, l, m):
    f = b * (g - 1 + r) * (1 - r**m) - g * l * r
    return r[np.where(np.sign(f[1:]) != np.sign(f[:-1]))[0]]


rng = np.random.default_rng(0)
max_rings = 0
for _ in range(3000):
    gg, bb, ll, mm = rng.uniform(1.0, 3), rng.uniform(.05, 10), rng.uniform(.05, 5), rng.integers(1, 40)
    max_rings = max(max_rings, len(rings(gg, bb, ll, mm)))
print(f"  g >= 1, 3000 random (b, l, m up to 40): most rings found = {max_rings} -> {ok(max_rings <= 1)} (one ring, no fold)")
gt, mt = 0.8, 1
hmax = ((gt - 1 + r) * (1 - r) / r).max()
bt, lt = 1.0, 0.6 * hmax / gt
rr = rings(gt, bt, lt, mt)
print(f"  g = {gt}, m = 1, b = {bt}, l = {lt:.4f}: rings at rho = {np.round(rr, 4)} (two rings plus the stable origin)")
fates = []
for R0_, rho0 in [(0.05, 0.0), (0.05, 0.5), (0.5, 0.2), (1.0, 0.6)]:
    s = solve_ivp(minimal_rhs, [0, 200], [R0_, 0, rho0], args=(gt, bt, lt, 2.0), rtol=1e-10, atol=1e-12, method="LSODA")
    fates.append((R0_, rho0, round(float(np.hypot(*s.y[:2, -1])), 3), round(float(s.y[2, -1]), 3)))
print(f"  (R0, rho0) -> (R_end, rho_end): {fates}")
print(f"  -> both 'dies out' and 'climbs to the ring' occur with m = 1: {ok(any(f[2] < 1e-3 for f in fates) and any(f[2] > 0.1 for f in fates))}")

print("== M4 AI cell invariants at any step size ==")
viol, rot_err = 0, 0.0
for _ in range(500):
    gg, bb, ll, ww = rng.uniform(.5, 3), rng.uniform(.05, 10), rng.uniform(.05, 5), rng.uniform(-5, 5)
    z, rh, hh = complex(*rng.normal(size=2)), rng.uniform(0, .999), rng.uniform(.01, 50)
    for _ in range(50):
        zr, _r = cell(z, rh, hh, gg, bb, ll, 0.0)
        z, rh = cell(z, rh, hh, gg, bb, ll, ww)
        rot_err = max(rot_err, abs(abs(z) - abs(zr)) / max(abs(z), 1e-300))
        viol += not (0 <= rh < 1) or not np.isfinite(z) or abs(z) > max(1, gg) * 10
print(f"  500 random cells x 50 steps, h up to 50: rho left [0,1), z non-finite or |z| unbounded {viol} times -> {ok(viol == 0)}")
print(f"  rotation changes |z| by at most {rot_err:.1e} relative -> {ok(rot_err < 1e-12)}")

eu_viol = 0
for _ in range(500):
    gg, bb, ll = rng.uniform(.5, 3), rng.uniform(.05, 10), rng.uniform(.05, 5)
    R_, rh, hh = abs(rng.normal()) + .1, rng.uniform(0, .999), rng.uniform(.5, 5)
    for _ in range(50):
        d = 1 - rh + R_
        R_, rh = R_ + hh * (gg / d - 1) * R_, rh + hh * (bb * R_ * (1 - rh) / d - ll * rh)
        if not (0 <= rh < 1):
            eu_viol += 1
            break
print(f"  baseline: plain Euler on the same equations left [0,1) in {eu_viol}/500 runs")

print("== M5 AI cell agrees with the ODE and keeps its fixed points ==")
TM = 20.0  # mid-climb, before the ring, so this measures real accuracy
sref = solve_ivp(minimal_rhs, [0, TM], [0.05, 0, 0], args=(g, b, l, w), rtol=1e-11, atol=1e-13, method="LSODA")
zref, rref = complex(*sref.y[:2, -1]), sref.y[2, -1]
errs = []
for hh in [0.2, 0.1, 0.05, 0.025]:
    z, rh = 0.05 + 0j, 0.0
    for _ in range(int(round(TM / hh))):
        z, rh = cell(z, rh, hh, g, b, l, w)
    errs.append(abs(z - zref))
    print(f"  h={hh:<6}: error in z at t={TM:.0f} (mid-climb, |z|={abs(zref):.3f}) = {errs[-1]:.2e}, in rho = {abs(rh - rref):.2e}")
order = np.log2(errs[-2] / errs[-1])
print(f"  observed order of accuracy = {order:.2f} (first-order scheme expected ~1) -> {ok(0.7 < order < 1.3)}")
rs = rings(g, b, l, 1)[0]
Rs = g - 1 + rs
z1, r1 = cell(Rs + 0j, rs, 3.0, g, b, l, w)
print(f"  ring (R*={Rs:.4f}, rho*={rs:.4f}) after a step of h=3: drift |R| {abs(abs(z1) - Rs):.1e}, rho {abs(r1 - rs):.1e} -> {ok(abs(abs(z1) - Rs) < 1e-4 and abs(r1 - rs) < 1e-4)}")
for name, f in [("exponential radius (first try)", cell_exp), ("Patankar radius (final)", cell)]:
    out = []
    for hh in [0.5, 1.5, 4.0, 20.0]:
        z, rh = 0.05 + 0j, 0.0
        tail = []
        with np.errstate(all="ignore"):
            for k in range(int(400 / hh)):
                z, rh = f(z, rh, hh, g, b, l, w)
                if k * hh > 300: tail.append(abs(z))
        out.append(f"h={hh}: {min(tail):.4g}..{max(tail):.4g}")
    print(f"  {name:32s} |z| late in run ({'; '.join(out)}), ring R* = {Rs:.4f}")
