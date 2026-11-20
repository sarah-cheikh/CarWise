
# CarWise - Dataset Documentation

This directory contains the datasets used for the CarWise machine learning project.

## 1. Dataset Organization

```text
data/
│
├── raw/          # Original downloaded datasets
├── interim/      # Intermediate cleaned or transformed data
├── processed/    # Final datasets prepared for experiments
└── README.md
```

### Data Handling

- Original datasets must remain unchanged in `raw/`.
- Intermediate transformations belong in `interim/`.
- Final experiment-ready datasets belong in `processed/`.
- Large datasets must not be committed to GitHub.
- Dataset download instructions and source references must be maintained here.

## 2. Primary Dataset: AutoScout24 Car Listings (D1)

**Source:** [Zenodo - AutoScout24 Car Listings Dataset](https://zenodo.org/records/17643343)

**DOI:** 10.5281/zenodo.17643343

**Expected filename:** `autoscout24_dataset_20251108.csv`

**Reported size:** Approximately 548.6 MB.

**Publisher-reported number of records:** Approximately 120,000 listings. The exact count must be verified during the data audit.

### Purpose

D1 is the primary dataset for:

- Regression model training and evaluation.
- Conformal prediction.
- Association rule mining.
- Similar vehicle retrieval.
- Exploratory data analysis.

### Important Features

The dataset is reported to contain information such as:

- Vehicle make and model.
- Registration date and production year.
- Asking price and currency.
- Mileage.
- Engine characteristics.
- Fuel type and transmission.
- Vehicle body type.
- Drivetrain.
- Equipment and seller-declared condition information.
- Location and seller information.

The actual schema and availability of these fields must be verified after downloading.

### Download Instructions

1. Open the Zenodo record linked above.
2. Review the dataset description and available files.
3. Download `autoscout24_dataset_20251108.csv`.
4. Place the original CSV inside:

```text
data/raw/
```

5. Do not modify the original file.

### License and Data Considerations

The Zenodo metadata indicates an MIT license. However, this does not automatically establish that the uploader has the right to redistribute all underlying AutoScout24 listing content.

Therefore:

- Cite the original dataset and its publisher.
- Do not redistribute the raw listings.
- Review the source terms before publishing derived data.
- Avoid exposing personal or identifying information.

### Data Privacy

The dataset may contain sensitive listing-related fields, including:

- VIN numbers.
- Seller names.
- Street addresses.
- Geographic coordinates.
- Free-text descriptions.

Where present, these fields must be excluded from modelling and public outputs.

VINs or other identifiers may be used temporarily for duplicate-group construction where justified. They must then be removed from modelling data.

## 3. External Validation Dataset: European Used Cars 100k Sample (D2)

**Source:** [Hugging Face - European Used Cars 100k Sample](https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample)

**Publisher:** KTHESAT

**Reported snapshot date:** October 12, 2026.

**Reported size:** 100,000 listings on the dataset card. The dataset viewer has shown a different row count, so this discrepancy must be investigated.

**License:** CC-BY-NC-4.0, as displayed on the dataset page.

### Purpose

D2 is intended for external validation rather than being merged with D1.

It will help evaluate:

- Generalization to a different dataset source.
- Model performance on shared vehicle attributes.
- Replication of selected association rules.
- Consistency with the dataset's provided price-evaluation labels.

### Important Considerations

- The dataset reportedly combines listings from mobile.de and AutoScout24.
- Some records may represent new or pre-registered vehicles.
- Missing values and inconsistent categorical labels must be investigated.
- The `price_evaluation` field must not be used as a model input or treated as verified transaction-price ground truth.

### Download Instructions

1. Open the Hugging Face dataset page.
2. Review its dataset card, files, and license.
3. Download the relevant data file or use the Hugging Face dataset-loading instructions.
4. Store the original data in:

```text
data/raw/
```

5. Record the exact file, version, and number of records used.

## 4. Optional Dataset: Sold/Delisted Listings (D3)

**Source:** [Hugging Face - European Used Cars Sold/Delisted Listings](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market)

**Publisher:** KTHESAT

**Reported size:** 679,148 listings.

**License:** CC-BY-NC-SA-4.0, as displayed on the dataset page.

### Potential Purpose

D3 may be investigated for optional analysis of:

- Listing price reductions.
- Previous versus current asking prices.
- Listing duration.
- Changes in advertised prices.

### Important Limitations

The term "sold/delisted" does not prove that a vehicle was successfully sold.

Delisting may occur for several reasons, and the available records may be incomplete or censored.

Consequently:

- Do not claim that delisted vehicles were sold.
- Do not interpret days on market as verified time-to-sale.
- Do not use this dataset unless its time fields and price changes pass the initial audit.

D3 is optional and must not delay the main project.

## 5. Initial Data Audit

Before using any dataset, perform an audit covering:

| Audit item | Objective |
|---|---|
| Row and column counts | Verify the actual dataset size and schema |
| Missing values | Identify incomplete attributes |
| Duplicate records | Detect repeated listings |
| Country distribution | Verify geographic coverage |
| Price distribution | Detect invalid prices and extreme values |
| Currency distribution | Ensure consistent currency handling |
| Vehicle condition | Separate used vehicles from new or pre-registered vehicles |
| Feature availability | Verify essential modelling attributes |
| Identifiers and PII | Identify information that must be excluded |
| Collection period | Establish whether vehicle age can be calculated reliably |

### Primary Market Scope

The initial target market is Germany, with prices expressed in EUR.

The German subset of D1 must be checked before this scope is finalized.

If the available German used-car subset is insufficient, the project scope or primary dataset must be reconsidered and documented.

## 6. Data Leakage Prevention

The following fields must not be used as predictive features when they directly reveal or mathematically determine the target price:

- Net price fields such as `price_net`, where applicable.
- VAT-related fields that directly reconstruct the target.
- Platform-generated price evaluation labels.
- Listing identifiers.
- VIN and seller identifiers.
- Other fields that encode the target price indirectly.

The final feature-selection decisions must be documented after inspecting the actual schemas.

## 7. Data Splitting and Reproducibility

- Keep duplicate listings within the same split.
- Use grouped splitting where duplicate groups are identified.
- Separate training, calibration, and test data for conformal prediction.
- Keep D2 separate for external validation.
- Record random seeds and preprocessing decisions.
- Save data audit summaries and dataset versions.

## 8. References

1. AutoScout24 Car Listings Dataset, Zenodo: https://zenodo.org/records/17643343
2. European Used Cars 100k Sample, Hugging Face: https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample
3. European Used Cars Sold/Delisted Listings, Hugging Face: https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market

Dataset descriptions, record counts, schemas, and licenses should be rechecked at the time of download.
