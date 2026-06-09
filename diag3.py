"""
diag3.py - Run from project root:
  python diag3.py
Shows actual t-stats using directional long/short net_r
"""
import csv, math, statistics
from pathlib import Path

DATASET = Path(
    "memory/bybit_expanded_derivatives_dataset_builder_r55_1/"
    "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
)

print(f"Loading dataset...")
with DATASET.open("r", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))

train = rows[:int(len(rows) * 0.70)]
print(f"Train rows: {len(train)}")
print()

# Directional baselines
long_rows  = [r for r in train if r.get("best_direction_label") == "LONG"]
short_rows = [r for r in train if r.get("best_direction_label") == "SHORT"]

def positive_rate(rows, col):
    vals = [r.get(col,"") for r in rows]
    valid = [v for v in vals if v not in ("","nan","None",None)]
    if not valid: return 0, 0
    pos = sum(1 for v in valid if float(v) > 0)
    return pos/len(valid), len(valid)

lr, ln = positive_rate(train, "long_net_r")
sr, sn = positive_rate(train, "short_net_r")
br, bn = positive_rate(train, "best_net_r")

print(f"=== DIRECTIONAL BASELINES ===")
print(f"long_net_r  > 0 : {lr:.1%}  (n={ln:,})")
print(f"short_net_r > 0 : {sr:.1%}  (n={sn:,})")
print(f"best_net_r  > 0 : {br:.1%}  (n={bn:,})  ← was the bias")
print()

# Feature t-stats using directional labels
COLUMN_ALIAS_MAP = {
    "bybit_funding_z":     "bybit_funding_zscore_30",
    "bybit_ls_ratio":      "bybit_long_short_account_ratio",
    "oi_price_divergence": "bybit_oi_price_divergence",
}
FEATURES = ["atr_pct","bybit_ls_ratio","volume_ratio_20","adx_14","rsi_14",
            "bybit_funding_z","bybit_oi_change_pct_1h","volume_ratio_20"]

print(f"=== FEATURE T-STATS (DIRECTIONAL) ===")
print(f"{'Feature':<30} {'LONG t':>8} {'SHORT t':>8} {'eligible?'}")
print("-" * 60)

T_THRESH = 2.0

for feat in ["atr_pct","bybit_ls_ratio","volume_ratio_20","adx_14",
             "rsi_14","bybit_funding_z","bybit_oi_change_pct_1h"]:
    col = COLUMN_ALIAS_MAP.get(feat, feat)

    # LONG: WIN = long_net_r > 0
    long_win  = [float(r[col]) for r in long_rows
                 if r.get(col,"") not in ("","nan")
                 and r.get("long_net_r","") not in ("","nan")
                 and float(r.get("long_net_r","0") or 0) > 0]
    long_loss = [float(r[col]) for r in long_rows
                 if r.get(col,"") not in ("","nan")
                 and r.get("long_net_r","") not in ("","nan")
                 and float(r.get("long_net_r","0") or 0) < 0]

    # SHORT: WIN = short_net_r > 0
    short_win  = [float(r[col]) for r in short_rows
                  if r.get(col,"") not in ("","nan")
                  and r.get("short_net_r","") not in ("","nan")
                  and float(r.get("short_net_r","0") or 0) > 0]
    short_loss = [float(r[col]) for r in short_rows
                  if r.get(col,"") not in ("","nan")
                  and r.get("short_net_r","") not in ("","nan")
                  and float(r.get("short_net_r","0") or 0) < 0]

    def t_stat(a, b):
        if len(a) < 2 or len(b) < 2: return 0.0
        ma, mb = statistics.mean(a), statistics.mean(b)
        va, vb = statistics.variance(a), statistics.variance(b)
        se = math.sqrt(va/len(a) + vb/len(b))
        return (ma - mb) / se if se > 0 else 0.0

    lt = t_stat(long_win,  long_loss)
    st = t_stat(short_win, short_loss)
    eligible = abs(lt) >= T_THRESH or abs(st) >= T_THRESH

    print(f"  {feat:<28} {lt:>8.2f} {st:>8.2f}  {'YES ✓' if eligible else 'no'}")

print()
print(f"T threshold: {T_THRESH}")
print()

# Show sample counts
print("=== SAMPLE COUNTS ===")
print(f"LONG  rows: {len(long_rows):,}")
print(f"SHORT rows: {len(short_rows):,}")
print(f"NONE  rows: {len(train)-len(long_rows)-len(short_rows):,}")
