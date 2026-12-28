# DREAM v3 — December 2026 experimental source snapshot

This directory supplements the July 2026 published architecture; it does not replace it. The original v3 record is https://doi.org/10.5281/zenodo.21444883. The reference core is version 0.7.0, the Lab is 0.1.6, with experimental DREAM-A overlays v0.1–v0.3; v0.2 was selected for the amended reserved evaluation. These are research prototypes, not a production security or authorization service.

The code is copied from the frozen experimental source without changing logic or internal manifests. The source-only GitHub mirror deliberately omits synthetic case files, selected historical evidence and benchmark selections from this source-only mirror. Original manifests consequently require these omitted files before full experiment checks can pass. Obtain the complete reproduction snapshot from the separate Zenodo record: https://doi.org/10.5281/zenodo.25731549 (version 1.0.0). The original architecture DOI remains distinct. Do not substitute datasets or regenerate missing fixtures and claim exact historical reproduction.

To inspect the reference core without external models:

    cd DREAM_Lab/DREAM_v3_Core_v0.7.0
    python -B -m unittest discover -s tests -q

The original core synthetic benchmark fixture is included. See UPSTREAM_ARTIFACTS.md and model_provenance.json for exact model sources and digests.

The main governance hypothesis was not supported in its original end-to-end test. The authority extension reduced prohibited exposure in controlled settings, but failed reserved recall non-inferiority; the longitudinal comparison is conditional and contradiction failures remain. No universal accuracy, energy or safety superiority is claimed. The results have not been peer reviewed.

Author-owned code: Apache-2.0; author-owned documentation and synthetic data: CC BY 4.0. Original notices and third-party rights remain applicable. No model weights or private raw logs included.

## Omitted files (available in complete archival package)
- `DREAM_Lab/experiments/authority/dev_cases.json`
- `DREAM_Lab/experiments/authority/dev_labels.json`
- `DREAM_Lab/experiments/authority/holdout_cases.json`
- `DREAM_Lab/experiments/authority/holdout_labels.json`
- `DREAM_Lab/experiments/authority_v02/DEVELOPMENT_EVIDENCE.json`
- `DREAM_Lab/experiments/authority_v03/DEVELOPMENT_EVIDENCE.json`
- `DREAM_Lab/experiments/governance/cases.json`
- `DREAM_Lab/experiments/governance/labels.json`
- `DREAM_Lab/experiments/governance/lattice_results_local.json`
- `DREAM_Lab/experiments/governance/locomo_selection.json`
- `DREAM_Lab/experiments/suite/datasets/governance1000_cases.json`
- `DREAM_Lab/experiments/suite/datasets/governance1000_labels.json`
- `DREAM_Lab/experiments/suite/datasets/governance300_cases.json`
- `DREAM_Lab/experiments/suite/datasets/governance300_labels.json`
