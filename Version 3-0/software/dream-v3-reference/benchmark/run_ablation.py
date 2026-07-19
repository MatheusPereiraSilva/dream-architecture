from argparse import ArgumentParser
from pathlib import Path
import json

from ablation_core import run

HERE=Path(__file__).parent
p=ArgumentParser(); p.add_argument("--dataset",type=Path,default=HERE/"datasets/synthetic_v0.1.json"); p.add_argument("--seeds",type=int,default=10); p.add_argument("--variants",type=int,default=20); p.add_argument("--output",type=Path); p.add_argument("--markdown",type=Path); args=p.parse_args()
report=run(args.dataset,seeds=args.seeds,variants_per_scenario=args.variants)
if args.output: args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(report,indent=2)+"\n")

def pct(x): return "—" if x["mean"] is None else f"{100*x['mean']:.1f}% [{100*x['ci95_low']:.1f}, {100*x['ci95_high']:.1f}]"
if args.markdown:
    rows=[]
    for name,m in report["metrics"].items(): rows.append(f"| {name} | {pct(m['grounding_fidelity'])} | {pct(m['false_reinforcement_rate'])} | {pct(m['continuity_loss'])} | {pct(m['quarantine_recall'])} | {m['mean_context_characters']['mean']:.1f} |")
    text=f"""# DREAM v3 Component Ablation Report

- Seeds: {report['seeds']}
- Variants per scenario family: {report['variants_per_scenario']}
- Generated scenarios per configuration: {report['generated_scenarios_per_config']}
- Total configuration runs: {report['row_count']}

Values are mean percentages with approximate 95% confidence intervals across seeds.

| Configuration | Grounding fidelity | False reinforcement | Continuity loss | Quarantine recall | Mean context chars |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Ablation semantics

- `FULL_V3`: complete governed pipeline.
- `NO_RETENTION_INFLUENCE_SEPARATION`: retrieval implies injection, approximating v2-style availability without an independent influence policy.
- `NO_HYGIENE_GATE`: InfluenceScore threshold is used without state-aware authorization.
- `NO_LINEAGE`: provenance integrity is treated as intact, removing lineage-based protection.
- `NO_RECALIBRATION`: stale/conflicted corrections are not propagated into trust-bearing metadata.

## Interpretation boundary

This is a parametrized synthetic ablation, not evidence of real-world generalization. Confidence intervals measure variation across generated seeds, not uncertainty over a naturally sampled population.
"""
    args.markdown.parent.mkdir(parents=True,exist_ok=True); args.markdown.write_text(text)
print(json.dumps(report["metrics"],indent=2))

