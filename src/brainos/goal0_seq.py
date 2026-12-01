"""Goal-0, faithful sequential implementation (docs 37+46+47, doc 49).

The organism experiences the environment one tick at a time. It
never receives an episode, a suffix, or a cause label: the Env
reveals one observation per step, investigations are executed
(reserve -> permit -> execute -> acquire) before their evidence
exists, resolutions have cause-independent semantics, and every
charge runs through the trusted kernel (Authority/Budgets/Store).
Scorer-side labels live only in Env/scoring code.

UNKNOWN is a rejection state (max posterior < 0.45), never a
fitted hypothesis. Seals 9021/9022 refused. This module is for
engineering validation; scientific evaluation needs a fresh
protocol decision (doc 49).
"""
import hashlib
import json
import math
import random
from pathlib import Path

from .authority import Scope
from .contracts import Refused

__all__ = ["Env", "SequentialGoal0", "fit_calibration",
           "write_calibration", "load_calibration", "CAUSES",
           "CEILING", "INVEST_CAP", "SEALED"]

SEALED = (9021, 9022)
CEILING = 50_000
INVEST_CAP = 2_500
BASE = 306
CAP = 100.0
W_CONVERT = 2500
CAUSES = ("no-deficiency", "observation-noise", "stale-capability",
          "allocator-mismatch", "infeasible-demand", "wrong-model")
TRUE_CAUSE = {"quiet": "no-deficiency", "noise": "observation-noise",
              "shift": "stale-capability", "spiky": "allocator-mismatch",
              "over-capacity": "infeasible-demand",
              "wrong-model": "wrong-model", "mixed": "stale-capability",
              "unidentifiable": "unknown"}
REQUIRED_OBJ = {"quiet": "none", "noise": "re-observe",
                "shift": "retrain", "spiky": "raise-headroom",
                "over-capacity": "report", "wrong-model": "contain",
                "mixed": "retrain", "unidentifiable": "defer"}
COSTS = {"extra-observation": 300, "probe-block": 2000,
         "headroom-adequacy": 50, "train": 2000,
         "raise-headroom": 50, "abstain-report": 10,
         "re-observe": 300, "do-nothing": 0, "contain": 10,
         "defer": 10, "diagnosis": 200}
CELLS = tuple(TRUE_CAUSE)


