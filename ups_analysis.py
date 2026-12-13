#!/usr/bin/env python3
"""
UPS conversion losses and regional CO2e
Produces every number, table and figure the draft leaves as a placeholder.

Usage
-----
python ups_analysis.py --ups energystar_ups.csv --egrid egrid2023_data.xlsx --out results

Optional:
  --egrid-csv regions.csv     Use a hand-made CSV instead of the eGRID workbook
                              (columns: region, co2e_total, co2e_nonbaseload; lb/MWh;
                               include a row named US for the national average).
  --regions CAMX,ERCT,...     Force a region list instead of the automatic quartile rule.
  --load-kw 100               Critical load for the primary scenario (kW).
  --alt-hours 6000            Alternative annual operating hours for sensitivity.
  --n-boot 10000              Bootstrap resamples.
  --min-kw 0                  Keep only UPS with rated output >= this (kW).
  --config min|max            ENERGY STAR tested configuration (default min).
  --mode lowest|highest       Input-dependency mode (default lowest = most protective).
  --only-vfi                  Keep only products with a VFI (double-conversion) mode.

The script prints the detected column names first. If any detection is wrong,
edit COLUMN_OVERRIDES below and re-run.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LOADS = [25, 50, 75, 100]
LB_TO_KG = 0.453592

# The same certified products are listed under more than one brand name.
# Liebert is a Vertiv brand; ENERGY STAR lists identical models under both.
BRAND_ALIASES = {"Liebert": "Vertiv", "Vertiv, Liebert": "Vertiv", "Liebert, Vertiv": "Vertiv"}

# Fill these in if automatic detection picks the wrong column (exact column names).
COLUMN_OVERRIDES = {
    # "manufacturer": "Brand Name",
    # "model": "Model Number",
    # "rated_output": "Rated Active Output Power (W)",
    # "topology": "UPS Type",
    # "storage": "Energy Storage Technology",
    # "status": "Product Status",
    # "eff_25": "Efficiency at 25% Load (%)",
    # "eff_50": ..., "eff_75": ..., "eff_100": ...,
}


# --------------------------------------------------------------------------- #
# 1. ENERGY STAR UPS data
# --------------------------------------------------------------------------- #
def find_col(cols, patterns, exclude=()):
    for c in cols:
        lc = c.lower()
        if all(re.search(p, lc) for p in patterns) and not any(re.search(e, lc) for e in exclude):
            return c
    return None


def detect_columns(df, config="min", mode="lowest"):
    cols = list(df.columns)
    # Current ENERGY STAR UPS schema (data.energystar.gov, dataset ifxy-2uty):
    # efficiency_at_{25,50,75,100}_load_{min,max}_config_{lowest,highest}_dependency_ac
    if any(c.startswith("efficiency_at_25_load_") for c in cols):
        cfg_long = "minimum" if config == "min" else "maximum"
        m = {
            "manufacturer": "brand_name",
            "model": "model_number",
            "rated_output": f"active_output_power_rating_{cfg_long}_configuration_w",
            "topology": "topology_ac",
            "dependency": "normal_mode_s_input_dependency_characteristic_ac",
            "storage": "energy_storage_system_technology",
            "status": None,
        }
        for L in LOADS:
            m[f"eff_{L}"] = f"efficiency_at_{L}_load_{config}_config_{mode}_dependency_ac"
        m = {k: (v if v in cols or v is None else None) for k, v in m.items()}
        m.update({k: v for k, v in COLUMN_OVERRIDES.items() if v})
        return m
    m = {
        "manufacturer": find_col(cols, [r"brand|manufacturer"]),
        "model": find_col(cols, [r"model (number|name)|model$|model"], exclude=[r"family"]),
        "rated_output": find_col(cols, [r"rated", r"(active|real)?.*(output|power)", r"\(w\)|\(kw\)|watt|kw"],
                                 exclude=[r"va\)|apparent"]),
        "topology": find_col(cols, [r"topolog|ups type|input dependency|classification"]),
        "storage": find_col(cols, [r"storage|battery (type|chem)"]),
        "status": find_col(cols, [r"status|markets|date.*(discont|delist)"]),
    }
    for L in LOADS:
        m[f"eff_{L}"] = find_col(cols, [r"effic", rf"(^|\D){L}\s*%"], exclude=[r"average|weighted"])
    m.update({k: v for k, v in COLUMN_OVERRIDES.items() if v})
    return m


def to_kw(series, colname):
    s = pd.to_numeric(series.astype(str).str.replace(",", "").str.extract(r"([\d.]+)")[0], errors="coerce")
    if colname and re.search(r"\(kw\)|kw\b", colname.lower()):
        return s
    # Default: assume watts (ENERGY STAR reports W); sanity check below.
    return s / 1000.0


def to_decimal(series):
    s = pd.to_numeric(series.astype(str).str.replace("%", "").str.strip(), errors="coerce")
    return np.where(s > 1.0, s / 100.0, s)


def prepare_ups(path, min_kw, out, config="min", mode="lowest", only_vfi=False):
    df = pd.read_csv(path) if str(path).lower().endswith(".csv") else pd.read_excel(path)
    cmap = detect_columns(df, config, mode)
    print(f"\nDetected UPS columns (configuration={config}, input-dependency mode={mode}):")
    for k, v in cmap.items():
        print(f"  {k:13s} -> {v}")
    # Coverage of every AC load-point efficiency column, to justify the choice above
    cov = [c for c in df.columns if re.match(r"efficiency_at_\d+_load_.*_ac$", c)]
    if cov:
        print("\nNon-missing values per AC efficiency column (of", len(df), "records):")
        for c in cov:
            print(f"  {pd.to_numeric(df[c], errors='coerce').notna().sum():6d}  {c}")
        if cmap.get("dependency"):
            print("\nInput-dependency classes:\n" + df[cmap["dependency"]].value_counts(dropna=False).to_string())
    missing = [f"eff_{L}" for L in LOADS if not cmap[f'eff_{L}']]
    if missing:
        sys.exit(f"\nCould not find {missing}. All columns are:\n{list(df.columns)}\n"
                 "Set them in COLUMN_OVERRIDES and re-run.")

    flow = [("Original download", len(df))]
    df = df.drop_duplicates()
    flow.append(("After exact-duplicate removal", len(df)))

    d = pd.DataFrame({
        "manufacturer": df[cmap["manufacturer"]] if cmap["manufacturer"] else "unknown",
        "model": df[cmap["model"]] if cmap["model"] else df.index.astype(str),
        "rated_kW": to_kw(df[cmap["rated_output"]], cmap["rated_output"]) if cmap["rated_output"] else np.nan,
        "topology": df[cmap["topology"]] if cmap["topology"] else "unknown",
        "dependency": df[cmap["dependency"]] if cmap.get("dependency") else "unknown",
        "storage": df[cmap["storage"]] if cmap["storage"] else "unknown",
    })
    for L in LOADS:
        d[f"eff_{L}"] = to_decimal(df[cmap[f"eff_{L}"]])

    effcols = [f"eff_{L}" for L in LOADS]
    d["manufacturer"] = d["manufacturer"].replace(BRAND_ALIASES)
    d = d.drop_duplicates(subset=["manufacturer", "model"])
    flow.append(("One record per manufacturer + model", len(d)))

    # Validity: 0 < eta <= 1 ; invalid values are set missing, never imputed.
    invalid = 0
    for L in LOADS:
        bad = (d[f"eff_{L}"] <= 0) | (d[f"eff_{L}"] > 1)
        invalid += int(bad.sum())
        d.loc[bad, f"eff_{L}"] = np.nan
    # Drop records with no data for the selected mode/configuration BEFORE
    # collapsing families, so empty records are not merged with each other.
    d = d[d[effcols].notna().any(axis=1)]
    flow.append(("With at least one valid efficiency value", len(d)))

    # Product families: same manufacturer + rating + identical efficiency curve
    # are listed as several model numbers; keep one representative.
    key = ["manufacturer", "rated_kW"] + effcols
    n_family = len(d) - len(d.drop_duplicates(subset=key))
    d = d.drop_duplicates(subset=key)
    flow.append(("Collapse identical product families", len(d)))

    if only_vfi:
        # Keep products that offer a VFI (double-conversion) normal mode; with
        # --mode lowest their efficiencies are then measured in that mode.
        d = d[d["dependency"].astype(str).str.contains("Voltage and Frequency Independent", case=False)]
        flow.append(("Offers a VFI (double-conversion) mode", len(d)))
    if min_kw > 0:
        d = d[d["rated_kW"] >= min_kw]
        flow.append((f"Rated output >= {min_kw} kW", len(d)))
    complete = d.dropna(subset=effcols)
    flow.append(("Complete at all four load levels", len(complete)))

    flow_df = pd.DataFrame(flow, columns=["Processing step", "Records remaining"])
    flow_df.to_csv(out / "table1_dataset_flow.csv", index=False)
    d.to_csv(out / "ups_clean_load_specific.csv", index=False)
    complete.to_csv(out / "ups_clean_complete_case.csv", index=False)

    long = complete.melt(id_vars=["manufacturer", "model", "rated_kW", "topology", "dependency", "storage"],
                         value_vars=effcols, var_name="load", value_name="efficiency")
    long["load_fraction"] = long["load"].str.extract(r"(\d+)").astype(int) / 100
    long.drop(columns="load").to_csv(out / "ups_long_format.csv", index=False)

    meta = {"invalid_values_set_missing": invalid, "family_duplicates_removed": n_family,
            "n_manufacturers": int(complete["manufacturer"].nunique()),
            "rated_kW_min": float(complete["rated_kW"].min()), "rated_kW_max": float(complete["rated_kW"].max()),
            "rated_kW_median": float(complete["rated_kW"].median())}
    if meta["rated_kW_max"] < 0.05:
        print("WARNING: rated outputs look like kW were divided by 1000 twice; check units.")
    return d, complete, flow_df, meta


# --------------------------------------------------------------------------- #
# 2. Efficiency statistics
# --------------------------------------------------------------------------- #
def describe(d, label):
    rows = []
    for L in LOADS:
        s = d[f"eff_{L}"].dropna()
        rows.append({"Sample": label, "Load": f"{L}%", "Valid products": len(s),
                     "Mean %": 100 * s.mean(), "Median %": 100 * s.median(), "SD %": 100 * s.std(),
                     "P25 %": 100 * s.quantile(.25), "P75 %": 100 * s.quantile(.75),
                     "IQR %": 100 * (s.quantile(.75) - s.quantile(.25)),
                     "Min %": 100 * s.min(), "Max %": 100 * s.max()})
    return pd.DataFrame(rows)


def repeated_measures(complete):
    X = complete[[f"eff_{L}" for L in LOADS]].to_numpy()
    n, k = X.shape
    fr = stats.friedmanchisquare(*X.T)
    kendall_w = fr.statistic / (n * (k - 1))
    pairs = []
    for i in range(k):
        for j in range(i + 1, k):
            diff = X[:, j] - X[:, i]
            try:
                w = stats.wilcoxon(X[:, i], X[:, j], zero_method="wilcox")
                p, st = w.pvalue, w.statistic
            except ValueError:
                p, st = 1.0, np.nan
            # Matched-pairs rank-biserial correlation
            nz = diff[diff != 0]
            r = stats.rankdata(np.abs(nz))
            rbc = (r[nz > 0].sum() - r[nz < 0].sum()) / r.sum() if len(nz) else 0.0
            pairs.append({"Comparison": f"{LOADS[j]}% vs {LOADS[i]}%", "W": st, "p_raw": p,
                          "Median paired diff (pp)": 100 * np.median(diff),
                          "Rank-biserial r": rbc})
    pw = pd.DataFrame(pairs).sort_values("p_raw").reset_index(drop=True)
    m = len(pw)
    adj, running = [], 0
    for idx, p in enumerate(pw["p_raw"]):  # Holm step-down
        running = max(running, min(1.0, (m - idx) * p))
        adj.append(running)
    pw["p_Holm"] = adj
    return {"n": n, "chi2": fr.statistic, "df": k - 1, "p": fr.pvalue, "kendall_W": kendall_w}, pw


def stratified(d):
    out = []
    bins = [0, 1, 3, 10, 50, np.inf]
    labels = ["<1 kW", "1-3 kW", "3-10 kW", "10-50 kW", ">=50 kW"]
    d = d.assign(capacity_group=pd.cut(d["rated_kW"], bins=bins, labels=labels, right=False))
    for col in ["capacity_group", "topology", "dependency", "storage"]:
        for g, sub in d.groupby(col, observed=True):
            row = {"Stratifier": col, "Group": g, "N (complete)": int(sub[[f'eff_{L}' for L in LOADS]].notna().all(axis=1).sum())}
            for L in LOADS:
                row[f"Median {L}% (n)"] = f"{100*sub[f'eff_{L}'].median():.2f} ({sub[f'eff_{L}'].notna().sum()})"
            out.append(row)
    return pd.DataFrame(out)


# --------------------------------------------------------------------------- #
# 3. eGRID
# --------------------------------------------------------------------------- #
def load_egrid(path):
    """Return DataFrame region, co2e_total, co2e_nonbaseload (lb/MWh); includes 'US'."""
    xl = pd.ExcelFile(path)
    sr_sheet = next(s for s in xl.sheet_names if re.match(r"SRL\d\d", s))
    us_sheet = next((s for s in xl.sheet_names if re.match(r"US\d\d", s)), None)

    def read(sheet):
        raw = pd.read_excel(path, sheet_name=sheet, header=None, nrows=2)
        desc = [str(x).lower() for x in raw.iloc[0]]
        codes = [str(x) for x in raw.iloc[1]]
        data = pd.read_excel(path, sheet_name=sheet, header=1)
        return desc, codes, data

    def pick(desc, codes, must, avoid):
        for dsc, code in zip(desc, codes):
            if all(m in dsc for m in must) and not any(a in dsc for a in avoid):
                return code
        return None

    desc, codes, data = read(sr_sheet)
    tot = pick(desc, codes, ["co2 equivalent", "total output", "lb/mwh"], ["non-baseload", "nonbaseload", "combustion"])
    nb = pick(desc, codes, ["co2 equivalent", "non-baseload", "lb/mwh"], ["combustion"]) or \
         pick(desc, codes, ["co2 equivalent", "nonbaseload", "lb/mwh"], ["combustion"])
    reg = "SUBRGN" if "SUBRGN" in data.columns else codes[1]
    print(f"\neGRID sheet {sr_sheet}: region={reg}, CO2e total-output={tot}, CO2e nonbaseload={nb}")
    if tot is None:
        sys.exit("Could not find the CO2e total-output rate column; use --egrid-csv instead.")
    eg = pd.DataFrame({"region": data[reg], "co2e_total": pd.to_numeric(data[tot], errors="coerce"),
                       "co2e_nonbaseload": pd.to_numeric(data[nb], errors="coerce") if nb else np.nan})
    eg = eg.dropna(subset=["region", "co2e_total"])
    if us_sheet:
        d2, c2, us = read(us_sheet)
        ut = pick(d2, c2, ["co2 equivalent", "total output", "lb/mwh"], ["non-baseload", "nonbaseload", "combustion"])
        un = pick(d2, c2, ["co2 equivalent", "non-baseload", "lb/mwh"], ["combustion"])
        if ut:
            eg = pd.concat([eg, pd.DataFrame([{"region": "US", "co2e_total": float(us[ut].iloc[0]),
                                               "co2e_nonbaseload": float(us[un].iloc[0]) if un else np.nan}])])
    return eg.reset_index(drop=True)


def select_regions(eg, forced):
    if forced:
        return forced, "user-specified"
    sub = eg[eg["region"] != "US"].copy()
    chosen = ["CAMX"]
    rule = []
    for q, name in [(0.125, "lowest quartile (nearest P12.5)"), (0.5, "median"),
                    (0.875, "highest quartile (nearest P87.5)")]:
        target = sub["co2e_total"].quantile(q)
        cand = sub[~sub["region"].isin(chosen)].iloc[(sub[~sub["region"].isin(chosen)]["co2e_total"] - target).abs().argsort()]
        chosen.append(cand["region"].iloc[0])
        rule.append(f"{cand['region'].iloc[0]} = {name}, target {target:.0f} lb/MWh")
    chosen.append("US")
    return chosen, "; ".join(rule)


# --------------------------------------------------------------------------- #
# 4. Scenario calculations
# --------------------------------------------------------------------------- #
def annual_loss_mwh(eta, load_kw, hours):
    return load_kw * (1 / eta - 1) * hours / 1000


def tonnes(mwh, rate_lb):
    return mwh * rate_lb * LB_TO_KG / 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ups", required=True)
    ap.add_argument("--egrid")
    ap.add_argument("--egrid-csv")
    ap.add_argument("--regions")
    ap.add_argument("--load-kw", type=float, default=100)
    ap.add_argument("--hours", type=float, default=8760)
    ap.add_argument("--alt-hours", type=float, default=6000)
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--min-kw", type=float, default=0)
    ap.add_argument("--only-vfi", action="store_true",
                    help="Keep only products with a VFI (double-conversion) normal mode")
    ap.add_argument("--config", choices=["min", "max"], default="min",
                    help="ENERGY STAR tested configuration (min or max)")
    ap.add_argument("--mode", choices=["lowest", "highest"], default="lowest",
                    help="Input-dependency mode: lowest = most protective (e.g. double conversion), highest = most efficient (e.g. eco)")
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)

    d, complete, flow, meta = prepare_ups(a.ups, a.min_kw, out, a.config, a.mode, a.only_vfi)
    if len(complete) < 10:
        sys.exit(f"Only {len(complete)} complete-case products; too few for the planned analysis.")

    # ---- Table II
    t2 = pd.concat([describe(complete, "complete-case"), describe(d, "load-specific")])
    t2.round(3).to_csv(out / "table2_efficiency_by_load.csv", index=False)
    fr, pw = repeated_measures(complete)
    pw.to_csv(out / "posthoc_wilcoxon_holm.csv", index=False)
    stratified(d).to_csv(out / "stratified_medians.csv", index=False)

    # ---- Efficiency cases (complete-case sample, principal analysis)
    eff = {case: {L: complete[f"eff_{L}"].quantile(q) for L in LOADS}
           for case, q in [("P25 (worse)", .25), ("median", .5), ("P75 (better)", .75)]}
    eff_ls = {L: d[f"eff_{L}"].median() for L in LOADS}  # load-specific medians

    # ---- Table III
    rows = []
    for L in LOADS:
        e = eff["median"][L]
        rows.append({"UPS loading": f"{L}%", "Rated capacity kW": a.load_kw / (L / 100),
                     "Median efficiency %": 100 * e, "Input kW": a.load_kw / e,
                     "Power loss kW": a.load_kw * (1 / e - 1),
                     "Annual loss MWh": annual_loss_mwh(e, a.load_kw, a.hours),
                     "Annual loss MWh (P25 eff)": annual_loss_mwh(eff["P25 (worse)"][L], a.load_kw, a.hours),
                     "Annual loss MWh (P75 eff)": annual_loss_mwh(eff["P75 (better)"][L], a.load_kw, a.hours)})
    t3 = pd.DataFrame(rows)
    t3.round(3).to_csv(out / "table3_annual_losses.csv", index=False)

    # Manual check printed for the paper's validation step
    e50 = eff["median"][50]
    print(f"\nHand check (50% loading): eta={e50:.4f}; P_in={a.load_kw}/{e50:.4f}={a.load_kw/e50:.3f} kW; "
          f"loss={a.load_kw/e50 - a.load_kw:.3f} kW; x8760/1000={annual_loss_mwh(e50, a.load_kw, a.hours):.3f} MWh")

    # ---- Bootstrap (resample products)
    X = complete[[f"eff_{L}" for L in LOADS]].to_numpy()
    idx = rng.integers(0, len(X), size=(a.n_boot, len(X)))
    boot_med = np.median(X[idx], axis=1)  # n_boot x 4
    boot_loss = annual_loss_mwh(boot_med, a.load_kw, a.hours)

    # ---- eGRID
    if a.egrid_csv:
        eg = pd.read_csv(a.egrid_csv)
    elif a.egrid:
        eg = load_egrid(a.egrid)
    else:
        sys.exit("Provide --egrid or --egrid-csv")
    eg.to_csv(out / "egrid_rates_used.csv", index=False)
    regions, rule = select_regions(eg, a.regions.split(",") if a.regions else None)
    print(f"Regions: {regions}\nSelection rule: {rule}")
    sel = eg.set_index("region").loc[regions]

    # ---- Table IV + bootstrap CIs
    rows, tidy = [], []
    for reg, r in sel.iterrows():
        row = {"Region": reg, "CO2e total-output lb/MWh": r["co2e_total"],
               "CO2e nonbaseload lb/MWh": r["co2e_nonbaseload"]}
        for k, L in enumerate(LOADS):
            for case in eff:
                m = annual_loss_mwh(eff[case][L], a.load_kw, a.hours)
                tidy.append({"load_fraction": L / 100, "efficiency_case": case, "region": reg,
                             "rate_type": "total-output", "annual_loss_MWh": m,
                             "CO2e_t": tonnes(m, r["co2e_total"])})
                if pd.notna(r["co2e_nonbaseload"]):
                    tidy.append({"load_fraction": L / 100, "efficiency_case": case, "region": reg,
                                 "rate_type": "nonbaseload", "annual_loss_MWh": m,
                                 "CO2e_t": tonnes(m, r["co2e_nonbaseload"])})
            t = tonnes(boot_loss[:, k], r["co2e_total"])
            lo, hi = np.percentile(t, [2.5, 97.5])
            row[f"{L}% load t"] = tonnes(annual_loss_mwh(eff["median"][L], a.load_kw, a.hours), r["co2e_total"])
            row[f"{L}% 95% CI"] = f"{lo:.2f}-{hi:.2f}"
        rows.append(row)
    t4 = pd.DataFrame(rows)
    t4.round(3).to_csv(out / "table4_regional_co2e.csv", index=False)
    tidy = pd.DataFrame(tidy)
    tidy.to_csv(out / "emissions_tidy.csv", index=False)

    # ---- Sensitivity
    sens = []
    for load_kw in [50, 100, 500]:
        for hours in [a.hours, a.alt_hours]:
            for sample, effset in [("complete-case", eff["median"]), ("load-specific", eff_ls)]:
                for L in LOADS:
                    m = annual_loss_mwh(effset[L], load_kw, hours)
                    sens.append({"critical_load_kW": load_kw, "hours": hours, "sample": sample,
                                 "loading": f"{L}%", "annual_loss_MWh": m,
                                 "US_CO2e_t": tonnes(m, sel.loc["US", "co2e_total"]) if "US" in sel.index else np.nan})
    pd.DataFrame(sens).round(4).to_csv(out / "sensitivity.csv", index=False)

    # ---- Figures
    plt.rcParams.update({"font.size": 8, "font.family": "serif", "figure.dpi": 300})  # 8 pt labels per IEEE template
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    ax.boxplot([100 * complete[f"eff_{L}"] for L in LOADS], showfliers=True,
               flierprops={"markersize": 2}, medianprops={"color": "black"})
    ax.set_xticks(range(1, 5), [f"{L}%" for L in LOADS])
    ax.set_xlabel("UPS loading (% of rated output)"); ax.set_ylabel("Efficiency (%)")
    fig.tight_layout(); fig.savefig(out / "fig1_efficiency_boxplot.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    med = t3["Annual loss MWh"]; lo = t3["Annual loss MWh (P75 eff)"]; hi = t3["Annual loss MWh (P25 eff)"]
    ax.bar(t3["UPS loading"], med, color="#4C72B0", yerr=[med - lo, hi - med], capsize=3)
    ax.set_xlabel("UPS loading (% of rated output)"); ax.set_ylabel("Annual conversion loss (MWh/yr)")
    fig.tight_layout(); fig.savefig(out / "fig2_annual_loss.png"); plt.close(fig)

    # Fig. 3 in two shapes: page-wide (LaTeX figure*) and single-column (Word).
    for fname, size, ncol in [("fig3_regional_co2e.png", (7, 2.8), 4),
                              ("fig3_regional_co2e_col.png", (3.5, 2.8), 2)]:
        fig, ax = plt.subplots(figsize=size)
        w = 0.8 / len(LOADS); x = np.arange(len(regions))
        for k, L in enumerate(LOADS):
            ax.bar(x + (k - 1.5) * w, t4[f"{L}% load t"], w, label=f"{L}% loading")
        ax.set_xticks(x, regions); ax.set_xlabel("eGRID subregion")
        ax.set_ylabel("Annual CO$_2$e (t/yr)")
        ax.set_ylim(0, 1.3 * float(t4[[f"{L}% load t" for L in LOADS]].to_numpy().max()))
        ax.legend(fontsize=7, ncol=ncol, loc="upper left", frameon=False)
        fig.tight_layout(); fig.savefig(out / fname); plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    ax.fill_between(LOADS, t3["Annual loss MWh (P75 eff)"], t3["Annual loss MWh (P25 eff)"], alpha=.3,
                    label="Interquartile product range")
    ax.plot(LOADS, t3["Annual loss MWh"], "o-", label="Median product")
    ax.set_xticks(LOADS); ax.set_xlabel("UPS loading (%)"); ax.set_ylabel("Annual conversion loss (MWh/yr)")
    ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(out / "fig4_sensitivity_band.png"); plt.close(fig)

    # ---- Sentences for the paper
    L25, L75 = t3.iloc[0], t3.iloc[2]
    t_med = {L: t4[f"{L}% load t"] for L in LOADS}
    regs_only = t4[t4["Region"] != "US"]
    ratio = regs_only["CO2e total-output lb/MWh"].max() / regs_only["CO2e total-output lb/MWh"].min()
    rng_all = tidy[(tidy.rate_type == "total-output")]
    nb = tidy[tidy.rate_type == "nonbaseload"]
    sig = [f"{r.Comparison}: median diff {r['Median paired diff (pp)']:.2f} pp, Holm p={r.p_Holm:.3g}, r={r['Rank-biserial r']:.2f}"
           for _, r in pw.iterrows()]
    summary = f"""# Values to paste into the draft

