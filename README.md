# DREAM — Dynamic Retention Episodic Architecture for Memory

**DREAM** is a model-independent architecture for persistent, opt-in, episodic memory in AI agent systems.

The project investigates how long-running AI systems can preserve useful continuity without allowing accumulated memories to become an uncontrolled source of recursive reinforcement, semantic drift, outdated assumptions, or false coherence.

This repository preserves each major architectural version in a separate directory so that the conceptual, experimental, and implementation history remains explicit and reproducible.

## Repository versions

| Version | Primary focus | Status |
|---|---|---|
| [Version 1-0](Version%201-0/) | Original DREAM proposal: episodic units, adaptive retention, opt-in persistence, and scalable memory orchestration | Historical foundation |
| [Version 2-0](Version%202-0/) | Empirical simulations, architectural refinements, public reference implementations, and DREAM-as-a-Support (DaaS) | Published and preserved |
| [Version 3-0](Version%203-0/) | Governed memory influence, meta-memory, Hygiene Gate, contradiction handling, provenance lineage, recalibration, and auditable decision traces | Current research version |

Each version is self-contained. Later versions extend the research without silently rewriting the artifacts, assumptions, or evidence of earlier releases.

## Architectural evolution

### Version 1.0 — Adaptive episodic memory

The first version introduced DREAM as a scalable episodic-memory framework built around:

- Episodic Units;
- explicit user opt-in;
- semantic retrieval;
- adaptive retention;
- memory lifecycle management;
- infrastructure-independent orchestration.

The central question was:

> How long should a memory remain available?

### Version 2.0 — Empirical and platform-oriented architecture

Version 2.0 moved DREAM from a conceptual proposal toward an empirically grounded architectural blueprint. It added:

- quantitative retention simulations;
- storage-growth evaluation;
- energy-related cost proxies;
- refined architecture and data flows;
- public reference implementations;
- a modular Python framework;
- DREAM-as-a-Support (DaaS).

DaaS reframed DREAM as a foundational platform layer capable of exposing memory primitives to complementary cognitive architectures.

