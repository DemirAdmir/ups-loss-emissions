# ups-loss-emissions

Analysis code for the paper

> A. Demir and M. Duerod, "Regional Greenhouse Gas Emissions from Load-Dependent Conversion Losses in Uninterruptible Power Supplies," 26th International Symposium INFOTEH-JAHORINA, March 2027.

The code combines load-point efficiency data for ENERGY STAR certified UPS products with U.S. EPA eGRID2023 subregional emission rates, and produces every number, table and figure in the paper.

![Annual CO2e from UPS conversion losses by eGRID subregion and loading](paper/figures/fig3_regional_co2e.png)

*The same conversion losses cause up to 2.9 times more emissions depending on the grid subregion (100 kW load, median product).*

## Contents

| File | Purpose |
|---|---|
| `ups_analysis.py` | Main analysis: data preparation, Tables I–V, Figs. 1–3, statistics |
| `size_check.py` | Capacity sensitivity: Spearman correlations and the ≥50/≥100 kW rows of Table V |
| `replace_figures.py` | Inserts the generated figures into the Word version of the paper |
| `tests/test_verification.py` | Checks the formulas by hand and checks the results against the paper |
| `DATA_LOG.md` | Data sources, download commands and SHA-256 checksums |
| `VERIFICATION.md` | How the code was written and verified, including AI assistance |

## Reproduce the paper

```mermaid
flowchart LR
    A[ENERGY STAR UPS data] --> C[ups_analysis.py]
    B[EPA eGRID2023] --> C
    C --> D[results/: Tables I–IV, Figs. 1–3]
    D --> E[size_check.py: Table V capacity rows]
    D --> F[tests: compare with paper]
    E --> F
```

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

All 15 tests should pass. The formula tests always run; the result tests are skipped until step 2 has been run.

The ENERGY STAR dataset is updated continuously. A later download may contain different products and give slightly different numbers; the checksum in `DATA_LOG.md` identifies the exact version used in the paper.

## Citation

If you use this code, please cite the paper above and this repository (version `v1.1-infoteh2027`).

## Licence

MIT, see [`LICENSE`](LICENSE).
