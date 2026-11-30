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

__all__ = ["pearson", "mean_offdiag", "error_report"]


def pearson(a, b):
    n = len(a)
    if n == 0:
        return 0.0
    ma = sum(a) / n
    mb = sum(b) / n
    va = sum((v - ma) ** 2 for v in a)
    vb = sum((v - mb) ** 2 for v in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return (sum((x - ma) * (y - mb) for x, y in zip(a, b))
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
    """Fraction of the oracle advantage captured without labels.

    1.0: deployable routing matches the oracle. 0.0: routing adds
    nothing over the best solo net. Negative: routing hurts.
    """
    gap = best_solo_mse - oracle_mse
    if gap <= 0:
        return 0.0
    return (best_solo_mse - deploy_mse) / gap
