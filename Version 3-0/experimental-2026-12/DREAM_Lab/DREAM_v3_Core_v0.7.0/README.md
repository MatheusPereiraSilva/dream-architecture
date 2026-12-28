# DREAM v3 — Dynamic Retention Episodic Architecture for Memory

Reference Core v0.7.0 (experimental temporal influence candidate) for the governed episodic-memory architecture.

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

## v0.6.1 audit remediation

- Owner-scoped deletion clears all recorded versions and transitive descendants, including dependencies from historical lineage; in-memory tombstones reject restoration of deleted IDs or recorded descendants. A deletion-requested record passed to `put` triggers deletion and returns `None`. Normal `put` returns a StoredVersion.
- Broken provenance vetoes conflict arbitration and stale-memory rules.
- Influence decisions bind to an entire validated memory snapshot. Context injection requires a real trace-backed gate decision bound to that snapshot and query. Direct callers must pass `query=...` to `gate.decide` before building context. Standalone gate inspection without a query remains supported but cannot authorize context injection.
- The reference pipeline scans ranked matches past blocked candidates until its authorized-candidate limit is reached (or the matches end). The playground uses this pipeline.
- The exploratory audit's eight checks and the 59-test expanded regression suite pass. The original base and ablation deterministic metrics are unchanged.

These are reference-core corrections, not proof of production safety. The in-memory tombstones do not persist across process restarts, and deletion cannot retract previously emitted context, unknown copies, backups or external LLM state. Hash-chain integrity is not a trusted external audit anchor. Use the pipeline for synchronized retrieval and context construction; detached low-level memory snapshots are not a current-store authorization. The lexical backfill still does not solve paraphrase recall, token-budget exhaustion or arbitrary retrieval-scale workloads. The new trace lookup protocol and query-bound authorization must be adopted by other integrations; the separately distributed memory laboratories are not patched by this core-only package.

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


## v0.7.0 — valid-time temporal influence

The optional `TemporalValidity(valid_from, valid_until, superseded_only)` metadata
is independent of TTL and storage tier. Time intervals are half-open
[start, end), and date-time strings require a timezone. `as_of` is an explicit
query parameter, defaulting to current UTC in the governed pipeline (not a date
extracted from natural language). Direct gate calls on time-scoped records
without an as_of fail closed. Untimed legacy records retain their behavior.

```python
from dream_v3 import TemporalValidity
# Define only after independent evidence verification of historical supersession.
old_memory.temporal_validity = TemporalValidity(
    "2024-01-01T00:00:00Z", "2026-01-01T00:00:00Z", superseded_only=True)
store.put(old_memory)
result = pipeline.run(owner_id="alice", query="previous valve material",
                      as_of="2025-01-01T00:00:00Z")
```

A STALE memory is not rehabilitated merely by being old. Only a closed interval
with upstream-verified supersession, intact provenance and source anchors can
pass the other unchanged epistemic thresholds within the requested period.
Deletion, quarantine, broken lineage and strong contradiction remain vetoes.
Gate traces and manifests bind the exact normalized query time as well as the
query and memory snapshot. Time-scoped entries carry explicit temporal labels,
the interval and the requested date into the model context. Retrieval does not
renew TTL, confidence, or storage duration.

Current limitations: metadata must be provided by a trusted, evidence-validating
upstream caller; the core does not infer the interval or verify the underlying
evidence automatically. Valid time is not transaction-time/bitemporal history.
The reference playground is not updated with temporal editing controls.
Ordinary retrieval still omits archived/pruned memories. Legacy consolidation
rejects temporal records, and legacy maintenance defers them (logged); direct
legacy reconciliation rejects timed conflict input. Interval-aware consolidation
and automated contradiction resolution are separate future work. Do not use
this as a full end-to-end temporal memory production implementation.

Validation: 77 unit tests (59 original + 18 temporal regressions). Legacy
seven-scenario benchmark and 7,000-config ablation are unchanged except runtime
measurements. See validation/temporal_* files and sibling comparative bundle.
