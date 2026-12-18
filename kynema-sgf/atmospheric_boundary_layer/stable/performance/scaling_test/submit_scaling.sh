#!/bin/bash
# Submit the strong-scaling test for the stable ABL regression input.
# Run from this directory after setting KYNEMA_SGF_EXE (and KYNEMA_SGF_ENV if
# needed). Each line of POINTS is "nodes ranks". The input has 1024 boxes, so
# 1024 ranks is one box per rank; other counts give several boxes per rank, or
# split the boxes further when there are more ranks than boxes.
set -euo pipefail
cd "$(dirname "$0")"

: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"

POINTS=(
    "1 104"
    "2 208"
    "3 256"
    "5 512"
    "10 1024"
    "20 2048"
)

for point in "${POINTS[@]}"; do
    read -r nodes ranks <<< "${point}"
    sbatch --export=ALL --nodes="${nodes}" --ntasks="${ranks}" run_scaling.sbatch
done
