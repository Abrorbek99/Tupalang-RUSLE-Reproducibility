# Tupalang River Basin soil erosion survey priorities (2001–2024): analysis code

**Author:** Abror Lolaev  
**Version:** 1.0.0  
**License:** MIT (original code and associated documentation only)

## Scope

This code-only release preserves seven Python/PyQGIS scripts and the pinned NumPy dependency file from the original research archive. It documents the analysis of soil erosion survey priorities in the Tupalang River Basin, Uzbekistan (2001–2024).

- `replay/`: repeat-analysis runner and analysis, summary, verification, GIS and plotting scripts.
- `visualization/Tupalang_QGIS_v2/TUPALANG.py`: QGIS figure-building script.
- `FILE_RELEASE_MANIFEST.csv`: SHA-256 checksums of the eight original files included in the release.
- `SHA256SUMS.txt`: checksums of all shipped files other than itself.

## Requirements and reproducibility

The replay scripts require Python 3.10+ and the NumPy version in `replay/requirements.txt`. A complete replay also requires the original processed input directories, reference cutoffs and the original input checksum file in `replay/`. The QGIS visualization script requires QGIS, its original project and spatial inputs; optional CMYK export requires Pillow and an appropriate colour profile.

**Required model inputs, reference results, the QGIS project, geospatial data, maps and figures are not included.** Therefore this is a code archive, not a self-contained reproducibility dataset. The input data and their redistribution rights are outside the scope of the MIT license. The seven original scripts and the dependency file are unchanged. The release was syntax- and checksum-checked, not fully replayed.

## Citation

Lolaev, A. (2026). *Tupalang River Basin Soil Erosion Survey Priorities (2001–2024): Analysis Code* (v1.0.0) [Software]. Use the version-specific DOI when available.

## Source data

Original inputs depend on third-party sources, potentially subject to separate terms: [MERIT Hydro](https://global-hydrodynamics.github.io/MERIT_Hydro/), [HydroSHEDS](https://www.hydrosheds.org/), [OpenStreetMap](https://www.openstreetmap.org/copyright), [geoBoundaries](https://www.geoboundaries.org/). No third-party datasets are redistributed here.
