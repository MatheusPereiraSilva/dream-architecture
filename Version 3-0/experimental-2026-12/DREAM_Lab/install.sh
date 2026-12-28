#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3.12}"
command -v "$PYTHON" >/dev/null || { echo "Python 3.12 necessário. Instale-o no Fedora ou indique PYTHON=/caminho/python3.12."; exit 1; }
"$PYTHON" -c 'import sys; assert sys.version_info[:2]==(3,12), "Use Python 3.12"'
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install pytest
.venv/bin/python -m pip install --no-deps -e DREAM_v3_Core_v0.7.0
.venv/bin/python lab.py doctor
echo "Dependências instaladas. Próximo: ./build_llama.sh cuda"
