#!/usr/bin/env bash
# Regenerate all evidence from the editable projects before checking connectivity.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
kicad-cli version
for name in Hub Pod; do
    sheet="hardware/$name/$name.kicad_sch"
    kicad-cli sch erc -o "reports/$name.rpt" "$sheet"
    tail -1 "reports/$name.rpt"
    kicad-cli sch export netlist --format kicadxml -o "reports/$name.xml" "$sheet"
    kicad-cli sch export pdf -o "reports/$name.pdf" "$sheet"
done
python3 tests/test_wiring.py
