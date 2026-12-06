
import pandas as pd

from src.similarity.finder import SimilarListingFinder

pool = pd.read_parquet("data/processed/similarity_pool.parquet")
finder = SimilarListingFinder(pool)

query = {
    "make": "Mini",
    "model": "One",
    "reg_year": 2017,
    "mileage_km": 106000,
    "power_hp": 137,
    "fuel": "Petrol",
    "transmission": "Automatic",
    "seller_country": "FR",
}

q = finder.standardize_query(query)

print("\nQUERY AFTER STANDARDIZATION")
for col in [
    "make_clean", "model_clean", "version", "reg_year",
    "vehicle_age", "mileage_km", "power_hp",
    "fuel_std", "transmission_std", "body_type_std",
    "seller_country",
]:
    print(f"{col}: {q.get(col)}")

result = finder.query(
    query,
    k=30,
    strategy="domain",
)

print("\nCANDIDATE TIER:", result.tier)
print("CANDIDATES:", result.n_candidates)

columns = [
    "id",
    "make_clean",
    "model_clean",
    "version",
    "reg_year",
    "vehicle_age",
    "mileage_km",
    "power_hp",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "seller_country",
    "price_eur",
    "distance",
]

print("\nTOP 30 COMPARABLES")
print(result.neighbors[columns].to_string(index=False))

print("\nFEATURE COMPLETENESS")
coverage = (
    result.neighbors[
        [
            "vehicle_age", "mileage_km", "power_hp",
            "fuel_std", "transmission_std",
            "body_type_std", "seller_country",
        ]
    ]
    .notna()
    .sum(axis=1)
)

print(coverage.value_counts().sort_index())
