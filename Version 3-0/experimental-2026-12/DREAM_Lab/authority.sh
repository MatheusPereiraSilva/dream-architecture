#!/usr/bin/env bash
set -euo pipefail
LAB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
EXP="$LAB/experiments/authority"
case "${1:-help}" in
 doctor|test) exec python3.12 -B "$EXP/run.py" "$@" ;;
 run) 
  PY="$LAB/experiments/governance/.venv-safe/bin/python"
  if [[ ! -x "$PY" || ! -d "$LAB/experiments/governance/upstream/SAFE-Mem/.git" ]]; then
    printf 'Ambiente SAFE-Mem ausente. Execute: bash governance.sh setup\n' >&2; exit 2
  fi
  exec "$PY" -B "$EXP/run.py" "$@" ;;
 *) printf '%s\n' 'bash authority.sh doctor' 'bash authority.sh test' 'bash authority.sh run dev --name auth-dev-01' 'bash authority.sh run replay --name auth-replay-01' 'bash authority.sh run holdout --name auth-holdout-01 --dev-run auth-dev-01 --confirm-holdout';;
esac
