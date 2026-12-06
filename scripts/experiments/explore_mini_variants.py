
import pandas as pd

pool = pd.read_parquet("data/processed/similarity_pool.parquet")

mini = pool[
    (pool["make_clean"] == "mini") &
    (pool["model_clean"] == "one")
].copy()

print("TOTAL MINI ONE-NORMALIZED LISTINGS:", len(mini))

print("\nPOWER DISTRIBUTION")
print(
    mini["power_hp"]
    .describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95])
)

print("\nMOST COMMON POWER VALUES")
print(mini["power_hp"].value_counts(dropna=False).head(20))

print("\nMOST COMMON VERSIONS")
print(mini["version"].value_counts(dropna=False).head(30).to_string())

print("\nPOWER AND VERSION COMBINATIONS")

print(
    mini.groupby(["power_hp", "version"], dropna=False)
    .size()
    .reset_index(name="count")
    .sort_values("count", ascending=False)
    .head(40)
    .to_string(index=False)
)

print("\nBODY TYPE DISTRIBUTION")
print(mini["body_type_std"].value_counts(dropna=False))

print("\nSAMPLE LISTINGS")
print(
    mini[
        [
            "id", "version", "reg_year", "power_hp",
            "body_type_std", "fuel_std", "transmission_std",
            "price_eur",
        ]
    ]
    .head(20)
    .to_string(index=False)
)
