# DREAM Lab — unified research suite
Frozen DREAM Core 0.7.0 / Lab 0.1.6 (24 December 2026).
One repository. All planned experiments have one central command. Existing
30-case pilot is preserved, not rerun. Models, compiled llama.cpp, installed
Python environments, external data, downloaded upstream repositories and
runs remain local and are excluded from Git. No patches to the frozen core.

## Install/update once
Merge the complete ZIP into ~/Documentos/DREAM_Lab without overwriting existing
files (use unzip -n). Do not delete your existing models, compiled server,
virtual environments, prepared data, or past runs. The previous governance
runtime is reused. No other ZIP is required between these commands.
The launcher installs the shared SAFE-Mem environment if absent. Existing
local weights remain prerequisites; external benchmark datasets and their
official code are fetched on demand with pinned repositories and recorded
dataset revisions/hashes. Internet is only needed for setup/downloads unless
you explicitly request the paid judge.

    cd ~/Documentos/DREAM_Lab
    bash dream.sh list
    bash dream.sh doctor

## Run one experiment at a time
    bash dream.sh run governance300
    bash dream.sh run governance1000
    bash dream.sh run locomo
    bash dream.sh run longmemeval
    bash dream.sh run locomo-native
    bash dream.sh run ablation
    bash dream.sh run scale
    bash dream.sh run lifecycle
    bash dream.sh run generalization --model ~/Documentos/DREAM_Lab/models/OTHER.gguf --name generalization-other-01

For each run, send runs/suite/<stage>-01/review.zip. New attempts must have
unique --name. No run overwrites another; existing pilot run stays in
runs/governance. Optional replay: bash dream.sh run governance30.

### What each actually measures
- governance300: 300 new cases, 50 per family, 900 units. Same validated
  DREAM/SAFE-Mem/RAG adapter and evaluator. Original 30 are not included.
  Based on pilot duration, ≈24 min extrapolation; 90 min soft limit.
- governance1000: 1,000 reserved synthetic cases, 3,000 units. Disjoint
  generated labels/topics/IDs, same 6 template-based families and methods;
  167 cases for four families and 166 for two. 4-hour limit checked between
  cases. This is held-out template-based evaluation, not independent
  real-world confirmation or the finalized eight-family DMGB.
- generalization: same 300 cases with a user-supplied alternate GGUF,
  same three systems and seed. Model SHA recorded before execution. To
  satisfy original plan try at least one or two other model families.
  No automatic model downloads or invented hashes; models not tested
  on RTX 3060 may fail.
- locomo: complete 1,986 questions, including adversarial; original frozen
  corpus, same local Qwen and embeddings, raw-turn controlled DREAM and RAG
  pipelines; official QA function from pinned commit invoked with no BERTScore
  (unused import removed). This is not native Mem0/SAFE-Mem/Graphiti
  product comparison or an official leaderboard. Coverage is reported.
- longmemeval: cleaned short 500 questions, full histories consumed in
  bounded embedding batches, original DREAM and RAG controlled pipeline,
  output in official hypothesis format. A full CPU embedding run can take
  many hours. The official QA score requires a separate judge.
- locomo-native: historical native DREAM/Mem0/Graphiti using existing lab
  runner with Qwen 7B. Its prior filter/metric and failure coverage differ
  from official LoCoMo; not an official score. Installs historical .venv
  if absent and prepares existing data if needed. Results in
  runs/suite_<name> and are not overwritten.
- ablation: existing frozen core component-ablation code (10 seeds ×
  20 variants), no LLM. Historical synthetic benchmark replication.
- scale: core reference lexical retrieval/store, 100/1,000/10,000 records,
  30 queries each, p50/p95 and peak process RSS, CPU only.
- lifecycle: frozen temporal regression plus 100 synthetic verified
  validity/current-vs-historical/delete cases, reference in-memory CPU.
  Does not establish cross-process durability, actual expiration clock,
  or a full revocation/TTL benchmark of every competing product.

## Official evaluator and resource limitations
LoCoMo official code: snap-research/locomo @ 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376.
LongMemEval official code: xiaowu0162/LongMemEval @ 9e0b455f4ef0e2ab8f2e582289761153549043fc.
The LongMemEval cleaned dataset is downloaded at resolved immutable
Hugging Face revision and checked on subsequent runs. The official
judge uses GPT-4o (paid; explicit manual consent, credential, and no
hidden automatic dispatch). If desired, after reviewing costs:
    bash dream.sh judge longmemeval-01 --allow-paid
Set OPENAI_API_KEY privately first, never commit it. Separate official_judge
output is preserved; no paid request is made by the benchmark command.
Alternative local/manual assessment may be used later but must not be
called the official result.

The local assistant has verified synthetic data constraints, frozen source
hashes and test/CPU mechanics, not the real end-to-end GPU or external
download/eval environment. The external and generalization commands may
need infrastructure troubleshooting. If a command fails, preserve its
partial results and consult the error log; do not change DREAM.

## GitHub
Only version source, scripts, manifests, synthetic data, and documentation.
Nested .gitignore protects vendor checkout, shared .venv-safe, external
datasets and evaluator environments; the original frozen .gitignore
already excludes models, llama.cpp, .venv and runs. Do not version secrets.
Run git status --short before committing. If assets are already tracked,
.gitignore doesn't untrack them; inspect without deleting any files.
The historical README remains frozen by the protocol; this README explains
the new suite. The package does not push or create a GitHub repository.
