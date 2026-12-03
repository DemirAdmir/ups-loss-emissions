# Data log

Raw files live in `data/raw/` and are never edited. They are not committed to git;
download them with the commands below and check the SHA-256 checksums.

## ENERGY STAR Certified Uninterruptible Power Supplies

- Publisher: U.S. EPA ENERGY STAR program
- Dataset ID: `ifxy-2uty` (data.energystar.gov)
- URL: https://data.energystar.gov/resource/ifxy-2uty.csv?$limit=50000
- Downloaded on: 2026-12-03 (10:49 CET)
- Saved as: `data/raw/energystar_ups.csv` (973 KB)
- Records: 911 (898 after one record per brand + model; 684 after collapsing identical product families; 637 complete at all four load points)
- SHA-256: `000210981f0da57636b1ff497ec9c86ed2bc4c04e015476f44f9a7af30f6a537`
- Download command:
  ```bash
  curl -L -o data/raw/energystar_ups.csv 'https://data.energystar.gov/resource/ifxy-2uty.csv?$limit=50000'
  ```
- Columns used (main analysis: minimum configuration, lowest input-dependency mode):
  - `brand_name`, `model_number`
  - `active_output_power_rating_minimum_configuration_w`
  - `topology_ac`, `normal_mode_s_input_dependency_characteristic_ac`
  - `energy_storage_system_technology`
  - `efficiency_at_{25,50,75,100}_load_min_config_lowest_dependency_ac`
- Note: the dataset is updated continuously, so a later download may differ.
  The checksum above identifies the exact version used in the paper.

## EPA eGRID

- Publisher: U.S. Environmental Protection Agency
- Release: eGRID2023 (data year 2023), revision 2, published June 2025
- Page: https://www.epa.gov/egrid/download-data
- URL: https://www.epa.gov/system/files/documents/2025-06/egrid2023_data_rev2.xlsx
- Downloaded on: 2026-12-03 (10:49 CET)
- Saved as: `data/raw/egrid2023_data_rev2.xlsx` (20 MB)
- Units: imperial (lb/MWh); the metric file was not used
- SHA-256: `895cd81dd8662406189ad8adf5a2578dcb362cdb5cff7cca81b10ee6bd2447c6`
- Download command:
  ```bash
  curl -L -o data/raw/egrid2023_data_rev2.xlsx 'https://www.epa.gov/system/files/documents/2025-06/egrid2023_data_rev2.xlsx'
  ```
- Sheets used: `SRL23` (subregions), `US23` (U.S. average)
- Fields used: subregion code, CO2e total-output emission rate (lb/MWh),
  CO2e non-baseload output emission rate (lb/MWh)

## Verify

```bash
shasum -a 256 data/raw/*
```
