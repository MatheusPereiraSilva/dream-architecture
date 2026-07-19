# DREAM v3 — Dynamic Retention Episodic Architecture for Memory

Reference Core v0.6 for the governed episodic-memory architecture.

Implemented:

- versioned Episodic Unit v3 domain model;
- independent retention and influence policy contracts;
- deterministic `InfluencePolicyEngine`;
- single `HygieneGate` authorization point;
- immutable, hash-addressed `DecisionTrace`;
- conservative DREAM v2 → v3 migration;
- invariant-focused unit tests.
- owner-scoped, versioned in-memory store;
- deterministic lexical retrieval that returns candidates, not authority;
- governed context builder with explicit uncertainty/conflict labels;
- end-to-end synchronous inference-memory pipeline;
- leakage and isolation tests.
- structured contradiction grouping and evidence reconciliation;
- controlled confidence recalibration;
- lineage-preserving semantic consolidation;
- non-destructive pruning recommendations;
- asynchronous maintenance cycle.
- versioned synthetic benchmark with seven scenario families;
- five comparable memory baselines;
- explicit epistemic-stability, continuity and cost metrics.
- multi-seed component ablation study with confidence intervals.

The default scoring weights are **experimental reference configuration**, not scientific conclusions. They are explicit, versioned and replaceable.

## Run

```bash
python -m unittest discover -s tests -v
python examples/run_reference_flow.py
python benchmark/run_benchmark.py --output benchmark/results/latest.json
python benchmark/run_ablation.py --output benchmark/results/ablation_latest.json --markdown benchmark/results/ablation_report.md
```

No third-party runtime dependency is required.

## Governance playground

Launch the local chat-style inspection interface:

```bash
python demo/server.py
```

The browser opens at `http://127.0.0.1:8765`. The playground exposes the real lexical retrieval, influence policy, Hygiene Gate, governed context builder, and immutable trace chain. It does not call an LLM or any external API.

On Windows, `start_playground.bat` can be opened directly. On Linux or macOS, run `sh start_playground.sh`.

## License

Source code, tests, executable examples, and benchmark scripts are licensed under the Apache License, Version 2.0. The synthetic benchmark dataset, generated results, and prose documentation are licensed under Creative Commons Attribution 4.0 International. See the release-level `LICENSE_SCOPE.md` for the complete artifact mapping.
