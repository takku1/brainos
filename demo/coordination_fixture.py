"""H2 endogenous coordination fixture (doc 138). Research fixture: numpy.

Can a population learn WHOM to consult, from task outcomes alone, when the
useful relationship is complementary (XOR: either message alone is worth
nothing)? Reuses H1's cells (demo/composition_fixture.py). Each seed hides a
random factor-to-cell assignment; routers see only (op, label a, label b)
and whether their own answer was right. Every arm consults one cell per
slot (2 messages; central receives all 6) and learns its own answer table.

Run: py demo/coordination_fixture.py [--seeds 4000-4009] [--out FILE]
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from composition_fixture import Cell  # noqa: E402

N = 6
ARMS = ("fixed", "random", "independent", "combinatorial", "interaction", "central")
ROUTING_OPS = {"fixed": 0, "random": 0, "independent": 12, "combinatorial": 30,
               "interaction": 30, "central": 60}
MESSAGES = {a: (6 if a == "central" else 2) for a in ARMS}
T_TRAIN, T_TEST, T_ADAPT = 6000, 2000, 4000
WINDOW = 500
PAIRS = [(i, j) for i in range(N) for j in range(N) if i != j]
ENVS = {
    "compose": {"ops": ("xor", "and", "or"), "labels": 6, "obs": [0, 1, 2, 3, 4, 5]},
    "null": {"ops": ("copy",), "labels": 6, "obs": [0, 1, 2, 3, 4, 5]},
    "redundant": {"ops": ("xor", "and", "or"), "labels": 5, "obs": [0, 1, 2, 3, 4, 0]},
    "xor_only": {"ops": ("xor",), "labels": 6, "obs": [0, 1, 2, 3, 4, 5]},
}


def target(op, fa, fb):
    return {"xor": fa ^ fb, "and": fa & fb, "or": fa | fb, "copy": fa}[op]


class Composer:
    """Two answer tables over the two slot beliefs (binarized):
    pair[(question, i, j)]  clean for that coalition on that question, but
                            cannot transfer to a question never asked;
    generic[op]             transfers across questions, but is polluted by
                            wrong coalitions unless fed only from trusted ones.
    Answers from the pair table once it has 8 observations, else generic.
    Engineering history (smoke seeds 1-2 only): one shared table deadlocked
    (true-pair rate at chance); tables keyed by cells alone were polluted by
    the same cells consulted on other questions (held-out XOR below chance)."""

    MIN_PAIR = 8

    def __init__(self, n_ops):
        self.pair = {}
        self.generic = np.ones((n_ops, 2, 2, 2))

    def answer(self, ctx, i, j, xa, xb, rng):
        t = self.pair.get((ctx, i, j))
        if t is not None and t.sum() - 8 >= self.MIN_PAIR:
            c = t[xa, xb]
        else:
            c = self.generic[ctx[0], xa, xb]
        return int(rng.integers(2)) if c[0] == c[1] else int(c[1] > c[0])

    def learn(self, ctx, i, j, xa, xb, y, generic=True):
        self.pair.setdefault((ctx, i, j), np.ones((2, 2, 2)))[xa, xb, y] += 1
        if generic:
            self.generic[ctx[0], xa, xb, y] += 1


class Router:
    def __init__(self, arm, env, rng):
        self.arm, self.rng = arm, rng
        self.L, self.n_ops = env["labels"], len(env["ops"])
        self.comp = Composer(self.n_ops)
        self.ucb_n, self.ucb_s, self.ctx_n = {}, {}, {}
        # interaction arm: message-level evidence (how a received belief
        # relates to the revealed answer) per (label, cell), and coalition
        # evidence per (op, cell pair): accuracy of that pair's own table.
        self.rel_sum = np.zeros((self.L, N))
        self.rel_n = np.zeros((self.L, N))
        self.pair_hit = {}                            # per question: (op,a,b) -> N x N
        self.pair_n = {}
        self.lab_sum = np.zeros((self.L, N))         # coalition outcome credited to
        self.lab_n = np.zeros((self.L, N))           # each member for its label
        self.op_hit = np.zeros(self.n_ops)
        self.op_n = np.zeros(self.n_ops)
        self.t = 0
        self.central = {}

    # -- selection -------------------------------------------------
    def _ucb(self, key, options, greedy):
        n = self.ctx_n.get(key[:-1] if self.arm == "independent" else key, 0)
        best, bv = [], -1e9
        for o in options:
            k = key + (o,)
            cnt = self.ucb_n.get(k, 0)
            mean = self.ucb_s.get(k, 0.0) / cnt if cnt else 0.5
            v = mean if greedy else mean + math.sqrt(2 * math.log(n + 1) / (cnt + 1))
            if v > bv + 1e-12:
                best, bv = [o], v
            elif abs(v - bv) <= 1e-12:
                best.append(o)
        return best[int(self.rng.integers(len(best)))]

    def _value(self, op, a, b, greedy):
        rel = self.rel_sum / (self.rel_n + 5.0)          # shrunk mean of x*y
        base = self.op_hit[op] / max(1.0, self.op_n[op])
        key = (op, a, b)
        ph = self.pair_hit.get(key, np.zeros((N, N)))
        pn = self.pair_n.get(key, np.zeros((N, N)))
        pair = np.where(pn >= 4, ph / np.maximum(pn, 1) - base, 0.0)
        lab = self.lab_sum / (self.lab_n + 5.0)
        # coalition -> member transfer: a pair found useful for one question
        # marks each member as relevant to its label in every other question
        # (the step combinatorial lacks; needed when single messages carry
        # no signal, e.g. pure XOR).
        trans = np.zeros((2, N))
        for k2, hit in self.pair_hit.items():
            n2 = self.pair_n[k2]
            if k2[1] not in (a, b) and k2[2] not in (a, b):
                continue
            b2 = self.op_hit[k2[0]] / max(1.0, self.op_n[k2[0]])
            ex = np.where(n2 >= 6, hit / np.maximum(n2, 1) - b2, 0.0)
            for slot, lab_ in ((0, a), (1, b)):
                if k2[1] == lab_:
                    trans[slot] = np.maximum(trans[slot], ex.max(1))
                if k2[2] == lab_:
                    trans[slot] = np.maximum(trans[slot], ex.max(0))
        V = (np.abs(rel[a]) + lab[a] + trans[0])[:, None]             + (np.abs(rel[b]) + lab[b] + trans[1])[None, :] + pair
        if not greedy:
            lt = math.log(self.t + 2)
            V = V + 0.3 * (np.sqrt(lt / (self.rel_n[a] + 1))[:, None]
                           + np.sqrt(lt / (self.rel_n[b] + 1))[None, :])                   + 0.3 * np.sqrt(lt / (pn + 1))
        np.fill_diagonal(V, -1e9)
        return V

    def trusted(self, op, a, b, i, j):
        """Feed the transferable table only from pairs the arm trusts."""
        if self.arm != "interaction":
            return True
        # trusted = this coalition has itself shown value on this question
        key = (op, a, b)
        n2 = self.pair_n.get(key, np.zeros((N, N)))[i, j]
        if n2 < 6:
            return False
        base = self.op_hit[op] / max(1.0, self.op_n[op])
        return self.pair_hit[key][i, j] / n2 - base > 0.1

    def choose(self, ctx, holders, greedy=False):
        op, a, b = ctx
        if self.arm == "fixed":
            return holders[a], holders[b]
        if self.arm == "random":
            return PAIRS[int(self.rng.integers(len(PAIRS)))]
        if self.arm == "independent":
            i = self._ucb((ctx, 0), range(N), greedy)
            j = self._ucb((ctx, 1), [c for c in range(N) if c != i], greedy)
            return i, j
        if self.arm == "combinatorial":
            return self._ucb((ctx,), PAIRS, greedy)
        if self.arm == "interaction":
            if not greedy and self.rng.random() < 0.05:   # bounded joint exploration
                return PAIRS[int(self.rng.integers(len(PAIRS)))]
            V = self._value(op, a, b, greedy)
            flat = np.flatnonzero(V >= V.max() - 1e-12)
            k = flat[int(self.rng.integers(len(flat)))]
            return int(k // N), int(k % N)
        raise ValueError(self.arm)

    # -- one question ----------------------------------------------
    def step(self, ctx, beliefs, y, holders, learn=True, greedy=False):
        op = ctx[0]
        xb = (beliefs > 0.5).astype(int)
        if self.arm == "central":
            return self._central(ctx, xb, y, learn), None
        i, j = self.choose(ctx, holders, greedy)
        ans = self.comp.answer(ctx, i, j, xb[i], xb[j], self.rng)
        r = int(ans == y)
        if learn:
            self.comp.learn(ctx, i, j, xb[i], xb[j], y,
                            generic=self.arm in ("fixed",) or self.trusted(op, ctx[1], ctx[2], i, j))
            self._update(ctx, i, j, r, xb, y)
        return r, (i, j)

    def _central(self, ctx, xb, y, learn):
        """Strong central control: receives all six beliefs every question,
        so it scores all 30 coalitions counterfactually at no exploration
        cost. Question-conditioned relational attention: once a question
        has 50 observations it answers with its best coalition; on a new
        question it attends, per label, to the cell whose coalitions scored
        best on other questions sharing that label, and answers with a
        generic table fed by each question's best coalition."""
        op, a, b = ctx
        if not hasattr(self, "cgen"):
            self.cgen = np.ones((self.n_ops, 2, 2, 2))
        st = self.central.setdefault(ctx, {"acc": np.zeros(len(PAIRS)), "n": 0,
                                           "tab": np.ones((len(PAIRS), 2, 2, 2))})
        pick = lambda c: int(self.rng.integers(2)) if c[0] == c[1] else int(c[1] > c[0])
        preds = [pick(st["tab"][k, xb[i], xb[j]]) for k, (i, j) in enumerate(PAIRS)]
        if st["n"] >= 50:
            best = np.flatnonzero(st["acc"] >= st["acc"].max() - 1e-12)
            kb = best[int(self.rng.integers(len(best)))]
            ans = preds[kb]
        else:
            score = np.zeros((2, N))
            for c2, s2 in self.central.items():
                if c2 == ctx or s2["n"] < 50:
                    continue
                M = np.full((N, N), -1.0)
                for k, (i, j) in enumerate(PAIRS):
                    M[i, j] = s2["acc"][k] / s2["n"]
                for slot, lab in ((0, a), (1, b)):
                    if c2[1] == lab:
                        score[slot] = np.maximum(score[slot], M.max(1))
                    if c2[2] == lab:
                        score[slot] = np.maximum(score[slot], M.max(0))
            i = int(np.argmax(score[0]))
            sc = score[1].copy(); sc[i] = -9
            j = int(np.argmax(sc))
            kb = PAIRS.index((i, j))
            ans = pick(self.cgen[op, xb[i], xb[j]])
        if learn:
            for k, (i, j) in enumerate(PAIRS):
                st["acc"][k] += (preds[k] == y)
                st["tab"][k, xb[i], xb[j], y] += 1
            st["n"] += 1
            if st["n"] >= 50:
                kb2 = int(np.argmax(st["acc"]))
                i, j = PAIRS[kb2]
                self.cgen[op, xb[i], xb[j], y] += 1
        return int(ans == y)

    def _update(self, ctx, i, j, r, xb, y):
        self.t += 1
        op, a, b = ctx
        if self.arm == "independent":
            self.ctx_n[(ctx,)] = self.ctx_n.get((ctx,), 0) + 1
            for key in ((ctx, 0, i), (ctx, 1, j)):
                self.ucb_n[key] = self.ucb_n.get(key, 0) + 1
                self.ucb_s[key] = self.ucb_s.get(key, 0.0) + r
        elif self.arm == "combinatorial":
            self.ctx_n[(ctx,)] = self.ctx_n.get((ctx,), 0) + 1
            key = (ctx, (i, j))
            self.ucb_n[key] = self.ucb_n.get(key, 0) + 1
            self.ucb_s[key] = self.ucb_s.get(key, 0.0) + r
        elif self.arm == "interaction":
            sy = 2 * y - 1
            for lab, c in ((a, i), (b, j)):
                self.rel_sum[lab, c] += (2 * xb[c] - 1) * sy
                self.rel_n[lab, c] += 1
            key = (op, a, b)
            self.pair_hit.setdefault(key, np.zeros((N, N)))[i, j] += r
            self.pair_n.setdefault(key, np.zeros((N, N)))[i, j] += 1
            base = self.op_hit[op] / max(1.0, self.op_n[op])
            for lab, c in ((a, i), (b, j)):
                self.lab_sum[lab, c] += r - base
                self.lab_n[lab, c] += 1
            self.op_hit[op] += r
            self.op_n[op] += 1

