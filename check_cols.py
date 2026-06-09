import csv
from pathlib import Path

p = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv")
with p.open("r", encoding="utf-8", newline="") as f:
    headers = set(csv.DictReader(f).fieldnames or [])

logical = [
    "bybit_ls_ratio",
    "bybit_funding_z",
    "oi_price_divergence",
    "atr_pct",
    "volume_ratio_20",
]

print("=== Column check for r56.4 ===")
for name in logical:
    status = "EXISTS" if name in headers else "MISSING - needs alias"
    print(f"  {name:<35} {status}")

print()
print("=== Alias candidates ===")
aliases = {
    "bybit_ls_ratio":      "bybit_long_short_account_ratio",
    "bybit_funding_z":     "bybit_funding_zscore_30",
    "oi_price_divergence": "bybit_oi_price_divergence",
}
for logical_name, actual_name in aliases.items():
    found = "EXISTS" if actual_name in headers else "ALSO MISSING"
    print(f"  {logical_name:<35} -> {actual_name:<40} [{found}]")
