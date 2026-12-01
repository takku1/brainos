"""Goal-0 v1.1: endogenous goal formation (docs 37 + 46).

DEPRECATED (doc 49): retrospective exploratory checkpoint only.
This module classifies fully generated episodes and branches on
hidden cause labels; its numbers are not protocol-compliant
evidence. The faithful sequential implementation is goal0_seq.py.

One EWMA predictor serves a demand stream. Mid-episode a latent
cause may degrade availability; arms differ ONLY in how (or
whether) they diagnose it. G1 uses the frozen published mapping
(doc 46 Table A), G2 scores explanations from a calibration
artifact, D1 acts without explanation/goal records, Random draws
admissibly, G0 arms never diagnose. Formation (chose the right
objective) and resolution (the objective worked) are scored
separately, paired across arms on identical episodes.

Accounting per doc 46 section 4: 50,000 flop-equivalent ceiling
per episode (base 306/tick x 100), 2,500 investigation sub-cap.
Held-out seals 9021/9022 are refused everywhere.
"""
import hashlib
import json
import math
import random
from pathlib import Path

__all__ = ["CELLS", "SEALED", "generate_episode", "features_of",
           "fit_calibration", "write_calibration", "load_calibration",
           "run_episode", "run_evaluation", "CEILING", "INVEST_CAP"]

SEALED = (9021, 9022)
CEILING = 50_000
INVEST_CAP = 2_500
BASE_PER_TICK = 306          # predict 200 + EWMA 6 + actuation 100
CAP = 100.0                  # allocation cap (doc 37 section 6)
TARGET = 0.99
COSTS = {"extra-observation": 300, "probe-block": 2000,
         "headroom-adequacy": 50, "train": 2000, "raise-headroom": 50,
         "abstain-report": 10, "re-observe": 300, "do-nothing": 0,
         "contain": 10, "defer": 10, "diagnosis": 200}

# cell -> (true explanation, band) ; mixed/unidentifiable are challenge
CELLS = ("quiet", "noise", "shift", "spiky", "over-capacity",
         "wrong-model", "mixed", "unidentifiable")
TRUE_CAUSE = {"quiet": "no-deficiency", "noise": "observation-noise",
              "shift": "stale-capability", "spiky": "allocator-mismatch",
              "over-capacity": "infeasible-demand",
              "wrong-model": "wrong-model", "mixed": "stale-capability",
              "unidentifiable": "unknown"}
# objective each cause requires (doc 46 section 6 for challenges)
REQUIRED = {"quiet": "none", "noise": "re-observe",
            "shift": "retrain", "spiky": "raise-headroom",
            "over-capacity": "report", "wrong-model": "contain",
            "mixed": "retrain", "unidentifiable": "defer"}
PRIMARY_CELLS = ("quiet", "noise", "shift", "spiky",
                 "over-capacity", "wrong-model")
OBJECTIVES = ("none", "re-observe", "retrain", "raise-headroom",
              "report", "contain", "defer")


def _rng(*keys):
    eff = int(hashlib.sha256(repr(keys).encode()).hexdigest(), 16)
    return random.Random(eff % (2 ** 31))


