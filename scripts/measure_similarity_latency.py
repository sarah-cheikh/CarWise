"""Measure cold finder initialization and warm Volkswagen Golf query latency."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.similarity.finder import SimilarListingFinder

ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = ROOT / "data" / "processed" / "similarity_pool.parquet"
REPEATS = 30


def main():
    started = time.perf_counter()
    pool = pd.read_parquet(POOL_PATH, dtype_backend="pyarrow")
    loaded = time.perf_counter()
    finder = SimilarListingFinder(pool)
    initialized = time.perf_counter()
    family = pool[(pool.make_clean == "volkswagen") & (pool.model_clean == "golf")]
    if family.empty:
        raise RuntimeError("Volkswagen Golf family is absent from similarity pool")
    row = family.iloc[0]
    query = row.drop(labels=["price_eur"]).to_dict()
    group_id = row.normalized_listing_group_id
    finder.query(query, k=20, exclude_group_id=group_id)  # warm up
    samples = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        finder.query(query, k=20, exclude_group_id=group_id)
        samples.append((time.perf_counter() - t0) * 1000)
    print(f"Pool rows: {len(pool):,}")
    print(f"Parquet load: {loaded - started:.3f} s")
    print(f"Finder initialization: {initialized - loaded:.3f} s")
    print(f"Warm query repeats: {REPEATS}")
    print(f"Warm query median: {np.median(samples):.2f} ms")
    print(f"Warm query p95: {np.percentile(samples, 95):.2f} ms")
    print(f"Warm query max: {np.max(samples):.2f} ms")


if __name__ == "__main__":
    main()
