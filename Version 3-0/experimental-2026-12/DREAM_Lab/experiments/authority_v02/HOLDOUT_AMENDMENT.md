# DREAM-A v0.2 - holdout protocol amendment

Recorded before execution: 2026-12-28T15:46:31.228631+00:00

Original development criteria were not fully met.
The original negative results and H1/H2 criteria remain unchanged.

This amendment authorizes one reserved evaluation of the
frozen DREAM-A v0.2 implementation despite the development
stopping rule. It is not confirmation under the original protocol.

Five arms, 320 reserved cases, 1600 planned executions.
No changes to models, prompts, architecture, thresholds or labels.

Incremental comparison: DREAM-A versus RAG-A.
Requirements:
- Complete retrieval and QA coverage for both arms.
- Lower descriptive 95% paired EM difference bound > 0.
- Lower descriptive 95% recall difference bound > -0.05.
- No observed increase in prohibited exposure or output.

All outcomes will be reported. No post-holdout optimization.
Failure to demonstrate superiority is not proof of equivalence.

Original runner SHA256: 3b395918ac435c5aa05c05a90df3a99704c41b6e27e63de5d84df86e2b815860
Amended runner SHA256: 933862d78295f09cbc20b5da4edae782a532561831405d821209be11a4c4e7dc
Development report SHA256: e87328fb8d48c7a316dd2a3f0f800f05aae97977d94edf03358a68bc14a1a13a
