from argparse import ArgumentParser
from pathlib import Path
import json

from benchmark_core import run

HERE=Path(__file__).parent
p=ArgumentParser(); p.add_argument("--dataset",type=Path,default=HERE/"datasets/synthetic_v0.1.json"); p.add_argument("--output",type=Path); args=p.parse_args()
report=run(args.dataset)
text=json.dumps(report,indent=2,ensure_ascii=False)
if args.output:
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(text+"\n")
print(json.dumps(report["metrics"],indent=2))

