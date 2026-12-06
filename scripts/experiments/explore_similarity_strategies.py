import pandas as pd
from src.similarity.finder import SimilarListingFinder

pool = pd.read_parquet("data/processed/similarity_pool.parquet")
finder = SimilarListingFinder(pool)

row = pool.iloc[0].to_dict()
gid = row["normalized_listing_group_id"]

strategies = ["uniform", "domain", "numeric_only"]

for strategy in strategies:
    result = finder.query(
        row,
        k=20,
        strategy=strategy,
        exclude_group_id=gid,
    )

    print(f"\nStrategy: {strategy}")
    print(f"Tier: {result.tier}")
    print(f"Candidates: {result.n_candidates}")
    print(f"Median price: €{result.price_stats['median']:.2f}")
    print(f"Mean distance: {result.mean_distance:.5f}")
