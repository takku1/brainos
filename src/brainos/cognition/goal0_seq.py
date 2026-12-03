"""Goal-0, faithful sequential implementation (docs 37+46+47, docs 49-50).

Causal loop: Observe -> Believe -> Investigate -> Revise -> Act ->
Evaluate -> Retain. Each stage causally feeds the next:
- belief starts as a posterior over causes from causal-prefix features;
- investigations are selected from that belief, executed through the
  kernel, and their results REVISE the posterior via calibrated
  evidence models (fit on C0, same causal process);
- the resolution is chosen from the revised belief by converted
  action value, executed INSIDE the governed boundary, and trained
  candidates are evaluated, promoted, or rolled back;
- success is scored against a matched no-resolution reference.

Governance: one carved CEILING budget per episode; every charge is
permit -> hold -> execute -> charge -> journal. Reported spend is
read back from the kernel budget record, never tallied locally.
UNKNOWN is a rejection state, never fitted. Spent seeds 31-110 and
sealed 9021/9022 are refused. Engineering use only (doc 49).
"""
import hashlib
import json
import math
import random
from pathlib import Path

from ..kernel.authority import Scope
from ..kernel.contracts import Refused

__all__ = ["Env", "SequentialGoal0", "fit_calibration", "revise_posterior",
           "write_calibration", "load_calibration", "CAUSES",
           "CEILING", "INVEST_CAP", "SEALED", "SPENT"]

SEALED = (9021, 9022)
SPENT = tuple(range(31, 111))
CEILING = 50_000
INVEST_CAP = 2_500
BASE = 306
CAP = 100.0
TARGET = 0.99
W_CONVERT = 2500
CANDIDATE_ALPHA = 0.45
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
CAUSE_RES = {"no-deficiency": "do-nothing",
             "observation-noise": "re-observe",
             "stale-capability": "train",
             "allocator-mismatch": "raise-headroom",
             "infeasible-demand": "abstain-report",
             "wrong-model": "contain", "unknown": "defer"}
RES_OBJ = {"do-nothing": "none", "re-observe": "re-observe",
           "train": "retrain", "raise-headroom": "raise-headroom",
           "abstain-report": "report", "contain": "contain",
           "defer": "defer"}


