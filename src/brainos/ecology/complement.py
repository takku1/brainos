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
           "compositional_index", "developmental_index",
           "differentiation_index", "task_affinity",
           "lookahead_affinity", "adjusted_mutual_info"]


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


def differentiation_index(competence_mse):
    """FUNCTIONAL differentiation from a competence matrix.

    competence_mse: {cell_id: {requirement: held-out MSE or None}}.
    Competence per cell/requirement is q = 1/(1+MSE) (nonnegative,
    higher is better); p_ik = q_ik / sum_k q_ik; D_i = 1 - H(p_i) /
    log(m) in [0, 1]: 0 when competence is uniform across
    requirements, 1 when concentrated on one.

    D alone is NOT evidence of useful specialization — a terrible
    cell competent at only one trivial requirement scores high.
    The result therefore always carries absolute competence
    alongside: {cell: {"D", "mean_q", "best_requirement"}} plus
    population means. Callers must read them together; this
    apparatus refuses to return a bare specialization score.
    Requirements with no measured cell are ignored; a cell with
    fewer than two measured requirements gets D=None (unknown,
    not zero)."""
    reqs = sorted({r for per in competence_mse.values()
                   for r, v in per.items() if v is not None})
    out = {}
    for cid, per in competence_mse.items():
        qs = {r: 1.0 / (1.0 + per[r]) for r in reqs
              if per.get(r) is not None}
        if len(qs) < 2:
            out[cid] = {"D": None,
                        "mean_q": (qs[next(iter(qs))] if qs else None),
                        "best_requirement": (
                            max(qs, key=qs.get) if qs else None)}
            continue
        tot = sum(qs.values())
        ps = [q / tot for q in qs.values()]
        ent = -sum(p * math.log(p) for p in ps if p > 0)
        out[cid] = {"D": 1.0 - ent / math.log(len(qs)),
                    "mean_q": tot / len(qs),
                    "best_requirement": max(qs, key=qs.get)}
    ds = [v["D"] for v in out.values() if v["D"] is not None]
    return {"per_cell": out,
            "mean_D": (sum(ds) / len(ds)) if ds else None,
            "requirements": reqs}


def task_affinity(gradients):
    """Pairwise gradient cosine between responsibilities inside
    one cell: A_ij = g_i . g_j / (|g_i| |g_j|). Positive: learning
    one responsibility helps the other (cooperation); near zero:
    independent; negative: potential local interference — a
    MEASURED pressure signal, never by itself a justification
    for any structural operation. gradients: {label: flat vector}
    as produced by TinyNet.loss_gradient. Returns {(a, b): cos}
    for a < b plus summary {min_pair, min_value, mean}."""
    labels = sorted(gradients)
    pairs = {}
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            ga, gb = gradients[a], gradients[b]
            dot = math.fsum(x * y for x, y in zip(ga, gb))
            na = math.sqrt(math.fsum(x * x for x in ga))
            nb = math.sqrt(math.fsum(y * y for y in gb))
            pairs[(a, b)] = (dot / (na * nb)
                             if na > 0 and nb > 0 else 0.0)
    vals = list(pairs.values())
    min_pair = min(pairs, key=pairs.get) if pairs else None
    return {"pairs": pairs, "min_pair": min_pair,
            "min_value": pairs[min_pair] if min_pair else None,
            "mean": (sum(vals) / len(vals)) if vals else None}


def lookahead_affinity(net, datasets, lr):
    """Lookahead inter-task affinity (TAG-style, Fifty et al. 2021):
    take one full-batch step on responsibility i from the current
    weights, measure the relative loss change on every j, restore.

        Z[i, j] = 1 - L_j(theta after step on i) / L_j(theta)

    transfer[i, j] = Z[i, j] / Z[i, i] for i != j: how much of the
    self-improvement a step on i also delivers to j (1 = fully
    shared learning, 0 = independent, < 0 = the step on i HURTS j).
    Unlike raw gradient cosine this reads the actual loss surface.
    The probe steps are real compute: restore() keeps the flops
    counter (conservation), so measurement is never free. Mask
    gains are held fixed (mask_lr=0). datasets: {label: [(x, t)]}.
    A measured pressure signal only; never by itself a
    justification for a structural operation."""
    labels = sorted(datasets)
    base = {j: net.evaluate(datasets[j])["mse"] for j in labels}
    snap = net.snapshot()
    z = {}
    for i in labels:
        net.train(datasets[i], 1, lr, mask_lr=0.0)
        for j in labels:
            after = net.evaluate(datasets[j])["mse"]
            z[(i, j)] = (1.0 - after / base[j]) if base[j] > 0 else 0.0
        net.restore(snap)
    transfer = {}
    for i in labels:
        for j in labels:
            if i != j and z[(i, i)] > 0:
                transfer[(i, j)] = z[(i, j)] / z[(i, i)]
    min_pair = min(transfer, key=transfer.get) if transfer else None
    return {"Z": z, "transfer": transfer, "min_pair": min_pair,
            "min_transfer": transfer[min_pair] if min_pair else None}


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


def adjusted_mutual_info(labels_a, labels_b):
    """Adjusted mutual information between two partitions of the
    same items (Vinh, Epps & Bailey 2010; max normalization, exact
    hypergeometric expectation). 1.0: identical partitions up to
    relabeling; ~0: no more agreement than chance; can be < 0.

    Used to ask whether an EMERGENT organization (which cell ended
    up responsible for which phenomenon) tracks a reference map
    (e.g. an environment's latent mechanisms) better than chance.
    labels_a / labels_b: {item: label} over the same items."""
    items = sorted(labels_a)
    if sorted(labels_b) != items:
        raise ValueError("partitions must cover the same items")
    n = len(items)
    ca, cb, nij = {}, {}, {}
    for it in items:
        a, b = labels_a[it], labels_b[it]
        ca[a] = ca.get(a, 0) + 1
        cb[b] = cb.get(b, 0) + 1
        nij[(a, b)] = nij.get((a, b), 0) + 1
    if n == 0:
        return 0.0

    def ent(counts):
        return -math.fsum((c / n) * math.log(c / n)
                          for c in counts.values() if c)
    ha, hb = ent(ca), ent(cb)
    mi = math.fsum((c / n) * math.log(c * n / (ca[a] * cb[b]))
                   for (a, b), c in nij.items())
    lg = math.lgamma
    emi = 0.0
    for ai in ca.values():
        for bj in cb.values():
            for k in range(max(1, ai + bj - n), min(ai, bj) + 1):
                logp = (lg(ai + 1) + lg(bj + 1) + lg(n - ai + 1)
                        + lg(n - bj + 1) - lg(n + 1) - lg(k + 1)
                        - lg(ai - k + 1) - lg(bj - k + 1)
                        - lg(n - ai - bj + k + 1))
                emi += (k / n) * math.log(k * n / (ai * bj))                     * math.exp(logp)
    denom = max(ha, hb) - emi
    if abs(denom) < 1e-12:
        return 1.0 if abs(mi - emi) < 1e-12 else 0.0
    return (mi - emi) / denom
