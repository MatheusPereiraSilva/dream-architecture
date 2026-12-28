#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Explicit installation in a new isolated directory only. No changes to DREAM_Lab.
repo="$PWD/upstream/SAFE-Mem"
commit=e6cbe4a428c0dc057bc28ced90d4684d620c56d5
mkdir -p upstream
if [[ ! -e "$repo" ]]; then
  git clone --no-checkout https://github.com/LVenum/SAFE-Mem.git "$repo"
  git -C "$repo" checkout --detach "$commit"
fi
[[ "$(git -C "$repo" rev-parse HEAD)" == "$commit" ]] || { echo "Commit diferente. Não alterei o repositório existente."; exit 1; }
[[ -z "$(git -C "$repo" status --porcelain --untracked-files=no)" ]] || { echo "Arquivos versionados modificados; pare."; exit 1; }
if [[ ! -x .venv-safe/bin/python ]]; then python3.12 -m venv .venv-safe; fi
.venv-safe/bin/python -m pip install -e "$repo"
.venv-safe/bin/python -m pip check
.venv-safe/bin/python -c 'from ams.memory import TypedStandingMemory; print("SAFE-Mem import OK")'
echo "Instalado em .venv-safe, sem baixar pesos adicionais. Execute probe_safe.py."
