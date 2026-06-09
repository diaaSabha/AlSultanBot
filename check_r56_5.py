import csv
from pathlib import Path

p = Path("memory/auto_edge_discovery_engine_r56/r56_5_validated_edge_catalog.csv")
with p.open("r", encoding="utf-8", newline="") as f:
    edges = list(csv.DictReader(f))

print(f"Total validated edges: {len(edges)}")
print()

win_rates = []
net_rs = []

print(f"{'candidate_id':<28} {'oos_wr':>7} {'oos_net_r':>10} {'samples':>8} {'direction':>8}")
print("-" * 70)
for e in edges:
    wr  = float(e.get("oos_win_rate",  0) or 0)
    nr  = float(e.get("oos_avg_net_r", 0) or 0)
    sc  = e.get("oos_sample_count", "?")
    cid = str(e.get("candidate_id", ""))[:28]
    dr  = str(e.get("direction", ""))
    win_rates.append(wr)
    net_rs.append(nr)
    print(f"  {cid:<28} {wr:>7.3f} {nr:>10.4f} {sc:>8} {dr:>8}")

print()
print("=== SUMMARY ===")
print(f"Mean OOS win_rate : {sum(win_rates)/len(win_rates):.3f}")
print(f"Min  OOS win_rate : {min(win_rates):.3f}")
print(f"Max  OOS win_rate : {max(win_rates):.3f}")
print(f"Mean OOS net_r    : {sum(net_rs)/len(net_rs):.4f}")
print(f"Edges > 80% WR    : {sum(1 for w in win_rates if w > 0.80)}")
print(f"Edges > 70% WR    : {sum(1 for w in win_rates if w > 0.70)}")
print(f"Edges > 60% WR    : {sum(1 for w in win_rates if w > 0.60)}")
print(f"Edges 50-60% WR   : {sum(1 for w in win_rates if 0.50 < w <= 0.60)}")

# Check baseline
dp = Path("memory/bybit_expanded_derivatives_dataset_builder_r55_1/r55_1_bybit_expanded_derivatives_feature_dataset.csv")
with dp.open("r", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))

holdout = rows[int(len(rows)*0.7):]
oos_wins = sum(1 for r in holdout if r.get("best_net_r","0") not in ("","nan") and float(r["best_net_r"]) > 0)
print()
print(f"=== HOLDOUT BASELINE ===")
print(f"Holdout rows      : {len(holdout)}")
print(f"best_net_r > 0    : {oos_wins} ({100*oos_wins/len(holdout):.1f}%)")
print(f"= Any random condition gets ~{100*oos_wins/len(holdout):.0f}% win_rate")
print(f"= This IS the label bias problem" if oos_wins/len(holdout) > 0.75 else "= Baseline looks reasonable")
