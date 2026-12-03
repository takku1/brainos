"""H3.1 decentralized coordination fixture (doc 138). Research fixture (numpy).

Final oscillation test. H3 showed a globally informed earliest-deadline gang
scheduler beats binding-level oscillators. Here no arm except the idealized
reference G0 has free global knowledge.

World (shared by all arms, pre-drawn per seed): N cells, each holding a
binary factor that flips with hazard h. Activities arrive asynchronously and
need two stage-1 cells (c0, c1) and then one stage-2 cell. With probability
`reassign` the stage-2 cell differs from the one announced at arrival
(changing dependency). Inputs become ready after random delays. Cells fail
temporarily (cannot send or receive). Every message, data or control, takes
L ticks and shares one channel budget B per tick (data first, control queued);
a cell sends at most one data message per tick. Answers are scored against
the world at the tick the last sample is delivered, so poorly aligned or
slow sampling is penalized. Utility = correct before the deadline.

Information: every cell knows its own bindings, deadlines and readiness.
Partner state is known only through messages. Data messages for an activity
can be overheard by that activity's other cells (shared medium); only the
oscillator arms use this. Stage-1 completion is announced by the activity's
aggregator to the stage-2 cell (all arms) and, where an arm needs it, to the
stage-1 cells (charged).

Arms:
  G0  idealized global EDF gang scheduler: free, instant knowledge (reference)
  G   global EDF gang scheduler that pays: readiness reports and completion
      notices to the centre, one command per scheduled send, all delayed L
  B   local earliest-deadline: each cell sends missing inputs as soon as ready
  D   local event-driven FIFO
  C   reservation: READY to partner; the lower-id cell proposes a tick its own
      calendar has free; the partner books it or counter-proposes; retry on
      timeout
  E   pulse-coupled binding oscillators: each stage-1 binding fires each
      period until notified of completion; an overheard partner pulse pulls
      the phase toward the partner's current phase; one cell's bindings repel
  F   hybrid: local earliest-deadline scheduling, stage-1 sends allowed only
      while the binding's phase is within one tick of firing; same coupling

Engineering fixes before any comparison (smoke seed 1): C recorded the
receiver instead of the sender as ready (deadlock, 49% starved in null);
hazard 0.04 -> 0.015 (at 0.04 every arm sat near 0.6 accuracy).

Run: py demo/decentral_coordination_fixture.py [--seeds 8000-8009] [--grid] [--out F]
"""
import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

T_SIM = 3000
TAU = 2 * math.pi
ENVS = {
    "base": dict(N=32, rate=1.2, hazard=0.015, delay_p=0.35, dl=(15, 40), budget=12, hubs=4, hub_w=3.0,
                 L=2, fail=0.002, down=30, reassign=0.3, disjoint=False),
    "large": dict(N=64, rate=2.4, hazard=0.015, delay_p=0.35, dl=(15, 40), budget=24, hubs=8, hub_w=3.0,
                  L=2, fail=0.002, down=30, reassign=0.3, disjoint=False),
    "null": dict(N=32, rate=0.5, hazard=0.0, delay_p=0.35, dl=(15, 40), budget=999, hubs=0, hub_w=1.0,
                 L=2, fail=0.0, down=30, reassign=0.0, disjoint=True),
}
GRID = {"G0": [{}], "G": [{}], "B": [{}], "D": [{}], "C": [{}],
        "E": [{"P": p, "K": k, "Kr": kr} for p in (3, 4, 6) for k in (0.3, 0.6, 1.0) for kr in (0.0, 0.4)],
        "F": [{"P": p, "K": k, "Kr": kr} for p in (3, 4, 6) for k in (0.3, 0.6, 1.0) for kr in (0.0, 0.4)]}
# Best per arm by mean utility over base + large, engineering seeds 8000-8009
# (results/decentral-h31/grid-eng.json); frozen before the 8100 series.
SELECTED = {"E": {"P": 4, "K": 0.3, "Kr": 0.4}, "F": {"P": 3, "K": 0.3, "Kr": 0.4}}


