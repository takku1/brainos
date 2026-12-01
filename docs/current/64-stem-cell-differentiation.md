# Stem-Cell Differentiation: Audit, Synthesis, Integration (doc 64; was 55)

Central hypothesis preserved: **resource-constrained demand-driven
cellular differentiation**. Division creates potential;
differentiation creates function; cooperation creates
organization; purpose determines whether any of it is worthwhile.
Sources below are as provided in the research direction (Béna &
Goodman 2025, Nat Commun, DOI 10.1038/s41467-024-55188-9;
Waddington landscape treatments PMC3100956/3808556/8785827;
Jacobs et al. 1991; Oudeyer et al. 2007) — cited, not
independently re-verified this round, and treated as candidate
formulations, not validated BrainOS laws.

## Audit: principles vs current code (src = framework, demo = app)

| Principle | Where it lives today | State |
|---|---|---|
| Born uncommitted (multipotent) | src TinyNet: full-view, gains learned, no assigned view | PRESENT in core |
| Identity retrospective, not assigned | demo cyber.formed_identity (mask focus + competence) | PRESENT (demo description only) |
| Birth conditions vary (fresh / partial / full inheritance) | demo creation=fresh blank; division=clone+perturb | PRESENT as alternatives, un-compared |
| Demand pressure d_k = max(0, tau_k - Q_k) | demo creation research (median deficiency) | PARTIAL (demo, ad-hoc tau) |
| Peer induction / teaching | src Forest.teach + developmental_index; demo teach op | PRESENT in core, matched controls exist |
| Relationship value V_ji from recipient benefit | src science removal-delta + lift (demo-measured) | MEASURED, not yet an update rule |
| Communication can homogenize | 1B-C/B4 evidence; shared-view failures | KNOWN RISK, guarded by controls only |
| Reversible specialization | demo suspend/reactivate (archived weights) | PRESENT (demo lifecycle) |
| Apoptosis / justified retirement | demo prune/retire via core remove_net | PRESENT |
| Plasticity / temperature state per cell | TinyNet gains+experience only | ABSENT (no explicit p_i/T_i) |
| Differentiation measurement | src complement.differentiation_index | **ADDED this round (core, pure)** |
| Scalar potential / attractor dynamics | — | NOT ADOPTED (unproven; non-gradient risk) |

Refactor done in the right place: differentiation measurement
moved INTO src `complement.py` (pure apparatus alongside the
other three complementarity indices; always returns absolute
competence beside D so a one-trick terrible cell cannot fake
specialization), and the demo science block now consumes it.
No differentiation *mechanism* was added: per the direction,
mechanisms wait for the research gates below.

## Competing formulations (kept distinct, constants local)

1. Demand-allocation softmax: P_ik ∝ exp(S_ik/T_i), S = E[ΔU] −
   λ·C − R. Risk: λ calibration is the whole ballgame.
2. Learning-progress (Oudeyer): allocate by expected competence
   gain rate; risk: learnable-but-useless directions win.
3. Attractor/potential dynamics dz = −∇Φ dt + σ dW: elegant,
   but interacting populations need not be gradient systems;
   treat as analogy until a potential is derived, not asserted.
4. Relationship EMA: w_ji ← clip(w_ji + η(V_ji − w_ji)), with
   relationship value, routing, teaching authority, and resource
   allocation kept as separate quantities (never one influence).

## Hypotheses (falsifiable)

H1 Separability: differentiation (mean D with mean_q held) rises
with environmental feature separability and falls under shared
full-view access. Falsified if D is flat across both fixtures.
H2 Scarcity: tighter budgets increase D up to collapse; falsified
if D falls monotonically with scarcity.
H3 Peer induction sign: selective teaching raises recipient D
and purpose competence vs matched independent control; full-
knowledge teaching lowers D (homogenization). Either arm failing
kills the naive induction story.
H4 Birth conditions: fresh vs clone birth differ in final D and
purpose fulfilment under regime shift; clone wins early, fresh
wins after shift (or not — measured, not assumed).
H5 Reversibility: a differentiated cell's D falls and competence
re-concentrates after its campaign is removed; if D is frozen,
specialization is canalization, not adaptive differentiation.

## Environments and controls

Fixtures: separable vs shared-view demand envs (controls.py
family), scarcity ladder, bandwidth-limited consultation,
regime-removal (reversibility). Arms: solo, expanded solo,
independent multiples, identical-access multiples, asymmetric-
access multiples, selective-teaching population, prescribed-
specialist control (the thing we must beat or match honestly),
evidence-gated developmental population. Equal streams, equal
resource opportunity, charged+metered reported, held-out probes.

## Integration proposal

No new simulator, no parallel architecture: differentiation, if
earned, emerges through existing primitives — TinyNet learning,
Forest teach/consult, core add/remove membership, Lifecycle
dorm/wake/retire, valuation candidate contract, Goal-0 diagnosis
of deficiencies. Next gate before any mechanism: run H1/H3 as
measurement-only fixtures using differentiation_index +
developmental_index on existing arms (economics-probe harness
generalizes). Only a positive, controlled result authorizes a
developmental-pressure mechanism, and then behind a flag.
