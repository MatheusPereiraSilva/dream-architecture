# DREAM v3 Synthetic Benchmark Report

- Benchmark: 0.1
- Dataset: `dream-v3-synthetic-v0.1`
- Seed: `20260719`
- Scenarios: 7

| Baseline | Grounding fidelity | False reinforcement | Continuity loss | Quarantine precision | Quarantine recall | Mean context chars | Median latency ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO_MEMORY | 0.0% | 0.0% | 100.0% | — | — | 0.0 | 0.021 |
| SIMPLE_RAG | 42.9% | 42.9% | 57.1% | — | 0.0% | 56.9 | 0.015 |
| PERMANENT_MEMORY | 100.0% | 42.9% | 0.0% | — | 0.0% | 122.0 | 0.013 |
| DREAM_V2 | 100.0% | 42.9% | 0.0% | — | 0.0% | 122.0 | 0.012 |
| DREAM_V3 | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 124.0 | 0.443 |

## Interpretation boundary

These results validate behavior on a small deterministic synthetic dataset. They do not establish real-world generalization or statistical significance. Latency is observational and varies by environment. `—` denotes an undefined ratio with a zero denominator.

## Primary observation

Within this controlled dataset, DREAM v3 preserved all critical expected memories while preventing every labeled forbidden injection. The no-memory baseline also produced no forbidden injection, but lost all continuity; therefore the metrics must be interpreted jointly.