The public DREAM v2 record is available on [Zenodo](https://zenodo.org/records/18224436).

### Version 3.0 — Governed memory influence

Version 3.0 addresses a deeper problem that emerges when persistent memory begins to affect future reasoning:

> Retaining a memory does not automatically authorize it to influence the current reasoning context.

DREAM v3 separates two independent responsibilities:

1. **Retention policy** — determines whether a memory should remain available, be archived, consolidated, or pruned.
2. **Influence policy** — determines whether a retrieved memory may affect the current query and with what degree of authority.

Retrieval therefore produces a candidate, not authorization.

## December 2026 experimental extension

The [December 2026 source snapshot](Version%203-0/experimental-2026-12/) preserves DREAM Core 0.7.0, Lab 0.1.6, and the DREAM-A authority experiments (v0.1–v0.3). This is an experimental extension, not a replacement of the original v3 publication. It includes frozen code, test suites, protocols and exact model provenance. The full reproducibility artifact (including synthetic inputs and numerical evidence) is identified by [10.5281/zenodo.25731549](https://doi.org/10.5281/zenodo.25731549).

The extended campaign identified limitations as well as conditional benefits: the original primary governance hypothesis was not supported, the authority extension failed recall non-inferiority on its reserved evaluation, and contradiction handling remains unresolved. No peer-reviewed or universal superiority claim is made. Refer to the source snapshot for scope and reproduction boundaries.

## DREAM v3 core capabilities

- Independent retention and influence policies.
- Versioned Episodic Unit v3 data model.
- Auditable meta-memory contract.
- Confidence, uncertainty, contradiction, salience, and source-reliability metadata.
- Temporal validity and grounding status.
- Provenance anchors and compression lineage.
- State-aware Hygiene Gate.
- Governed context construction with authority labels.
- Contradiction detection and evidence reconciliation.
- Controlled epistemic recalibration.
- Lineage-preserving semantic consolidation.
- Non-destructive pruning analysis.
- Typed feedback events that prevent retrieval from becoming reinforcement.
- Owner-scoped storage, retrieval, and maintenance.
- Immutable canonical-JSON hash-chain decision traces.
- Conservative migration path from DREAM v2 records.
- Controlled benchmark and component-ablation framework.
- Local interactive governance playground.

## DREAM v3 architecture

The v3 execution model is divided into two planes.

### Synchronous influence plane

```text
Query
  → owner-scoped retrieval
  → Influence Policy Engine
  → Hygiene Gate
  → Governed Context Builder
  → downstream reasoning context
  → immutable decision trace
```

### Asynchronous maintenance plane

```text
Memory store
  → contradiction detection
  → evidence reconciliation
  → epistemic recalibration
  → lineage-preserving consolidation
  → pruning analysis
  → versioned memory updates and audit events
```

The Hygiene Gate may authorize, qualify, arbitrate, reduce, quarantine, consolidate, or block a memory depending on its epistemic state and query-conditioned influence.

## Repository structure

```text
dream-architecture/
├── Version 1-0/       # Original conceptual architecture
├── Version 2-0/       # Simulations, refined architecture, DaaS, and v2 implementations
├── Version 3-0/       # Governed-memory architecture and current reference core
└── README.md          # Cross-version project overview
```

A recommended structure for the current version is:

```text
Version 3-0/
├── paper/
├── architecture/
├── contracts/
├── software/
│   └── dream-v3-reference/
├── CITATION.cff
├── LICENSE_SCOPE.md
├── RELEASE_NOTES.md
├── REPRODUCIBILITY.md
├── ZENODO_PUBLICATION_GUIDE.md
└── SHA256SUMS
```

## Run DREAM v3

DREAM v3 requires Python 3.11 or newer and has no third-party runtime dependency.

```bash
cd "Version 3-0/software/dream-v3-reference"
python examples/run_reference_flow.py
python examples/run_maintenance_cycle.py
```

Run the complete regression suite:

```bash
python -m unittest discover -s tests -v
```

The original July reference core contains **46 unit and integration tests**. The December experimental Core 0.7.0 adds audit and temporal regressions (77 tests).

## Interactive governance playground

The local playground provides a chat-style interface for inspecting DREAM v3 in real time.

### Windows

Open:

```text
Version 3-0\software\dream-v3-reference\start_playground.bat
```

### Linux or macOS

```bash
cd "Version 3-0/software/dream-v3-reference"
sh start_playground.sh
```

The interface opens at:

```text
http://127.0.0.1:8765
```

It exposes:

- stored Episodic Units;
- retrieval candidates;
- relevance and Influence Scores;
- confidence, uncertainty, reliability, and contradiction features;
- grounding and provenance state;
- Hygiene Gate actions and reason codes;
- injected and omitted memories;
- governed context;
- immutable traces and chain integrity;
- editable memory metadata;
- real-time execution of the regression suite.

The playground uses the real DREAM v3 reference components. It does not call an external LLM or API.

## Controlled evaluation

The v3 benchmark covers seven scenario families:

- stable preference;
- changed preference;
- corrected fact;
- repeated error;
- conflicting sources;
- broken compression lineage;
- rare but critical memory.

It compares five configurations:

- no persistent memory;
- simple retrieval-augmented generation;
- permanent memory;
- a DREAM v2-style retention baseline;
- the complete DREAM v3 governance pipeline.

Within the controlled synthetic evaluation, the complete DREAM v3 configuration achieved:

| Metric | Result |
|---|---:|
| Grounding fidelity | 100% |
| False reinforcement rate | 0% |
| Continuity loss | 0% |
| Quarantine recall | 100% |

The component ablation executes 7,000 generated configuration runs. Removing retention–influence separation produced the largest degradation, reaching approximately **34.3% false reinforcement**.

These results are architecture-level evidence in a controlled synthetic environment. They do not establish generalization to natural conversations, arbitrary language models, multilingual settings, adversarial workloads, or production-scale deployments.

## Research boundaries

DREAM v3 is a research architecture and executable reference prototype. It is intended for architectural validation, controlled experimentation, and reproducible research.

It is not presented as:

- a production-ready memory service;
- a universal truth-determination mechanism;
- a complete cognitive architecture;
- a consciousness or AGI model;
- a neural-weight modification system;
- proof that the current policy weights are optimal.

In DREAM v3, **memory influence** means controlled context authorization and conditioning, not modification of model parameters.

## Licensing

DREAM v3 uses artifact-scoped dual licensing:

- **Apache License 2.0** for source code, tests, executable examples, and benchmark scripts.
- **Creative Commons Attribution 4.0 International** for papers, documentation, diagrams, specifications, and synthetic datasets.

See `Version 3-0/LICENSE_SCOPE.md` for the complete mapping.

Earlier versions remain governed by the licenses distributed with their respective artifacts.

## Citation

The original version-specific DREAM v3.0 record is [10.5281/zenodo.21444883](https://doi.org/10.5281/zenodo.21444883). Cite that record for the published architecture. Cite [DREAM v3 — Experimental Reproduction Artifacts and Benchmarks, version 1.0.0 (10.5281/zenodo.25731549)](https://doi.org/10.5281/zenodo.25731549) for the December 2026 experimental artifacts. These are distinct research records.

## Attribution

Patrick Morrison is acknowledged for conceptual discussions that helped sharpen the ideas of dynamic equilibrium, memory persistence versus memory influence, meta-memory, cognitive hygiene, contradiction pressure, and epistemic stability.

Morrison's Athena / Destiny prototype was shared under a restrictive license and is not included in DREAM v3. It was treated as conceptual reference only and was not used as the DREAM codebase. The DREAM v3 implementation was developed independently.

## Author

**Matheus Pereira da Silva**  
Independent AI Researcher

## Project status

Version 3.0 is the current research version. Versions 1.0 and 2.0 remain preserved as historical and reproducibility artifacts.
