# r51.0 Patch Package

Copy the folders in this zip into the project root, preserving paths.

Files included:

- research/edge_evidence_reconstruction_r51.py
- data/edge_evidence_reconstruction_r51.py
- data/extended_public_aggtrade_collection_r51.py
- tests/test_edge_evidence_reconstruction_r51.py
- tools/audit_r51_edge_evidence_reconstruction.py
- docs/R51_EDGE_EVIDENCE_RECONSTRUCTION.md
- APPLY_R51_PATCH.ps1

Minimum validation:

```powershell
python tools/audit_r51_edge_evidence_reconstruction.py
python -m unittest tests.test_edge_evidence_reconstruction_r51
```

Run local reconstruction from available memory artifacts:

```powershell
python -u -m data.edge_evidence_reconstruction_r51 --overwrite-output --progress
```

Optional public-data smoke collection:

```powershell
python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --smoke
```

Full collection target:

```powershell
python -u -m data.extended_public_aggtrade_collection_r51 --overwrite-output --progress --target-trades-per-symbol 1000000 --max-pages-per-symbol 1100
```
