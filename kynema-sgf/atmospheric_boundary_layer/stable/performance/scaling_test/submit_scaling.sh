#!/bin/bash
# Submit the strong-scaling test for the stable ABL regression input.
# Run from this directory after setting KYNEMA_SGF_EXE (and KYNEMA_SGF_ENV if
# needed). Each line of POINTS is "nodes ranks". The input has 1024 boxes, so
# 1024 ranks is one box per rank; other counts give several boxes per rank, or
# split the boxes further when there are more ranks than boxes.
#
# QOS sets the Slurm quality of service (default "normal"). Use QOS=standby
# for the regular monthly runs, so no project is charged.
# DEPENDENCY, if set, is passed to sbatch --dependency (e.g. afterok:<build job>).
set -euo pipefail
cd "$(dirname "$0")"

: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"
QOS=${QOS:-normal}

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
    sbatch --export=ALL --qos="${QOS}" ${DEPENDENCY:+--dependency="${DEPENDENCY}"} --nodes="${nodes}" --ntasks="${ranks}" run_scaling.sbatch
done
