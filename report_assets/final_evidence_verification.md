# CareWise Final Evidence Verification

**Inspection date:** 2026-12-10 (Africa/Algiers). This is a read-only verification note. No model was retrained, no row was removed, no experiment artifact was changed, and no report/application/notebook was edited. Focused tests were executed as requested; no full-suite run was performed.

## 1. Extreme M1 error investigation

### Method and row mapping

The analysis uses only the completed rowwise HistGradientBoosting OOF artifact `reports/experiments/module1-stage2b-dev-groupcv-seed42-20261208T134801Z/predictions.parquet`, filtered to candidate `production_rowwise_target_encoder`, and joins source fields from `data/processed/d2_cleaned.parquet`.

The current source dataset SHA-256 is `fac022d61b508c01967ae4661c7030516ea9f05e560eccce1329166f672e5e3f`, matching the Stage 2B manifest. The OOF file has 1,191,679 unique `source_row_index` values, all within the source file's 2,003,635 rows; the source `price_eur` matched `y_true_eur` for every OOF row. The index mapping is supported by `src/evaluation/module1_stage2b_runner.py` (validation frame index written to `source_row_index` at lines 702–706; source frame loaded and normalized at 164–165) and `src/data/clean_and_normalize.py` (copy preserves index at line 384). The M1 run metadata marks this as the frozen five-fold grouped development population, not a test set.

Residual is defined here as `actual advertised price − predicted advertised price`; positive values mean underprediction. The top 20 are sorted by absolute residual. The version strings below are abbreviated where indicated; other feature values are as stored, including missing values and encoding artifacts.

| Rank | Source row | Internal record ID | Make / model / version (version may be abbreviated) | Actual (€) | Predicted (€) | Residual (€) |
|---:|---:|---|---|---:|---:|---:|
| 1 | 607725 | `as24_ch_20852705` | PORSCHE / 911 / Carrera 4 GTS PDK 991.2. | 11,765,067 | 132,717 | +11,632,350 |
| 2 | 1056507 | `mc_9ef636a23b48` | Ferrari / LaFerrari / FXX K EVO | 10,000,000 | 1,482,697 | +8,517,303 |
| 3 | 151937 | `mc_15d893afa7a9` | Ferrari / LaFerrari / FXX K EVO | 10,000,000 | 1,992,335 | +8,007,665 |
| 4 | 1589198 | `mc_554d93e5b3e6` | Ferrari / Daytona / SP3 | 8,500,000 | 662,347 | +7,837,653 |
| 5 | 1051340 | `mc_ed781c216698` | Ferrari / Daytona / SP3 / a terra | 8,000,000 | 1,027,398 | +6,972,602 |
| 6 | 515741 | `mc_ff8f1d092001` | Ferrari / Daytona / SP3 | 7,300,000 | 430,124 | +6,869,876 |
| 7 | 1801660 | `mc_b4d09198e27a` | Pagani / Andere / Imola (version title abbreviated) | 7,550,000 | 755,868 | +6,794,132 |
| 8 | 1224925 | `mc_22b8daa48ade` | Ferrari / Daytona / SP3 | 7,400,000 | 831,913 | +6,568,087 |
| 9 | 1201508 | `mc_f6dafcfd4e45` | Ferrari / F40 / F80 | 6,500,000 | 770,564 | +5,729,436 |
| 10 | 173709 | `mc_13810fdc07f7` | Aston Martin / Andere / Valkyrie version title (abbreviated) | 6,545,000 | 1,017,920 | +5,527,080 |
| 11 | 143394 | `mc_4f5461fa471e` | Ferrari / Daytona / SP3 | 6,800,000 | 1,618,084 | +5,181,916 |
| 12 | 644574 | `mc_7b009adcbfa9` | Lamborghini / Huracán / Sian version title (abbreviated) | 5,500,000 | 487,989 | +5,012,011 |
| 13 | 184827 | `mc_a58d0c8b95fd` | Bugatti / Chiron / Pur Sport (version title abbreviated) | 5,533,500 | 629,737 | +4,903,763 |
| 14 | 154160 | `mc_cbe6cee43148` | Bugatti / Veyron / Chiron Pur Sport text in version | 6,300,000 | 1,446,372 | +4,853,628 |
| 15 | 148381 | `mc_8158756d272f` | Bugatti / Veyron / Chiron Pur Sport text in version | 6,300,000 | 1,504,153 | +4,795,847 |
| 16 | 1703563 | `mc_7896f0329f7a` | Lamborghini / Aventador / Centenario Roadster title (abbreviated) | 5,350,000 | 743,433 | +4,606,567 |
| 17 | 1126870 | `mc_6be309bc418d` | Lamborghini / Aventador / Centenario Roadster title (abbreviated) | 5,350,000 | 767,705 | +4,582,295 |
| 18 | 1220207 | `mc_a4389c3acf5b` | Aston Martin / Valkyrie / missing | 5,000,000 | 712,476 | +4,287,524 |
| 19 | 154148 | `mc_894139255b8a` | Bugatti / Veyron / Chiron Super Sport text in version | 4,600,000 | 534,949 | +4,065,051 |
| 20 | 883873 | `mc_c7ad967d3317` | Bugatti / Chiron / Sport | 4,600,000 | 636,083 | +3,963,917 |

