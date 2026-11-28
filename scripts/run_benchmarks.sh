#!/bin/bash
# Reproducible benchmark: every scenario from a freshly built lab.
# Writes one JSON per scenario to results/latest/, then results/latest/RESULTS.md.
# Earlier runs saved in other results/ folders are left untouched.
# Run: sudo ./scripts/run_benchmarks.sh
cd "$(dirname "$0")/.."
OUT=results/latest
mkdir -p "$OUT"
rm -f "$OUT"/*.json

scenario() {   # scenario <label> <bottleneck.py run args...>
  local label=$1; shift
  echo "=== $label ==="
  python3 bottleneck.py run "$@" --label "$label" --json-out "$OUT/$label.json"
}

./clear_fault.sh >/dev/null
python3 bottleneck.py check || { echo "Lab does not match spec; stopping."; exit 1; }

# Healthy network: these should all PASS
scenario 1-single-h1-h3         --flow h1:h3
scenario 2-single-h1-h2         --flow h1:h2
scenario 3-fan-in-h1h2-to-h3    --flow h1:h3 --flow h2:h3
scenario 4-shared-source-link  --flow h1:h3 --flow h1:h2

# Faults on r1->h3: these should FAIL and name r1-h3
./inject_fault.sh degrade >/dev/null
scenario 5-fault-degrade        --flow h1:h3
./clear_fault.sh >/dev/null

./inject_fault.sh down >/dev/null
scenario 6-fault-down           --flow h1:h3 --repeat 1
./clear_fault.sh >/dev/null

if ./inject_fault.sh loss >/dev/null 2>&1; then
  scenario 7-fault-loss         --flow h1:h3
else
  echo "=== 7-fault-loss: SKIPPED (netem not available in this kernel) ==="
fi
./clear_fault.sh >/dev/null

python3 scripts/make_table.py "$OUT"/*.json > "$OUT/RESULTS.md"
if [ -n "$SUDO_USER" ]; then chown -R "$SUDO_USER": results; fi
echo; cat "$OUT/RESULTS.md"
