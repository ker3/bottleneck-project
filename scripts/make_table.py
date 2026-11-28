"""Turn results/*.json into a markdown table"""
import json
import platform
import sys

rows = []
for path in sorted(sys.argv[1:]):
    with open(path) as f:
        r = json.load(f)
    for fl in r["flows"]:
        found = ", ".join(sorted({s["link"] for s in fl["suspects"]})) or "-"
        neck = fl.get("bottleneck") or "none (equal links)"
        rows.append(f"| {r['label']} | {fl['src']}→{fl['dst']} | {neck} | {fl['predicted_mbit']:g} "
                    f"| {fl['measured_mbit']:.1f} | {fl['ratio']:.2f} | {fl['result']} | {found} |")

print(f"Measured on `{platform.node()}`, kernel {platform.release()}. "
      "Each value is the median of the runs listed in its JSON file.\n")
print("| Scenario | Flow | Predicted bottleneck | Predicted (Mbit) | Measured (Mbit) | Ratio | Result | Suspect link |")
print("|---|---|---|---|---|---|---|---|")
print("\n".join(rows))
