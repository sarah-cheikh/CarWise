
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

for coverage in [None, 5, 6, 7]:
    result = finder.query(
        query,
        k=20,
        strategy="domain",
        min_feature_coverage=coverage,
    )

    print(f"\nMinimum coverage: {coverage}")
    print("Candidates:", result.n_candidates)
    print("Returned:", len(result.neighbors))
    print("Median:", result.price_stats.get("median"))
    print("P25:", result.price_stats.get("p25"))
    print("P75:", result.price_stats.get("p75"))
    print("Mean distance:", result.mean_distance)
