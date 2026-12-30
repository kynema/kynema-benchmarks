#!/bin/bash
# Summarize the scaling runs: mean wall time per step (skipping the first
# SKIP steps, which include start-up costs) and the projected cost of the full
# 4 h regression run (115,200 steps).
set -euo pipefail
cd "$(dirname "$0")"
SKIP=${SKIP:-50}
FULL_STEPS=115200

printf "%6s %6s %8s %12s %12s %12s\n" nodes ranks steps "s/step" "wall_h" "node_h"
for log in runs/N*_R*/kynema_sgf.log; do
    dir=$(basename "$(dirname "${log}")")
    nodes=${dir#N}; nodes=${nodes%%_*}
    ranks=${dir##*_R}
    awk -v skip="${SKIP}" -v full="${FULL_STEPS}" -v nodes="${nodes}" -v ranks="${ranks}" '
        /WallClockTime in Evolve\(\) for step/ {
            step = $6; sub(":", "", step)
            if (step + 0 > skip) { sum += $NF; n++ }
        }
        END {
            if (n == 0) { printf "%6s %6s %8s %12s\n", nodes, ranks, 0, "no data"; exit }
            t = sum / n
            printf "%6d %6d %8d %12.3f %12.1f %12.0f\n", nodes, ranks, n, t, t * full / 3600, t * full / 3600 * nodes
        }' "${log}"
done | sort -n -k2
