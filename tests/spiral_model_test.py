"""Standalone test of the SPIRAL variant of the recursive-adaptation model.

Kept separate from feedback_model_test.py, which tests the original and the
bounded rewrite and is left unchanged.

Spiral model (n = 2, G = I, D = delta*I):

    P      = Pmax * X / (Pmax*(1 - rho) + X),      X = kappa * ||a||        (p = 1)
    rho'   = alpha * P * (1 - rho**m) - lambda * rho
    a'     = P * a/||a||  -  (D + omega*K) a  -  mu * ||a||**q * a
    K      = [[0, -1], [1, 0]]   (skew-symmetric: K^T = -K)

The only new piece is omega*K. Because a^T K a = 0, it rotates a without
changing ||a||, so the radius still obeys the original growth law and the
rotation is layered on top. F(a) = a/||a|| ("grow along the direction you
already have") is unit length, and P*F(a) = Pmax*kappa*a/(Pmax(1-rho)+X) is
smooth at a = 0 because p = 1.

Linearised at small ||a||, the a-dynamics are a' = (sigma(rho) I - omega K) a with
sigma(rho) = kappa/(1 - rho) - delta. Eigenvalues sigma +/- i*omega: complex, so it
spirals. Each turn multiplies the radius by exp(2*pi*sigma(rho)/omega), and
sigma grows as rho rises, so the coil is tight at the bottom and flares going up.

Trade-off: rotation needs signed components, so a >= 0 is dropped for this
variant (read a as signed deviations from a baseline).
"""
import numpy as np
from scipy.integrate import solve_ivp

ok = lambda c: "PASS" if c else "FAIL"
K = np.array([[0.0, -1.0], [1.0, 0.0]])
BASE = dict(kap=1.0, delta=0.97, mu=0.02, q=2.0, omega=3.0, alp=0.3, lam=0.25, Pmax=10.0, m=1)


def rhs(t, y, kap, delta, mu, q, omega, alp, lam, Pmax, m):
    rho, a = y[0], y[1:]
    R = np.hypot(*a)
    X = kap * R
    c = Pmax * kap / (Pmax * (1 - rho) + X)  # P * a/||a|| = c * a
    P = c * R
    drho = alp * P * (1 - rho ** m) - lam * rho
    da = c * a - delta * a - omega * (K @ a) - mu * R ** q * a
    return np.concatenate([[drho], da])


def simulate(T=60.0, r0=0.05, **over):
    pars = {**BASE, **over}
    t = np.linspace(0, T, 30001)
    s = solve_ivp(rhs, [0, T], [0.0, r0, 0.0], t_eval=t, args=tuple(pars.values()),
                  method="LSODA", rtol=1e-10, atol=1e-12)
    rho, a1, a2 = s.y
    return s.t, rho, np.hypot(a1, a2), np.unwrap(np.arctan2(a2, a1)), pars


print("== S1 skew term rotates but never changes the radius ==")
print(f"  a^T K a for random a: max |value| = {max(abs(v @ K @ v) for v in np.random.default_rng(0).normal(size=(1000, 2))):.1e}")
t, rho0, r0, _, _ = simulate(omega=0.0)
_, rho3, r3, _, _ = simulate(omega=3.0)
d = max(np.abs(r0 - r3).max(), np.abs(rho0 - rho3).max())
print(f"  max |difference| in (rho, ||a||) between omega=0 and omega=3: {d:.1e} -> {ok(d < 1e-6)}")

print("== S2 linearisation: complex eigenvalues, so a spiral ==")
p = BASE
for rho in [0.0, 0.3, 0.6]:
    sig = p["kap"] / (1 - rho) - p["delta"]
    J = sig * np.eye(2) - p["omega"] * K
    ev = np.linalg.eigvals(J)
    print(f"  rho={rho}: eigenvalues {ev[0]:.3f}, {ev[1]:.3f}; per-turn radius factor exp(2*pi*sigma/omega) = {np.exp(2*np.pi*sig/p['omega']):.3f}")
print("  -> the per-turn widening grows with rho: tight at the bottom, flaring higher up")

print("== S3 shape of the climb (m = 1, no fold) ==")
t, rho, r, th, _ = simulate()
turns = th / (2 * np.pi)
for k in range(0, int(abs(turns[-1])) + 1, 2):
    i = np.argmin(np.abs(np.abs(turns) - k))
    if t[i] > 30: break
    print(f"  turn {k:>3}: t={t[i]:6.2f}  height rho={rho[i]:.3f}  radius={r[i]:.3f}")
climb = t < 24
print(f"  rho rises monotonically during the climb: {ok(np.all(np.diff(rho[climb]) >= -1e-12))}")
print(f"  radius rises monotonically during the climb: {ok(np.all(np.diff(r[climb]) >= -1e-12))}")
print(f"  rho stays in [0,1): {ok(rho.min() >= 0 and rho.max() < 1)}")

print("== S4 the top is a ring: a stable limit cycle ==")
tail = t > 45
spin = (th[-1] - th[tail][0]) / (t[-1] - t[tail][0])
print(f"  over t in [45,60]: radius {r[tail].min():.4f}..{r[tail].max():.4f}, rho {rho[tail].min():.4f}..{rho[tail].max():.4f}, angular speed {abs(spin):.3f} (omega = {BASE['omega']})")
print(f"  -> constant radius and height while still turning: {ok(np.ptp(r[tail]) < 1e-3 and abs(abs(spin) - BASE['omega']) < 1e-2)}")

print("== S5 with the fold restored (m = 20): the coil snaps to the top ==")
t, rho, r, th, _ = simulate(m=20)
i = np.argmax(np.diff(rho) / np.diff(t))
print(f"  steepest climb at t={t[i]:.2f}, rho {rho[i]:.3f} with radius {r[i]:.3f}; top ring at rho={rho[-1]:.3f}, radius={r[-1]:.3f}")
print("  -> smooth horn for m = 1, coil then sudden jump for m = 20 (the tipping point)")
