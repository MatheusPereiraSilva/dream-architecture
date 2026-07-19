# Reproducibility guide

## Requirements

- Python 3.11 or newer.
- No runtime dependencies are required for the reference core.
- Tests use Python's standard-library `unittest` runner.

## Test suite

From the `dream-v3-reference` directory:

```bash
python3 -m unittest discover -s tests -v
```

Expected result for release candidate 3.0.0-rc.4: 46 tests pass.

## Interactive playground

```bash
python3 demo/server.py
```

Open `http://127.0.0.1:8765`. The interface is local and does not call an LLM or external service.

## Base benchmark

```bash
python3 benchmark/run_benchmark.py \
  --output benchmark/results/latest.json
```

The base benchmark evaluates five systems across seven scenario families.

## Ablation

```bash
python3 benchmark/run_ablation.py \
  --output benchmark/results/ablation_latest.json
```

The ablation executes 10 seeds × 20 variants × 7 families × 5 configurations, totaling 7,000 runs.

## Interpretation constraints

- Seeds are perturbations from a synthetic generator, not samples from a natural population.
- Approximate intervals describe generator stability only.
- Undefined precision or recall remains undefined; it is not converted to a perfect score.
- Latency is observational for an in-memory Python reference environment.
- Regeneration can change wall-clock latency fields while leaving behavioral metrics unchanged.

## Integrity

Verify all release files from the package root:

```bash
sha256sum -c SHA256SUMS
```
