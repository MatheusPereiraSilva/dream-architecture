# Upstream artifacts and reproducibility boundaries

| Artifact | Recorded revision / identifier | SHA-256 / notes |
|---|---|---|
| DREAM core/Lab | Core 0.7.0 / Lab 0.1.6, freeze 20261224 | Individual hashes in frozen manifests |
| DREAM-A | v0.1, v0.2, v0.3, 20261228 | Exact individual manifests; v0.2 selected after development |
| Qwen2.5-7B-Instruct GGUF | bartowski/Qwen2.5-7B-Instruct-GGUF; cbb359826916fce274d03a9ee3859f400d2b6f1a; Q4_K_M | da5c9930891bea8fef464ab3827008e1c461000d9911be8da474e0c6772f4689 |
| BGE-small-en-v1.5 GGUF Q8_0 | CompendiumLabs/bge-small-en-v1.5-gguf; d32f8c040ea3b516330eeb75b72bcc2d3a780ab7 | ec38e8da142596baa913124ae50550de284b6916bf59577ef2f0cb9660c2f514 |
| Llama 3.1 8B Instruct GGUF | bartowski/Meta-Llama-3.1-8B-Instruct-GGUF; c17199b442aed9e7c9935d2a1b36ad9e1c0416a0; Q4_K_M | f2be3e1a239c12c9f3f01a962b11fb2807f8032fdb63b0a5502ea42ddef55e44 |
| Mistral 7B Instruct v0.3 GGUF | bartowski/Mistral-7B-Instruct-v0.3-GGUF; 61fd4167fff3ab01ee1cfe0da183fa27a944db48; Q4_K_M | 1270d22c0fbb3d092fb725d4d96c457b7b687a5f5a715abe1e818da303e562b6 |
| llama.cpp | b13435, 0c93da0d76cbbb62489684e048407cfeff73bd31 (full commit supplied by author; matches frozen build short commit) | Original llama-server binary hash b7172acd1d42945990847084598741a1184f863aa763f7e4a18aba7512a466ff |
| SAFE-Mem | LVenum/SAFE-Mem e6cbe4a428c0dc057bc28ced90d4684d620c56d5 | Apache 2.0 upstream; git blob manifest in source |
| LoCoMo | snap-research/locomo 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376 | 79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4 |
| LongMemEval-short-cleaned | Hugging Face xiaowu0162/longmemeval-cleaned revision 98d7416c24c778c2fee6e6f3006e7a073259d48f; evaluator 9e0b455f4ef0e2ab8f2e582289761153549043fc | d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442 |
| Native comparators | mem0ai 2.2.1, graphiti-core 0.31.2; Kuzu 0.11.3; Qdrant client 1.20.1 | Original requirements and reference environment included |

Original DREAM v3.0 research record (author-confirmed DOI): https://doi.org/10.5281/zenodo.21444883. The experimental reproduction artifact, version 1.0.0, has the separate DOI https://doi.org/10.5281/zenodo.25731549.

Sources: https://github.com/MatheusPereiraSilva/dream-architecture; https://github.com/ggml-org/llama.cpp; https://github.com/LVenum/SAFE-Mem; https://github.com/snap-research/locomo; https://github.com/xiaowu0162/LongMemEval; https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned; https://huggingface.co/CompendiumLabs/bge-small-en-v1.5-gguf. Original corpora and upstream software are not redistributed. The LongMemEval code repository advertises MIT; do not presume all underlying dialogue data share that license. Obtain model weights from the original publisher/provider and verify the exact digests and applicable usage conditions. This is a reference snapshot, not a fully self-contained binary image.

The code's original download.sh downloads the historical 3B Qwen artifact, not the 7B used in the final campaign. Do not substitute it. The 7B model SHA-256 was independently re-read by the author on the original machine on 2026-12-28 and matches the archived digest. All three GGUF source URLs and pinned revisions were recovered from the author’s shell history. Their publicly displayed SHA-256 values match the respective archived digests. For Mistral the main file page displays the matching file commit; its pinned file page could not be retrieved directly by the web reader. The Qwen local GGUF metadata confirms Qwen2.5 7B Instruct, quantization version 2 and file type 15. See model_provenance.json for the exact URLs, licenses and verification scope; no weights were downloaded again. Prepared embeddings may differ across builds; original prepared-file hashes are in the freeze manifest. Use documented corpus/embedding artifacts and record whether a reconstruction differs.