def make_cells(seed):
    rng = np.random.default_rng(seed)
    cells = [Cell(rng) for _ in range(N)]
    f = rng.integers(0, 2, (2000, N))
    for i, c in enumerate(cells):
        c.fit(c.state(f[:, i], rng), f[:, i])
    return cells, rng


def beliefs_for(cells, obs, f, rng):
    return np.stack([cells[j].belief(cells[j].state(f[:, obs[j]], rng)) for j in range(N)], 1)


def contexts(env, pairs, n, rng):
    ops = env["ops"]
    out = []
    for _ in range(n):
        a, b = pairs[int(rng.integers(len(pairs)))]
        if rng.random() < 0.5:
            a, b = b, a
        out.append((int(rng.integers(len(ops))), a, b))
    return out


def first_reach(arm_c, fix_c, frac):
    k = np.ones(WINDOW) / WINDOW
    ra = np.convolve(arm_c, k, "valid")
    rf = np.convolve(fix_c, k, "valid")
    hit = np.flatnonzero(ra >= frac * rf)
    return int(hit[0] + WINDOW) if len(hit) else None


def run(env_name, seed):
    env = ENVS[env_name]
    cells, rng = make_cells(seed)
    obs = list(rng.permutation(env["obs"]))
    label_pairs = list(itertools.combinations(range(env["labels"]), 2))
    order = rng.permutation(len(label_pairs))
    held = [label_pairs[k] for k in order[:5]]
    trained = [label_pairs[k] for k in order[5:]]

    def holders_of(obs):
        h = {}
        for j, fct in enumerate(obs):
            h.setdefault(fct, j)                 # duplicated factor: first holder
        return h

    def data(n, pairs, obs):
        f = rng.integers(0, 2, (n, N))
        B = beliefs_for(cells, obs, f, rng)
        C = contexts(env, pairs, n, rng)
        y = [target(env["ops"][c[0]], f[t, c[1]], f[t, c[2]]) for t, c in enumerate(C)]
        return C, B, y

    tr, te_in, te_out = data(T_TRAIN, trained, obs), data(T_TEST, trained, obs), data(T_TEST, held, obs)
    obs2 = list(rng.permutation(env["obs"]))
    while obs2 == obs:
        obs2 = list(rng.permutation(env["obs"]))
    ad = data(T_ADAPT, trained, obs2)
    h1, h2 = holders_of(obs), holders_of(obs2)
    dup = [j for j, fct in enumerate(obs) if obs.count(fct) > 1]
    res = {}
    curves = {}
    for arm in ARMS:
        R = Router(arm, env, np.random.default_rng(seed * 31 + ARMS.index(arm)))
        corr, both_dup, need_one = [], 0, 0
        for c, b, y in zip(*tr):
            r, pick = R.step(c, b, y, h1)
            corr.append(r)
            if dup and pick is not None and (c[1] == obs[dup[0]] or c[2] == obs[dup[0]]):
                need_one += 1
                both_dup += int(set(pick) == set(dup))
        frozen = lambda d: float(np.mean([R.step(c, b, y, h1, learn=False, greedy=True)[0]
                                          for c, b, y in zip(*d)]))
        acc_in, acc_out = frozen(te_in), frozen(te_out)
        adapt = [R.step(c, b, y, h2)[0] for c, b, y in zip(*ad)]
        curves[arm] = (np.array(corr), np.array(adapt))
        res[arm] = {"train_acc": float(np.mean(corr)), "last1000": float(np.mean(corr[-1000:])),
                    "frozen_trained": acc_in, "frozen_heldout": acc_out,
                    "adapt_last1000": float(np.mean(adapt[-1000:])),
                    "messages": MESSAGES[arm], "routing_ops": ROUTING_OPS[arm]}
        if dup:
            res[arm]["dup_both_rate"] = both_dup / max(1, need_one)
    fx_tr, fx_ad = curves["fixed"]
    for arm in ARMS:
        a_tr, a_ad = curves[arm]
        res[arm]["regret"] = float((fx_tr - a_tr).sum())
        res[arm]["reach95"] = first_reach(a_tr, fx_tr, 0.95)
        res[arm]["recover90"] = first_reach(a_ad, fx_ad, 0.90)
    return res


