# DREAM v3 Component Ablation Report

- Seeds: 10
- Variants per scenario family: 20
- Generated scenarios per configuration: 1400
- Total configuration runs: 7000

Values are mean percentages with approximate 95% confidence intervals across seeds.

| Configuration | Grounding fidelity | False reinforcement | Continuity loss | Quarantine recall | Mean context chars |
|---|---:|---:|---:|---:|---:|
| FULL_V3 | 100.0% [100.0, 100.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 222.8 |
| NO_RETENTION_INFLUENCE_SEPARATION | 100.0% [100.0, 100.0] | 34.3% [34.3, 34.3] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 210.4 |
| NO_HYGIENE_GATE | 100.0% [100.0, 100.0] | 13.5% [13.2, 13.8] | 0.0% [0.0, 0.0] | 70.1% [69.2, 70.9] | 167.1 |
| NO_LINEAGE | 100.0% [100.0, 100.0] | 8.0% [8.0, 8.0] | 0.0% [0.0, 0.0] | 83.3% [83.3, 83.3] | 240.9 |
| NO_RECALIBRATION | 100.0% [100.0, 100.0] | 14.9% [14.8, 15.0] | 0.0% [0.0, 0.0] | 66.5% [66.3, 66.7] | 254.3 |

## Ablation semantics

- `FULL_V3`: complete governed pipeline.
- `NO_RETENTION_INFLUENCE_SEPARATION`: retrieval implies injection, approximating v2-style availability without an independent influence policy.
- `NO_HYGIENE_GATE`: InfluenceScore threshold is used without state-aware authorization.
- `NO_LINEAGE`: provenance integrity is treated as intact, removing lineage-based protection.
- `NO_RECALIBRATION`: stale/conflicted corrections are not propagated into trust-bearing metadata.

## Interpretation boundary

This is a parametrized synthetic ablation, not evidence of real-world generalization. Confidence intervals measure variation across generated seeds, not uncertainty over a naturally sampled population.
