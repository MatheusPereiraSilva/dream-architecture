#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
backend="${1:-cuda}"
[[ "$backend" == cuda || "$backend" == cpu ]] || { echo "Uso: ./build_llama.sh cuda|cpu"; exit 2; }
for x in git cmake; do command -v "$x" >/dev/null || { echo "Instale $x."; exit 1; }; done
if [[ "$backend" == cuda ]]; then
  command -v nvcc >/dev/null || { echo "nvcc ausente. Instale CUDA Toolkit compatível com seu Fedora; driver NVIDIA não substitui o Toolkit."; exit 1; }
  nvidia-smi || exit 1
fi
if [[ ! -d tools/llama.cpp/.git ]]; then
  git clone --depth 1 --branch b13435 https://github.com/ggml-org/llama.cpp.git tools/llama.cpp
fi
[[ "$(git -C tools/llama.cpp rev-parse --short=9 HEAD)" == "0c93da0d7" ]] || { echo "Revisão do llama.cpp diferente de b13435. Não alterei a instalação."; exit 1; }
cuda=OFF; [[ "$backend" == cuda ]] && cuda=ON
cmake -S tools/llama.cpp -B tools/llama.cpp/build -DGGML_CUDA="$cuda" -DCMAKE_BUILD_TYPE=Release
cmake --build tools/llama.cpp/build --config Release -t llama-server -j "${BUILD_JOBS:-6}"
tools/llama.cpp/build/bin/llama-server --list-devices
