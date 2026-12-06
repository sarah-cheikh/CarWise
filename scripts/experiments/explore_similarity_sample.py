import pandas as pd
from src.similarity.finder import SimilarListingFinder

pool = pd.read_parquet("data/processed/similarity_pool.parquet")
finder = SimilarListingFinder(pool)

sample = pool.sample(n=100, random_state=42)

results = []

for _, row in sample.iterrows():
    result = finder.query(
        row.to_dict(),
        k=20,
        strategy="domain",
        exclude_group_id=row["normalized_listing_group_id"],
    )

    distances = result.neighbors["distance"]

    results.append({
        "make": row["make_clean"],
        "model": row["model_clean"],
        "year": row["reg_year"],
        "mileage": row["mileage_km"],
        "power": row["power_hp"],
        "tier": result.tier,
        "nearest_distance": distances.min(),
        "median_distance": distances.median(),
        "mean_distance": distances.mean(),
        "p90_distance": distances.quantile(0.90),
    })

df = pd.DataFrame(results)

print("\nHighest mean distances:")
print(
    df.sort_values("mean_distance", ascending=False)
      .head(10)
      .to_string(index=False)
)

print("\nOverall distance statistics:")
print(df[[
    "nearest_distance",
    "median_distance",
    "mean_distance",
    "p90_distance",
]].describe().round(4))