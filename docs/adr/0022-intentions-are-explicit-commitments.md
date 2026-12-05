# 0022 Intentions are explicit commitments, not inferred action choices

Status: accepted for terminology and operational readouts, 2026-12-03.

## Decision

Keep Intention as the existing Activities entity. Distinguish authorized
purpose, motivational pressure (drive), desired outcome (goal), selected
commitment (intention), attempt (activity), operation (action), and demonstrated
ability (competence). A developmental objective is a goal about the system's
capabilities or organization, not a separate controller or authority.

Endogenous Motivational Dynamics names the proposed process of generating,
evaluating, adopting and revising pursuits. It is a BrainOS synthesis, not an
established unified theory or an implemented subsystem. Candidate goals precede
commitment; generating a candidate does not already create an intention.

Operational readouts must not infer commitment from `selected_by="cell"`.
That field identifies the selector of an action, not the existence or origin of
an intention. Accept an explicit optional intention ID; retain `intent` as a
legacy textual projection when a reference is supplied. Scheduler/operator
action selection does not preclude an adopted intention. The reference remains
a trace link, not an authority grant or proof of endogenous formation.

## Alternatives and consequences

Keeping the automatic inference falsely equates action selection with commitment.
Renaming every legacy `intent` field would change stored experiments and live
recovery contracts without establishing the missing motivational mechanism.
Neither is justified. Preserve existing record keys and default no-intention
readouts; add a reference only when explicitly supplied. Earlier reports keep
their historical vocabulary, with a pointer to the current clarification.

No changes to Activities, Scheduler, persistence, kernel purpose authority or
frozen fixtures are required. Verify cell action choice without commitment,
explicit commitments under different action selectors, invalid references and
existing operational views. The canonical definitions and implementation limits
are recorded in doc 145.
