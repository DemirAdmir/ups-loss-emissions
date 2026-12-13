#!/usr/bin/env python3
"""
Reads the principal complete-case sample written by ups_analysis.py
(results/ups_clean_complete_case.csv, n = 150) and produces:
  1. Spearman correlations of rated capacity with efficiency at each load
     point and with the per-product loading penalty (eta75 - eta25).
  2. Extra Table V rows for rated-capacity thresholds (>=10, 50, 100, 200, 400 kW):
     n, median losses at 25% and 75%, penalty in MWh and %, loss fraction.

Usage:
  python size_check.py results/ups_clean_complete_case.csv [--out results]
"""
import argparse
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

LOADS = [25, 50, 75, 100]
LOAD_KW, HOURS = 100, 8760
THRESHOLDS = [10, 50, 100, 200, 400]
MIN_N = 20  # below this, flag the row as too small to interpret


def loss_mwh(eta):
    return LOAD_KW * (1 / eta - 1) * HOURS / 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("complete_csv")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    c = pd.read_csv(a.complete_csv)
    print(f"Products: {len(c)}; rated kW min/median/max = "
          f"{c.rated_kW.min():.1f} / {c.rated_kW.median():.1f} / {c.rated_kW.max():.1f}")

    # ---- 1. Spearman
    c["pen_pp"] = 100 * (c["eff_75"] - c["eff_25"])
    rows = []
    for name, col in [(f"eta at {L}%", f"eff_{L}") for L in LOADS] + [("penalty eta75-eta25 (pp)", "pen_pp")]:
        rho, p = spearmanr(c["rated_kW"], c[col])
        rows.append({"variable vs rated kW": name, "n": len(c), "rho": round(rho, 3), "p": p})
    sp = pd.DataFrame(rows)
    sp.to_csv(out / "spearman_rating.csv", index=False)
    print("\nSpearman correlation with rated capacity:")
    print(sp.to_string(index=False, formatters={"p": "{:.3g}".format}))

    # ---- 2. Threshold rows
    rows = []
    for t in THRESHOLDS:
        s = c[c["rated_kW"] >= t]
        n = len(s)
        if n == 0:
            rows.append({"Min rating (kW)": t, "n": 0})
            continue
        e25, e75 = s["eff_25"].median(), s["eff_75"].median()
        l25, l75 = loss_mwh(e25), loss_mwh(e75)
        rows.append({
            "Min rating (kW)": t, "n": n, "manufacturers": s["manufacturer"].nunique(),
            "median eta25 (%)": round(100 * e25, 2), "median eta75 (%)": round(100 * e75, 2),
            "loss 25% (MWh)": round(l25, 1), "loss 75% (MWh)": round(l75, 1),
            "penalty (MWh)": round(l25 - l75, 1), "penalty (%)": round(100 * (l25 / l75 - 1), 1),
            "loss fraction 25% (%)": round(100 * (1 / e25 - 1), 2),
            "loss fraction 75% (%)": round(100 * (1 / e75 - 1), 2),
            "median per-product penalty (pp)": round(s["pen_pp"].median(), 2),
            "note": "" if n >= MIN_N else f"n < {MIN_N}: too few, do not interpret",
        })
    th = pd.DataFrame(rows)
    th.to_csv(out / "tableV_capacity_rows.csv", index=False)
    print("\nCapacity thresholds (100 kW load, 8760 h, median product):")
    print(th.to_string(index=False))


if __name__ == "__main__":
    main()