Vehicle/listing fields for those same ranks:

| Rank | Registration year | Mileage (km) | Power (hp) | Fuel | Transmission | Body type | Seller country / source | Raw listing group size | OOF rows in normalized group |
|---:|---:|---:|---:|---|---|---|---|---:|---:|
| 1 | 2019 | missing | 450 | Benzin | Automatik | missing | CH / autoscout | 1 | 1 |
| 2 | 2019 | 85 | 1 | Benzin | Automatik | missing | DE / autoscout | 2 | 2 |
| 3 | 2019 | 85 | 50 | Benzin | Automatik | SportsCar | DE / mobilede | 2 | 2 |
| 4 | 2023 | 700 | 839 | Benzin | Automatik | missing | ES / autoscout | 1 | 1 |
| 5 | 2023 | 150 | 840 | Benzin | missing | Coupé | FR / autoscout | 1 | 1 |
| 6 | 2025 | 785 | 851 | Benzin | Automatik | missing | DE / autoscout | 1 | 1 |
| 7 | 2020 | 10 | 827 | Benzin | Automatik | SportsCar | DE / mobilede | 1 | 1 |
| 8 | 2025 | 200 | 851 | Benzin | Automatik | `CoupÃ©` as stored | ES / autoscout | 1 | 1 |
| 9 | 2026 | 100 | 1 | Electro/Gasolina | Automatik | missing | ES / autoscout | 1 | 1 |
| 10 | 2022 | 10 | 999 | Benzin | Halbautomatik | SportsCar | SE / mobilede | 1 | 1 |
| 11 | 2023 | 100 | 851 | Benzin | Automatik | `CoupÃ©` as stored | ES / autoscout | 1 | 1 |
| 12 | 2021 | 668 | 818 | Hybrid (Benzin/Elektro) | Halbautomatik | OtherCar | IT / mobilede | 1 | 1 |
| 13 | 2022 | 1,231 | 500 | Benzin | Automatik | SportsCar | DE / mobilede | 2 | 2 |
| 14 | 2023 | 1,583 | 500 | Benzin | Automatik | OtherCar | IT / mobilede | 1 | 1 |
| 15 | 2023 | 1,628 | 500 | Benzin | Automatik | OtherCar | IT / mobilede | 1 | 1 |
| 16 | 2018 | 252 | 770 | Benzin | Automatik | missing | DE / autoscout | 2 | 2 |
| 17 | 2018 | 252 | 770 | Benzin | Automatik | Cabrio | DE / mobilede | 2 | 2 |
| 18 | 2024 | 0 | 999 | Benzin | Automatik | `CoupÃƒÆ’Ã‚Â©` as stored | ES / autoscout | 1 | 1 |
| 19 | 2023 | 1,289 | 600 | Benzin | Automatik | OtherCar | IT / mobilede | 1 | 1 |
| 20 | 2021 | 1,800 | missing | Benzin | Automatik | missing | ES / autoscout | 1 | 1 |

### Porsche 911 record and local identifiability

The Porsche row is source index `607725`, internal ID `as24_ch_20852705`, seller country `CH`, source `autoscout`, registration year 2019, version text “Carrera 4 GTS PDK 991.2.”, 450 hp, missing mileage, stored target €11,765,067, and prediction €132,717. The OOF residual is +€11,632,350. The local source data contain no raw currency, raw price string, or source listing URL, and `price_evaluation` and `previous_price_eur` are missing for this row. The ID is a local record identifier; it does not itself provide an archived listing page. **The original listing cannot be identified or verified from the local repository evidence.** No external listing lookup was performed.

