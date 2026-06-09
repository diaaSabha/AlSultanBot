from pathlib import Path

patterns = [
    "r60_2", "r60.2", "regime",
    "r60_3", "r60.3", "signal_score", "score",
    "r60_4", "r60.4", "entry_gate", "entry",
    "r60_5", "r60_6", "r60_7", "pipeline",
    "APPROVED", "REJECTED",
]

files = []
for root in ["data", "research", "tools", "tests"]:
    p = Path(root)
    if p.exists():
        files.extend(p.rglob("*.py"))

out = Path("memory/institutional_runner_v2/r60_15_pipeline_binding_source_scan.txt")
out.parent.mkdir(parents=True, exist_ok=True)

lines = []
for f in files:
    name = str(f).replace("\\", "/")
    if "r60" not in name.lower() and "regime" not in name.lower() and "entry" not in name.lower():
        continue
    try:
        text = f.read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    hits = []
    for pat in patterns:
        if pat.lower() in text.lower() or pat.lower() in name.lower():
            hits.append(pat)
    if hits:
        lines.append("=" * 120)
        lines.append(name)
        lines.append("HITS: " + ", ".join(sorted(set(hits))))
        for i, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            if any(p.lower() in low for p in patterns):
                lines.append(f"{i}: {line[:220]}")

out.write_text("\n".join(lines), encoding="utf-8")
print(out)
