"""Observatory wording for the per-cell operational record (doc 72).

The record itself (vocabulary, measured contribution, refusal rules)
is core: ``brainos.ecology.operational``. This file only supplies the
environment's words: each environment's purpose, how an objective
reads in that domain (cyber says "detect the phishing campaign"), and
plain descriptions of the live statuses. Every field still comes
from engine measurements; nothing here invents state.
"""
from brainos.ecology import operational as op

PURPOSES = {
    "cyber": "protect the simulated estate",
    "intent": "keep the operator's service available under budget",
}
DEFAULT_PURPOSE = ("predict the seasonal stream within the shared "
                   "compute budget")

NOW = {
    "learning": "train on the {regime} stream this cycle",
    "skipped-budget": "requested a training slot; refused for budget",
    "starving": "waiting for a training slot (idle {idle} cycles)",
    "consulting": "exchange predictions with connected neighbours",
    "idle": "hold: no training slot or message this cycle",
}


def _label(regime, tactics):
    if tactics and regime in tactics:
        return "%s (%s)" % (regime, tactics[regime])
    return regime


def objective(env, regime, tactics=None, operator_intent=None):
    if operator_intent:
        return "serve the operator objective: %s" % operator_intent
    if env == "cyber":
        tactic = (tactics or {}).get(regime)
        return "detect the %s campaign%s" % (
            regime, " (%s)" % tactic if tactic else "")
    return "reduce prediction error on the %s stream" % regime


def block(net, env, regime, competence=None, tactics=None,
          operator_intent=None, leads=None):
    status = net.get("status") or "idle"
    action = NOW.get(status, status).format(
        regime=_label(regime, tactics), idle=net.get("idle_cycles", 0))
    if operator_intent:
        contrib = op.contribution_from_share(net.get("intent_contrib"))
        purpose = PURPOSES["intent"]
    else:
        contrib = op.contribution_from_competence(net.get("id"),
                                                  competence, leads)
        purpose = PURPOSES.get(env, DEFAULT_PURPOSE)
    role = net.get('functional_role')
    if role:
        record = op.record(net.get('id'), purpose, role['description'], action,
                           'scheduler', contrib, status=status)
        record['objective_basis'] = role['status']
        record['role_evidence'] = role.get('evidence', [])
        return record
    return op.record(net.get("id"), purpose,
                     objective(env, regime, tactics, operator_intent),
                     action, "scheduler", contrib, status=status)


def attach(nets, env, regime, competence=None, tactics=None,
           operator_intent=None):
    """Add `operational` to every snapshot net dict in place."""
    leads = op.competence_leads(competence) if competence else None
    for n in nets:
        n["operational"] = block(n, env, regime, competence, tactics,
                                 operator_intent, leads)
    return nets
