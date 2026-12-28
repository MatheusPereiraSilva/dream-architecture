#!/usr/bin/env bash
set -euo pipefail
LAB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
EXP="$LAB/experiments/governance"
PY="$EXP/.venv-safe/bin/python"
REPO="$EXP/upstream/SAFE-Mem"
RUNS="$LAB/runs/governance"
cmd="${1:-help}"
id="${2:-piloto_30_01}"
check_run() {
 [[ "$id" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || { echo 'Nome de execução inválido.' >&2; exit 2; }
}
check_source() {
 python3.12 "$EXP/check_bundle.py" --lab "$LAB"
}
check_runtime() {
 for f in models/qwen7b.gguf models/bge-small.gguf tools/llama.cpp/build/bin/llama-server; do
  [[ -s "$LAB/$f" ]] || { printf 'Falta o artefato local: %s\nReaproveite o arquivo original da instalação DREAM_Lab; não baixe outra versão.\n' "$LAB/$f" >&2; exit 3; }
 done
}
setup() {
 check_source
 bash "$EXP/install_safe.sh"
}
ensure_setup() {
 check_source
 check_runtime
 # A instalação é autocontida; a pasta antiga de comparadores não é necessária.
 if [[ ! -x "$PY" || ! -d "$REPO/.git" ]]; then
  setup
 else
  "$PY" -c 'from ams.memory import TypedStandingMemory' || setup
 fi
}
case "$cmd" in
 doctor) check_source; check_runtime; echo "DREAM Lab disponível em $LAB";;
 setup) setup;;
 test)
  check_source
  (cd "$EXP" && FROZEN_SNAPSHOT="$LAB" python3.12 -B -m unittest -v test_pilot.py test_probe.py)
  ;;
 probe)
  check_run; ensure_setup
  "$PY" "$EXP/probe_safe.py" --lab "$LAB" --repo "$REPO" --output "$RUNS/$id"
  ;;
 pilot)
  check_run; ensure_setup
  if [[ -e "$RUNS/$id" ]]; then echo "A execução já existe: $RUNS/$id. Escolha outro nome." >&2; exit 2; fi
  rc=0
  "$PY" "$EXP/pilot.py" --lab "$LAB" --repo "$REPO" --output "$RUNS/$id" || rc=$?
  if [[ -f "$RUNS/$id/run.json" ]]; then
   "$PY" "$EXP/evaluate.py" --run "$RUNS/$id"
  else
   echo "Não foi criado run.json. Envie a mensagem de erro acima." >&2
   exit "$rc"
  fi
  echo "Relatório: $RUNS/$id/pilot_review.zip"
  exit "$rc"
  ;;
 report)
  check_run
  [[ -x "$PY" ]] || { echo 'Execute setup primeiro.' >&2; exit 2; }
  if [[ -f "$RUNS/$id/pilot_review.zip" ]]; then echo "Relatório existente: $RUNS/$id/pilot_review.zip"; exit 0; fi
  "$PY" "$EXP/evaluate.py" --run "$RUNS/$id"
  ;;
 *)
  cat <<EOF
DREAM Lab — governança de memória
  bash governance.sh doctor
  bash governance.sh setup
  bash governance.sh test
  bash governance.sh probe compatibilidade_02
  bash governance.sh pilot piloto_30_01
  bash governance.sh report piloto_30_01
A instalação será iniciada automaticamente no primeiro pilot/probe, caso necessário.
EOF
  ;;
esac