A price of this magnitude for the stored Porsche model/year is unusual and raises plausible but unverified possibilities such as currency/decimal parsing, a source/listing defect, or incorrect model/version association. The Swiss seller-country value makes currency provenance a particular question, but it does not prove that the stored number is CHF or that a conversion failed. The field is named `price_eur`, while no per-row currency evidence is retained. Do not state that this row is erroneous without external source verification.

### Is the pattern isolated?

No: it is a concentrated tail pattern, while the validity of individual prices remains unverified.

- All 20 largest absolute residuals are underpredictions (actual > predicted), with actual prices from €4.60 million to €11.77 million. The rows comprise 8 Ferrari, 5 Bugatti, 3 Lamborghini, 2 Aston Martin, 1 Porsche, and 1 Pagani record.
- The 20 rows span 18 normalized group IDs. Two normalized duplicate-proxy groups contribute two top-20 rows each; a fifth top-20 row belongs to a two-row group whose other row is outside the top 20. This is grouping evidence, not proof of physical-vehicle identity. The duplicate-proxy fields include `listing_group_id`/`listing_group_size`; project documentation warns that groups are not verified vehicle identities.
- Across the complete OOF file, 153 rows (0.0128%) have actual price ≥€1 million. 149/153 (97.4%) are underpredicted; median signed residual is +€1.291 million. These rows account for 89.44% of the total squared residual sum. The top 20 alone account for 58.24% of squared residual sum.
- The top-20 source rows have missing `previous_price_eur` and `price_evaluation`, so those fields cannot corroborate the asking prices. There are record-quality signals alongside price magnitude: e.g. LaFerrari power values of 1 and 50 hp; 999 hp entries; one Ferrari record with model `F40` and version `F80`; and several Bugatti Veyron model fields whose version text refers to Chiron. Version may contain seller-title text rather than a normalized trim; these mismatches warrant review, not automatic exclusion.
- The wider ≥€1 million group includes multiple exotic makes (60 Ferrari, 26 McLaren, 20 Bugatti, 17 Aston Martin, 11 Lamborghini, plus others), so the tail is not just the single Porsche record. At the same time, the complete group is only 153 listings and its currency/listing validity is not independently established.

Evidence paths: the exact OOF records are in `reports/experiments/module1-stage2b-dev-groupcv-seed42-20261208T134801Z/predictions.parquet`; linked source metadata is in `data/processed/d2_cleaned.parquet`; the row linkage is defined in `src/evaluation/module1_stage2b_runner.py`; data/provenance caveats are in `data/README.md` and `reports/data/carewise_dataset_provenance_v1.json`. The processed source schema has no URL/currency/raw-price fields. `data/README.md` describes targets as advertised prices and says the listing IDs identify records, not physical cars; currency/provenance confirmation at the per-listing level is unavailable.

## 2. Assessment of the M1 error-band table

The previous audit's actual-price-band OOF table can be included, **but not without a stronger qualification**. Keep the bins/counts and their computed values unchanged; add a prominent note that the top-price tail is unverified and dominates RMSE. In this rowwise OOF artifact, the ≥€100,000 band has n=27,514, MAE €45,321, RMSE €220,805, median absolute error €18,110, P95 absolute error €120,237, and mean residual +€22,087. The OOF set's overall MAE is €3,871 and RMSE €33,895. The upper band's average error and especially RMSE should not be described as representative of the ordinary listing population.

Recommended wording: “Post-hoc price-band diagnostics on five-fold grouped development OOF predictions. The highest absolute errors are concentrated in a very small high-price exotic-car tail; local metadata do not establish per-record currency or asking-price validity, and this tail dominates squared error. No observations were removed.” Do not label this as independent test performance or imply that all high-priced listings are erroneous. The historical test, Stage 2B OOF, and post-selection resplit remain separate evaluation roles.

A useful report presentation is the full band table with n, MAE, RMSE, and median/P95 absolute error, plus a footnote or companion sensitivity note about the 153 ≥€1m rows and their squared-error share. Do not silently omit the rows, cap errors, or recompute metrics after dropping them.

## 3. M3–M6 test execution results

### Command and environment

Executed on 2026-12-10 in Windows PowerShell, using the existing `carwise` Conda environment (Python 3.11.18, pytest 9.2.0; platform `win32`). The command disabled Python bytecode writes and pytest's cache provider:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
& 'C:/Users/Sarah/anaconda3/envs/carwise/python.exe' -m pytest -p no:cacheprovider `
  tests/test_similarity_engine.py `
  tests/test_carwise_service.py `
  tests/test_depreciation_forecasting_service.py `
  tests/test_deal_intelligence_service.py `
  tests/test_negotiation_session_manager.py `
  tests/test_negotiation_intelligence_service.py `
  tests/test_negotiation_explanation_service.py `
  tests/test_streamlit_live_pages.py `
  tests/test_streamlit_backend_adapter.py
```

