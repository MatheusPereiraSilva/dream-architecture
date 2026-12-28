#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then echo "Execute ./install.sh primeiro."; exit 1; fi
if [[ $# -eq 0 ]]; then
 echo "DREAM Lab — laboratório local"
 echo "  ./start.sh doctor"
 echo "  ./start.sh prepare"
 echo "  ./start.sh plan primeiro --preset smoke"
 echo "  ./start.sh run primeiro"
 echo "  ./start.sh report primeiro"
 echo "  ./start.sh plan piloto --preset pilot"
 echo "  ./start.sh plan completo --preset full"
 exit 0
fi
exec .venv/bin/python lab.py "$@"