def world(env, seed):
    rng = np.random.default_rng(seed)
    N = env["N"]
    vals = (rng.integers(0, 2, N)[None, :] + np.cumsum(rng.random((T_SIM, N)) < env["hazard"], 0)) % 2
    down = np.zeros((T_SIM, N), bool)
    for c in range(N):
        t = 0
        while t < T_SIM:
            if rng.random() < env["fail"]:
                down[t:t + env["down"], c] = True
                t += env["down"]
            t += 1
    w = np.ones(N); w[:env["hubs"]] = env["hub_w"]; w /= w.sum()
    acts, recent = [], []
    for t in range(T_SIM):
        for _ in range(rng.poisson(env["rate"])):
            if env["disjoint"]:
                busy = {c for (t0, cs) in recent if t - t0 < 20 for c in cs}
                free = [c for c in range(N) if c not in busy]
                pool = free if len(free) >= 4 else list(range(N))
                cells = [int(x) for x in rng.choice(pool, 3, replace=False)]
            else:
                cells = [int(x) for x in rng.choice(N, 3, replace=False, p=w)]
            c2 = cells[2]
            if rng.random() < env["reassign"]:
                c2 = int(rng.choice([c for c in range(N) if c not in cells]))
            recent.append((t, cells))
            acts.append({"id": len(acts), "t": t, "c": cells, "c2": c2, "dl": t + int(rng.integers(*env["dl"])),
                         "d": [int(x) - 1 for x in rng.geometric(env["delay_p"], 3)]})
    return vals, down, acts


