#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p models DREAM_external_locomo
download() {
 local url="$1" target="$2" digest="$3"
 if [[ -f "$target" ]] && echo "$digest  $target" | sha256sum -c --status; then echo "Verificado: $target"; return; fi
 if [[ -f "$target" ]]; then echo "Arquivo existente com hash diferente: $target. Mova-o antes de continuar."; exit 1; fi
 curl -fL --retry 2 --continue-at - "$url" -o "$target.part"
 echo "$digest  $target.part" | sha256sum -c
 mv "$target.part" "$target"
}
download https://raw.githubusercontent.com/snap-research/locomo/main/data/locomo10.json DREAM_external_locomo/locomo10.json 79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4
download https://huggingface.co/CompendiumLabs/bge-small-en-v1.5-gguf/resolve/d32f8c040ea3b516330eeb75b72bcc2d3a780ab7/bge-small-en-v1.5-q8_0.gguf models/bge-small.gguf ec38e8da142596baa913124ae50550de284b6916bf59577ef2f0cb9660c2f514
download https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf models/qwen3b.gguf 626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d
echo "Download verificado. Execute ./start.sh prepare."
