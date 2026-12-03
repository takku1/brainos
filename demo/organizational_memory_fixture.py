"""H4 contextual organizational memory fixture (doc 138). Research fixture.

Builds on the frozen H2b fixture (demo/coordination_ablation_fixture.py,
unchanged). The learner is H2b arm D. Hypothesis: knowledge about which
cells answer for which labels and which coalitions work can be retained
per latent organizational regime and selectively reactivated when that
regime recurs, without hurting stable-world performance or adaptation to
genuinely new regimes.

Arms (no arm sees holders or regime identity, except `fixed` and the
diagnostic `oracle`):
  none    D, no forgetting
  exp     D, exponential evidence discount (best H2b baseline)
  cpd     D, change-point revalidation of individual evidence entries
  cache   exp + regime snapshots; on a detected performance drop, restore
          the snapshot that best explains recent outcomes, no revalidation
  com     exp + regime snapshots; on a detected drop, rank snapshots by how
          well they explain recent outcomes, revalidate the best (route by
          it for REVAL questions) and keep it only if it performs near its
          recorded level; otherwise open a new regime. Historical evidence
          is kept; only current applicability changes.
  oracle  exp + snapshots keyed by the true assignment, restored at the
          true change point (diagnostic ceiling, not a candidate)

The snapshot is a copy of the learner's own evidence stores; it is the
same state the learner already owns, not a second memory system.

Second experiment (bridge): the coalition-to-member bridge every question
(full), recomputed every 100 updates (amort), or only on questions seen
fewer than 50 times (gated), against D0 (no bridge).

Run:
  py demo/organizational_memory_fixture.py memory [--seeds 4000-4009] [--out F]
  py demo/organizational_memory_fixture.py bridge [--seeds 4000-4009] [--out F]
"""
import argparse
import copy
import json
import math
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coordination_ablation_fixture as ab  # noqa: E402
import coordination_fixture as h2  # noqa: E402

N = ab.N
STORES = ("base", "pair", "rel", "lab", "relq", "labq", "cell", "gen")
T_TRAIN, SEG = 6000, 2000
WIN, DROP, SNAP_EVERY, QUIET = 150, 0.12, 500, 1000
REVAL, REVAL_MARGIN, MAX_CAND = 80, 0.08, 2
# Engineering revision 1 (seeds 4000-4009): acceptance was 'success >= ref -
# 0.12'; wrong snapshots passed it because AND/OR questions score ~0.75
# under almost any routing (2.5-6 false recalls per run). Now a recalled
# snapshot must be calibrated: mean(outcome - its own predicted success for
# the coalitions it chose) >= -REVAL_MARGIN over at least 40 scored questions.
# Detection window 100 -> 150 (fewer stable-world false alarms).
ROLL = 200


