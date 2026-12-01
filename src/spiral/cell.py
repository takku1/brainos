"""Structure-preserving spiral cell (doc 88, section 2).

One step of size h, with g, Omega and q evaluated at the start of the step:

    C   = (I - h*Omega/2)^-1 (I + h*Omega/2)                (Cayley, by linear solve)
    z'  = (1 + h*q) / (1 + h*delta) * C z  [+ h*b(x) / (1 + h*delta)  if inject]
    k   = alpha*c*g*R/d * s_m(rho),   s_m = 1 + rho + ... + rho^(m-1)
    rho'= rho* + (rho - rho*) * exp(-(k + lam) h),   rho* = k/(k + lam)

with R = ||z||, d = 1 - rho + R, q = c*g/d. Omega = U V^T - V U^T. The same (U, V) feed both
solvers, so the dense solve is an exact reference for the Woodbury (low-rank) solve.

Guarantees for every h > 0 (doc 88, D1-D6): C orthogonal; R' - R = h(P - delta R)/(1 + h delta);
rho stays in [0,1); R <= max(R0, c/delta) (or (c + beta)/delta with injection); z = 0 is a fixed
point without injection.

The step runs in float32 for fp16/bf16 states (linalg.solve has no half kernel) and in the
state's own dtype for float32/float64; z is cast back, rho is never stored below float32.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class SpiralState:
    z: torch.Tensor    # (B, n)
    rho: torch.Tensor  # (B,)


def _J(r: int, B: int, device, dtype) -> torch.Tensor:
    I = torch.eye(r, device=device, dtype=dtype)
    Z = torch.zeros_like(I)
    J = torch.cat([torch.cat([Z, I], 1), torch.cat([-I, Z], 1)], 0)
    return J.expand(B, 2 * r, 2 * r)


def skew_from_uv(U: torch.Tensor, V: torch.Tensor) -> torch.Tensor:
    """Omega = U V^T - V U^T for U, V of shape (B, n, r)."""
    return U @ V.transpose(1, 2) - V @ U.transpose(1, 2)


def cayley_dense(Omega: torch.Tensor, z: torch.Tensor, h: float) -> torch.Tensor:
    """C z with C = (I - a Omega)^-1 (I + a Omega), a = h/2. Omega (B, n, n), z (B, n)."""
    a = h / 2
    n = z.shape[-1]
    I = torch.eye(n, device=z.device, dtype=z.dtype).expand_as(Omega)
    rhs = z + a * (Omega @ z.unsqueeze(-1)).squeeze(-1)
    return torch.linalg.solve(I - a * Omega, rhs.unsqueeze(-1)).squeeze(-1)


def cayley_woodbury(U: torch.Tensor, V: torch.Tensor, z: torch.Tensor, h: float) -> torch.Tensor:
    """Same C z for Omega = W J W^T, W = [U V], in O(n r^2 + r^3):
    (I - a Omega)^-1 = I - W (J/a + W^T W)^-1 W^T."""
    a = h / 2
    B, n, r = U.shape
    W = torch.cat([U, V], dim=2)                         # (B, n, 2r)
    J = _J(r, B, z.device, z.dtype)
    Wtz = (W.transpose(1, 2) @ z.unsqueeze(-1))          # (B, 2r, 1)
    y = z.unsqueeze(-1) + a * (W @ (J @ Wtz))            # (I + a Omega) z
    M = J / a + W.transpose(1, 2) @ W                    # invertible: PSD + nonsingular skew
    corr = W @ torch.linalg.solve(M, W.transpose(1, 2) @ y)
    return (y - corr).squeeze(-1)


def _safe_norm(z: torch.Tensor) -> torch.Tensor:
    s = (z * z).sum(-1)
    return torch.sqrt(torch.clamp_min(s, torch.finfo(z.dtype).tiny))


class SpiralCell(nn.Module):
    """Spiral recurrent cell.

    Args:
        n: latent size.  d_in: conditioning input size.
        rank: rank r of Omega = U V^T - V U^T (r = n // 2 can express any skew matrix).
        solver: "woodbury" or "dense" (same parameters, used for parity checks).
        m: excitation gate exponent.  inject: bounded input injection (doc 88 U2, V-inject).
        beta: injection bound.  h: default step size.
        gain: "direction" (g sees z/R), "state" (g sees x and rho only), "constant".
        rotation: "learned", "fixed" (input-independent learned Omega), "none".
        excitation: "feedback" (rho dynamics), "fixed" (rho held at its initial value).
    """

    def __init__(self, n: int, d_in: int, rank: int = 4, solver: str = "woodbury", m: int = 1,
                 inject: bool = False, beta: float = 1.0, h: float = 1.0, gain: str = "direction",
                 rotation: str = "learned", excitation: str = "feedback", eps: float = 1e-6):
        super().__init__()
        assert solver in ("woodbury", "dense") and gain in ("direction", "state", "constant")
        assert rotation in ("learned", "fixed", "none", "unconstrained")
        assert excitation in ("feedback", "fixed")
        self.g_override: float | None = None   # intervention: hold the gain constant
        assert m >= 1 and rank >= 1 and h > 0
        self.n, self.d_in, self.r, self.solver, self.m = n, d_in, rank, solver, int(m)
        self.inject, self.beta, self.h, self.eps = inject, beta, h, eps
        self.gain_mode, self.rotation, self.excitation = gain, rotation, excitation
        # positive physical constants (softplus of raw); initial c/delta ~ 1.5 opens from small R
        self.raw = nn.ParameterDict({k: nn.Parameter(torch.tensor(v)) for k, v in
                                     dict(c=1.0, alpha=0.5, lam=0.0, delta=0.0).items()})
        gin = d_in + 1 + (n if gain == "direction" else 0)
        self.gain_lin = nn.Linear(gin, 1)
        rin = d_in + 1
        self.U0 = nn.Parameter(torch.randn(n, rank) / n ** 0.5)
        self.V0 = nn.Parameter(torch.randn(n, rank) / n ** 0.5)
        if rotation in ("learned", "unconstrained"):
            self.rot_lin = nn.Linear(rin, 2 * n * rank)
            nn.init.normal_(self.rot_lin.weight, std=0.1 / (rin ** 0.5))
            nn.init.zeros_(self.rot_lin.bias)
        if inject:
            self.inj_lin = nn.Linear(d_in, n)
        self.z0 = nn.Parameter(torch.randn(n) * 0.1)   # learned nonzero start (V-init); see init_state

    def consts(self) -> dict[str, torch.Tensor]:
        return {k: F.softplus(v) + 1e-4 for k, v in self.raw.items()}

    def init_state(self, B: int, device=None, r_min: float = 0.05) -> SpiralState:
        z0 = self.z0
        nz = _safe_norm(z0.unsqueeze(0))[0]
        z0 = z0 * torch.clamp_min(r_min / nz, 1.0)      # ||z0|| >= r_min, so not the absorbing zero
        z = z0.unsqueeze(0).expand(B, -1).to(device if device is not None else z0.device)
        return SpiralState(z=z.clone(), rho=torch.zeros(B, device=z.device))

    def uv(self, x: torch.Tensor, rho: torch.Tensor):
        B = x.shape[0]
        U = self.U0.expand(B, -1, -1)
        V = self.V0.expand(B, -1, -1)
        if self.rotation in ("learned", "unconstrained"):
            d = self.rot_lin(torch.cat([x, rho.unsqueeze(-1)], -1)).view(B, self.n, 2 * self.r)
            U = U + d[..., : self.r]
            V = V + d[..., self.r:]
        return U, V

    def gain(self, z, R, rho, x):
        if self.g_override is not None:
            return torch.full((z.shape[0],), float(self.g_override), device=z.device, dtype=z.dtype)
        if self.gain_mode == "constant":
            return torch.sigmoid(self.gain_lin.bias).expand(z.shape[0])
        parts = [x, rho.unsqueeze(-1)]
        if self.gain_mode == "direction":
            parts.append(z / torch.sqrt(R * R + self.eps ** 2).unsqueeze(-1))
        return torch.sigmoid(self.gain_lin(torch.cat(parts, -1))).squeeze(-1)

    def forward(self, x: torch.Tensor, state: SpiralState, h: float | None = None):
        h = self.h if h is None else h
        out_dtype = state.z.dtype
        work = out_dtype if out_dtype in (torch.float32, torch.float64) else torch.float32
        x, z, rho = x.to(work), state.z.to(work), state.rho.to(work)
        with torch.autocast(device_type=z.device.type, enabled=False):
            k_ = self.consts()
            c, alpha, lam, delta = k_["c"], k_["alpha"], k_["lam"], k_["delta"]
            R = _safe_norm(z)
            d = 1 - rho + R
            g = self.gain(z, R, rho, x)
            q = c * g / d
            P = q * R
            if self.rotation == "none":
                Cz = z
            elif self.rotation == "unconstrained":    # ablation: same (U, V), no skew, no Cayley
                U, V = self.uv(x, rho)
                Cz = z + h * (U @ (V.transpose(1, 2) @ z.unsqueeze(-1))).squeeze(-1)
            else:
                U, V = self.uv(x, rho)
                Cz = cayley_woodbury(U, V, z, h) if self.solver == "woodbury" else \
                    cayley_dense(skew_from_uv(U, V), z, h)
            fac = (1 + h * q) / (1 + h * delta)
            z_new = fac.unsqueeze(-1) * Cz
            if self.inject:
                v = self.inj_lin(x)
                b = self.beta * v / torch.clamp_min(_safe_norm(v), 1.0).unsqueeze(-1)
                z_new = z_new + (h / (1 + h * delta)) * b
            if self.excitation == "fixed":
                rho_new = rho
            else:
                s = torch.ones_like(rho)
                p = torch.ones_like(rho)
                for _ in range(self.m - 1):
                    p = p * rho
                    s = s + p
                k = alpha * c * g * R / d * s
                rs = k / (k + lam)
                rho_new = rs + (rho - rs) * torch.exp(-(k + lam) * h)
        aux = dict(R=R, P=P, q=q, g=g, rho=rho)
        # rho stays float32: in bf16, 0.999 rounds to exactly 1.0, which would break rho < 1.
        return SpiralState(z=z_new.to(out_dtype), rho=rho_new), aux
