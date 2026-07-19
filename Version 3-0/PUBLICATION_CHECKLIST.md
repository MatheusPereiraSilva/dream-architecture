# DREAM v3 publication checklist

## Blocking author decisions

- [x] Choose the final licensing model: Apache-2.0 for code and CC BY 4.0 for content/data.
- [ ] Add the final repository URL to `CITATION.cff`.
- [ ] Confirm author name, affiliation, contact email, and ORCID.
- [ ] Decide whether the first deposit is labeled v3.0.0 or v3.0.0-rc.1.
- [ ] Confirm whether Patrick Morrison should appear only in acknowledgments or also as a non-author contributor in Zenodo metadata.

## Licensing model

Apache-2.0 applies to source code. CC BY 4.0 applies to the paper, diagrams, specifications, documentation, and synthetic dataset. The full texts and `LICENSE_SCOPE.md` are included in the release candidate.

## Scientific review

- [ ] Verify every bibliographic entry against its primary source.
- [ ] Add DOI values where available.
- [ ] Confirm the exact DREAM v2 DOI and use `isNewVersionOf` if the Zenodo version chain supports it.
- [ ] Conduct an independent review of EXPECTED and FORBIDDEN scenario labels.
- [ ] Execute historical DREAM v2 code directly or preserve the operational-baseline caveat.
- [ ] Freeze policy weights and seeds before the final benchmark run.
- [ ] Replace draft generator intervals in the paper table with exact values from the archived JSON or remove them from the table.

## Release engineering

- [ ] Remove all `__pycache__`, temporary files, and local environment artifacts.
- [ ] Add an explicit dependency lock or document that the core has no runtime dependencies.
- [ ] Run all 46 tests from a clean extraction.
- [ ] Regenerate base and ablation results from the clean extraction.
- [ ] Recompute `SHA256SUMS` after every final change.
- [ ] Tag the source repository with the exact version string.
- [ ] Archive the tagged source, not a mutable working branch.

## Zenodo deposit

- [ ] Upload the final paper, source archive, contracts, architecture, evaluation report, and checksums.
- [ ] Import and review `zenodo_metadata_draft.json` manually.
- [x] Select the final license and access rights; confirm the mixed-license scope remains visible in the Zenodo description.
- [ ] Link DREAM v2 as the previous version.
- [ ] Reserve the DOI before the final paper export if the DOI should appear inside the paper.
- [ ] Preview every file and metadata field before publishing.
- [ ] Publish only after the DOI, version, filenames, and checksums agree.