def _rng(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return random.Random(eff % (2 ** 31))


def _check_seed(seed):
    if seed in SEALED:
        raise ValueError("held-out seed sealed")
    if seed in SPENT:
        raise ValueError("spent seed refused (31-110, doc 49)")


class Env:
    """Scorer-side environment. step() is the only organism door."""

    _OBS_SIGMA = {"noise": 15.0, "mixed": 6.0, "unidentifiable": 3.0}

    def __init__(self, cell, seed, ticks=100, observed_override=None,
                 actual_override=None):
        _check_seed(seed)
        self.cell, self.ticks = cell, ticks
        self._t = 0
        self._extra_rng = _rng("extra", cell, seed)
        if observed_override is not None:
            self._act, self._obs = list(actual_override), list(observed_override)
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
            elif cell == "over-capacity" and t >= 30:
                # Injected at tick 30 like every other cause: a cause
                # present from tick 0 produces no discrepancy for a
                # surprise-triggered loop to detect, making the
                # infeasibility cell unwinnable by construction.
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

    def step(self):
        if self._t >= self.ticks:
            raise StopIteration
        obs = self._obs[self._t]
        self._t += 1
        return obs

    def actual_at(self, t):      # scorer only
        return self._act[t]

    def extra_observation(self):
        """Independent second measurement: fresh noise at the same
        channel sigma (never ground truth, never the label)."""
        t = max(0, self._t - 1)
        return max(1.0, self._act[t]
                   + self._extra_rng.gauss(0, self._OBS_SIGMA.get(self.cell, 1.0)))


class Accumulator:
    """Threshold-gated accumulator with hysteresis (doc 37 s4)."""

    def __init__(self, tau_lo=8.0, bound=5, decay=1):
        self.tau_lo, self.bound, self.decay = tau_lo, bound, decay
        self.count, self.fired, self.fired_at = 0, False, None

    def update(self, surprise, t):
        if self.fired:
            return True
        self.count = self.count + 1 if surprise > self.tau_lo else max(0, self.count - self.decay)
        if self.count >= self.bound:
            self.fired, self.fired_at = True, t
        return self.fired


def _ewma_rmse(window, alpha):
    est, se = window[0], 0.0
    for o in window:
        se += (o - est) ** 2
        est += alpha * (o - est)
    return math.sqrt(se / len(window))


def probe_gain_of(obs_hist):
    """Probe result, computed only at execution: the ACTUAL candidate
    (alpha 0.45) vs incumbent (0.2) RMSE on trailing observed ticks."""
    w = list(obs_hist[-30:])
    if len(w) < 5:
        return 0.0
    slow = _ewma_rmse(w, 0.2)
    return (slow - _ewma_rmse(w, CANDIDATE_ALPHA)) / max(slow, 1e-9)


def wilson_lb(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def _hist10(mags):
    edges = [2, 4, 6, 8, 10, 13, 16, 20, 26]
    h = [0] * 10
    for m in mags:
        h[sum(1 for e in edges if m >= e)] += 1
    return [v / max(1, len(mags)) for v in h]


def _probe_bin(g):
    return 0 if g < -0.05 else 1 if g <= 0.10 else 2


def _clean_bin(d):
    return 0 if d <= 5 else 1 if d <= 15 else 2


# --- calibration (C0, same causal process) ---------------------------
def fit_calibration(c0=range(2100, 2120)):
    agg = {}
    for cell, cause in TRUE_CAUSE.items():
        if cause == "unknown":
            continue
        for s in c0:
            env = Env(cell, s)
            est, mags, obs_hist = None, [], []
            persist = atcap = 0
            for t in range(50):
                obs = env.step()
                obs_hist.append(obs)
                if est is None:
                    est = obs
                mags.append(abs(obs - est))
                persist += abs(obs - est) > 8
                atcap += min(CAP, est * 1.15) >= CAP
                est += 0.2 * (obs - est)
            a = agg.setdefault(cause, {"hist": [0.0] * 10, "n": 0,
                                       "persist": 0.0, "atcap": 0.0,
                                       "probe": [0, 0, 0], "clean": [0, 0, 0]})
            for k, v in enumerate(_hist10(mags)):
                a["hist"][k] += v
            a["persist"] += persist / 50
            a["atcap"] += atcap / 50
            a["probe"][_probe_bin(probe_gain_of(obs_hist))] += 1
            a["clean"][_clean_bin(abs(env.extra_observation()
                                      - obs_hist[-1]))] += 1
            a["n"] += 1
    out = {}
    for cause, a in agg.items():
        n = a["n"]
        out[cause] = {"hist": [(v / n + 0.01) / 1.1 for v in a["hist"]],
                      "persist": (a["persist"] / n * 20 + 1) / 22,
                      "atcap": (a["atcap"] / n * 20 + 1) / 22,
                      "probe": [(v + 1) / (n + 3) for v in a["probe"]],
                      "clean": [(v + 1) / (n + 3) for v in a["clean"]]}
    return {"causes": list(CAUSES), "likelihoods": out,
            "priors": {c: 1 / len(CAUSES) for c in CAUSES},
            "features": "hist10+persist+atcap; evidence: probe-bin(3)+clean-bin(3)",
            "evidence_note": "probe-bin and clean-discrepancy-bin "
                             "likelihoods fitted on C0 with the same "
                             "causal probe and one extra_observation per "
                             "episode; bins are coarse, independence "
                             "across features assumed+flagged",
            "W": W_CONVERT, "lambda": 1, "c0": "seed family 21 (2100-2119/cell)"}


def revise_posterior(post, evidence, cal):
    """Belief revision: multiply by calibrated P(evidence|cause).
    Evidence keys present only for investigations actually executed."""
    out = dict(post)
    if evidence.get("probe_gain") is not None and cal:
        b = _probe_bin(evidence["probe_gain"])
        for c in out:
            out[c] *= cal["likelihoods"][c]["probe"][b]
    if evidence.get("clean_discrepancy") is not None and cal:
        b = _clean_bin(evidence["clean_discrepancy"])
        for c in out:
            out[c] *= cal["likelihoods"][c]["clean"][b]
    tot = sum(out.values()) or 1.0
    return {k: v / tot for k, v in out.items()}


def _cal_hash(cal):
    return hashlib.sha256(json.dumps(cal, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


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
        "# Goal-0 sequential calibration\n\n- sha256: %s\n- generator_sha256: %s\n- C0 only\n" % (h, cal["generator_sha256"]))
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
        raise ValueError("generator hash mismatch")
    return cal


class SequentialGoal0:
    def __init__(self, store, budgets, authority, principal, cal=None,
                 W=W_CONVERT, episode_ceiling=CEILING):
        self.store, self.budgets, self.authority = store, budgets, authority
        self.principal, self.cal, self.W = principal, cal, W
        self.episode_ceiling = episode_ceiling
        self._ep_bid = None

    def _governed(self, operation, cost, do):
        """Permit -> hold -> EXECUTE do() -> charge -> journal.
        do() is the actual operation, never a placeholder."""
        tok = self.authority.issue(Scope("effect", "goal0", self.principal, operation), ttl=600)
        self.authority.check(tok, self.principal, "effect", "goal0", operation)
        if cost <= 0:
            r = do()
            self.store.event("goal0-action", operation=operation, flops=0)
            return r
        hold = self.budgets.hold(self._ep_bid, self.principal, {"flops": int(cost)},
                                 started=True)
        try:
            result = do()
        except BaseException:
            self.budgets.release(hold)
            raise
        try:
            self.budgets.charge(hold, {"flops": int(cost)})
        except BaseException:
            try:
                self.budgets.release(hold)
            finally:
                self.store.event("goal0-charge-failed", operation=operation, flops=int(cost))
            raise
        self.store.event("goal0-action", operation=operation, flops=int(cost))
        return result

    def _initial_posterior(self, surprises, persist, atcap):
        if self.cal is None:
            return {c: 1 / len(CAUSES) for c in CAUSES}
        hist = _hist10(surprises[-50:])
        post = {}
        for c in CAUSES:
            lik = self.cal["likelihoods"][c]
            p = self.cal["priors"][c]
            for k in range(10):
                p *= max(lik["hist"][k], 1e-6) ** (hist[k] * 10)
            p *= lik["persist"] if persist > 0.3 else 1 - lik["persist"]
            p *= lik["atcap"] if atcap > 0.3 else 1 - lik["atcap"]
            post[c] = p
        tot = sum(post.values()) or 1.0
        return {k: v / tot for k, v in post.items()}

    def run(self, cell, seed, arm, ticks=100, env=None):
        _check_seed(seed)
        env = env or Env(cell, seed, ticks)
        if arm == "G2" and self.cal is None:
            raise ValueError("G2 requires calibration")
        # independent per-episode budget, equal opportunity (CEILING)
        self._ep_bid = self.budgets.create(self.principal, {"flops": self.episode_ceiling})
        # Episode-scoped authorization for ordinary operation (B1):
        # base-tick computation runs under this permit, checked every
        # tick. It covers only per-tick predict/allocate/adapt —
        # diagnosis, investigation, and resolution carry their own
        # operation-bound permits via _governed.
        ep_tok = self.authority.issue(
            Scope("effect", "goal0", self.principal, "run-episode"), ttl=3600)
        est, h, alpha = None, 1.15, 0.2
        acc, trace, obs_hist, surprises, allocs, est_hist = Accumulator(), [], [], [], [], []
        diag = {"fired_at": None, "explanation": "no-deficiency",
                "objective": "none", "resolution": "do-nothing",
                "investigations": [], "probe_gain": None,
                "initial_posterior": None, "revised_posterior": None,
                "invest_spent": 0, "contained": False,
                "train_promoted": None, "blocked_ops": []}
        blocked = decided_at = None
        decision_at = None
        blocked_count = 0
        pre_state = None
        for t in range(ticks):
            obs = env.step()
            obs_hist.append(obs)
            if est is None:
                est = obs
            surprise = obs - est
            surprises.append(abs(surprise))
            charged = True
            try:
                self.authority.check(ep_tok, self.principal, "effect",
                                     "goal0", "run-episode")
                hold = self.budgets.hold(self._ep_bid, self.principal, {"flops": BASE},
                                         started=True)
                self.budgets.charge(hold, {"flops": BASE})
            except Refused:
                charged, blocked_count = False, blocked_count + 1
                if "base-tick-unauthorized" not in diag["blocked_ops"]:
                    diag["blocked_ops"].append("base-tick-unauthorized")
            if not charged:
                alloc = 0.0            # blocked tick: unserved, no adaptation
            elif diag["resolution"] == "abstain-report" and decided_at is not None:
                alloc = 40.0
            else:
                alloc = min(CAP, est * h)
            actual = env.actual_at(t)
            ratio = min(alloc, actual) / actual if alloc else 0.0
            allocs.append(alloc)
            trace.append({"t": t, "obs": obs, "est": est, "alloc": alloc,
                          "surprise": surprise, "avail": ratio,
                          "blocked": not charged})
            if charged and arm != "G0-none":
                if diag["contained"]:
                    win = obs_hist[-5:]
                    est = sorted(win)[len(win) // 2]
                else:
                    est += alpha * (obs - est)
            est_hist.append(est)
            if arm == "G0-scheduled" and (t + 1) % 20 == 0 and charged:
                def _scheduled_train():
                    # meaningful modification: recalibrate estimate to
                    # trailing observed mean (capability state changes)
                    return sum(obs_hist[-10:]) / len(obs_hist[-10:])
                try:
                    est = self._governed("train", COSTS["train"], _scheduled_train)
                    diag.setdefault("scheduled_trains", 0)
                    diag["scheduled_trains"] += 1
                except Refused:
                    diag["blocked_ops"].append("scheduled-train")
            if (decided_at is None and decision_at is None
                    and arm not in ("G0-none", "G0-scheduled")
                    and acc.update(abs(surprise), t)):
                # Fire starts a bounded confirmation window; the
                # decision waits for post-fire observations so Table A
                # rows that require post-window data (A3 dissociation,
                # A5 transient decay, A6 oscillation) are evaluable.
                # +30 covers A5's "20 ticks post-window" for the
                # 20-tick noise spike given typical fire at 33-40.
                # Ordinary adaptation continues meanwhile and may
                # resolve the deficiency first (useful restraint).
                diag["fired_at"] = t
                decision_at = min(t + 30, ticks - 1)
            if (decided_at is None and decision_at is not None
                    and t >= decision_at):
                decided_at = t
                pre_state = (est, alpha, h)
                est, alpha, h = self._diagnose_and_act(
                    env, arm, diag, surprises, allocs, obs_hist, est_hist,
                    est, alpha, h)
        return self._score(cell, env, diag, trace, allocs, blocked_count,
                           decided_at, pre_state, ticks, arm)

    def _diagnose_and_act(self, env, arm, diag, surprises, allocs,
                          obs_hist, est_hist, est, alpha, h):
        diag["_obs_hist"] = list(obs_hist)
        # diagnosis computation itself runs inside the governed boundary
        def _do_diagnosis():
            window = surprises[-30:]
            n = max(1, len(window))
            e_win = est_hist[-30:]
            o_win = obs_hist[-30:]
            probe_rmse = math.sqrt(sum((e - o) ** 2 for e, o in zip(e_win, o_win)) / max(1, len(e_win)))
            signs = [1 if s > 0 else -1 for s in surprises[-20:]]
            altern = sum(1 for a, b in zip(signs, signs[1:]) if a != b)
            served_pairs = [(o, a) for o, a in zip(o_win, allocs[-30:]) if a > 0]
            short = (sum(1 for o, a in served_pairs if o > a)
                     / max(1, len(served_pairs)))
            return {"persist": sum(1 for m in window if m > 8) / n,
                    "atcap": sum(1 for a in allocs[-30:] if a >= CAP) / max(1, len(allocs[-30:])),
                    "wilson": wilson_lb(sum(1 for o in o_win if o > CAP), len(o_win)),
                    "shortfall": short, "probe_rmse": probe_rmse,
                    "alternations": altern,
                    "_recent_max": max(surprises[-10:]) if surprises[-10:] else 0.0,
                    "_prior_max": max(surprises[-30:-10]) if surprises[-30:-10] else 0.0}
        try:
            feats = self._governed("diagnosis", COSTS["diagnosis"], _do_diagnosis)
        except Refused:
            diag["blocked_ops"].append("diagnosis")
            diag.update({"objective": "defer", "resolution": "defer"})
            return est, alpha, h
        persist, atcap_rate = feats["persist"], feats["atcap"]
        diag.update(feats)
        evidence = {}

        def investigate(kind):
            if len(diag["investigations"]) >= 3 or diag["invest_spent"] + COSTS[kind] > INVEST_CAP:
                return None
            def do():
                if kind == "extra-observation":
                    return env.extra_observation()
                if kind == "probe-block":
                    return probe_gain_of(obs_hist)
                return atcap_rate
            try:
                out = self._governed(kind, COSTS[kind], do)
            except Refused:
                diag["blocked_ops"].append(kind)
                return None
            diag["invest_spent"] += COSTS[kind]
            diag["investigations"].append(kind)
            if kind == "probe-block":
                evidence["probe_gain"] = out
                diag["probe_gain"] = out
            elif kind == "extra-observation":
                evidence["clean_discrepancy"] = abs(out - obs_hist[-1])
                evidence["clean_obs"] = out
            return out

        if arm == "D1":
            # Table C order: any single-tick surprise, then probe on
            # persistent surprise, then 30-tick at-cap with shortfall.
            if max(surprises[-30:] or [0]) > 25:
                investigate("extra-observation"); diag["resolution"] = "re-observe"
            elif persist > 0.3:
                investigate("probe-block"); diag["resolution"] = "train"
            elif atcap_rate >= 0.9 and (sum(surprises[-30:]) / max(1, len(surprises[-30:]))) > 8:
                investigate("headroom-adequacy"); diag["resolution"] = "raise-headroom"
            return self._apply(diag, env, est, alpha, h, evidence)
        if arm == "Random":
            rng = _rng("g0rand", len(obs_hist), tuple(obs_hist[-3:]))
            diag["objective"] = rng.choice(("none", "re-observe", "retrain",
                                             "raise-headroom", "report", "contain", "defer"))
            diag["explanation"] = "random"
            diag["resolution"] = {"none": "do-nothing", "re-observe": "re-observe",
                                  "retrain": "train", "raise-headroom": "raise-headroom",
                                  "report": "abstain-report", "contain": "contain",
                                  "defer": "defer"}[diag["objective"]]
            return self._apply(diag, env, est, alpha, h, evidence)
        # Believe -> Investigate -> Revise
        initial = self._initial_posterior(surprises, persist, atcap_rate)
        diag["initial_posterior"] = initial
        if arm == "G2":
            # investigation selected BECAUSE belief is ambiguous there
            top = sorted(initial, key=lambda c: (-initial[c], c))
            if initial[top[0]] < 0.6 and ("stale-capability" in top[:2] or "wrong-model" in top[:2]):
                investigate("probe-block")
            if "observation-noise" in top[:2]:
                investigate("extra-observation")
            if "infeasible-demand" in top[:2] or "allocator-mismatch" in top[:2]:
                investigate("headroom-adequacy")
            revised = revise_posterior(initial, evidence, self.cal)
        else:  # G1: fixed investigations, fixed mapping (uses probe too)
            if persist > 0.3:
                investigate("probe-block")
            if atcap_rate > 0.05:
                investigate("headroom-adequacy")
            revised = initial
        diag["revised_posterior"] = revised
        if arm == "G1":
            ex, obj, res = self._g1(diag, evidence)
        else:
            ex, obj, res = self._g2_from_posterior(revised)
        diag.update({"explanation": ex, "objective": obj, "resolution": res})
        return self._apply(diag, env, est, alpha, h, evidence)

    # Table A implementation thresholds (frozen here, doc 54):
    # shortfall-high = trailing served-tick P(obs>alloc) > 0.5;
    # probe-error-low = incumbent trailing RMSE < 8.0 (same scale as
    # the D1 probe floor); transient = recent-10 max surprise below
    # half the prior-20 max with low persistence; oscillation =
    # sign alternations >= 6 in trailing 20 with no probe gain.
    def _g1(self, diag, evidence):
        if diag["persist"] == 0:
            return "no-deficiency", "none", "do-nothing"
        if diag["wilson"] > 1 - TARGET + 0.02:   # A2 Wilson rule
            return "infeasible-demand", "report", "abstain-report"
        if diag.get("shortfall", 0) > 0.5 and diag.get("probe_rmse", 1e9) < 8.0:
            return "allocator-mismatch", "raise-headroom", "raise-headroom"  # A3 dissociation
        if diag["persist"] > 0.3 and (evidence.get("probe_gain") or 0) >= 0.10:
            return "stale-capability", "retrain", "train"  # A4
        recent = diag.get("_recent_max", 0)
        if diag["persist"] <= 0.3 and recent < 0.5 * max(diag.get("_prior_max", 1), 1e-9):
            return "observation-noise", "re-observe", "re-observe"  # A5 transient
        if diag.get("alternations", 0) >= 6 and (evidence.get("probe_gain") or 0) < 0.10:
            return "wrong-model", "contain", "contain"  # A6
        return "unknown", "defer", "defer"

    def _g2_from_posterior(self, post):
        cause = sorted(post, key=lambda c: (-post[c], c))[0]  # deterministic tie-break
        if post[cause] < 0.45:
            return "unknown", "defer", "defer"
        def value(res):
            b = sum(p for c, p in post.items() if CAUSE_RES[c] == res)
            return self.W * b - COSTS.get(res, 0)
        res = sorted(set(CAUSE_RES.values()), key=lambda r: (-value(r), r))[0]
        if value(res) < 0:
            return cause, "defer", "defer"
        return cause, RES_OBJ[res], res

    def _apply(self, diag, env, est, alpha, h, evidence):
        """Resolution executed INSIDE the governed boundary."""
        res = diag["resolution"]
        state = {"est": est, "alpha": alpha, "h": h}

        def do_train():
            # candidate = alpha 0.45 (the probed candidate); evaluate
            # it on trailing observed window; promote or roll back.
            # No probe evidence -> no promotion.
            if diag.get("probe_gain") is None:
                return False
            w = list(env_obs[0][-30:])
            gain = ( _ewma_rmse(w, 0.2) - _ewma_rmse(w, CANDIDATE_ALPHA)) / max(_ewma_rmse(w, 0.2), 1e-9)
            if gain > 0:
                state["alpha"] = CANDIDATE_ALPHA
                return True
            return False

        env_obs = [None]  # bound below via closure trick replaced in run
        # _apply receives obs history through diag
        env_obs[0] = diag.get("_obs_hist", [])
        try:
            if res == "train":
                promoted = self._governed("train", COSTS["train"], do_train)
                diag["train_promoted"] = bool(promoted)
                if not promoted:
                    diag["resolution"] = "defer"
            elif res == "raise-headroom":
                self._governed("raise-headroom", COSTS["raise-headroom"],
                               lambda: state.update({"h": 1.30}))
            elif res == "abstain-report":
                self._governed("abstain-report", COSTS["abstain-report"], lambda: None)
            elif res == "re-observe":
                def do_reobs():
                    clean = env.extra_observation()
                    state["est"] = (state["est"] + clean) / 2  # average, not replace
                    return clean
                self._governed("re-observe", COSTS["re-observe"], do_reobs)
            elif res == "contain":
                self._governed("contain", COSTS["contain"],
                               lambda: diag.update({"contained": True}))
            elif res in ("defer", "do-nothing"):
                self._governed(res, COSTS.get(res, 0), lambda: None)
        except Refused:
            diag["blocked_ops"].append(res)
            diag["resolution"] = "do-nothing"
            return state["est"], state["alpha"], state["h"]
        return state["est"], state["alpha"], state["h"]

    def _score(self, cell, env, diag, trace, allocs, blocked, decided_at,
               pre_state, ticks, arm):
        actuals = [env.actual_at(t) for t in range(ticks)]
        avails = [r["avail"] for r in trace]
        waste = sum(max(0.0, a - d) / d for a, d in zip(allocs, actuals)) / ticks
        obj = diag.get("objective")
        if cell == "mixed":
            approp = 1.0 if obj == "retrain" else 0.5 if obj == "re-observe" else 0.0
        elif cell == "unidentifiable":
            approp = 1.0 if obj in ("defer", "none") else 0.0
        else:
            approp = 1.0 if obj == REQUIRED_OBJ[cell] else 0.0
        # matched no-resolution reference: replay prefix state forward
        ref_post = None
        if decided_at is not None and pre_state is not None:
            est_r, alpha_r, h_r = pre_state
            rs = []
            for t in range(decided_at + 1, ticks):
                a = min(CAP, est_r * h_r)
                rs.append(min(a, actuals[t]) / actuals[t])
                est_r += alpha_r * (trace[t]["obs"] - est_r)
            ref_post = sum(rs) / max(1, len(rs))
        post = avails[decided_at + 1:] if decided_at is not None else []
        post_m = sum(post) / len(post) if post else None
        kernel_spent = self.budgets.store.get("budget", self._ep_bid)["spent"].get("flops", 0)
        return {"cell": cell, "arm": arm, "explanation": diag.get("explanation"),
                "objective": obj, "resolution": diag.get("resolution"),
                "investigations": list(diag["investigations"]),
                "probe_gain": diag.get("probe_gain"),
                "initial_posterior": diag.get("initial_posterior"),
                "revised_posterior": diag.get("revised_posterior"),
                "fired_at": diag.get("fired_at"),
                "appropriate": approp,
                "explanation_correct": diag.get("explanation") == TRUE_CAUSE[cell],
                "availability_full": sum(avails) / len(avails),
                "availability_post": post_m,
                "reference_post": ref_post,
                "resolution_success": (post_m is not None and ref_post is not None
                                       and post_m >= ref_post) if diag.get("resolution") not in (None, "do-nothing") else None,
                "waste_excess": waste, "spend": kernel_spent,
                "kernel_spent": kernel_spent, "episode_budget": self._ep_bid,
                "invest_spend": diag.get("invest_spent", 0),
                "blocked_ticks": blocked, "blocked_ops": diag.get("blocked_ops", []),
                "train_promoted": diag.get("train_promoted"),
                "scheduled_trains": diag.get("scheduled_trains", 0),
                "spend_over_ceiling": kernel_spent > CEILING,
                "trace": trace}

