# Source-first, then demo integration audit

Scope: current working-tree source inventory, public contracts of candidate
mechanisms, then Observatory imports, entry points, mutation boundaries,
coverage and checkpoint behavior. The AST inventory is saved at
`results/src-demo-inventory.json`; direct imports are inventory evidence, not
proof that a mechanism runs. This is a targeted integration audit, not an
independent review of every line or a scientific reproduction.

## Findings before implementation

| ID | Finding | Disposition |
| --- | --- | --- |
| INT-01 | blocking: `capabilities.skills.SkillRegistry` persists metadata but has no executable contract boundary; demo `_run_task` hand-rolls execution | Add core SkillExecutor and a thin connector binding |
| INT-02 | blocking: selected seek-information in OrganismRegulator has no actuator; ResearchService is absent from Engine | Queue bounded measurement research and execute a real governed callback |
| INT-03 | blocking: source research state has no checkpoint contract for pending requests, calibration or subscribers | Add JSON state snapshot/restore; persist adapter state |
| INT-04 | optional: core interoception and reliability are absent despite real reserve and outcome observations | Wire honest diagnostic signals, with native units and verified outcomes |
| INT-05 | optional: new Rev3 jobs have no Observatory consumer | Use producer-owned measurement analysis jobs on the existing cell registry |
| INT-06 | blocking: static coverage and `not_implemented` text would become stale after adapters land | Make coverage reflect initialized/exercised adapter state and expose snapshots |
| INT-07 | fyi: Organization, DevelopmentLoop, critical inheritance and Spiral are not drop-in Forest actuators | Retain explicit gaps; do not counterfeit integration or efficacy |

Initial verdict: request-changes for the missing execution, research actuator,
state continuation and visibility contracts above. Repairs use the
implementation loop under these issue IDs; they do not waive failed research.

Decision and trust boundaries: [ADR 0005](../adr/0005-observatory-framework-adapters.md).
