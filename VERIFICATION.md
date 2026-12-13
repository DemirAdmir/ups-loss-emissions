# Code provenance and verification

This document records how the analysis code was written and how it was checked, as disclosed in the paper's acknowledgment.

## AI assistance

Claude (Anthropic) was used to help write parts of the analysis code and for language editing of the paper. The authors designed the study, chose every method and parameter, ran all analyses and are responsible for all results.

| File | Origin |
|---|---|
| `ups_analysis.py` | Written by the authors with AI assistance for parts of the code |
| `size_check.py` | Drafted with AI assistance; reviewed and run by the authors |
| `tests/test_verification.py` | Drafted with AI assistance; reviewed and run by the authors |

## How the code was verified

1. **Formulas checked by hand.** The loss formula, Eqs. (1)–(3), and the emission formula, Eq. (4), are checked against independent hand calculations in `tests/test_verification.py` (Part A). One example, at 50% loading: η = 0.9570, P_in = 100/0.9570 = 104.493 kW, loss = 4.493 kW, × 8760 h / 1000 = 39.361 MWh. The script prints this example each time it runs.
2. **Results recomputed independently.** The principal-sample medians are recomputed directly from the cleaned data, separately from the script's own summary code, and compared with the paper (Part B).
3. **Every number in the paper compared with the result files.** Tables I, III, IV and V and the Spearman correlations are tested against the values printed in the paper (Part B).
4. **Raw records checked by hand.** Products were picked from the raw ENERGY STAR file and their annual losses at 25% and 75% loading were calculated by hand, then compared with the cleaned data:

| Product (brand, model) | Rated kW | η25 | η75 | Hand loss 25% (MWh) | Script loss 25% (MWh) | Match |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |
| | | | | | | |

5. **Data integrity.** Raw files are identified by SHA-256 checksums (`DATA_LOG.md`) and are never edited; every cleaning step is counted in Table I.
6. **Second author review.** The code and results were reviewed by the co-author.

## Verification record

| Check | Done by | Date | Result |
|---|---|---|---|
| `python -m pytest -v` | A. Demir | 2026-12-13 | 14 passed (Python 3.14.0, pytest 9.2.0) |
| Hand check of three raw records (table above) | | | |
| Code review by co-author | | | |
| Paper numbers compared with `results/` | | | |
