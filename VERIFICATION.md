# Code provenance and verification

This document records how the analysis code was written and how it was checked, as disclosed in the paper's acknowledgment.

## AI assistance

Claude (Anthropic) was used to help write parts of the analysis code and for language editing of the paper. The authors designed the study, chose every method and parameter, ran all analyses and are responsible for all results.

| File | Origin |
|---|---|
| `ups_analysis.py` | Written by the authors with AI assistance for parts of the code |
| `size_check.py` | Drafted with AI assistance; reviewed and run by the authors |
| `replace_figures.py` | Drafted with AI assistance; reviewed and run by the authors |
| `tests/test_verification.py` | Drafted with AI assistance; reviewed and run by the authors |

## How the code was verified

1. **Formulas checked by hand.** The loss formula, Eqs. (1)–(3), and the emission formula, Eq. (4), are checked against independent hand calculations in `tests/test_verification.py` (Part A). One example, at 50% loading: η = 0.9570, P_in = 100/0.9570 = 104.493 kW, loss = 4.493 kW, × 8760 h / 1000 = 39.361 MWh. The script prints this example each time it runs.
2. **Results recomputed independently.** The principal-sample medians are recomputed directly from the cleaned data, separately from the script's own summary code, and compared with the paper (Part B).
3. **Every number in the paper compared with the result files.** Tables I, III, IV and V and the Spearman correlations are tested against the values printed in the paper (Part B).
4. **Raw records checked by hand.** Three products (smallest, median and largest rating) were traced from the raw ENERGY STAR file to the cleaned data, and their annual losses at 25% loading were calculated by hand as 876 × (1/η25 − 1):

| Product (brand, model) | Rated kW | η25 | η75 | Hand loss 25% (MWh) | Script loss 25% (MWh) | Match |
|---|---|---|---|---|---|---|
| Ablerex Electronics, MP410K0DCALA | 10 | 0.940 | 0.944 | 55.91 | 55.91 | Yes |
| Vertiv (also listed as Liebert), 51SA030QAA | 30 | 0.955 | 0.966 | 41.28 | 41.28 | Yes |
| Fuji Electric, UPS7400WX-T3U/1000 | 1000 | 0.963 | 0.972 | 33.66 | 33.66 | Yes |

5. **Data integrity.** Raw files are identified by SHA-256 checksums (`DATA_LOG.md`) and are never edited; every cleaning step is counted in Table I.
6. **Second author review.** The code and results were reviewed by the co-author.

## Issue found during verification

The hand check of raw records (step 4) showed that model 51SA030QAA appears in the ENERGY STAR file under both Liebert and Vertiv, with identical values. Liebert is a Vertiv brand, and 42 products in the principal sample were listed under both names (some records as "Vertiv, Liebert"), so they were counted twice: 150 instead of 103 products. Version v1.1 assigns all Liebert records to Vertiv before duplicates are removed (`BRAND_ALIASES` in `ups_analysis.py`), and `test_no_cross_brand_duplicates` guards against the problem returning. All results in the paper were recomputed. The main loading and regional results were unchanged; the sample size (103 products from 15 brands), the statistics and the capacity-sensitivity values were updated.

## Verification record

| Check | Done by | Date | Result |
|---|---|---|---|
| `python -m pytest -v` | A. Demir | 2026-12-13 | 15 passed (v1.1, after duplicate fix) |
| Hand check of three raw records (table above) | A. Demir | 2026-12-13 | 3/3 match raw file and script; found Liebert/Vertiv duplicates |
| Paper numbers compared with `results/` | A. Demir | 2026-12-13 | Covered by tests; 15 passed |
| Code review by co-author | | | |
