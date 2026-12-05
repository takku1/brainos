"""Bounded private-copy learning; only the caller owns governance/live state.

Threads provide overlapping work, not a promise of Python CPU acceleration.
Every wave freezes residuals and probe messages before any result is promoted.
"""
from concurrent.futures import Future, ThreadPoolExecutor
from copy import deepcopy
import math
import threading

from ..kernel.contracts import Refused
from ..kernel.development import spending


def _compute(candidate, residuals, epochs, lr):
    try:
        candidate.train(residuals, epochs, lr)
        return candidate, None
    except BaseException as exc:
        return candidate, exc


_POOLS = {}
_POOLS_LOCK = threading.Lock()


def _pool(workers):
    """One long-lived executor per worker count. Creating and joining a
    fresh pool every wave cost more than the training it overlapped."""
    with _POOLS_LOCK:
        pool = _POOLS.get(workers)
        if pool is None:
            pool = _POOLS[workers] = ThreadPoolExecutor(
                max_workers=workers, thread_name_prefix="brainos-train")
        return pool


def _submit(workers, n_items, fn, *args):
    """Run inline when no overlap is possible; otherwise use the pool.
    Same function, same arguments, same result object either way."""
    if workers <= 1 or n_items <= 1:
        future = Future()
        future.set_result(fn(*args))
        return future
    return _pool(workers).submit(fn, *args)


def _loss(net, probe, contributions):
    return sum((net.predict(x) + c - y) ** 2
               for (x, y), c in zip(probe, contributions)) / max(1, len(probe))


def train_wave(forest, ids, train, probe):
    """Yield (cell id, delta, ran) after stable owner-side settlement.

    Caller bounds ids to worker count, and holds its mutation lock. Drain
    every submitted attempt even if a sibling fails: work already running
    cannot be made free by an earlier exception. Never send Forest to workers.
    """
    f = forest
    pending = []
    first_error = None
    try:
        # Preparation is owner-only and observes one common live population.
        for nid in ids:
            net = f.by_id[nid]
            contrib = f._contrib(net, [x for x, _ in train])
            residuals = [(x, y - c) for (x, y), c in zip(train, contrib)]
            probe_contrib = f._contrib(net, [x for x, _ in probe], meter="measure")
            before = _loss(net, probe, probe_contrib)
            cost = {"flops": f.epochs * len(train) * net.n_params()}
            try:
                # Started at admission: compute is submitted before settlement.
                hold = f.budgets.hold(f.budget_id, f.principal, cost, started=True)
            except Refused:
                f._journal("slot-skipped-budget", net=nid)
                continue
            # Register hold before any allocation/copy that could fail.
            item = dict(net=net, hold=hold, cost=cost, before=before,
                        probe_contrib=probe_contrib, future=None)
            pending.append(item)
            item.update(candidate=deepcopy(net), residuals=residuals,
                        base=net.competence_version())

        for item in pending:
            item['future'] = _submit(f.training_workers, len(pending), _compute,
                                     item['candidate'], item['residuals'],
                                     f.epochs, f.lr)
        results = []
        for item in pending:
            net, cost = item['net'], item['cost']
            try:
                with spending(f.budgets, item['hold'], cost,
                              lambda cost=cost: f._journal(
                                  "spent", what="cell-train", flops=int(cost['flops'])),
                              fail_cost=cost):
                    candidate, error = item['future'].result()
                    # Conservation also applies to rejected/failed work.
                    net.flops = max(net.flops, candidate.flops)
                    net.experience = max(net.experience, candidate.experience)
                    if error is not None:
                        raise error
                after = _loss(candidate, probe, item['probe_contrib'])
                before = item['before']
                if not math.isfinite(before) or not math.isfinite(after):
                    f._journal("slot-divergent", net=net.id,
                               reason="non-finite-held-probe-loss", flops=int(cost['flops']))
                    results.append((net.id, 0.0, True))
                    continue
                improved = after < before
                young = candidate.experience < 3 * len(train) * f.epochs
                if improved or (young and f.arm in ("F0", "F-E")):
                    if net.competence_version() != item['base']:
                        # Publication revalidates the authoritative base.
                        f._journal("slot-stale-base", net=net.id,
                                   flops=int(cost['flops']))
                        results.append((net.id, 0.0, True))
                        continue
                    tok = f._permit(net.id, "promote")
                    f.authority.check(tok, f.principal, "lifecycle", net.id, "promote")
                    net.restore(candidate.snapshot())
                    f._journal("promoted", net=net.id, before=before, after=after,
                               reason="improved" if improved else "canopy-young")
                else:
                    f._journal("held", net=net.id, before=before, after=after,
                               reason="no-improvement")
                results.append((net.id, before - after, True))
            except Refused:
                f._journal("slot-skipped-budget", net=net.id, reason="settlement-refused")
            except BaseException as exc:
                f._journal("slot-failed", net=net.id, flops=int(cost['flops']))
                if first_error is None:
                    first_error = exc
            finally:
                # spending settled this hold, including failure paths.
                item['hold'] = None
        # All started work has settled before publishing allocation state.
        for result in results:
            yield result
        if first_error is not None:
            raise first_error
    finally:
        # Handles preparation/submission failures too. Submitted work must be
        # charged even if pool submission or owner settlement was interrupted.
        for item in pending:
            if item['hold'] is None:
                continue
            future = item['future']
            try:
                if future is not None:
                    candidate, _ = future.result()
                    net = item['net']
                    net.flops = max(net.flops, candidate.flops)
                    net.experience = max(net.experience, candidate.experience)
                    f.budgets.charge(item['hold'], item['cost'])
                    f._journal("spent", what="cell-train", flops=int(item['cost']['flops']))
            finally:
                try:
                    f.budgets.release(item['hold'])
                except Refused:
                    pass
