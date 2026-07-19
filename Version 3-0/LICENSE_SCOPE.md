# DREAM v3 license scope

Copyright 2026 Matheus Pereira da Silva.

This release uses two licenses. The applicable license is determined by artifact path and type.

## Apache License 2.0

The following material is licensed under the Apache License, Version 2.0, reproduced in `LICENSE-APACHE-2.0.txt`:

- All source code under `software/dream-v3-reference/src/`.
- Tests under `software/dream-v3-reference/tests/`.
- Executable examples and benchmark scripts under `software/dream-v3-reference/examples/` and `software/dream-v3-reference/benchmark/*.py`.
- Software packaging and configuration files, including `pyproject.toml`.
- Contract validation code contained in the architecture-contract archive.

SPDX identifier: `Apache-2.0`.

## Creative Commons Attribution 4.0 International

The following material is licensed under Creative Commons Attribution 4.0 International, reproduced in `LICENSE-CC-BY-4.0.txt`:

- Papers and reports under `paper/`.
- Architecture specifications and diagrams under `architecture/`.
- Documentation, release notes, ADR prose, schemas, examples, and migration documentation.
- The synthetic benchmark dataset and published machine-readable benchmark results.

SPDX identifier: `CC-BY-4.0`.

Attribution should identify Matheus Pereira da Silva, the DREAM v3 title, the released version, and the corresponding Zenodo DOI or record URL when available. Adaptations must indicate that changes were made.

## Exclusions and third-party material

Patrick Morrison's Athena / Destiny prototype is not distributed in this release and is not covered by either DREAM v3 license. Conceptual acknowledgment does not transfer or relicense his software. Any future third-party material retains its separately stated license.

If an artifact combines executable code and explanatory documentation, the code portions are Apache-2.0 and the prose, figures, and dataset portions are CC BY 4.0 unless a more specific notice states otherwise.
