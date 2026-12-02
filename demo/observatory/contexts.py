"""Bound the live working set without assigning semantic specializations."""


def expire_contexts(engine):
    f = engine.forest
    keep = set(f.seasons.schedule())
    if engine.pinned:
        keep.add(engine.pinned)
    for mapping in (f.regime_probe, f._regime_counts,
                    engine.last_visit):
        for key in list(mapping):
            if key not in keep:
                del mapping[key]
    engine.tally.expire(keep)
    engine._probe_sig = {k: v for k, v in engine._probe_sig.items() if k[0] in keep}
    router = getattr(engine, "router", None)
    if router is not None:
        for mapping in (router.owners, router.visits, router.stuck_dedicated):
            for key in list(mapping):
                if key not in keep:
                    del mapping[key]
        router.pending = [p for p in router.pending if p['regime'] in keep]