class R(ab.Router):
    """H2b router with a pluggable bridge and a step that reports the pair."""

    def __init__(self, arm, env, forget, rng, bridge="full"):
        super().__init__(arm, env, forget, rng)
        self.bridge, self.Tl, self.Tl_t = bridge, None, -10 ** 9

    def _trans_table(self):
        PS = self.pair.S.reshape(self.C, N, N)
        PN = self.pair.N.reshape(self.C, N, N)
        bctx = np.array([self._bm(o) for o in range(self.no)])[self.c_op]
        ex = np.where(PN >= 6, PS / np.maximum(PN, 1) - bctx[:, None, None], 0.0)
        rows, cols = ex.max(2), ex.max(1)
        T = np.zeros((self.L, N))
        for lb in range(self.L):
            if (self.c_a == lb).any():
                T[lb] = np.maximum(T[lb], rows[self.c_a == lb].max(0))
            if (self.c_b == lb).any():
                T[lb] = np.maximum(T[lb], cols[self.c_b == lb].max(0))
        self.route_ops += self.C * N * N
        return T

    def _bridge(self, c):
        if self.bridge == "full":
            return self._trans_table()
        if self.bridge == "amort":
            if self.Tl is None or self.t - self.Tl_t >= 100:
                self.Tl, self.Tl_t = self._trans_table(), self.t
            return self.Tl
        if self.bridge == "gated":
            n = self.pair.N[c * N * N:(c + 1) * N * N].sum()
            return self._trans_table() if n < 50 else None
        return None

    def _value(self, ctx, greedy):
        op, a, b = ctx
        c = self.cix(ctx)
        bm = self._bm(op)
        sl = slice(c * N * N, (c + 1) * N * N)
        pn = self.pair.N[sl].reshape(N, N)
        ps = self.pair.S[sl].reshape(N, N)
        if self.T:
            ka, kb = slice(a * N, a * N + N), slice(b * N, b * N + N)
            rel, lab = self.rel, self.lab
        else:
            ka, kb = slice(c * 2 * N, c * 2 * N + N), slice(c * 2 * N + N, c * 2 * N + 2 * N)
            rel, lab = self.relq, self.labq
        ma = np.abs(rel.S[ka] / (rel.N[ka] + 5)) + lab.S[ka] / (lab.N[ka] + 5)
        mb = np.abs(rel.S[kb] / (rel.N[kb] + 5)) + lab.S[kb] / (lab.N[kb] + 5)
        V = ma[:, None] + mb[None, :]
        self.route_ops += 2 * N + N * N
        if self.I:
            V = V + np.where(pn >= 4, ps / np.maximum(pn, 1) - bm, 0.0)
        if self.Br:
            T = self._bridge(c)
            if T is not None:
                V = V + T[a][:, None] + T[b][None, :]
        if not greedy:
            lt = math.log(self.t + 2)
            V = V + 0.3 * (np.sqrt(lt / (rel.N[ka] + 1))[:, None] + np.sqrt(lt / (rel.N[kb] + 1))[None, :]) \
                  + 0.3 * np.sqrt(lt / (pn + 1))
        np.fill_diagonal(V, -1e9)
        return V

    def step2(self, ctx, beliefs, y, holders, learn=True, greedy=False):
        xb = (beliefs > 0.5).astype(int)
        i, j = self.choose(ctx, holders, greedy)
        r = int(self._answer(ctx, i, j, xb[i], xb[j]) == y)
        if learn:
            self.t += 1
            op, a, b = ctx
            c = self.cix(ctx)
            pk = (c * N + i) * N + j
            self.cell.add(pk * 4 + 2 * xb[i] + xb[j], y)
            if self.arm == "fixed" or self.trusted(ctx, i, j):
                self.gen.add(op * 4 + 2 * xb[i] + xb[j], y)
            bm = self._bm(op)
            self.base.add(op, r)
            self.pair.add(pk, r)
            sy = 2 * y - 1
            for s, lb, cl in ((0, a, i), (1, b, j)):
                v = (2 * xb[cl] - 1) * sy
                self.rel.add(lb * N + cl, v); self.lab.add(lb * N + cl, r - bm)
                self.relq.add((c * 2 + s) * N + cl, v); self.labq.add((c * 2 + s) * N + cl, r - bm)
            self.updates += 6
        return r, i, j


