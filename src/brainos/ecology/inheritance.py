"""Critical inheritance (docs 84/85): adopt first, check cheaply, reset
on stall.

Doc 69 found that inheriting a predecessor's weights reaches
competence at a fifth of the cost of rediscovery, but that checking
inheritance with a *parallel* probe (train blank and inherited side by
side) cost more than it protected. Enquist, Eriksson & Ghirlanda
(2007) describe the cheap version, the *critical social learner*:
copy first, and fall back to individual learning only when the copy
demonstrably fails. That is this module.

``critical_adopt`` runs one inheritance decision:

1. Start from the inherited candidate (the cheap, usually-right path).
2. Train it ``check_after`` steps, then validate on held data the
   learner is allowed to see (never the evaluation probe).
3. If validation error is above ``stall_threshold``, the copy is
   judged stale: discard it and start blank. The discarded work stays
   charged (conservation: rollback never erases spend).
4. Return the kept learner and a record of what happened and why.

Domain-free: the caller supplies constructors, a training step and a
validator. Nothing here knows what a TinyNet is.
"""
from ..kernel.contracts import Refused

__all__ = ["critical_adopt"]


def critical_adopt(inherited, make_blank, train_step, validate,
                   check_after, stall_threshold, cost=None):
    """Adopt ``inherited`` unless it stalls; else reset to blank.

    inherited       learner built from the predecessor (or None: no
                    predecessor, start blank with no check)
    make_blank      () -> fresh learner
    train_step      (learner) -> None, one unit of training
    validate        (learner) -> error on learner-visible validation data
    check_after     training steps on the copy before judging it
    stall_threshold copy is stale if validate(copy) > this after check
    cost            optional (learner) -> spend already charged to it

    Returns (learner, record). record["steps_used"] counts the steps
    spent here so the caller can continue the budget from there.
    """
    if check_after < 1:
        raise Refused("check_after must be >= 1 training step")
    if inherited is None:
        return make_blank(), {"choice": "blank", "reason": "no predecessor",
                              "checked": False, "steps_used": 0,
                              "discarded_cost": 0}
    for _ in range(check_after):
        train_step(inherited)
    err = validate(inherited)
    if err <= stall_threshold:
        return inherited, {"choice": "inherit", "checked": True,
                           "validation_error": err,
                           "threshold": stall_threshold,
                           "reason": "copy progressing",
                           "steps_used": check_after, "discarded_cost": 0}
    return make_blank(), {"choice": "reset", "checked": True,
                          "validation_error": err,
                          "threshold": stall_threshold,
                          "reason": "copy stalled: inherited knowledge "
                                    "does not fit the current world",
                          "steps_used": check_after,
                          "discarded_cost": cost(inherited) if cost else 0}