class Sim:
    def __init__(self, env, vals, down, acts, arm, prm, seed):
        self.env, self.vals, self.dn, self.arm, self.prm = env, vals, down, arm, prm
        self.rng = np.random.default_rng(seed)
        self.N, self.B, self.L = env["N"], env["budget"], env["L"]
        self.by_t = {}
        for a in acts:
            self.by_t.setdefault(a["t"], []).append(a)
        self.n = len(acts)
        self.active, self.inbox, self.outbox = [], {}, []
        self.S = dict(done=0, correct=0, late=0, starved=0, data=0, ctrl=0, blocked=0, ops=0,
                      lat=[], stale=[])
        self.cal = [dict() for _ in range(self.N)]          # C: cell -> {tick: act id}
        self.cbook = {}                                     # G: tick -> set(cells)
        self.omega = TAU / prm.get("P", 4)

    # -- messaging -------------------------------------------------------
    def ctrl(self, kind, dst, **kw):
        self.outbox.append((kind, dst, kw))

    def flush_ctrl(self, t, room):
        sent = self.outbox[:max(0, room)]
        self.outbox = self.outbox[max(0, room):]
        for kind, dst, kw in sent:
            self.S["ctrl"] += 1
            self.inbox.setdefault(t + self.L, []).append((kind, dst, kw))

    # -- helpers ---------------------------------------------------------
    def up(self, c, t):
        return not self.dn[t, c]

    def need(self, st):
        return [st["c"][0], st["c"][1]] if st["stage"] == 1 else [st["c2"]]

    def ready(self, st, c, t):
        if st["stage"] == 1:
            return st["rdy"][c] <= t
        return st["rdy2"] is not None and st["rdy2"] <= t

    def run(self):
        for t in range(T_SIM):
            self.tick(t)
        S, n = self.S, self.n
        return {"utility": S["correct"] / n, "deadline_success": S["done"] / n,
                "accuracy_when_done": S["correct"] / max(1, S["done"]),
                "latency": float(np.mean(S["lat"])) if S["lat"] else None,
                "staleness": float(np.mean(S["stale"])) if S["stale"] else None,
                "data_per_activity": S["data"] / n, "ctrl_per_activity": S["ctrl"] / n,
                "msgs_per_activity": (S["data"] + S["ctrl"]) / n, "blocked_per_activity": S["blocked"] / n,
                "starved": S["starved"] / n, "ops_per_tick": S["ops"] / T_SIM, "n": n}

    def tick(self, t):
        L = self.L
        for a in self.by_t.get(t, []):
            st = dict(a, stage=1, rdy={a["c"][0]: t + a["d"][0], a["c"][1]: t + a["d"][1]}, rdy2=None,
                      samp={}, s1=None, sent=0, done1_known=set(),
                      psi={a["c"][0]: self.rng.uniform(0, TAU), a["c"][1]: self.rng.uniform(0, TAU)},
                      pend=None, ready_sent=set(), partner_ready=set(), booked=None, rep=set(), notified=False)
            self.active.append(st)
            if self.arm == "G0":
                pass
        keep = []
        for st in self.active:
            if t > st["dl"]:
                self.S["late"] += 1
                self.S["starved"] += int(st["sent"] == 0)
                for c in range(self.N):
                    self.cal[c] = {k: v for k, v in self.cal[c].items() if v != st["id"]}
            else:
                keep.append(st)
        self.active = keep
        byid = {st["id"]: st for st in self.active}
        # deliveries
        for kind, dst, kw in self.inbox.pop(t, []):
            st = byid.get(kw.get("a"))
            if kind == "data":
                if st is not None and kw["stage"] == st["stage"]:
                    st["samp"][kw["c"]] = (kw["ts"], kw["v"])
                continue
            if st is None or (dst is not None and not self.up(dst, t)):
                continue
            self.on_ctrl(kind, dst, st, kw, t)
        # data decisions
        req = self.decide(t)
        used, sends = set(), []
        for c, st in req:
            if c in used or len(sends) >= self.B or not self.up(c, t):
                self.S["blocked"] += 1
                continue
            used.add(c); sends.append((c, st))
        for c, st in sends:
            st["sent"] += 1; self.S["data"] += 1
            self.inbox.setdefault(t + L, []).append(
                ("data", None, {"a": st["id"], "c": c, "ts": t, "v": int(self.vals[t, c]), "stage": st["stage"]}))
            if self.arm in ("E", "F") and st["stage"] == 1:        # overheard pulse
                other = st["c"][1] if c == st["c"][0] else st["c"][0]
                self.inbox.setdefault(t + L, []).append(("pulse", other, {"a": st["id"], "c": c}))
        self.flush_ctrl(t, self.B - len(sends))
        # progress (aggregator)
        keep = []
        for st in self.active:
            c0, c1 = st["c"][0], st["c"][1]
            if st["stage"] == 1 and c0 in st["samp"] and c1 in st["samp"]:
                st["inter"] = st["samp"][c0][1] ^ st["samp"][c1][1]
                st["s1"] = min(st["samp"][c0][0], st["samp"][c1][0])
                st["stage"], st["samp"] = 2, {}
                self.ctrl("done1", st["c2"], a=st["id"])
                if self.arm in ("C", "E", "F"):
                    self.ctrl("done1", c0, a=st["id"]); self.ctrl("done1", c1, a=st["id"])
                if self.arm == "G":
                    self.ctrl("cdone", None, a=st["id"])
            elif st["stage"] == 2 and st["c2"] in st["samp"] and st["samp"][st["c2"]][0] >= st["rdy2"]:
                ans = st["inter"] ^ st["samp"][st["c2"]][1]
                tgt = int(self.vals[t, c0] ^ self.vals[t, c1] ^ self.vals[t, st["c2"]])
                self.S["done"] += 1; self.S["correct"] += int(ans == tgt)
                self.S["lat"].append(t - st["t"]); self.S["stale"].append(t - st["s1"])
                continue
            keep.append(st)
        self.active = keep

    # -- control handling --------------------------------------------------
    def on_ctrl(self, kind, dst, st, kw, t):
        L = self.L
        if kind == "done1":
            if dst == st["c2"]:
                st["rdy2"] = t + st["d"][2]
                if self.arm == "G":
                    st["rep"].discard(("r2",))
            else:
                st["done1_known"].add(dst)
                self.cal[dst] = {k: v for k, v in self.cal[dst].items() if v != st["id"]}
            return
        if kind == "ready":                                   # C: partner is ready
            sender = st["c"][1] if dst == st["c"][0] else st["c"][0]
            st["partner_ready"].add(sender)
            self.try_propose(st, dst, t)
        elif kind == "propose":
            tk = kw["tick"]
            if tk > t and tk not in self.cal[dst]:
                self.cal[dst][tk] = st["id"]
            else:
                tk2 = max(tk, t + L + 1)
                while tk2 in self.cal[dst]:
                    tk2 += 1
                self.cal[dst][tk2] = st["id"]
                self.ctrl("counter", kw["frm"], a=st["id"], tick=tk2, frm=dst)
        elif kind == "counter":
            old = st["booked"]
            if old is not None:
                self.cal[dst].pop(old, None)
            tk = kw["tick"]
            if tk not in self.cal[dst] and kw.get("round", 0) < 3:
                self.cal[dst][tk] = st["id"]; st["booked"] = tk
            else:
                st["booked"] = None
                self.try_propose(st, dst, t, force=True)
        elif kind == "pulse":                                  # E/F: overheard partner pulse
            if dst in st["psi"]:
                target = (self.L * self.omega) % TAU
                st["psi"][dst] += self.prm["K"] * math.sin(target - st["psi"][dst])

    def try_propose(self, st, c, t, force=False):
        c0, c1 = st["c"][0], st["c"][1]
        leader = min(c0, c1)
        if c != leader or st["stage"] != 1 or not self.ready(st, c, t):
            return
        if st["booked"] is not None and not force:
            return
        partner = c1 if c == c0 else c0
        if partner not in st["partner_ready"] and not force:
            return
        tk = t + self.L + 1
        while tk in self.cal[c]:
            tk += 1
        self.cal[c][tk] = st["id"]; st["booked"] = tk
        self.S["ops"] += 1
        self.ctrl("propose", partner, a=st["id"], tick=tk, frm=c)

    # -- arm policies --------------------------------------------------------
    def eligible(self, c, t, missing_only=True):
        out = []
        for st in self.active:
            if c in self.need(st) and self.ready(st, c, t) and (not missing_only or not st.get(("sent", st["stage"], c))):
                out.append(st)
        return out

    def mark(self, req):
        for c, st in req:
            st[("sent", st["stage"], c)] = True
        return req

    def decide(self, t):
        arm, N, L = self.arm, self.N, self.L
        req = []
        if arm in ("B", "D"):
            for c in range(N):
                el = self.eligible(c, t)
                if el:
                    key = (lambda s: s["dl"]) if arm == "B" else (lambda s: (s["rdy"].get(c, s["rdy2"] or 0), s["id"]))
                    req.append((c, min(el, key=key)))
            return self.mark([r for r in req if self.up(r[0], t)])
        if arm == "C":
            for st in self.active:                              # readiness announcements and retries
                if st["stage"] != 1:
                    continue
                for c in (st["c"][0], st["c"][1]):
                    if self.ready(st, c, t) and c not in st["ready_sent"] and self.up(c, t):
                        st["ready_sent"].add(c)
                        partner = st["c"][1] if c == st["c"][0] else st["c"][0]
                        self.ctrl("ready", partner, a=st["id"])
                        self.try_propose(st, c, t)
                leader = min(st["c"][0], st["c"][1])
                if st["booked"] is not None and t > st["booked"] + 2 * L + 2 and leader not in st["done1_known"]:
                    st["ready_sent"] = set(); st["partner_ready"] = set(); st["booked"] = None
            for c in range(N):
                aid = self.cal[c].get(t)
                st = next((s for s in self.active if s["id"] == aid and s["stage"] == 1), None) if aid is not None else None
                if st is not None:
                    req.append((c, st))
                    continue
                el = [s for s in self.eligible(c, t) if s["stage"] == 2]
                if el:
                    req.append((c, min(el, key=lambda s: s["dl"])))
            return self.mark(req)
        if arm in ("E", "F"):
            K, Kr = self.prm["K"], self.prm["Kr"]
            fires = {}
            binds = {}
            for st in self.active:
                if st["stage"] == 1:
                    for c in st["psi"]:
                        binds.setdefault(c, []).append(st)
            for c, sts in binds.items():
                for st in sts:
                    rivals = [s2["psi"][c] for s2 in sts if s2 is not st]
                    rep = np.mean([math.sin(p - st["psi"][c]) for p in rivals]) if rivals else 0.0
                    self.S["ops"] += 1 + len(rivals)
                    p = st["psi"][c] + self.omega - Kr * rep
                    gate = math.cos(p) >= math.cos(self.omega / 2) if arm == "F" else p >= TAU
                    st["psi"][c] = p % TAU
                    if gate and self.ready(st, c, t) and c not in st["done1_known"]:
                        fires.setdefault(c, []).append(st)
            for c in range(N):
                cand = fires.get(c, [])
                if arm == "F":
                    cand = cand + [s for s in self.eligible(c, t) if s["stage"] == 2]
                    if cand:
                        req.append((c, min(cand, key=lambda s: s["dl"])))
                else:
                    if cand:
                        req.append((c, min(cand, key=lambda s: s["dl"])))
                    else:
                        el = [s for s in self.eligible(c, t) if s["stage"] == 2]
                        if el:
                            req.append((c, min(el, key=lambda s: s["dl"])))
            for c, st in req:
                if st["stage"] == 2:
                    st[("sent", 2, c)] = True
            return req
        if arm == "G0":
            used, n = set(), 0
            for st in sorted(self.active, key=lambda s: s["dl"]):
                if st.get("pend") is not None and st["pend"] >= t:
                    continue
                cs = self.need(st)
                self.S["ops"] += len(cs)
                if (all(self.ready(st, c, t) and self.up(c, t) for c in cs) and not used & set(cs)
                        and n + len(cs) <= self.B):
                    req += [(c, st) for c in cs]
                    used |= set(cs); n += len(cs)
                    st["pend"] = t + L
            return req
        if arm == "G":
            # cells report readiness to the centre (one message per readiness event)
            for st in self.active:
                for c in self.need(st):
                    key = ("r", st["stage"], c)
                    if self.ready(st, c, t) and key not in st["rep"] and self.up(c, t):
                        st["rep"].add(key)
                        self.ctrl("report", None, a=st["id"], key=key)
            # commands that arrive now execute now
            for c, st in self.cbook.pop(t, []):
                req.append((c, st))
            return req
        raise ValueError(arm)