class Mem:
    MEMORY = ("cache", "com", "oracle")

    def __init__(self, kind, env, seed):
        self.kind = kind
        forget = kind if kind in ("none", "exp", "cpd") else "exp"
        arm = "fixed" if kind == "fixed" else "D"
        # Engineering revision 2: memory arms share exp's random stream, so
        # they are identical to exp until memory first acts (paired contrast).
        self.R = R(arm, env, forget, np.random.default_rng(seed * 43 + sum(map(ord, forget if arm == "D" else kind))))
        self.snaps, self.cur, self.next_id = {}, 0, 1
        self.recent, self.hist, self.last500 = deque(maxlen=WIN), deque(maxlen=WIN), deque(maxlen=500)
        self.t = self.since = 0
        self.reval, self.prev_truth = None, None
        self.stats = dict(detections=0, recalls=0, false_recalls=0, missed_recalls=0, reval_q=0,
                          reval_episodes=0, rejected=0, new_regimes=0)

    # -- state ---------------------------------------------------------
    def _save(self):
        return {n: (getattr(self.R, n).S.copy(), getattr(self.R, n).N.copy()) for n in STORES}

    def _load(self, st):
        for n, (S, Nn) in st.items():
            e = getattr(self.R, n)
            e.S, e.N = S.copy(), Nn.copy()

    def _loglik(self, st):
        S, Nn = st["pair"]
        ll, m = 0.0, 0
        for ctx, i, j, r in self.hist:
            k = (self.R.cix(ctx) * N + i) * N + j
            if Nn[k] >= 4:
                p = min(0.95, max(0.05, S[k] / Nn[k]))
                ll += math.log(p if r else 1 - p); m += 1
        return ll / m if m >= 10 else -9.0

    def storage_floats(self):
        live = sum(int((getattr(self.R, n).N > 0).sum()) * 2 for n in STORES)
        snaps = sum(int((v["state"][n][1] > 0).sum()) * 2 for v in self.snaps.values() for n in STORES)
        return live + snaps

    # -- one question ----------------------------------------------------
    def step(self, ctx, beliefs, y, holders, truth):
        self.t += 1; self.since += 1
        if self.kind == "oracle" and self.prev_truth is not None and truth != self.prev_truth:
            if truth in self.snaps:
                self._load(self.snaps[truth]["state"]); self.stats["recalls"] += 1
            self.cur, self.since = truth, 0
        if self.kind == "oracle" and self.prev_truth is None:
            self.cur = truth
        self.prev_truth = truth
        r, i, j = self.R.step2(ctx, beliefs, y, holders if self.kind == "fixed" else None)
        if self.kind not in self.MEMORY:
            return r
        self.recent.append(r); self.hist.append((ctx, i, j, r)); self.last500.append(r)
        if self.reval is not None:
            self._reval_step(r, truth, ctx, i, j)
            return r
        if self.since >= QUIET and self.t % SNAP_EVERY == 0:
            self.snaps[self.cur] = {"state": self._save(), "ref": float(np.mean(self.last500)), "truth": truth}
        if (self.kind in ("cache", "com") and len(self.recent) == WIN and self.since >= WIN
                and self.cur in self.snaps and np.mean(self.recent) < self.snaps[self.cur]["ref"] - DROP):
            self._on_drop(truth)
        return r

    def _on_drop(self, truth):
        self.stats["detections"] += 1
        self.since = 0
        cands = sorted((k for k in self.snaps if k != self.cur),
                       key=lambda k: -self._loglik(self.snaps[k]["state"]))
        known = [k for k in self.snaps if self.snaps[k]["truth"] == truth and k != self.cur]
        if not cands:
            self._new_regime()
        elif self.kind == "cache":
            self._accept(cands[0], truth)
        else:
            self.reval = {"cands": cands[:MAX_CAND], "k": 0, "n": 0, "hits": 0, "saved": self._save(),
                          "known": known}
            self.stats["reval_episodes"] += 1
            self._load(self.snaps[cands[0]]["state"])
        self.recent.clear()

    def _reval_step(self, r, truth, ctx, i, j):
        v = self.reval
        self.stats["reval_q"] += 1
        cid = v["cands"][v["k"]]
        S, Nn = self.snaps[cid]["state"]["pair"]
        k = (self.R.cix(ctx) * N + i) * N + j
        v["n"] += 1
        if Nn[k] >= 4:
            v["hits"] += r - S[k] / Nn[k]
            v.setdefault("scored", 0)
            v["scored"] += 1
        if v["n"] < REVAL:
            return
        sc = v.get("scored", 0)
        if sc >= 40 and v["hits"] / sc >= -REVAL_MARGIN:
            self.reval = None
            self._accept(cid, truth)
            return
        self.stats["rejected"] += 1
        v["k"] += 1; v["n"] = v["hits"] = v["scored"] = 0
        if v["k"] < len(v["cands"]):
            self._load(self.snaps[v["cands"][v["k"]]]["state"])
            return
        if v["known"]:
            self.stats["missed_recalls"] += 1
        self._load(v["saved"])
        self.reval = None
        self._new_regime()

    def _accept(self, cid, truth):
        if self.kind == "cache":
            self._load(self.snaps[cid]["state"])
        self.stats["recalls"] += 1
        self.stats["false_recalls"] += int(self.snaps[cid]["truth"] != truth)
        self.cur, self.since = cid, 0
        self.recent.clear()

    def _new_regime(self):
        self.cur, self.next_id = self.next_id, self.next_id + 1
        self.stats["new_regimes"] += 1
        self.since = 0


SCEN = ("stable", "abrupt", "drift", "recurring", "novel", "similar")
KINDS = ("fixed", "none", "exp", "cpd", "cache", "com", "oracle")


def plans(obs, rng, env):
    seen = [list(obs)]

    def fresh():
        while True:
            o = list(rng.permutation(env["obs"]))
            if all(o != s for s in seen):
                seen.append(o)
                return o
    R2, R3, R4, R5 = fresh(), fresh(), fresh(), fresh()
    R1 = list(obs)
    R1s = ab.swap(R1, 0, 1)
    d1 = ab.swap(R1, 2, 3); d2 = ab.swap(d1, 4, 5); d3 = ab.swap(d2, 0, 2)
    return {"stable": [R1] * 4, "abrupt": [R2] * 4, "drift": [d1, d2, d3, d3],
            "recurring": [R2, R1, R2, R1], "novel": [R2, R3, R4, R5], "similar": [R2, R1s, R1, R1s]}


