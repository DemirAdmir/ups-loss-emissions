# ups-loss-emissions

Analysis code for the paper

> A. Demir and M. Duerod, "Regional Greenhouse Gas Emissions from Load-Dependent Conversion Losses in Uninterruptible Power Supplies," 26th International Symposium INFOTEH-JAHORINA, March 2027.

The code combines load-point efficiency data for ENERGY STAR certified UPS products with U.S. EPA eGRID2023 subregional emission rates, and produces every number, table and figure in the paper.

## Contents

| File | Purpose |
|---|---|
| `ups_analysis.py` | Main analysis: data preparation, Tables I–V, Figs. 1–3, statistics |
| `size_check.py` | Capacity sensitivity: Spearman correlations and the ≥50/≥100 kW rows of Table V |
| `tests/test_verification.py` | Checks the formulas by hand and checks the results against the paper |
| `DATA_LOG.md` | Data sources, download commands and SHA-256 checksums |
| `VERIFICATION.md` | How the code was written and verified, including AI assistance |

## Reproduce the paper

Requires Python 3.11 or later.

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

1. Download the two data files into `data/raw/` with the commands in [`DATA_LOG.md`](DATA_LOG.md), and check the checksums. The raw data are not stored in this repository.
2. Run the analysis:

```bash
python ups_analysis.py --ups data/raw/energystar_ups.csv \
    --egrid data/raw/egrid2023_data_rev2.xlsx --only-vfi --min-kw 10 --out results
python size_check.py results/ups_clean_complete_case.csv --out results
```

3. Check the results against the paper:

```bash
python -m pytest -v
```

All 14 tests should pass. The formula tests always run; the result tests are skipped until step 2 has been run.

The ENERGY STAR dataset is updated continuously. A later download may contain different products and give slightly different numbers; the checksum in `DATA_LOG.md` identifies the exact version used in the paper.

## Citation

If you use this code, please cite the paper above and this repository (version `v1.0-infoteh2027`).

## Licence

MIT, see [`LICENSE`](LICENSE).