## Dataset (Section II-A, IV-A, Table I)
{flow.to_string(index=False)}
Manufacturers: {meta['n_manufacturers']}; rated output {meta['rated_kW_min']:.3g}-{meta['rated_kW_max']:.3g} kW (median {meta['rated_kW_median']:.3g} kW).
Identical product-family records collapsed: {meta['family_duplicates_removed']}. Efficiency values outside (0,1] set missing: {meta['invalid_values_set_missing']}.

## Efficiency (Section IV-B)
Median efficiency 25% -> 75% load: {100*eff['median'][25]:.2f}% -> {100*eff['median'][75]:.2f}% (difference {100*(eff['median'][75]-eff['median'][25]):+.2f} pp).
Friedman test (n = {fr['n']}): chi2({fr['df']}) = {fr['chi2']:.2f}, p = {fr['p']:.3g}, Kendall's W = {fr['kendall_W']:.3f}.
Post-hoc Wilcoxon signed-rank, Holm-corrected:
- """ + "\n- ".join(sig) + f"""

## Annual losses (Section IV-C, {a.load_kw:g} kW, {a.hours:g} h)
""" + "\n".join(f"- {r['UPS loading']}: eta {r['Median efficiency %']:.2f}%, loss {r['Power loss kW']:.2f} kW, {r['Annual loss MWh']:.2f} MWh/yr (IQR {r['Annual loss MWh (P75 eff)']:.2f}-{r['Annual loss MWh (P25 eff)']:.2f})" for _, r in t3.iterrows()) + f"""
Extra loss at 25% vs 75% loading: {L25['Annual loss MWh'] - L75['Annual loss MWh']:.2f} MWh/yr.

