#!/bin/bash
# Check the benchmark inputs the monthly suite does not cover: each runs for
# one time step with the month's build (see check_inputs.py and
# input_checks.json). Submit from this directory after the monthly runs, e.g.
#
#   sbatch --qos=standby --export=ALL,KYNEMA_SGF_EXE=<env>/kynema_sgf,WORK_DIR=<dir>,MONTH=2027-01 \
#       check_inputs.sbatch
#
# Environment variables:
#   KYNEMA_SGF_EXE  kynema_sgf executable (required)
#   WORK_DIR        where the checks run (required); emptied per check
#   MONTH           YYYY-MM; the report is also written beside that month's records
#   PYTHON          Python with the regression tools' packages (default: python3)
#   CHECK_INPUTS_PY path to check_inputs.py (default: ../check_inputs.py from
#                   the submit directory)
#   CHECK_ARGS      extra arguments for check_inputs.py, e.g. "--only burggraf_flow"
#SBATCH --job-name=kynema-sgf-input-checks
#SBATCH --account=hfm
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --time=02:00:00
#SBATCH --output=%x-%j.out

set -euo pipefail
: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"
: "${WORK_DIR:?Set WORK_DIR to the work directory}"
# Slurm runs a copy of this script, so find check_inputs.py from where the job
# was submitted: submit from this directory, or set CHECK_INPUTS_PY.
SCRIPT=${CHECK_INPUTS_PY:-${SLURM_SUBMIT_DIR}/../check_inputs.py}
[ -f "${SCRIPT}" ] || { echo "no check_inputs.py at ${SCRIPT}" >&2; exit 1; }

mkdir -p "${WORK_DIR}"
# shellcheck disable=SC2086
"${PYTHON:-python3}" "${SCRIPT}" --exe "${KYNEMA_SGF_EXE}" --work-dir "${WORK_DIR}" \
    ${MONTH:+--month "${MONTH}"} ${CHECK_ARGS:-}
