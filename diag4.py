"""
diag4.py - Run from project root:
  python diag4.py
Deep investigation: why are all directional t-stats exactly 0.00?
"""
import csv, math, statistics
from pathlib import Path

DATASET = Path(
    "memory/bybit_expanded_derivatives_dataset_builder_r55_1/"
    "r55_1_bybit_expanded_derivatives_feature_dataset.csv"
)

print("Loading dataset...")
with DATASET.open("r", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))

train = rows[:int(len(rows) * 0.70)]
print(f"Train rows: {len(train)}")
print()

# Investigation 1: what values does long_net_r actually have?
print("=== LONG_NET_R sample values (first 20 rows) ===")
for r in train[:20]:
    print(f"  best_dir={r.get('best_direction_label','?'):6s}  "
          f"long_net_r={r.get('long_net_r','MISSING'):12s}  "
          f"short_net_r={r.get('short_net_r','MISSING'):12s}  "
          f"atr_pct={r.get('atr_pct','MISSING'):10s}")
print()

# Investigation 2: are long_net_r / short_net_r actually present?
sample = train[0]
print("=== Column check ===")
for col in ["long_net_r", "short_net_r", "best_net_r",
            "long_label", "short_label", "best_direction_label",
            "atr_pct", "bybit_long_short_account_ratio"]:
    val = sample.get(col, "MISSING")
    print(f"  {col:<40} = {str(val)[:30]}")
print()

# Investigation 3: distribution of long_net_r
long_vals = [r.get("long_net_r","") for r in train]
missing = sum(1 for v in long_vals if v in ("","nan","None",None))
zero    = sum(1 for v in long_vals if v == "0" or v == "0.0")
valid   = [float(v) for v in long_vals if v not in ("","nan","None",None)]
print(f"=== LONG_NET_R distribution ===")
print(f"  Missing/empty: {missing:,}")
print(f"  Zero (0.0):    {zero:,}")
print(f"  Valid:         {len(valid):,}")
if valid:
    print(f"  Mean: {statistics.mean(valid):.4f}")
    print(f"  Min:  {min(valid):.4f}")
    print(f"  Max:  {max(valid):.4f}")
    pos = sum(1 for v in valid if v > 0)
    print(f"  > 0:  {pos:,} ({100*pos/len(valid):.1f}%)")
print()

# Investigation 4: LONG rows - do their long_net_r values actually differ by win/loss?
long_rows = [r for r in train if r.get("best_direction_label") == "LONG"]
long_win  = [float(r["long_net_r"]) for r in long_rows
             if r.get("long_net_r","") not in ("","nan") and float(r.get("long_net_r","0")) > 0]
long_loss = [float(r["long_net_r"]) for r in long_rows
             if r.get("long_net_r","") not in ("","nan") and float(r.get("long_net_r","0")) < 0]

print(f"=== LONG rows with atr_pct split by long_net_r WIN/LOSS ===")
print(f"  LONG rows total: {len(long_rows):,}")
print(f"  WIN  (long_net_r > 0): {len(long_win):,}")
print(f"  LOSS (long_net_r < 0): {len(long_loss):,}")
print()

# Get atr_pct for long win vs long loss
atr_win  = [float(r["atr_pct"]) for r in long_rows
            if r.get("long_net_r","") not in ("","nan")
            and r.get("atr_pct","") not in ("","nan")
            and float(r.get("long_net_r","0")) > 0]
atr_loss = [float(r["atr_pct"]) for r in long_rows
            if r.get("long_net_r","") not in ("","nan")
            and r.get("atr_pct","") not in ("","nan")
            and float(r.get("long_net_r","0")) < 0]

print(f"=== ATR_PCT: LONG WIN vs LONG LOSS ===")
print(f"  WIN  n={len(atr_win):,}  mean={statistics.mean(atr_win):.6f}" if atr_win else "  WIN: empty")
print(f"  LOSS n={len(atr_loss):,}  mean={statistics.mean(atr_loss):.6f}" if atr_loss else "  LOSS: empty")

if len(atr_win) >= 2 and len(atr_loss) >= 2:
    mu_w, mu_l = statistics.mean(atr_win), statistics.mean(atr_loss)
    va, vb = statistics.variance(atr_win), statistics.variance(atr_loss)
    se = math.sqrt(va/len(atr_win) + vb/len(atr_loss))
    t = (mu_w - mu_l) / se if se > 0 else 0.0
    print(f"  t-stat: {t:.4f}")
    print(f"  Difference: {abs(mu_w - mu_l):.6f}")
print()

# Investigation 5: what does r56.1-r11 actually use for win/loss split?
print("=== KEY QUESTION ===")
print("Does best_direction_label == LONG mean long_net_r is the relevant outcome?")
for r in train[:5]:
    bd = r.get("best_direction_label","?")
    ln = r.get("long_net_r","?")
    sn = r.get("short_net_r","?")
    bn = r.get("best_net_r","?")
    print(f"  best_dir={bd:6s}  long_net_r={ln:12s}  short_net_r={sn:12s}  best_net_r={bn}")
