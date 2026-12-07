# Data inventory and usage

## Data currently present

This checkout uses the D2 European used-car listing snapshot referenced by the upstream provenance information below. The target is advertised listing price in EUR, not verified transaction price.

| File | Current role | Observed dimensions |
|---|---|---:|
| `data/raw/train-00000-of-00001 (1).parquet` | Raw D2 source | 2,003,645 × 26 |
| `data/processed/d2_cleaned.parquet` | Processed Module 1 source | 2,003,635 × 33 |
| `data/processed/module2_transactions.parquet` | Module 2 transaction input/output artifact | 1,639,534 transactions |
| `data/processed/similarity_pool.parquet` | Module 3 listing pool and forecast support reference | 1,639,534 rows |

These are observations from the current checkout and should be rechecked if the files are replaced. The raw/processed row-count difference is not silently reconciled: the training pipeline’s processed file reproduces 83 verified feed-error flags and exact saved split sizes; the current raw file produces 89 flags and is not the recorded training input.

## Provenance and license

The earlier project provenance record identifies the D2 European Used Cars 100k Sample by KTHESAT, hosted on Hugging Face, and records CC-BY-NC-4.0. The available local parquet is much larger than the dataset-card name suggests; retain the exact local file and dimensions as the operative record. Check the dataset card/license before redistribution. The older plans also referenced an AutoScout24 D1 source and a sold/delisted D3 dataset; neither is present in this checkout and neither is currently used.

- [D2 dataset card](https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample)
- [D1 reference in prior project plan](https://zenodo.org/records/17643343)
- [D3 reference in prior project plan](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market)

## Data-quality and target limitations

- Listing prices are asking prices, not observed transactions.
- Listing IDs identify records, not physical vehicles. Timestamped repeated observations for the same car are not established.
- `previous_price_eur` is available for some listings but lacks a usable paired timestamp in this snapshot.
- Trim, engine code, condition, accident/service history, and other value drivers are incomplete or unavailable.
- Similarity group keys are candidate duplicate proxies, not vehicle identity.
- D1/D3 absence is checked in the current checkout; no external-validation result is claimed.

See `notebooks/data_preparation/01_dataset_audit.ipynb` for computed schema, missingness, distributions, date and duplicate checks. See `02_cleaning_and_preprocessing.ipynb` for production normalization and the reproducible Module 1 split. Those notebooks do not overwrite datasets.
