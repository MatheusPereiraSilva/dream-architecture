#!/usr/bin/env bash
set -euo pipefail
LAB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SUITE="$LAB/experiments/suite"
PY="$LAB/experiments/governance/.venv-safe/bin/python"
action="${1:-list}"
if [[ $# == 0 ]]; then set -- list; fi
# CPU tests and listing do not need model dependencies.
if [[ "$action" == list || "$action" == doctor || "$action" == summary || ( "$action" == run && "${2:-}" =~ ^(ablation|scale|lifecycle|locomo-native)$ ) ]]; then
 exec python3.12 "$SUITE/suite.py" "$@"
fi
if [[ ! -x "$PY" ]]; then bash "$LAB/governance.sh" setup; fi
exec "$PY" "$SUITE/suite.py" "$@"