class GSim(Sim):
    """Centre for arm G: its view is built only from delivered reports."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.known = {}      # act id -> set of (stage, cell) reported ready
        self.cdone = set()
        self.busy = {}       # tick -> set(cells) booked

    def on_ctrl(self, kind, dst, st, kw, t):
        if kind == "report":
            self.known.setdefault(st["id"], set()).add(kw["key"][1:])
            return
        if kind == "cdone":
            self.cdone.add(st["id"])
            return
        if kind == "cmd":
            self.cbook.setdefault(t, []).append((dst, st))
            return
        super().on_ctrl(kind, dst, st, kw, t)

    def tick(self, t):
        L = self.L
        n = 0
        ex = t + L
        used = set(self.busy.get(ex, set()))
        for st in sorted(self.active, key=lambda s: s["dl"]):
            if st.get("pend") is not None and st["pend"] >= t:
                continue
            stg = 2 if st["id"] in self.cdone else 1
            cs = [st["c"][0], st["c"][1]] if stg == 1 else [st["c2"]]
            self.S["ops"] += len(cs)
            if stg != st["stage"]:
                continue
            kn = self.known.get(st["id"], set())
            if all((stg, c) in kn for c in cs) and not used & set(cs) and n + len(cs) <= self.B:
                for c in cs:
                    self.ctrl("cmd", c, a=st["id"])
                used |= set(cs); n += len(cs)
                st["pend"] = ex + L + 1
        self.busy[ex] = used
        super().tick(t)


def simulate(env, vals, down, acts, arm, prm, seed):
    cls = GSim if arm == "G" else Sim
    return cls(env, vals, down, acts, arm, prm, seed).run()


def run(args):
    env_name, seed, grid = args
    env = ENVS[env_name]
    vals, down, acts = world(env, seed)
    out = {}
    for arm, prms in GRID.items():
        for prm in (prms if grid else [SELECTED.get(arm, prms[0])]):
            key = arm + ("" if not prm else "|" + ",".join(f"{k}={v}" for k, v in prm.items()))
            out[key] = simulate(env, vals, down, acts, arm, prm, seed * 59 + len(key))
    return env_name, seed, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="8000-8009")
    ap.add_argument("--envs", default="base,large,null")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out")
    o = ap.parse_args(argv)
    lo, hi = (int(v) for v in o.seeds.split("-"))
    jobs = [(e, s, o.grid) for e in o.envs.split(",") for s in range(lo, hi + 1)]
    with ProcessPoolExecutor(o.workers) as ex:
        rows = list(ex.map(run, jobs))
    runs = {}
    for e, s, r in rows:
        runs.setdefault(e, {})[str(s)] = r
    if o.out:
        Path(o.out).parent.mkdir(parents=True, exist_ok=True)
        Path(o.out).write_text(json.dumps({"protocol": "docs/current/138-distributed-compositional-integration.md",
                                           "experiment": "H3.1", "seeds": o.seeds, "grid": o.grid,
                                           "selected": SELECTED, "runs": runs}, indent=1), encoding="utf-8")
    print("done", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