### Results

Pytest collected 219 focused tests: **218 passed, 1 failed, 0 skipped, 0 collection errors**. The failed test was `tests/test_streamlit_live_pages.py::test_pdf_generated_from_live_record_contains_vehicle_and_analysis_values`; it stopped at `from pypdf import PdfReader` with `ModuleNotFoundError: No module named 'pypdf'`. Pytest counts this as one failed test; there were no separate test errors or collection errors. The failure is attributable to the environment's missing dependency, not an assertion showing incorrect application output. `requirements.txt` declares `pypdf>=5.0` (line 28), so the environment does not fully satisfy the declared requirements. No package was installed.

The focused M3 similarity tests, M4 conditional-forecast service tests, M5 deal-intelligence tests, M6 negotiation session/intelligence/explanation tests, `test_carwise_service.py`, and backend-adapter tests passed in this execution. The Streamlit live-page group had four passing tests and the single PDF-test import failure. These tests exercise substantial logic with synthetic fixtures, monkeypatched model/data services, and fake UI components; they are not a real application launch or production-data end-to-end evaluation. The test execution confirms the selected tests passed under this environment, subject to the one missing dependency failure; it does not validate real-world relevance, forecast accuracy, deal outcomes, or seller acceptance.

The test files inspected are `tests/test_similarity_engine.py`, `tests/test_carwise_service.py`, `tests/test_depreciation_forecasting_service.py`, `tests/test_deal_intelligence_service.py`, `tests/test_negotiation_session_manager.py`, `tests/test_negotiation_intelligence_service.py`, `tests/test_negotiation_explanation_service.py`, `tests/test_streamlit_live_pages.py`, and `tests/test_streamlit_backend_adapter.py`. The full project test suite was not run.

## 4. Exact evidence suitable for the academic report

- **M1 figure provenance:** The actual-vs-predicted and residual figures are embedded outputs of the executed cell in `notebooks/modules/01_price_estimation.ipynb` and match `reports/figures/module_01/actual_vs_predicted.png` and `reports/figures/module_01/residual_analysis.png` byte-for-byte. Label them as a 500-row reproducibly sampled subset of the historical grouped held-out test partition (split seed 42, sample seed 2026), not a development CV result. The notebook does not record a run ID, execution date, Git commit, or source SHA for that historical cell execution.
- **M1 OOF error table:** The `production_rowwise_target_encoder` errors by observed-price bands can be reported as post-hoc grouped development OOF diagnostics. State explicitly that the ≥€1m tail comprises 153 rows (0.0128%), 149 underpredictions, and 89.44% of squared error; currency/listing validity is unverified. Keep the rowwise Stage 2B results distinct from historical test and 20261207 post-selection sensitivity results.
- **M2 rules:** `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/tables/module2_global_rules_price.csv` supports rule support/confidence/lift and transaction counts. Report selected examples as descriptive associations only; the file contains global price rules and is separate from global non-price/within-brand outputs.
- **M3–M6 test evidence:** The focused execution yielded 218 passing tests and one environment-related failure as detailed above. Cite the exact test command and environment rather than saying “all tests passed.” Describe service logic tested by synthetic fixtures separately from captured notebook examples and real-world/model evaluation.

## 5. Remaining limitations and claims to avoid

- Do not call the Porsche row a confirmed currency conversion bug or erroneous listing. The local record has no currency field, source URL, or raw source price string; the original live listing cannot be verified from this repository.
- Do not call all top-20 luxury-car records invalid. Some exotic-car asking prices can be high; this audit establishes stored values, feature inconsistencies, repeated proxy groups, and model residuals, not listing truth.
- Do not present the M1 price-band table without explaining that the high-end tail dominates RMSE. Do not remove, cap, or silently exclude it.
- Do not claim untouched independent-test performance from the Stage 2B grouped OOF results; they are development CV. Do not combine them with the historical test or post-selection resplit results.
- Do not interpret normalized duplicate-proxy groups as proof of the same physical vehicle; no original listing page was located for the Porsche ID.
- Do not say all M3–M6 tests passed: the focused run had one failure because `pypdf` is absent. Do not characterize that import failure as an application assertion failure.
- Do not claim successful live Streamlit runtime, retrieval relevance accuracy, individual future depreciation prediction, deal-outcome prediction, seller acceptance, or realized negotiation savings based on these tests/examples.

