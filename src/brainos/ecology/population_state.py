"""Private snapshots for rollback of Forest-owned population transitions."""
import copy


_REGISTRIES = ("rho", "last_trained", "probe", "slot_counts", "edges",
               "_stale", "_discovery", "_retired", "charged")


def snapshot(f):
    saved = {"nets": list(f.nets), "by_id": dict(f.by_id),
             "regime_probe": {k: dict(v) for k, v in f.regime_probe.items()},
             "_edge_dirty": True,
             "_net_state": [(n, copy.deepcopy(vars(n))) for n in f.nets]}
    for name in _REGISTRIES:
        if hasattr(f, name):
            saved[name] = copy.copy(getattr(f, name))
    return saved


def restore(f, saved):
    for name, value in saved.items():
        if name == "_net_state":
            for net, state in value:
                # Rollback restores weights, never an older version: the
                # revision and generation high-water marks survive it.
                revision, generation = net.revision, net.generation
                before = net.weights_digest()
                vars(net).clear()
                vars(net).update(copy.deepcopy(state))
                net.generation = max(generation, net.generation)
                net.revision = max(revision, net.revision) + (
                    net.weights_digest() != before)
            continue
        cur = getattr(f, name, None)
        if isinstance(cur, list) and isinstance(value, list):
            cur[:] = value
        elif isinstance(cur, (dict, set)) and type(cur) is type(value):
            cur.clear()
            cur.update(value)
        else:
            setattr(f, name, value)
