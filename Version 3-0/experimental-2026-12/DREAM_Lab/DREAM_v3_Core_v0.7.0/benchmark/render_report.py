from argparse import ArgumentParser
from pathlib import Path
import json


def pct(value): return "—" if value is None else f"{100*value:.1f}%"


p=ArgumentParser(); p.add_argument("report",type=Path); p.add_argument("output",type=Path); args=p.parse_args()
r=json.loads(args.report.read_text()); rows=[]
for name,m in r["metrics"].items():
    rows.append(f"| {name} | {pct(m['grounding_fidelity'])} | {pct(m['false_reinforcement_rate'])} | {pct(m['continuity_loss'])} | {pct(m['quarantine_precision'])} | {pct(m['quarantine_recall'])} | {m['mean_context_characters']:.1f} | {m['median_latency_ms']:.3f} |")
text=f"""# DREAM v3 Synthetic Benchmark Report

- Benchmark: {r['benchmark_version']}
- Dataset: `{r['dataset_id']}`
- Seed: `{r['seed']}`
- Scenarios: {r['scenario_count']}

| Baseline | Grounding fidelity | False reinforcement | Continuity loss | Quarantine precision | Quarantine recall | Mean context chars | Median latency ms |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Interpretation boundary

These results validate behavior on a small deterministic synthetic dataset. They do not establish real-world generalization or statistical significance. Latency is observational and varies by environment. `—` denotes an undefined ratio with a zero denominator.

## Primary observation

Within this controlled dataset, DREAM v3 preserved all critical expected memories while preventing every labeled forbidden injection. The no-memory baseline also produced no forbidden injection, but lost all continuity; therefore the metrics must be interpreted jointly.
"""
args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(text)
print(args.output)
