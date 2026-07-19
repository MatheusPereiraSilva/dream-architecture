# DREAM v3.0.0-rc.4

## Release scope

This release candidate advances DREAM from adaptive retention to governed memory influence. The principal architectural change is the explicit separation of the policy that determines whether and how long a memory persists from the policy that determines whether and how strongly it may influence the current reasoning context.

The official architecture name is **DREAM — Dynamic Retention Episodic Architecture for Memory**.

## Included contributions

- Versioned Episodic Unit v3 and auditable meta-memory contract.
- Independent retention and influence policies.
- State-aware Hygiene Gate with explicit reason codes and actions.
- Owner-scoped retrieval and governed context construction.
- Immutable canonical-JSON hash-chain decision trace.
- Typed feedback events that prevent retrieval from reinforcing memory authority.
- Contradiction detection, reconciliation, recalibration, lineage-preserving consolidation, and non-destructive pruning analysis.
- Conservative DREAM v2 migration fixture.
- Controlled benchmark against four baselines.
- Component ablation across 7,000 generated configuration runs.
- Architecture specification, contracts, diagrams, paper draft, and evaluation report.
- Local chat-style governance playground with live memory, gate, context, trace, and test inspection.

## Controlled results

In the seven-family synthetic base benchmark, the complete DREAM v3 configuration achieved 100% grounding fidelity, 0% false reinforcement, and 0% continuity loss. Across the generated ablation, removing retention–influence separation produced the largest false-reinforcement degradation. These results are architecture-level evidence only and do not establish natural-language, model-independent, or production-scale generalization.

## Verification status

- 46 unit and integration tests passed on 19 July 2026.
- Publication paper candidate v0.2 rendered and visually reviewed in DOCX and PDF formats.
- Base benchmark regenerated successfully.
- Ablation regenerated successfully.
- Paper draft visually reviewed after DOCX rendering: 15 pages, no clipping or overlap.

## Known limitations

- Synthetic scenarios and author-defined labels.
- Operational DREAM v2 baseline rather than direct execution of historical v2 code.
- Lexical reference retrieval.
- Extractive reference consolidation.
- No production-scale or adversarial performance claim.
- Hand-defined deterministic influence weights.

## Attribution

Patrick Morrison is credited for conceptual discussions that sharpened dynamic equilibrium, persistence versus influence, meta-memory, cognitive hygiene, contradiction pressure, and epistemic stability. His Athena / Destiny prototype is not included in this release and was not used as the DREAM v3 codebase.

## Licensing

- Source code under `software/` is licensed under Apache License 2.0.
- The paper, evaluation report, specifications, documentation, diagrams, and synthetic dataset are licensed under Creative Commons Attribution 4.0 International.
- `LICENSE_SCOPE.md` controls the mapping. Third-party material, if later added, remains subject to its own notice.