def boot(d, n=4000):
    rng = np.random.default_rng(0)
    d = np.asarray(d, float)
    ms = np.sort([rng.choice(d, len(d)).mean() for _ in range(n)])
    return [float(d.mean()), float(ms[int(.025 * n)]), float(ms[int(.975 * n)])]


def summarize(runs):
    out = {}
    for env, rs in runs.items():
        e = {}
        for arm in ARMS:
            g = lambda k: [r[arm][k] for r in rs]
            reach = g("reach95")
            rec = g("recover90")
            e[arm] = {k: float(np.mean(g(k))) for k in
                      ("train_acc", "last1000", "frozen_trained", "frozen_heldout",
                       "adapt_last1000", "regret")}
            e[arm]["reach95_reached"] = sum(x is not None for x in reach)
            e[arm]["reach95_median"] = (float(np.median([x for x in reach if x is not None]))
                                        if any(x is not None for x in reach) else None)
            e[arm]["recover90_reached"] = sum(x is not None for x in rec)
            e[arm]["recover90_median"] = (float(np.median([x for x in rec if x is not None]))
                                          if any(x is not None for x in rec) else None)
            if "dup_both_rate" in rs[0][arm]:
                e[arm]["dup_both_rate"] = float(np.mean(g("dup_both_rate")))
        d = lambda a, b, k: boot(np.subtract([r[a][k] for r in rs], [r[b][k] for r in rs]))
        e["interaction_minus_independent_heldout"] = d("interaction", "independent", "frozen_heldout")
        e["interaction_minus_combinatorial_heldout"] = d("interaction", "combinatorial", "frozen_heldout")
        e["interaction_minus_fixed_heldout"] = d("interaction", "fixed", "frozen_heldout")
        e["interaction_minus_independent_regret"] = d("interaction", "independent", "regret")
        e["interaction_minus_combinatorial_regret"] = d("interaction", "combinatorial", "regret")
        e["interaction_minus_independent_last1000"] = d("interaction", "independent", "last1000")
        e["central_minus_interaction_frozen_trained"] = d("central", "interaction", "frozen_trained")
        out[env] = e
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="4000-4009")
    ap.add_argument("--envs", default="compose,xor_only,null,redundant")
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    runs = {}
    for env in o.envs.split(","):
        runs[env] = [run(env, s) for s in range(lo, hi + 1)]
        print(env, "done", flush=True)
    summ = summarize(runs)
    print(json.dumps(summ, indent=1))
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": "H2", "summary": summ, "runs": runs}, indent=1),
                               encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
