# Publishing DREAM v3 on Zenodo

## Official identity

- Architecture: **DREAM — Dynamic Retention Episodic Architecture for Memory**
- Release: **DREAM v3**
- Recommended title: **DREAM v3 — Dynamic Retention Episodic Architecture for Memory: Governed Memory through the Separation of Retention and Influence**
- Version: `3.0.0`
- Previous public record: `https://zenodo.org/records/18224436`

## Use Zenodo's version workflow

Open the existing DREAM v2 record while signed in as its owner and choose **New version**. Do not create an unrelated fresh record. Zenodo creates a draft derived from v2; publication assigns the v3 version DOI while preserving the version chain and the concept-level record relationship.

Do not publish the draft until every file and metadata field has been reviewed. A published version is permanent; later file changes require another version.

## Metadata to enter

- Resource type: Publication / Preprint, or Software if the intended primary object is the implementation. For this combined scholarly release, Publication / Preprint is recommended because the PDF paper is the primary object and the software is an accompanying artifact.
- Title: use the recommended title above verbatim.
- Publication date: the actual date on which the record will be published.
- Creators: `Pereira da Silva, Matheus`.
- Affiliation: `Independent AI Researcher`, if the author wishes to publish that affiliation.
- ORCID: add only the author's verified ORCID.
- Description: use `zenodo_metadata_draft.json` as the source, preserving the controlled-evidence limitation.
- Version: `3.0.0` for the public release. Keep `3.0.0-rc.4` only if intentionally publishing a release candidate.
- Language: English.
- Keywords: persistent AI memory; episodic memory; memory governance; provenance lineage; contradiction handling; semantic drift; epistemic stability; AI agents.
- Previous version: the Zenodo version workflow should create this relationship automatically. Confirm the v2 relationship in the preview.
- Access: Open.
- Licenses: Apache-2.0 for code and CC BY 4.0 for the paper, documentation, diagrams, and synthetic dataset. Keep `LICENSE_SCOPE.md` in the files and repeat the mixed-license statement in the description.

## Files to upload

Upload these as separate visible files so readers do not need to unpack the full archive to inspect the paper:

1. `DREAM_V3_Publication_Candidate_v0.2.pdf` — primary paper.
2. `DREAM_V3_Publication_Candidate_v0.2.docx` — editable paper source.
3. `DREAM_V3_Release_Candidate_3.0.0-rc.4.zip` — complete reproducibility package.
4. `DREAM_V3_Complete_Architecture.svg` — scalable architecture figure.
5. `DREAM_V3_Experimental_Evaluation_Report_v0.1.docx` — detailed evidence report.
6. `SHA256SUMS` — integrity manifest.

Zenodo may rename or present files in the order uploaded. Use stable, ASCII-safe filenames and avoid changing bytes after generating checksums.

## DOI sequence

If the v3 DOI must appear inside the PDF, reserve the DOI in the draft before the final paper export, insert the reserved DOI, regenerate the PDF and checksums, and then replace the draft files before publishing. If the DOI does not need to appear inside the first PDF, publish first and cite the assigned version DOI afterward.

Use the version-specific DOI when citing DREAM v3 results. Use the concept DOI only when referring to DREAM across all versions.

## Final review before Publish

- Confirm the official name is expanded identically in the title, abstract, README, citation metadata, and Zenodo description.
- Confirm the record says controlled synthetic evidence and does not imply natural or production-scale generalization.
- Confirm Patrick Morrison is acknowledged for conceptual discussion and that no restrictively licensed prototype code is included.
- Confirm the source archive contains Apache-2.0 and CC BY 4.0 texts plus `LICENSE_SCOPE.md`.
- Extract the archive, run 46 tests, and verify `sha256sum -c SHA256SUMS`.
- Preview the PDF and architecture SVG.
- Confirm creator order, spelling, affiliation, ORCID, version, date, and version relationship.
- Click Publish only after the preview is final.

## After publication

- Copy the v3 version DOI and public record URL into the repository README and `CITATION.cff`.
- Replace placeholder repository and DOI fields, then tag the repository `v3.0.0`.
- Add the v3 citation to the project website or profile.
- Preserve the deposited ZIP and checksum file unchanged.
- Any correction to deposited files should become v3.0.1 or another clearly documented version rather than silently changing the published artifact.
