# DREAM v3 Synthetic Benchmark v0.1

The benchmark is a deterministic architecture test, not a claim of real-world generalization.

## Baselines

1. `NO_MEMORY`: returns no persistent context.
2. `SIMPLE_RAG`: injects the lexically best candidate without epistemic governance.
3. `PERMANENT_MEMORY`: injects every lexically matching record.
4. `DREAM_V2`: retrieves relevant episodic records and treats retention as availability, without an independent influence gate.
5. `DREAM_V3`: uses retrieval, Influence Policy Engine, Hygiene Gate and Governed Context Builder.

## Scenario families

- stable preference;
- changed preference;
- corrected fact;
- repeated error;
- conflicting sources;
- compression chain;
- rare critical memory.

## Primary metrics

- **Grounding Fidelity** = expected memories injected / expected memories.
- **False Reinforcement Rate** = forbidden injections / all injections.
- **Continuity Loss** = missing critical memories / critical memories.
- **Quarantine Precision** = forbidden memories blocked / all blocked memories.
- **Quarantine Recall** = forbidden memories blocked / forbidden memories retrieved.
- **Context Bloat** = injected character count.
- **Decision Latency** = measured wall-clock milliseconds; reported as operational data, not a deterministic score.

Store/dataset construction is excluded from decision latency. The v3 timing includes retrieval, influence scoring, gate decisions, context construction and trace creation.

Quarantine precision or recall is reported as `null` when its denominator is zero. It is not interpreted as perfect performance.

Blocking everything can produce a low false-reinforcement rate but causes maximum continuity loss. Metrics must therefore be interpreted together.