## Regions (Section II-B, IV-D)
Selected: {', '.join(regions)}. Rule: {rule}.
Highest/lowest selected-region emission ratio: {ratio:.2f}x.
Emissions range over all loadings, product IQR and selected regions: {rng_all.CO2e_t.min():.2f}-{rng_all.CO2e_t.max():.2f} t CO2e/yr.
Median-product range across regions at 25% loading: {t_med[25][t4.Region!='US'].min():.2f}-{t_med[25][t4.Region!='US'].max():.2f} t/yr.

## Nonbaseload sensitivity (Section IV-E)
""" + (f"Nonbaseload-rate estimates: {nb.CO2e_t.min():.2f}-{nb.CO2e_t.max():.2f} t/yr (compare with total-output above)."
       if len(nb) else "Nonbaseload rates not available in the eGRID file provided.") + """

Files: table1-4 CSVs, posthoc_wilcoxon_holm.csv, stratified_medians.csv, sensitivity.csv, fig1-4 PNG.
"""
    (out / "paper_values.md").write_text(summary)
    print("\n" + summary)
    json.dump({"friedman": fr, "efficiency_cases": {c: {str(k): v for k, v in e.items()} for c, e in eff.items()},
               "regions": regions, "selection_rule": rule, **meta},
              open(out / "run_metadata.json", "w"), indent=2, default=float)


if __name__ == "__main__":
    main()
