#!/usr/bin/env bash
# Stage new evidence in an empty directory. Never test stale exports.
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
kicad-cli version
for name in Hub Pod; do
    sheet="hardware/$name/$name.kicad_sch"
    kicad-cli sch erc -o "$stage/$name.rpt" "$sheet"
    grep 'ERC messages:' "$stage/$name.rpt"
    kicad-cli sch export netlist --format kicadxml -o "$stage/$name.xml" "$sheet"
    kicad-cli sch export pdf -o "$stage/$name.pdf" "$sheet"
    for ext in rpt xml pdf; do
        test -s "$stage/$name.$ext"
    done
done
WIRING_REPORTS="$stage" python3 tests/test_wiring.py
python3 -B tests/test_power.py
mkdir -p reports
cp "$stage"/{Hub,Pod}.{rpt,xml,pdf} reports/
echo "Regression passed with five unresolved power errors. Power and fabrication on HOLD."
