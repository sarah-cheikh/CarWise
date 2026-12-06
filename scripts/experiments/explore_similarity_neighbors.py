import pandas as pd
from src.similarity.finder import SimilarListingFinder

pool = pd.read_parquet("data/processed/similarity_pool.parquet")
finder = SimilarListingFinder(pool)

row = pool.sample(n=100, random_state=42)
row = row.loc[
    (row["make_clean"] == "mini") &
    (row["model_clean"] == "one")
].iloc[0]

result = finder.query(
    row.to_dict(),
    k=20,
    strategy="domain",
    exclude_group_id=row["normalized_listing_group_id"],
)

features = [
    "vehicle_age",
    "mileage_km",
    "power_hp",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "seller_country",
]

neighbors = result.neighbors.copy()
neighbors["available_features"] = (
    neighbors[features].notna().sum(axis=1)
)

for threshold in [5, 6, 7]:
    filtered = neighbors[
        neighbors["available_features"] >= threshold
    ]

    print(f"\nMinimum completeness: {threshold}/7")
    print("Retained listings:", len(filtered))

    if len(filtered):
        print("Median price:", filtered["price_eur"].median())
        print("P25:", filtered["price_eur"].quantile(0.25))
        print("P75:", filtered["price_eur"].quantile(0.75))
