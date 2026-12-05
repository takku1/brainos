"""Per-cell operational record (doc 58 sec. 3, doc 72).

Answers four questions about any cell, from execution records only:

  purpose       the externally authorized mission (descriptive wording here)
  objective     the desired outcome this cell is working toward
  action        the operation it executes now, and who selected it
  contribution  measured marginal value to the purpose, with the
                instrument named

Current vocabulary is in doc 145. An intention is a selected commitment,
not any action choice and not necessarily a self-generated goal. Only an
explicit intention reference supports the legacy textual ``intent`` field.
``selected_by`` identifies the action selector; it neither establishes a
commitment nor excludes an adopted one. This readout does not resolve the
reference, grant authority, or prove endogenous motivational development.

Two rules this module enforces:

1. Unknown contribution never implies unknown activity. Every record
   carries a concrete action; a missing action is refused.
2. "Not measured" describes the instrument, not the cell. Contribution
   states are exactly ``measured``, ``not yet measured`` (an
   instrument exists but has no reading for this cell) and
   ``not measured`` (no instrument).

Domain-free: environments pass their own purpose and objective
wording. Nothing here knows about any application.
"""
from ..kernel.contracts import Refused

__all__ = ["CONTRIBUTION_STATES", "SELECTORS", "LEAD_MARGIN",
           "competence_leads", "contribution_from_competence",
           "contribution_from_share", "record"]

CONTRIBUTION_STATES = ("measured", "not yet measured", "not measured")
SELECTORS = ("cell", "scheduler", "operator")
LEAD_MARGIN = 0.05
COMPETENCE_BASIS = "held-probe error per season vs every other cell"
SHARE_BASIS = "deployment share (correlation, not causal)"


def competence_leads(competence, margin=LEAD_MARGIN):
    """Map cell id -> regimes where it holds the population-best error.

    ``competence`` is {cell_id: {regime: error or None}}. A cell leads a
    regime when its error is the minimum and at least ``margin``
    (relative) below the runner-up; a lone measured cell leads by
    default. Ties and near-ties lead nobody: redundancy is not a niche.
    """
    leads = {cid: [] for cid in (competence or {})}
    regimes = sorted({r for per in (competence or {}).values()
                      for r, v in (per or {}).items() if v is not None})
    for r in regimes:
        ranked = sorted((per[r], cid) for cid, per in competence.items()
                        if per and per.get(r) is not None)
        best, cid = ranked[0]
        if len(ranked) == 1 or best <= ranked[1][0] * (1.0 - margin):
            leads[cid].append(r)
    return leads


def contribution_from_competence(cell_id, competence, leads=None):
    """Contribution measured as seasons this cell uniquely covers."""
    if not competence or cell_id not in competence:
        return {"state": "not measured",
                "detail": "no per-season competence measurement yet",
                "basis": "no competence instrument has run"}
    led = (leads if leads is not None
           else competence_leads(competence)).get(cell_id, [])
    if led:
        return {"state": "measured", "led": list(led),
                "detail": "population-best on " + ", ".join(led),
                "basis": COMPETENCE_BASIS}
    return {"state": "measured", "led": [],
            "detail": "leads no season: another cell is as good or "
                      "better on every season measured",
            "basis": COMPETENCE_BASIS}


def contribution_from_share(share):
    """Contribution measured as deployment share of an operator objective."""
    if share is None:
        return {"state": "not yet measured",
                "detail": "operator objective active; this cell has not "
                          "been deployed yet",
                "basis": SHARE_BASIS}
    return {"state": "measured",
            "detail": "deployed on %.1f%% of operator ticks"
                      % (100.0 * share),
            "basis": SHARE_BASIS}


def record(cell_id, purpose, objective, action, selected_by,
           contribution, objective_basis=None, status=None, *, intention_id=None):
    """Build a descriptive record, optionally linking an explicit commitment.

    The caller owns the reference's provenance. Absence means no intention
    is evidenced by this projection, not proof that none exists elsewhere.
    """
    if not purpose or not objective:
        raise Refused("operational record needs purpose and objective")
    if not action:
        raise Refused("unknown contribution never implies unknown "
                      "activity: a record must name the current action")
    if selected_by not in SELECTORS:
        raise Refused("selected_by must be one of %s" % (SELECTORS,))
    if intention_id is not None and (not isinstance(intention_id,str)
            or not intention_id.strip() or len(intention_id)>256):
        raise Refused("bounded nonempty intention reference required")
    if not contribution or contribution.get("state") not in \
            CONTRIBUTION_STATES:
        raise Refused("contribution state must be one of %s"
                      % (CONTRIBUTION_STATES,))
    result = {
        "cell": cell_id,
        "purpose": purpose,
        "objective": objective,
        "objective_basis": objective_basis or
        "the cell's training loss on the stream it is fed",
        # Compatibility text; the reference is separate from the goal wording.
        "intent": objective if intention_id is not None else None,
        "action": {"description": action, "status": status,
                   "selected_by": selected_by},
        "contribution": contribution,
    }
    if intention_id is not None:
        result["intention_id"]=intention_id
    return result