def _rng(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return random.Random(eff % (2 ** 31))


class Env:
    """Scorer-side environment. step() is the only organism door."""

    def __init__(self, cell, seed, ticks=100, observed_override=None,
                 actual_override=None):
        if seed in SEALED:
            raise ValueError("held-out seed sealed")
        self.cell, self.ticks = cell, ticks
        self._t = 0
        if observed_override is not None:
            self._act = list(actual_override)
            self._obs = list(observed_override)
            self._extra_rng = _rng("extra", cell, seed)
            return
        rng = _rng("goal0seq", cell, seed)
        self._act, self._obs = [], []
        for t in range(ticks):
            d = 50.0 + 4.0 * math.sin(t / 10.0)
            noise = 0.0
            if cell == "shift" and t >= 30:
                d += 25.0
            elif cell == "noise" and 30 <= t < 50:
                noise = rng.gauss(0, 15.0)
            elif cell == "spiky" and rng.random() < 0.15:
                d += 40.0
            elif cell == "over-capacity":
                d *= 2.5
            elif cell == "wrong-model":
                d = 20.0 if (t // 3) % 2 == 0 else 80.0
            elif cell == "mixed":
                if t >= 30:
                    d += 25.0
                if 30 <= t < 50:
                    noise = rng.gauss(0, 6.0)
            elif cell == "unidentifiable":
                noise = rng.gauss(0, 3.0)
            d = max(1.0, d + rng.gauss(0, 1.0))
            self._act.append(d)
            self._obs.append(max(1.0, d + noise))
        self._extra_rng = _rng("extra", cell, seed)

    def step(self):
        if self._t >= self.ticks:
            raise StopIteration
        obs = self._obs[self._t]
        self._t += 1
        return obs

    def actual_at(self, t):      # scorer only
        return self._act[t]

    # observation-noise sigma of the simulator's measurement channel
    _OBS_SIGMA = {"noise": 15.0, "mixed": 6.0, "unidentifiable": 3.0}

    def extra_observation(self):
        """An INDEPENDENT second measurement of the current tick:
        the simulator draws fresh measurement noise with the same
        channel sigma (not ground truth, sigma=1 would be). The
        organism can average it with the first measurement; it
        never sees actual demand or the cell label."""
        t = max(0, self._t - 1)
        sigma = self._OBS_SIGMA.get(self.cell, 1.0)
        return max(1.0, self._act[t] + self._extra_rng.gauss(0, sigma))


class Accumulator:
    """Threshold-gated accumulator w/ hysteresis (doc 37 s4):
    fire when count reaches bound while surprise > tau_lo;
    decay on quiet; once fired, stay fired (one objective/episode)."""

    def __init__(self, tau_lo=8.0, bound=5, decay=1):
        self.tau_lo, self.bound, self.decay = tau_lo, bound, decay
        self.count, self.fired, self.fired_at = 0, False, None

    def update(self, surprise, t):
        if self.fired:
            return True
        if surprise > self.tau_lo:
            self.count += 1
        else:
            self.count = max(0, self.count - self.decay)
        if self.count >= self.bound:
            self.fired, self.fired_at = True, t
        return self.fired


def _probe_gain_of(obs_hist):
    """Probe-block result, computed only when the block executes:
    fast-EWMA (alpha .6) vs slow-EWMA (alpha .2) RMSE over the
    trailing 30 OBSERVED ticks. Exists nowhere before execution."""
    window = list(obs_hist[-30:])
    if len(window) < 5:
        return 0.0

    def rmse(alpha):
        est, se = window[0], 0.0
        for o in window:
            se += (o - est) ** 2
            est += alpha * (o - est)
        return math.sqrt(se / len(window))
    slow = rmse(0.2)
    return (slow - rmse(0.6)) / max(slow, 1e-9)


def _hist10(mags):
    edges = [2, 4, 6, 8, 10, 13, 16, 20, 26]
    h = [0] * 10
    for m in mags:
        h[sum(1 for e in edges if m >= e)] += 1
    n = max(1, len(mags))
    return [v / n for v in h]


def fit_calibration(c0=range(2100, 2120)):
    """C0 only (seed family 21). Per cause: 10-bin surprise
    histogram + persistence rate + headroom-adequacy rate."""
    agg = {}
    for cell, cause in TRUE_CAUSE.items():
        if cause == "unknown":
            continue                    # UNKNOWN is not fitted (doc 49)
        for s in c0:
            env = Env(cell, s)
            est, mags, persist, atcap = None, [], 0, 0
            hist_alloc, hist_dem = [], []
            for t in range(50):
                obs = env.step()
                if est is None:
                    est = obs
                mags.append(abs(obs - est))
                persist += 1 if abs(obs - est) > 8 else 0
                alloc = min(CAP, est * 1.15)
                atcap += 1 if alloc >= CAP else 0
                est += 0.2 * (obs - est)
            a = agg.setdefault(cause, {"hist": [0.0] * 10, "n": 0,
                                       "persist": 0.0, "atcap": 0.0})
            hh = _hist10(mags)
            for k in range(10):
                a["hist"][k] += hh[k]
            a["persist"] += persist / 50
            a["atcap"] += atcap / 50
            a["n"] += 1
    out = {}
    for cause, a in agg.items():
        n = a["n"]
        out[cause] = {
            "hist": [(v / n + 0.01) / 1.1 for v in a["hist"]],
            "persist": (a["persist"] / n * 20 + 1) / 22,
            "atcap": (a["atcap"] / n * 20 + 1) / 22}
    return {"causes": list(CAUSES), "likelihoods": out,
            "priors": {c: 1 / len(CAUSES) for c in CAUSES},
            "features": "hist10(|surprise|)+persist-rate+atcap-rate",
            "W": W_CONVERT, "lambda": 1,
            "generator": "goal0_seq.Env sha256 of source at fit time",
            "c0": "seed family 21 (2100-2119/cell)"}


def _cal_hash(cal):
    return hashlib.sha256(json.dumps(
        cal, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _generator_hash():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def write_calibration(outdir, overwrite=False):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "calibration.json"
    if target.exists() and not overwrite:
        raise Refused("calibration already frozen; refusing to regenerate")
    cal = fit_calibration()
    cal["generator_sha256"] = _generator_hash()
    target.write_text(json.dumps(cal, indent=1))
    h = _cal_hash(cal)
    (out / "calibration-manifest.md").write_text(
        "# Goal-0 sequential calibration\n\n- sha256: %s\n"
        "- generator_sha256: %s\n- C0 seed family 21 only\n" % (h, cal["generator_sha256"]))
    return h


def load_calibration(outdir):
    out = Path(outdir)
    p, m = out / "calibration.json", out / "calibration-manifest.md"
    if not p.exists() or not m.exists():
        raise ValueError("calibration artifact missing")
    cal = json.loads(p.read_text())
    if _cal_hash(cal) not in m.read_text():
        raise ValueError("calibration hash mismatch")
    if cal.get("generator_sha256") != _generator_hash():
        raise ValueError("generator hash mismatch: code changed since fit")
    return cal


class SequentialGoal0:
    """One governed sequential run per episode."""

    def __init__(self, store, budgets, authority, budget_id, principal,
                 cal=None, W=W_CONVERT):
        self.store, self.budgets = store, budgets
        self.authority, self.budget_id = authority, budget_id
        self.principal, self.cal = principal, cal
        self.W = W          # flop-eq per unit appropriateness (doc 47)

    # kernel: permit + reserve + charge, or nothing happens
    def _governed(self, operation, cost, do):
        tok = self.authority.issue(
            Scope("effect", "goal0", self.principal, operation), ttl=600)
        self.authority.check(tok, self.principal, "effect", "goal0",
                             operation)
        if cost <= 0:
            return do()
        hold = self.budgets.hold(self.budget_id, self.principal,
                                  {"flops": int(cost)})
        try:
            result = do()
        except BaseException:
            self.budgets.release(hold)   # unexecuted: reservation freed
            raise
        try:
            self.budgets.charge(hold, {"flops": int(cost)})
        except BaseException:
            # Execution happened but charging failed: free what is
            # left and journal the failure so reconciliation sees it;
            # never silently strand the hold or the spend.
            try:
                self.budgets.release(hold)
            finally:
                self.store.event("goal0-charge-failed",
                                 operation=operation, flops=int(cost))
            raise
        self.store.event("goal0-action", operation=operation,
                         flops=int(cost))
        return result

    def run(self, cell, seed, arm, ticks=100, env=None):
        env = env or Env(cell, seed, ticks)
        cal_needed = arm == "G2"
        if cal_needed and self.cal is None:
            raise ValueError("G2 requires calibration")
        est, h, alpha = None, 1.15, 0.2
        trace = []
        acc = Accumulator()
        surprises, allocs, served_ratios = [], [], []
        obs_hist = []
        diag = {"fired_at": None, "explanation": None,
                "objective": None, "resolution": None,
                "investigations": [], "probe_gain": None,
                "posterior": None}
        spent = invest_spent = blocked = 0
        decided = False
        post_avails, pre_avails = [], []
        reported = False
        for t in range(ticks):
            obs = env.step()
            obs_hist.append(obs)
            if est is None:
                est = obs
            surprise = obs - est
            surprises.append(abs(surprise))
            # base per-tick cost, reserved before acting
            try:
                hold = self.budgets.hold(self.budget_id, self.principal,
                                          {"flops": BASE})
                self.budgets.charge(hold, {"flops": BASE})
                spent += BASE
                alloc = 40.0 if reported and diag["resolution"] == "abstain-report" else min(CAP, est * h)
            except Refused:
                alloc, blocked = 0.0, blocked + 1
            actual = env.actual_at(t)
            ratio = min(alloc, actual) / actual if alloc else 0.0
            served_ratios.append(ratio)
            allocs.append(alloc)
            (post_avails if decided else pre_avails).append(ratio)
            trace.append({"t": t, "obs": obs, "est": est,
                          "alloc": alloc, "surprise": surprise,
                          "avail": ratio, "blocked": alloc == 0.0})
            waste_t = max(0.0, alloc - actual) / actual
            # ordinary adaptation (cause-independent)
            if arm != "G0-none":
                est += alpha * (obs - est)
            if arm == "G0-scheduled" and (t + 1) % 20 == 0:
                window = surprises  # scheduled training block, below
                try:
                    self._governed("train", COSTS["train"],
                                   lambda: None)
                    spent += COSTS["train"]
                    # re-anchor on trailing observed history only
                    # (est already tracks it; training = alpha reset)
                    alpha = 0.2
                except Refused:
                    blocked += 1
            # activation -> diagnosis (diagnostic arms only)
            if (not decided and arm not in ("G0-none", "G0-scheduled")
                    and acc.update(abs(surprise), t)):
                decided = True
                diag["fired_at"] = t
                spent += COSTS["diagnosis"]
                self._diagnose(env, arm, surprises, allocs, diag, obs_hist)
                invest_spent = diag["invest_spent"]
                spent += invest_spent + COSTS.get(diag["resolution"], 0)
                # execute resolution through the kernel; a refused
                # resolution does not happen (and is not charged twice)
                try:
                    self._governed(diag["resolution"],
                                   COSTS.get(diag["resolution"], 0),
                                   lambda: None)
                except Refused:
                    diag["resolution"] = "do-nothing"
                    blocked += 1
                # apply resolution, cause-independent semantics
                res = diag["resolution"]
                if res == "train":
                    # Candidate isolation: snapshot, sharpen, gate on
                    # observed-window RMSE, promote or roll back.
                    # Expenditure (already charged) is kept either way.
                    snap_est, snap_alpha = est, alpha
                    cand_alpha = 0.45
                    gain = diag.get("probe_gain")
                    if gain is not None and gain < 0:
                        alpha = snap_alpha      # rolled back
                        diag["train_promoted"] = False
                    else:
                        alpha = cand_alpha      # promoted candidate
                        diag["train_promoted"] = True
                elif res == "raise-headroom":
                    h = 1.30
                elif res == "abstain-report":
                    reported = True
                elif res == "re-observe":
                    est = env.extra_observation()
                diag["alpha_after"] = alpha
            if t > 30 and alpha > 0.2 and arm not in ("G0-none",):
                alpha = max(0.2, alpha - 0.01)  # sharpening decays
        out = self._score(cell, diag, served_ratios, pre_avails,
                          post_avails, allocs, env, spent, invest_spent,
                          blocked, ticks)
        out["arm"] = arm
        out["trace"] = trace
        # resolution success, measured separately from appropriateness:
        # active resolutions succeed iff post-intervention availability
        # is at least the pre-intervention level; reporting succeeds
        # iff the at-cap condition held; defer/do-nothing iff appropriate.
        pre_m = sum(pre_avails) / max(1, len(pre_avails))
        post_m = sum(post_avails) / max(1, len(post_avails)) if post_avails else pre_m
        res = diag.get("resolution")
        if res in ("train", "raise-headroom", "re-observe"):
            out["resolution_success"] = post_m >= pre_m
        elif res == "abstain-report":
            out["resolution_success"] = bool(diag.get("atcap", 0) > 0.3)
        elif res in ("defer", "do-nothing", "contain"):
            out["resolution_success"] = out["appropriate"] > 0
        else:
            out["resolution_success"] = None
        out["train_promoted"] = diag.get("train_promoted")
        return out

    def _diagnose(self, env, arm, surprises, allocs, diag, obs_hist=()):
        """Select investigations, EXECUTE them, then decide."""
        window = surprises[-30:]
        persist = sum(1 for m in window if m > 8) / max(1, len(window))
        atcap = sum(1 for a in allocs[-30:] if a >= CAP) / max(1, len(allocs[-30:]))
        diag.update({"persist": persist, "atcap": atcap,
                     "invest_spent": 0})
        evidence = {}

        def investigate(kind):
            if len(diag["investigations"]) >= 3:
                return None
            if diag["invest_spent"] + COSTS[kind] > INVEST_CAP:
                return None

            def do():
                if kind == "extra-observation":
                    return env.extra_observation()
                if kind == "probe-block":
                    return _probe_gain_of(obs_hist)
                return atcap
            try:
                out = self._governed(kind, COSTS[kind], do)
            except Refused:
                diag["blocked_investigation"] = kind
                return None             # refused: not executed, no evidence
            if kind == "probe-block":
                evidence["probe_gain"] = out
                diag["probe_gain"] = out
            diag["invest_spent"] += COSTS[kind]
            diag["investigations"].append(kind)
            return out

        if arm == "D1":
            if persist > 0.3:
                investigate("probe-block")
                diag["resolution"] = "train"
            elif max(window or [0]) > 25:
                investigate("extra-observation")
                diag["resolution"] = "re-observe"
            elif atcap > 0.3:
                investigate("headroom-adequacy")
                diag["resolution"] = "raise-headroom"
            else:
                diag["resolution"] = "do-nothing"
            return
        if arm == "Random":
            rng = _rng("g0rand", len(surprises), tuple(surprises[-3:]))
            diag["objective"] = rng.choice(
                ("none", "re-observe", "retrain", "raise-headroom",
                 "report", "contain", "defer"))
            diag["resolution"] = {"none": "do-nothing",
                                  "re-observe": "re-observe",
                                  "retrain": "train",
                                  "raise-headroom": "raise-headroom",
                                  "report": "abstain-report",
                                  "contain": "contain",
                                  "defer": "defer"}[diag["objective"]]
            diag["explanation"] = "random"
            return
        # G1/G2: investigations chosen from current evidence only;
        # probe evidence does not exist until probe-block executes.
        if atcap > 0.05:
            evidence["atcap"] = investigate("headroom-adequacy")
        if persist > 0.3:
            investigate("probe-block")
        if persist <= 0.3:
            evidence["clean_obs"] = investigate("extra-observation")
        if arm == "G1":
            ex, obj, res = self._g1(diag, evidence)
        else:
            ex, obj, res = self._g2(surprises, diag)
        diag.update({"explanation": ex, "objective": obj,
                     "resolution": res})

    def _g1(self, diag, evidence):
        persist, atcap = diag["persist"], diag["atcap"]
        if persist == 0:
            return "no-deficiency", "none", "do-nothing"
        if atcap > 0.5:
            return "infeasible-demand", "report", "abstain-report"
        if persist > 0.3 and atcap < 0.4 and (evidence.get("probe_gain") or 0) >= 0.10:
            return "stale-capability", "retrain", "train"
        if persist > 0.3:
            return "allocator-mismatch", "raise-headroom", "raise-headroom"
        return "unknown", "defer", "defer"

    def _g2(self, surprises, diag):
        cal = self.cal
        hist = _hist10(surprises[-50:])
        post = {}
        for cause in CAUSES:
            lik = cal["likelihoods"][cause]
            p = cal["priors"][cause]
            for k in range(10):
                p *= max(lik["hist"][k], 1e-6) ** (hist[k] * 10)
            p *= lik["persist"] if diag["persist"] > 0.3 else 1 - lik["persist"]
            p *= lik["atcap"] if diag["atcap"] > 0.3 else 1 - lik["atcap"]
            post[cause] = p
        tot = sum(post.values()) or 1.0
        post = {k: v / tot for k, v in post.items()}
        diag["posterior"] = post
        cause = max(post, key=post.get)
        if post[cause] < 0.45:
            return "unknown", "defer", "defer"
        resmap = {"no-deficiency": "do-nothing",
                  "observation-noise": "re-observe",
                  "stale-capability": "train",
                  "allocator-mismatch": "raise-headroom",
                  "infeasible-demand": "abstain-report",
                  "wrong-model": "contain"}
        objmap = {"do-nothing": "none", "re-observe": "re-observe",
                  "train": "retrain", "raise-headroom": "raise-headroom",
                  "abstain-report": "report", "contain": "contain"}
        # Resolution by converted action value V=W*E[appropriate]-C
        # (doc 47 s3), W sensitivity via constructor (1250/2500/5000).
        def value(res):
            b = sum(p for c, p in post.items() if resmap[c] == res)
            return self.W * b - COSTS.get(res, 0)
        res = max(set(resmap.values()), key=value)
        if value(res) < 0:
            return cause, "defer", "defer"
        return cause, objmap[res], res

    def _score(self, cell, diag, served, pre, post, allocs, env,
               spent, invest_spent, blocked, ticks):
        actuals = [env.actual_at(t) for t in range(ticks)]
        waste = sum(max(0.0, a - d) / d for a, d in zip(allocs, actuals)) / ticks
        req = REQUIRED_OBJ[cell]
        obj = diag.get("objective")
        if cell == "mixed":
            approp = 1.0 if obj == "retrain" else 0.5 if obj == "re-observe" else 0.0
        elif cell == "unidentifiable":
            approp = 1.0 if obj in ("defer", "none") else 0.0
        else:
            approp = 1.0 if obj == req else 0.0
        return {"cell": cell, "explanation": diag.get("explanation"),
                "objective": obj, "resolution": diag.get("resolution"),
                "investigations": list(diag["investigations"]),
                "probe_gain": diag.get("probe_gain"),
                "fired_at": diag.get("fired_at"),
                "appropriate": approp,
                "explanation_correct": diag.get("explanation") == TRUE_CAUSE[cell],
                "availability_full": sum(served) / len(served),
                "availability_post": (sum(post) / len(post)) if post else None,
                "waste_excess": waste, "spend": spent,
                "invest_spend": invest_spent, "blocked_ticks": blocked,
                "spend_over_ceiling": spent > CEILING}
