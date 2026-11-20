
# CarWise
### Machine Learning-Based Used-Car Valuation and Market Analysis

CarWise is a machine learning project designed to help users evaluate used-car asking prices through predictive modelling, market analysis, and comparable vehicle listings.

Instead of relying on a single predicted price, CarWise combines price estimation with uncertainty intervals, association rules, and similar-vehicle analysis to provide users with more informative and transparent insights.

> **Project status:** Under development  
> **Project type:** Academic Machine Learning Project  
> **Team size:** 2 students  
> **Development period:** November–December 2026  
> **Deadline:** December 10, 2026

---

## 1. Project Objectives

The main objective is to develop an explainable machine learning system that helps users understand whether a used car's advertised asking price is consistent with the available market evidence.

CarWise aims to:

- Estimate typical advertised asking prices based on vehicle characteristics.
- Quantify prediction uncertainty using conformal prediction.
- Discover associations between vehicle characteristics and price segments.
- Retrieve similar vehicle listings for comparison.
- Evaluate a seller's asking price against model predictions and comparable listings.
- Provide transparent explanations and evidence-based negotiation insights.

**Important:** CarWise estimates advertised asking prices, not actual transaction prices or the vehicle's true mechanical value.

## 2. Main Modules

### A. Price Estimation
Develop and compare regression models to estimate used-car asking prices.

Models under consideration:
- Ridge Regression
- Decision Tree Regressor
- Random Forest Regressor
- HistGradientBoostingRegressor

A simple group-based median baseline will also be used for comparison.

### B. Uncertainty Estimation
Apply split conformal prediction to construct prediction intervals around estimated prices.

The objective is to evaluate whether these intervals achieve their intended coverage and how their widths vary across different vehicle segments.

### C. Association Rule Mining
Use FP-Growth to discover meaningful associations between vehicle characteristics and price segments.

Rules will be evaluated using:
- Support
- Confidence
- Lift

The analysis will distinguish general brand-related price patterns from associations observed within individual brands.

### D. Similar Vehicle Retrieval
Identify comparable listings using Gower distance and nearest-neighbour methods.

Different similarity-weighting strategies will be compared to determine which produces the most useful vehicle comparisons.

### E. Asking-Price Evaluation
Compare a seller's asking price against two independent references:

1. The model's prediction interval.
2. The price distribution of comparable vehicle listings.

The system will describe whether the asking price is relatively high, low, or consistent with the available evidence.

### F. Explainability and Reliability
Evaluate model performance, feature importance, prediction interval coverage, and the reliability of generated insights.

## 3. Datasets

The project will investigate three datasets:

| Dataset | Purpose |
|---|---|
| AutoScout24 Car Listings (D1) | Primary training, calibration, testing, association rules and similarity analysis |
| European Used Cars 100k Sample (D2) | External validation and comparison |
| Sold/Delisted Listings (D3) | Optional analysis of listing price reductions, subject to data verification |

Dataset details, sources, licenses, and data-handling rules are documented in [`data/README.md`](data/README.md).

All datasets must undergo an initial quality audit before being used in experiments.

## 4. Project Architecture

CarWise follows an offline-training and application-inference architecture.

1. **Data preparation:** Audit, clean, transform, and split datasets.
2. **Model development:** Train and evaluate regression models.
3. **Market analysis:** Mine association rules and retrieve comparable listings.
4. **Integration:** Combine model predictions and market evidence.
5. **Application:** Present results through an interactive Streamlit interface.

## 5. Repository Structure

```text
CarWise/
│
├── data/
│   ├── raw/
│   ├── interim/
│   ├── processed/
│   └── README.md
│
├── notebooks/
├── src/
│   ├── data/
│   ├── features/
│   ├── models/
│   ├── association_rules/
│   ├── similarity/
│   └── evaluation/
│
├── models/
├── results/
│   ├── figures/
│   ├── metrics/
│   └── tables/
│
├── app/
│   ├── app.py
│   ├── pages/
│   └── components/
│
├── reports/
│   ├── figures/
│   └── documentation/
│
├── tests/
├── requirements.txt
├── .gitignore
└── README.md
```

## 6. Research Questions

The project investigates the following questions:

1. Which regression approach provides the most accurate asking-price estimates compared with simple baselines?
2. How well do the models generalize to unseen vehicle models and external datasets?
3. Which vehicle characteristics contribute most to price predictions?
4. Do conformal prediction intervals achieve reliable coverage across different vehicle segments?
5. Which association rules reveal meaningful price-related patterns beyond brand effects?
6. How consistent are model estimates with prices observed among comparable listings?

## 7. Technologies

- **Language:** Python
- **Data processing:** Pandas, NumPy
- **Visualization:** Matplotlib, Seaborn
- **Machine Learning:** Scikit-learn
- **Association Rules:** MLxtend
- **Similarity Analysis:** Gower distance, Nearest Neighbours
- **Application:** Streamlit
- **Development:** Jupyter Notebook, VS Code, Git and GitHub

## 8. Team

| Member | Responsibilities |
|---|---|
| Student A | Data audit and preparation, price estimation, conformal prediction, model evaluation |
| Student B | Exploratory analysis, association rules, similarity analysis, application development and documentation |

Both members will participate in integration, validation, and final evaluation.

## 9. Limitations

- The datasets contain advertised listing prices, not necessarily completed transaction prices.
- Data quality, collection periods, and geographic coverage must be verified.
- Association rules identify patterns, not causal relationships.
- Similarity results depend on the available vehicle attributes and selected distance strategy.
- Prediction intervals provide statistical coverage under assumptions; they do not guarantee accuracy for every individual vehicle.

## 10. Project Status

The project is currently in its initial setup and data-audit phase.

Upcoming milestones:
- [ ] Complete dataset audit.
- [ ] Finalize data cleaning and preprocessing.
- [ ] Perform exploratory data analysis.
- [ ] Develop and evaluate regression models.
- [ ] Implement conformal prediction.
- [ ] Develop association-rule analysis.
- [ ] Implement similar-vehicle retrieval.
- [ ] Integrate the Streamlit application.
- [ ] Perform final testing and document results.
