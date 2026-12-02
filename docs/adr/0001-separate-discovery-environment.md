# 0001: Separate the discovery environment from CyberSeasons

Date: 2026-12-01. Status: accepted for experimental implementation.

Context: CyberSeasons supplies tasks and labels. The requested research target
is acquisition of useful information without initial cognitive responsibilities.

Decision: add a separate demo environment and narrow observation interface,
reusing kernel governance and finite budgets. Keep simulator truth outside the
policy interface and preserve the Observatory benchmark. The first learner is
an engineering control, not an emergence demonstration.

Alternatives: extend CyberSeasons (retains task-taxonomy assumptions); replace
Forest (unnecessarily breaks the controlled benchmark); add an isolated
environment (chosen; adds adapter code but keeps evidence distinct).

Consequences: no migration or live-state modification. Synthetic observation
costs and informative channels must be disclosed. Revisit this decision when
the environment supports compositional investigations and stable contracts for
the source ResearchService and Organization mechanisms. The verification plan
and remaining scientific questions are in doc 93.