def run_memory(args):
    env_name, seed = args
    env, obs, held, trained, data, holders, rng = ab.world(env_name, seed)
    tr = data(T_TRAIN, trained, obs)
    P = plans(obs, rng, env)
    segs = {sc: [(o, data(SEG, trained, o)) for o in P[sc]] for sc in SCEN}
    curves, info = {}, {}
    for kind in KINDS:
        M0 = Mem(kind, env, seed)
        h1, t1 = holders(obs), tuple(obs)
        pre = [M0.step(c, b, y, h1, t1) for c, b, y in zip(*tr)]
        base = dict(M0.stats)
        for sc in SCEN:
            M = copy.deepcopy(M0)
            corr, seen, starts, returns = [], [t1], [], []
            prev = t1
            for o, dd in segs[sc]:
                t = tuple(o)
                if t != prev:
                    starts.append(len(corr))
                    if t in seen:
                        returns.append(len(corr))
                seen.append(t); prev = t
                hk = holders(o)
                corr += [M.step(c, b, y, hk, t) for c, b, y in zip(*dd)]
            curves[(kind, sc)] = np.array(corr)
            info[(kind, sc)] = {"starts": starts, "returns": returns,
                                "stats": {k: M.stats[k] - base[k] for k in M.stats},
                                "storage": M.storage_floats(), "routing_ops": M.R.route_ops,
                                "pre_last1000": float(np.mean(pre[-1000:]))}
    out = {}
    kf = np.ones(ROLL) / ROLL
    for (kind, sc), a in curves.items():
        if kind == "fixed":
            continue
        fx = curves[("fixed", sc)]
        inf = info[(kind, sc)]
        bounds = inf["starts"] + [len(a)]
        rec = []
        for s0, s1 in zip(bounds[:-1], bounds[1:]):
            ra = np.convolve(a[s0:s1], kf, "valid"); rf = np.convolve(fx[s0:s1], kf, "valid")
            hit = np.flatnonzero(ra >= 0.9 * rf)
            rec.append(int(hit[0] + ROLL) if len(hit) else None)
        row = {"acc": float(a.mean()), "regret": float((fx - a).sum()), "recovery": rec,
               **inf["stats"], "storage": inf["storage"], "routing_ops": inf["routing_ops"],
               "pre_last1000": inf["pre_last1000"]}
        if inf["returns"]:
            row["return500"] = float(np.mean([a[s:s + 500].mean() for s in inf["returns"]]))
            row["fixed_return500"] = float(np.mean([fx[s:s + 500].mean() for s in inf["returns"]]))
        out[f"{kind}|{sc}"] = row
    return env_name, seed, out


def run_bridge(args):
    env_name, seed = args
    env, obs, held, trained, data, holders, rng = ab.world(env_name, seed)
    tr, te_in, te_out = data(ab.T_TRAIN, trained, obs), data(ab.T_TEST, trained, obs), data(ab.T_TEST, held, obs)
    h1 = holders(obs)
    variants = {"fixed": ("fixed", "full"), "D0": ("D0", "full"), "full": ("D", "full"),
                "amort": ("D", "amort"), "gated": ("D", "gated")}
    out, curves = {}, {}
    for name, (arm, br) in variants.items():
        Rt = R(arm, env, "none", np.random.default_rng(seed * 47 + sum(map(ord, name))), bridge=br)
        hd = h1 if arm == "fixed" else None
        corr = [Rt.step2(c, b, y, hd)[0] for c, b, y in zip(*tr)]
        n_train_ops = Rt.route_ops
        fz = lambda d: float(np.mean([Rt.step2(c, b, y, hd, learn=False, greedy=True)[0] for c, b, y in zip(*d)]))
        curves[name] = np.array(corr)
        out[name] = {"frozen_trained": fz(te_in), "frozen_heldout": fz(te_out),
                     "routing_ops_per_q": n_train_ops / len(corr)}
    for name in out:
        out[name]["regret"] = float((curves["fixed"] - curves[name]).sum())
    return env_name, seed, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("memory", "bridge"))
    ap.add_argument("--seeds", default="4000-4009")
    ap.add_argument("--envs", default="compose,xor_only")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    fn = run_memory if o.what == "memory" else run_bridge
    jobs = [(e, s) for e in o.envs.split(",") for s in range(lo, hi + 1)]
    with ProcessPoolExecutor(o.workers) as ex:
        rows = list(ex.map(fn, jobs))
    runs = {}
    for e, s, r in rows:
        runs.setdefault(e, {})[str(s)] = r
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": f"H4-{o.what}", "seeds": o.seeds, "runs": runs}, indent=1),
                               encoding="utf-8")
    print("done", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
