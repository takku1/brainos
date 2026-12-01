"""Complementarity measurement apparatus (1B-R).

Question: does the population contain USEFUL complementary competence,
or do the members err identically? Three separate quantities, never
conflated:

- signed residual correlation: do nets miss in the same DIRECTION?
  (Complementary knowledge shows up here first.)
- squared-error correlation: do nets miss on the same SAMPLES?
  (Shared difficulty; high values do not imply shared direction.)
- complementarity index: how much of the oracle's advantage over the
  best solo net survives label-blind deployment? In [0, 1] when the
  deployable router is sane; the oracle bound alone is not evidence.

Positive control: perfectly complementary one-hot errors -> signed
correlation near -1, complementarity near 1. Negative control:
identical errors -> correlation 1, complementarity 0. The apparatus
must separate these before any claim about the forest is trusted.
"""
import math

__all__ = ["pearson", "mean_offdiag", "error_report",
           "complementarity_index", "routing_index",
           "compositional_index", "developmental_index"]


def pearson(a, b):
    if len(a) != len(b):
        raise ValueError("pearson requires equal-length series")
    n = len(a)
    if n < 2:
        return 0.0
    ma = math.fsum(a) / n
    mb = math.fsum(b) / n
    va = math.fsum((v - ma) ** 2 for v in a)
    vb = math.fsum((v - mb) ** 2 for v in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return (math.fsum((x - ma) * (y - mb) for x, y in zip(a, b))
            / math.sqrt(va * vb))


def mean_offdiag(corr):
    vals = [v for (i, j), v in corr.items() if i != j]
    return sum(vals) / max(1, len(vals))


def error_report(errs):
    """errs: {id: [signed residuals]}. Returns correlations keyed by
    (id, id) pairs plus summary scalars.

    complementarity = 1 - deployable_gap / oracle_gap is filled by the
    caller (needs routed numbers); here we report the bound half:
    oracle_advantage = (best_solo_mse - oracle_mse) / best_solo_mse
    computed from squared errors, which the caller supplies via
    `sq`: {id: [squared errors]}.
    """
    ids = list(errs)
    signed = {}
    for i in range(len(ids)):
        for j in range(len(ids)):
            if i == j:
                signed[(ids[i], ids[j])] = 1.0
            elif (ids[j], ids[i]) in signed:
                signed[(ids[i], ids[j])] = signed[(ids[j], ids[i])]
            else:
                signed[(ids[i], ids[j])] = pearson(errs[ids[i]],
                                                  errs[ids[j]])
    return {"signed_corr": signed,
            "mean_signed_corr": mean_offdiag(signed)}


def complementarity_index(best_solo_mse, deploy_mse, oracle_mse):
    """ROUTING complementarity: fraction of the oracle advantage
    captured by selecting between experts without labels.

    1.0: deployable routing matches the oracle. 0.0: routing adds
    nothing over the best solo net. Negative: routing hurts.
    This is the frozen 1B-C metric. It cannot see joint features:
    on the product control (y=x1*x2) it reads ~0 even though the
    combined information solves the task. That limit is why
    routing, compositional, and developmental complementarity are
    three separate quantities.
    """
    gap = best_solo_mse - oracle_mse
    if gap <= 0:
        return 0.0
    return (best_solo_mse - deploy_mse) / gap


routing_index = complementarity_index


def compositional_index(best_solo_mse, joint_mse, oracle_mse):
    """COMPOSITIONAL complementarity: fraction of the oracle gap
    captured by a JOINT predictor trained on combined information.

    Same scale as routing, different deployable: the joint model may
    synthesize features no solo net holds (e.g. the product of two
    views). Registered for future composition experiments; NOT part
    of the frozen 1B-C gates.
    """
    gap = best_solo_mse - oracle_mse
    if gap <= 0:
        return 0.0
    return (best_solo_mse - joint_mse) / gap


def developmental_index(baseline_mse, taught_mse, oracle_mse):
    """DEVELOPMENTAL complementarity: fraction of the oracle gap
    closed by one cell improving another (teaching/transfer).

    baseline: the student's solo MSE before contact. taught: the
    same student's solo MSE after learning from a peer, measured
    alone (no consultation at scoring time). Registered for future
    peer-teaching experiments; NOT part of the frozen 1B-C gates.
    """
    gap = baseline_mse - oracle_mse
    if gap <= 0:
        return 0.0
    return (baseline_mse - taught_mse) / gap