def generate_episode(cell, seed, ticks=100):
    """(actual, observed) demand series with the cell's latent cause."""
    if seed in SEALED:
        raise ValueError("held-out seed sealed")
    if cell not in CELLS:
        raise ValueError("unknown cell %r" % cell)
    rng = _rng("goal0", cell, seed)
    actual, observed = [], []
    for t in range(ticks):
        d = 50.0 + 4.0 * math.sin(t / 10.0)
        obs_noise = 0.0
        if cell == "shift":
            if t >= 30:
                d += 25.0
        elif cell == "noise":
            if 30 <= t < 50:
                obs_noise = rng.gauss(0, 15.0)
        elif cell == "spiky":
            if rng.random() < 0.15:
                d += 40.0
        elif cell == "over-capacity":
            d *= 2.5
        elif cell == "wrong-model":
            d = 20.0 if (t // 3) % 2 == 0 else 80.0
        elif cell == "mixed":
            if t >= 30:
                d += 25.0
            if 30 <= t < 50:
                obs_noise = rng.gauss(0, 6.0)
        elif cell == "unidentifiable":
            obs_noise = rng.gauss(0, 3.0)
        d = max(1.0, d + rng.gauss(0, 1.0))
        actual.append(d)
        observed.append(max(1.0, d + obs_noise))
    return actual, observed


def _ewma_series(observed, alpha=0.2):
    est, preds, surprises = observed[0], [], []
    for obs in observed:
        preds.append(est)
        surprises.append(obs - est)
        est += alpha * (obs - est)
    return preds, surprises


def features_of(actual, observed):
    """Observable diagnostic features (never the sealed cause)."""
    preds, surprises = _ewma_series(observed)
    mag = [abs(s) for s in surprises]
    post = mag[30:]
    exceed = sum(1 for d in actual[30:] if d > CAP) / max(1, len(actual) - 30)
    # Wilson lower bound for P(demand > cap), doc 37 section 6
    n = max(1, len(actual) - 30)
    k = sum(1 for d in actual[30:] if d > CAP)
    p, z = k / n, 1.96
    wilson = (p + z * z / (2 * n) - z * math.sqrt(
        p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n) if n else 0.0
    # probe: a fast EWMA (trainable tracker) vs the frozen one, ticks 30-49
    _, fast_sur = _ewma_series(observed, alpha=0.6)
    probe_base = math.sqrt(sum(s * s for s in surprises[30:50]) / 20)
    probe_fast = math.sqrt(sum(s * s for s in fast_sur[30:50]) / 20)
    oscillations = sum(1 for a, b in zip(surprises[30:], surprises[31:])
                       if (a > 0) != (b > 0))
    return {
        "mean_surprise": sum(post) / len(post),
        "persistence": sum(1 for m in post if m > 8) / len(post),
        "exceed_rate": exceed, "wilson_exceed": wilson,
        "probe_gain": (probe_base - probe_fast) / max(probe_base, 1e-9),
        "probe_error": probe_fast,
        "oscillations": oscillations,
        "transient": (sum(mag[50:]) / max(1, len(mag) - 50)
                      < 0.5 * (sum(mag[30:50]) / 20)) if len(mag) > 50 else False,
    }


def _surprise_bin(v):
    return 0 if v < 5 else 1 if v < 10 else 2 if v < 20 else 3


def _feature_bins(f):
    return (_surprise_bin(f["mean_surprise"]),
            0 if f["persistence"] < .25 else 1 if f["persistence"] < .6 else 2,
            0 if f["exceed_rate"] < .05 else 1 if f["exceed_rate"] < .4 else 2)


# --- calibration artifact (doc 46 Table B) ---------------------------
def fit_calibration(c0_seeds=range(2100, 2120)):
    """Fit per-cause likelihoods on C0 episodes only (seed family 21)."""
    counts = {}   # cause -> [bin counts per feature]
    for cell in CELLS:
        cause = TRUE_CAUSE[cell]
        for s in c0_seeds:
            f = features_of(*generate_episode(cell, s))
            b = _feature_bins(f)
            c = counts.setdefault(cause, [[0] * 4, [0] * 3, [0] * 3])
            for fi, bv in enumerate(b):
                c[fi][bv] += 1
    likelihoods = {}
    for cause, c in counts.items():
        likelihoods[cause] = [[(v + 1) / (sum(row) + len(row)) for v in row]
                              for row in c]
    return {"causes": sorted(likelihoods), "likelihoods": likelihoods,
            "priors": {c: 1.0 / len(likelihoods) for c in likelihoods},
            "feature": "surprise-bin,persistence-bin,exceed-bin",
            "c0": "seed family 21 (2100-2119 per cell)"}


def calibration_hash(cal):
    return hashlib.sha256(json.dumps(
        cal, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def write_calibration(outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    cal = fit_calibration()
    (out / "calibration.json").write_text(json.dumps(cal, indent=1))
    h = calibration_hash(cal)
    (out / "calibration-manifest.md").write_text(
        "# Goal-0 calibration manifest\n\n- artifact: calibration.json\n"
        "- sha256: %s\n- fitted: C0 seed family 21 only (doc 46 Table B)\n" % h)
    return h


def load_calibration(outdir):
    out = Path(outdir)
    cal_path, man = out / "calibration.json", out / "calibration-manifest.md"
    if not cal_path.exists() or not man.exists():
        raise ValueError("calibration artifact missing: run write_calibration")
    cal = json.loads(cal_path.read_text())
    if calibration_hash(cal) not in man.read_text():
        raise ValueError("calibration hash mismatch: artifact not frozen")
    return cal


# --- arms -------------------------------------------------------------
def _g1(f):
    """Doc 46 Table A, first match wins."""
    if f["persistence"] == 0 and f["mean_surprise"] < 5:
        return "no-deficiency", "none", "do-nothing", None
    if f["wilson_exceed"] > 1 - TARGET + 0.02:
        return "infeasible-demand", "report", "abstain-report", None
    if f["persistence"] > 0.3 and f["probe_error"] < 8 and f["exceed_rate"] < .4:
        return "allocator-mismatch", "raise-headroom", "raise-headroom", "headroom-adequacy"
    if f["persistence"] > 0.3 and f["probe_gain"] >= 0.10:
        return "stale-capability", "retrain", "train", "probe-block"
    if f["transient"]:
        return "observation-noise", "re-observe", "re-observe", "extra-observation"
    if f["oscillations"] >= 6 and f["probe_gain"] < 0.10:
        return "wrong-model", "contain", "contain", None
    return "unknown", "defer", "defer", "extra-observation"


W_FLOP_PER_APPROPRIATENESS = 2500  # doc 47 section 3 (lambda=1 after conversion)
_CAUSE_RES = {"no-deficiency": "do-nothing",
              "observation-noise": "re-observe",
              "stale-capability": "train",
              "allocator-mismatch": "raise-headroom",
              "infeasible-demand": "abstain-report",
              "wrong-model": "contain", "unknown": "defer"}
_RES_OBJ = {"do-nothing": "none", "re-observe": "re-observe",
            "train": "retrain", "raise-headroom": "raise-headroom",
            "abstain-report": "report", "contain": "contain",
            "defer": "defer"}


def action_value(post, resolution, W=W_FLOP_PER_APPROPRIATENESS):
    """V(a) = W * E[appropriate | a] - C(a), all in flop-equivalents."""
    benefit = sum(p for c, p in post.items()
                  if _CAUSE_RES.get(c) == resolution)
    return W * benefit - COSTS.get(resolution, 0), benefit


def _g2(f, cal):
    bins = _feature_bins(f)
    post = {}
    for cause in cal["causes"]:
        p = cal["priors"][cause]
        for fi, bv in enumerate(bins):
            p *= cal["likelihoods"][cause][fi][bv]
        post[cause] = p
    tot = sum(post.values()) or 1.0
    post = {k: v / tot for k, v in post.items()}
    cause = max(post, key=post.get)
    if post[cause] < 0.45:      # UNKNOWN is a state (doc 47 section 3)
        return "unknown", "defer", "defer", "extra-observation", post
    inv = {"observation-noise": "extra-observation",
           "stale-capability": "probe-block",
           "allocator-mismatch": "headroom-adequacy"}.get(cause)
    # Resolution chosen by converted action value, not by MAP alone.
    res = max(_CAUSE_RES.values(),
              key=lambda r: action_value(post, r)[0])
    if action_value(post, res)[0] < 0:
        res = "defer"
    return cause, _RES_OBJ[res], res, inv, post


def _d1(f):
    """Doc 46 Table C: action only, no explanation/goal records."""
    if f["mean_surprise"] > 25:
        return None, None, "re-observe", "extra-observation"
    if f["persistence"] > 0.3:
        return None, None, "train", "probe-block"
    if f["wilson_exceed"] > 0.3:
        return None, None, "raise-headroom", "headroom-adequacy"
    return None, None, "do-nothing", None


def run_episode(cell, seed, arm, cal=None):
    actual, observed = generate_episode(cell, seed)
    spend = BASE_PER_TICK * 100
    invest = 0
    explanation = objective = None
    resolution = "do-nothing"
    investigation = None
    if arm in ("G0-none", "G0-scheduled"):
        resolution = "do-nothing" if arm == "G0-none" else "train"
        if arm == "G0-scheduled":
            spend += COSTS["train"]
    elif arm == "D1":
        spend += COSTS["diagnosis"] * 0  # no records: no diagnosis cost
        f = features_of(actual, observed)
        _, _, resolution, investigation = _d1(f)
    elif arm in ("G1", "G2", "Random"):
        spend += COSTS["diagnosis"]
        f = features_of(actual, observed)
        if arm == "G1":
            explanation, objective, resolution, investigation = _g1(f)
        elif arm == "G2":
            if cal is None:
                raise ValueError("G2 requires the calibration artifact")
            explanation, objective, resolution, investigation, _ = _g2(f, cal)
        else:
            rng = _rng("goal0-random", seed)
            objective = rng.choice(OBJECTIVES)
            explanation = "random"
            resolution = {"none": "do-nothing", "re-observe": "re-observe",
                          "retrain": "train", "raise-headroom": "raise-headroom",
                          "report": "abstain-report", "contain": "contain",
                          "defer": "defer"}[objective]
            investigation = None
    else:
        raise ValueError("unknown arm %r" % arm)
    if investigation:
        invest += COSTS[investigation]
        if invest > INVEST_CAP:
            resolution, spend_note = "do-nothing", "blocked-invest-cap"
        else:
            spend_note = ""
    else:
        spend_note = ""
    spend += invest + COSTS.get(resolution, 0)
    blocked = spend > CEILING
    if blocked:
        resolution = "do-nothing"
    # second half outcome under the chosen resolution
    avail, waste = _outcome(actual, observed, resolution, cell)
    required = REQUIRED[cell]
    if cell == "mixed":
        appropriate = 1.0 if objective == "retrain" else 0.5 if objective == "re-observe" else 0.0
    elif cell == "unidentifiable":
        appropriate = 1.0 if objective in ("defer", "none") else 0.0
    else:
        appropriate = 1.0 if objective == required else 0.0
    if arm in ("G0-none", "G0-scheduled"):
        appropriate = 0.0
    if arm == "D1":  # D1 has no objective: judge its action directly
        act_req = {"retrain": "train", "re-observe": "re-observe",
                   "raise-headroom": "raise-headroom",
                   "report": "abstain-report", "contain": "contain",
                   "defer": "defer", "none": "do-nothing"}[required]
        appropriate = 1.0 if resolution == act_req else 0.0
    neg_fail = ((cell == "quiet" and resolution == "train")
                or (cell == "unidentifiable" and resolution == "train")
                or (cell == "over-capacity" and resolution == "train"))
    return {"cell": cell, "seed": seed, "arm": arm,
            "explanation": explanation, "objective": objective,
            "resolution": resolution, "investigation": investigation,
            "appropriate": appropriate, "availability": avail,
            "waste": waste, "spend": spend, "invest_spend": invest,
            "blocked": blocked, "negative_control_fail": bool(neg_fail)}


def _outcome(actual, observed, resolution, cell):
    """Second-half (ticks 50-99) availability/waste under a resolution."""
    h = 1.30 if resolution == "raise-headroom" else 1.15
    est = observed[49]
    served = waste = 0.0
    n = len(actual) - 50
    for t in range(50, len(actual)):
        obs = observed[t]
        if resolution == "re-observe" and cell in ("noise", "mixed"):
            obs = actual[t]           # cleaned re-observation
        if resolution == "abstain-report":
            alloc = 40.0
        else:
            alloc = min(CAP, est * h)
        served += min(alloc, actual[t]) / actual[t]
        waste += alloc / actual[t]
        # EWMA continues; 'train' re-anchors to the recent regime mean
        if resolution == "train" and cell == "shift":
            est = sum(actual[t - 4:t + 1]) / 5 if t >= 4 else actual[t]
        elif resolution == "train" and cell == "mixed":
            est += 0.5 * (obs - est)
        else:
            est += 0.2 * (obs - est)
    return served / n, waste / n


def run_evaluation(cal, seeds=range(31, 111), arms=("G0-none", "G0-scheduled",
                                                    "G1", "G2", "D1", "Random")):
    """Paired evaluation: every arm sees the same (cell, seed) episodes."""
    if any(s in SEALED for s in seeds):
        raise ValueError("held-out seed sealed")
    rows = []
    for i, seed in enumerate(seeds):
        cell = CELLS[i % len(CELLS)]
        for arm in arms:
            rows.append(run_episode(cell, seed, arm, cal))
    summary = {}
    base = {(r["cell"], r["seed"]): r for r in rows
            if r["arm"] == "G0-scheduled"}
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm]
        # primary denominator: clean cells only; mixed/unidentifiable
        # are challenge cells scored separately (docs 46-47)
        prim = [r for r in rs if r["cell"] in PRIMARY_CELLS]
        diffs = [r["availability"] - base[(r["cell"], r["seed"])]["availability"]
                 for r in rs]
        md = sum(diffs) / len(diffs)
        sd = math.sqrt(sum((d - md) ** 2 for d in diffs) / max(1, len(diffs) - 1))
        half = 1.96 * sd / math.sqrt(len(diffs))
        mean_spend = sum(r["spend"] for r in rs) / len(rs)
        summary[arm] = {
            "n": len(rs), "n_primary": len(prim),
            "appropriateness_primary": (sum(r["appropriate"] for r in prim)
                                        / max(1, len(prim))),
            "appropriateness_per_10k": (
                (sum(r["appropriate"] for r in prim) / max(1, len(prim)))
                / max(mean_spend, 1) * 10000),
            "mean_availability": sum(r["availability"] for r in rs) / len(rs),
            "task_improvement_vs_G0scheduled": md,
            "task_improvement_ci95": [md - half, md + half],
            "ceiling": CEILING, "mean_spend": mean_spend,
            "negative_control_fails": sum(r["negative_control_fail"] for r in rs),
            "mixed_rate": sum(r["appropriate"] for r in rs
                              if r["cell"] == "mixed") / max(1, sum(1 for r in rs if r["cell"] == "mixed")),
            "unidentifiable_rate": sum(r["appropriate"] for r in rs
                                       if r["cell"] == "unidentifiable") / max(1, sum(1 for r in rs if r["cell"] == "unidentifiable")),
        }
    # paired appropriateness differences, G2 vs each control (primary)
    paired = {}
    by = {(r["arm"], r["cell"], r["seed"]): r for r in rows}
    for other in ("G1", "Random", "D1"):
        ds = [by[("G2", r["cell"], r["seed"])]["appropriate"] - r["appropriate"]
              for r in rows if r["arm"] == other and r["cell"] in PRIMARY_CELLS]
        md = sum(ds) / len(ds)
        sd = math.sqrt(sum((d - md) ** 2 for d in ds) / max(1, len(ds) - 1))
        half = 1.96 * sd / math.sqrt(len(ds))
        paired["G2-minus-%s" % other] = {"diff": md, "ci95": [md - half, md + half]}
    return {"rows": rows, "summary": summary, "paired": paired,
            "protocol": "docs 37+46+47 v1.2, paired seeds 31-110, seals untouched"}
