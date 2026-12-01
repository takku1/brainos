"""Models for Track G: shared encoder -> recurrent core -> shared decoder (+ optional halting head).

Cores (all stepped one time step at a time, in Python, so per-step overhead is comparable):
  spiral       SpiralCell (V-init: learned nonzero z0) ; spiral_inj (V-inject: bounded input injection)
  tanh         vanilla tanh RNN
  gru, lstm    torch GRUCell / LSTMCell
  antisym      AntisymmetricRNN (Chang et al. 2019): h + eps*tanh((W - W^T - gamma I) h + V x + b)
  ortho        orthogonal RNN: modReLU(Q h + V x + b), Q = Cayley(skew A) (scoRNN-style)
  gated1       bounded-gain control: (1 - g) h + g tanh(W x + U h + b), g scalar sigmoid. No spiral geometry.
Spiral ablations are passed as SpiralCell keyword arguments (rotation, gain, excitation, m, solver, rank).
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from spiral.cell import SpiralCell, SpiralState, _safe_norm

D_IN = 32


class TanhCore(nn.Module):
    def __init__(self, h, d_in=D_IN):
        super().__init__(); self.h = h
        self.lin = nn.Linear(d_in + h, h)

    def init_state(self, B, device): return torch.zeros(B, self.h, device=device)
    def step(self, x, s, **_): return torch.tanh(self.lin(torch.cat([x, s], -1))), {}
    def features(self, s): return s
    def feat_dim(self): return self.h


class GRUCore(nn.Module):
    def __init__(self, h, d_in=D_IN):
        super().__init__(); self.h = h; self.c = nn.GRUCell(d_in, h)

    def init_state(self, B, device): return torch.zeros(B, self.h, device=device)
    def step(self, x, s, **_): return self.c(x, s), {}
    def features(self, s): return s
    def feat_dim(self): return self.h


class LSTMCore(nn.Module):
    def __init__(self, h, d_in=D_IN):
        super().__init__(); self.h = h; self.c = nn.LSTMCell(d_in, h)

    def init_state(self, B, device):
        z = torch.zeros(B, self.h, device=device); return (z, z.clone())
    def step(self, x, s, **_): return self.c(x, s), {}
    def features(self, s): return s[0]
    def feat_dim(self): return self.h


class AntisymCore(nn.Module):
    def __init__(self, h, d_in=D_IN, eps=0.1, gamma=0.01):
        super().__init__(); self.h, self.eps, self.gamma = h, eps, gamma
        self.W = nn.Parameter(torch.randn(h, h) / h ** 0.5)
        self.V = nn.Linear(d_in, h)

    def init_state(self, B, device): return torch.zeros(B, self.h, device=device)
    def step(self, x, s, **_):
        A = self.W - self.W.T - self.gamma * torch.eye(self.h, device=s.device)
        return s + self.eps * torch.tanh(s @ A.T + self.V(x)), {}
    def features(self, s): return s
    def feat_dim(self): return self.h


class OrthoCore(nn.Module):
    def __init__(self, h, d_in=D_IN):
        super().__init__(); self.h = h
        self.A = nn.Parameter(torch.randn(h, h) * 0.1 / h ** 0.5)
        self.V = nn.Linear(d_in, h)
        self.b = nn.Parameter(torch.zeros(h))
        self._Q = None

    def init_state(self, B, device):
        S = (self.A - self.A.T) / 2
        I = torch.eye(self.h, device=device)
        self._Q = torch.linalg.solve(I - S / 2, I + S / 2)   # once per sequence
        return torch.zeros(B, self.h, device=device)

    def step(self, x, s, **_):
        u = s @ self._Q.T + self.V(x)
        return torch.sign(u) * F.relu(u.abs() + self.b), {}   # modReLU
    def features(self, s): return s
    def feat_dim(self): return self.h


class Gated1Core(nn.Module):
    def __init__(self, h, d_in=D_IN):
        super().__init__(); self.h = h
        self.lin = nn.Linear(d_in + h, h)
        self.g = nn.Linear(d_in + h, 1)

    def init_state(self, B, device): return torch.zeros(B, self.h, device=device)
    def step(self, x, s, **_):
        xs = torch.cat([x, s], -1)
        g = torch.sigmoid(self.g(xs))
        return (1 - g) * s + g * torch.tanh(self.lin(xs)), {"g": g.squeeze(-1)}
    def features(self, s): return s
    def feat_dim(self): return self.h


class SpiralCore(nn.Module):
    """Wraps SpiralCell. excitation: 'feedback' | 'fixed' (rho held at a learned constant) | 'none' (rho = 0).
    Interventions (eval only): set self.intervene = {'rho': 'freeze'|'shuffle'|float, 'rotation_off': bool,
    'gain': float}."""

    def __init__(self, h, d_in=D_IN, inject=False, excitation="feedback", **kw):
        super().__init__(); self.h = h
        self.exc = excitation
        self.cell = SpiralCell(n=h, d_in=d_in, inject=inject,
                               excitation="fixed" if excitation in ("fixed", "none") else "feedback", **kw)
        self.rho_fixed = nn.Parameter(torch.tensor(0.0)) if excitation == "fixed" else None
        self.intervene: dict = {}

    def init_state(self, B, device):
        st = self.cell.init_state(B, device)
        if self.rho_fixed is not None:
            st.rho = (torch.sigmoid(self.rho_fixed) * 0.99).expand(B).clone()
        self._rho0 = None
        return st

    def step(self, x, s, h=None):
        iv = self.intervene
        saved_rot = self.cell.rotation
        if iv.get("rotation_off"):
            self.cell.rotation = "none"
        self.cell.g_override = iv.get("gain")
        try:
            nxt, aux = self.cell(x, s, h=h)
        finally:
            self.cell.rotation = saved_rot
            self.cell.g_override = None
        r = iv.get("rho")
        if r is not None:
            if self._rho0 is None:
                self._rho0 = nxt.rho.detach().clone()
            if r == "freeze":
                nxt.rho = self._rho0.clone()
            elif r == "shuffle":
                nxt.rho = nxt.rho[torch.randperm(nxt.rho.shape[0], device=nxt.rho.device)]
            else:
                nxt.rho = torch.full_like(nxt.rho, float(r))
        if self.rho_fixed is not None:
            nxt.rho = s.rho
        if self.exc == "none":
            nxt.rho = torch.zeros_like(nxt.rho)
        return nxt, aux

    def features(self, s):
        return torch.cat([s.z, s.rho.unsqueeze(-1).to(s.z.dtype), _safe_norm(s.z).unsqueeze(-1)], -1)

    def feat_dim(self): return self.h + 2


CORES = dict(tanh=TanhCore, gru=GRUCore, lstm=LSTMCore, antisym=AntisymCore, ortho=OrthoCore, gated1=Gated1Core,
             spiral=SpiralCore, spiral_inj=lambda h, **kw: SpiralCore(h, inject=True, **kw))


class SeqModel(nn.Module):
    def __init__(self, core: str, d_raw: int, n_classes: int, hidden: int, halting: bool = False,
                 d_in: int = D_IN, **core_kw):
        super().__init__()
        self.core_name = core
        self.enc = nn.Sequential(nn.Linear(d_raw, d_in), nn.Tanh())
        self.core = CORES[core](hidden, d_in=d_in, **core_kw)
        f = self.core.feat_dim()
        self.dec = nn.Sequential(nn.Linear(f, 64), nn.ReLU(), nn.Linear(64, n_classes))
        self.halt = nn.Linear(f, 1) if halting else None

    def forward(self, x: torch.Tensor, think_steps: int | None = None, record: bool = False, h: float | None = None):
        """x: (T, B, d). If think_steps is given, x must have T = 1 and is repeated for think_steps steps.
        Returns dict(logits=(B,C) final, step_logits=(S,B,C) if halting or record, halt=(S,B) if halting,
        trace=list of per-step aux if record)."""
        B = x.shape[1]
        s = self.core.init_state(B, x.device)
        kw = {"h": h} if h is not None else {}
        stepf = getattr(self, "_step", self.core.step)
        if think_steps is not None:
            for t in range(x.shape[0] - 1):           # read-in prefix (no outputs, no halting)
                s, _ = stepf(self.enc(x[t]), s, **kw)
            xe_static, T = self.enc(x[-1]), think_steps
        else:
            xe_static, T = None, x.shape[0]
        step_logits, halts, trace = [], [], []
        need_steps = self.halt is not None or record
        for t in range(T):
            xe = xe_static if xe_static is not None else self.enc(x[t])
            s, aux = stepf(xe, s, **kw)
            if need_steps:
                feat = self.core.features(s)
                step_logits.append(self.dec(feat))
                if self.halt is not None:
                    halts.append(torch.sigmoid(self.halt(feat)).squeeze(-1))
                if record:
                    trace.append({k: v.detach() for k, v in aux.items()} |
                                 {"feat": feat.detach(), "rho_state": getattr(s, "rho", torch.zeros(B, device=x.device)).detach()})
        out = {"logits": step_logits[-1] if need_steps else self.dec(self.core.features(s))}
        if need_steps:
            out["step_logits"] = torch.stack(step_logits)
        if halts:
            out["halt"] = torch.stack(halts)
        if record:
            out["trace"] = trace
        return out


def core_params(model: SeqModel) -> int:
    return sum(p.numel() for p in model.core.parameters())


def match_hidden(core: str, target: int, d_raw: int, n_classes: int, **kw) -> int:
    """Smallest hidden size whose core parameter count is closest to target."""
    best, best_err = None, None
    for h in range(8, 400, 2):
        m = SeqModel(core, d_raw, n_classes, h, **kw)
        err = abs(core_params(m) - target)
        if best_err is None or err < best_err:
            best, best_err = h, err
        if core_params(m) > target * 1.2:
            break
    return best


def ponder_loss(step_logits: torch.Tensor, halt: torch.Tensor, y: torch.Tensor, tau: float):
    """PonderNet-style: p_t = lambda_t prod_{j<t}(1 - lambda_j), last step absorbs the remainder.
    loss = sum_t p_t CE_t + tau * sum_t p_t * t (expected executed steps)."""
    S = halt.shape[0]
    lam = halt.clone()
    lam[-1] = 1.0
    surv = torch.cumprod(torch.cat([torch.ones_like(lam[:1]), 1 - lam[:-1]]), 0)
    p = lam * surv                                         # (S, B)
    ce = torch.stack([F.cross_entropy(step_logits[t], y, reduction="none") for t in range(S)])
    steps = torch.arange(1, S + 1, device=halt.device, dtype=p.dtype).unsqueeze(-1)
    return (p * ce).sum(0).mean() + tau * (p * steps).sum(0).mean(), p


def halt_decision(halt: torch.Tensor, step_logits: torch.Tensor):
    """Deterministic inference: stop at the first step where cumulative halting probability >= 0.5."""
    S = halt.shape[0]
    lam = halt.clone(); lam[-1] = 1.0
    surv = torch.cumprod(torch.cat([torch.ones_like(lam[:1]), 1 - lam[:-1]]), 0)
    cum = torch.cumsum(lam * surv, 0)
    stop = (cum >= 0.5).float().argmax(0)                   # (B,)
    logits = step_logits[stop, torch.arange(stop.shape[0], device=stop.device)]
    return logits, stop + 1
