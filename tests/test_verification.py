"""
Verification tests for the INFOTEH 2027 UPS paper.

Part A checks the formulas in ups_analysis.py against independent hand
calculations. It needs no data and always runs.

Part B checks that the result files in results/ reproduce the numbers printed
in the paper. It runs only after the analysis has been run (see README); the
tests are skipped if the files are missing.

Run from the repository root:
    python -m pytest -v
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import ups_analysis as ua

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"


def need(name):
    path = RES / name
    if not path.exists():
        pytest.skip(f"{name} not found; run the analysis first (see README)")
    return pd.read_csv(path)


# Part A: formulas against independent hand calculations
def test_loss_formula_matches_definition():
    # Eq. (2)-(3): P_loss = P_out (1/eta - 1); E = P_loss * H / 1000
    p_out, eta, hours = 100.0, 0.957, 8760
    p_in = p_out / eta                      # independent route via P_in
    expected = (p_in - p_out) * hours / 1000
    assert ua.annual_loss_mwh(eta, p_out, hours) == pytest.approx(expected)
    assert expected == pytest.approx(39.361, abs=1e-3)


@pytest.mark.parametrize("eta, mwh", [(0.948, 48.05), (0.957, 39.36), (0.958, 38.41), (0.955, 41.28)])
def test_table3_values_by_hand(eta, mwh):
    assert ua.annual_loss_mwh(eta, 100, 8760) == pytest.approx(mwh, abs=0.01)


def test_unit_conversion():
    assert ua.LB_TO_KG == pytest.approx(0.45359237, abs=1e-6)
    assert ua.tonnes(48.05, 429.98) == pytest.approx(48.05 * 429.98 * 0.45359237 / 1000, rel=1e-6)
    assert ua.tonnes(48.05, 429.98) == pytest.approx(9.37, abs=0.01)


def test_loss_scales_linearly_with_load_and_hours():
    base = ua.annual_loss_mwh(0.95, 100, 8760)
    assert ua.annual_loss_mwh(0.95, 300, 8760) == pytest.approx(3 * base)
    assert ua.annual_loss_mwh(0.95, 100, 4380) == pytest.approx(base / 2)


def test_regional_ratio():
    assert 1248.58 / 429.98 == pytest.approx(2.90, abs=0.005)   # SRMW / CAMX


# Part B: result files against the numbers in the paper
def test_table1_dataset_flow():
    t = need("table1_dataset_flow.csv")
    counts = t["Records remaining"].tolist()
    for n in [911, 808, 599, 295, 106, 103]:
        assert n in counts, f"{n} records not found in Table I flow"


def test_no_cross_brand_duplicates():
    # Liebert is a Vertiv brand; the same certified products must be counted once.
    c = need("ups_clean_complete_case.csv")
    assert not c["manufacturer"].astype(str).str.contains("Liebert").any()
    key = ["model", "rated_kW", "eff_25", "eff_50", "eff_75", "eff_100"]
    assert c.duplicated(subset=key).sum() == 0


def test_principal_sample_recomputed_independently():
    c = need("ups_clean_complete_case.csv")
    assert len(c) == 103
    assert c["manufacturer"].nunique() == 15
    assert c["rated_kW"].median() == pytest.approx(30.0)
    for load, paper in [(25, 94.80), (50, 95.70), (75, 95.80), (100, 95.50)]:
        assert 100 * np.median(c[f"eff_{load}"]) == pytest.approx(paper, abs=0.005)


def test_table3_annual_losses():
    t = need("table3_annual_losses.csv")
    assert t["Annual loss MWh"].tolist() == pytest.approx([48.05, 39.36, 38.41, 41.28], abs=0.01)


def test_table4_emissions():
    t = need("table4_regional_co2e.csv").set_index("Region")
    at25 = {"CAMX": 9.37, "NEWE": 11.84, "SPNO": 18.91, "SRMW": 27.21, "US": 16.80}
    at100 = {"CAMX": 8.05, "NEWE": 10.17, "SPNO": 16.25, "SRMW": 23.38, "US": 14.43}
    for region in at25:
        assert t.loc[region, "25% load t"] == pytest.approx(at25[region], abs=0.01)
        assert t.loc[region, "100% load t"] == pytest.approx(at100[region], abs=0.01)


def test_capacity_sensitivity():
    t = need("tableV_capacity_rows.csv").set_index("Min rating (kW)")
    assert t.loc[50, "n"] == 39 and t.loc[100, "n"] == 20
    assert t.loc[50, "penalty (MWh)"] == pytest.approx(4.7, abs=0.05)
    assert t.loc[100, "penalty (MWh)"] == pytest.approx(3.8, abs=0.05)


def test_spearman():
    t = need("spearman_rating.csv").set_index("variable vs rated kW")
    assert t.loc["eta at 25%", "rho"] == pytest.approx(0.673, abs=0.001)
    assert t.loc["penalty eta75-eta25 (pp)", "rho"] == pytest.approx(-0.205, abs=0.001)
