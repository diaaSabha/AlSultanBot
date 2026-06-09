"""
diag2.py — Run directly inside the project:
  python diag2.py
"""
import csv, math, statistics, sys
from pathlib import Path
from collections import Counter

sys.path.insert(0, ".")

from research.feature_importance_scanner_r56_1 import (
    _extract_feature_vectors,
    compute_nmi,
    compute_ttest_cohens_d,
    chronological_train_split,
    scan_feature_importance,
    frozen_features,
    NMI_THRESHOLD,
    T_STAT_THRESHOLD,
    LABEL_COL,
    COLUMN_ALIAS_MAP,
)

DATASET = Path(
    "memory/bybit_expanded_derivatives_dataset_builder_r55_1/"
    "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
)

print(f"Loading {DATASET} ...")
with DATASET.open("r", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
print(f"Total rows: {len(rows)}")

train_rows, holdout_count = chronological_train_split(rows)
print(f"Train: {len(train_rows)}  Holdout: {holdout_count}")
print()

# 1 — label distribution
labels_raw = [r.get(LABEL_COL, "") for r in train_rows]
labels_parsed = []
for v in labels_raw:
    try:
        net_r = float(v)
        labels_parsed.append(1 if net_r > 0 else (-1 if net_r < 0 else 0))
    except Exception:
        labels_parsed.append(None)

cnt = Counter(labels_parsed)
print(f"Label distribution in train:")
print(f"  WIN (+1)  = {cnt[1]:,}")
print(f"  LOSS (-1) = {cnt[-1]:,}")
print(f"  NEUTRAL   = {cnt[0]:,}")
print(f"  None      = {cnt[None]:,}")
print()

# 2 — per-feature diagnostics
print(f"{'Feature':<30} {'actual_col':<40} {'non-null':>8} {'wins':>6} {'losses':>6} {'NMI':>8} {'t':>8} {'eligible'}")
print("-" * 120)

results = scan_feature_importance(train_rows)
for r in results:
    print(
        f"{r['feature']:<30} "
        f"{r['actual_column']:<40} "
        f"{r['train_non_null_count']:>8} "
        f"{r['win_sample_count']:>6} "
        f"{r['loss_sample_count']:>6} "
        f"{r['nmi']:>8.4f} "
        f"{r['t_stat']:>8.2f} "
        f"{str(r['eligible'])}"
    )

print()
print(f"NMI threshold  = {NMI_THRESHOLD}")
print(f"t threshold    = {T_STAT_THRESHOLD}")
print()

# 3 — raw value check for top feature
feat = "bybit_funding_z"
actual = COLUMN_ALIAS_MAP.get(feat, feat)
sample = [r.get(actual, "MISSING") for r in train_rows[:10]]
print(f"First 10 values of {actual}: {sample}")
nonzero = sum(1 for r in train_rows if r.get(actual, "0") not in ("0", "0.0", "", "nan"))
print(f"Non-zero rows: {nonzero:,} / {len(train_rows):,} ({100*nonzero/len(train_rows):.1f}%)")
