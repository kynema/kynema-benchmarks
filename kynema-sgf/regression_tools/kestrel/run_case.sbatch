#!/bin/bash
# Run one benchmark input on Kestrel CPU nodes. The node count, rank count,
# wall time and QOS are set when submitting (see each case's README), e.g.
#
#   sbatch --nodes=8 --ntasks=768 --time=16:00:00 --qos=normal \
#       --export=ALL,INPUT=<input file>,RUN_DIR=<run directory> run_case.sbatch
#
# Use --qos=standby for the regular monthly runs, so no project is charged.
#
# Environment variables:
#   KYNEMA_SGF_EXE  kynema_sgf executable (required), e.g. the kynema_sgf link
#                   that build_kynema_sgf.sh leaves in its Spack environment
#   INPUT           input file (required); a copy is kept in RUN_DIR
#   RUN_DIR         directory to run in (required); created if missing
#   EXTRA_ARGS      extra input overrides, e.g. "time.stop_time=100"
#   PRE_RUN         shell command run in RUN_DIR before the solver starts,
#                   e.g. to fill the input from a precursor run's output; it
#                   sees INPUT_LOCAL (the input file name in RUN_DIR)
#   BENCHMARKS_VERSION  kynema-benchmarks commit the input comes from, recorded
#                   in run_info.txt and shown with the run on the website.
#                   Taken from git when the input is in a git checkout; set
#                   it when the scripts were copied without .git, e.g.
#                   BENCHMARKS_VERSION=$(git rev-parse --short=12 HEAD) on the
#                   machine the files were synced from
#                   (submit_convective_turbine_chain.sh sets it)
#
# Pass PRE_RUN and EXTRA_ARGS through the environment with --export=ALL, not
# in the --export list, which splits values at commas.
#
# If RUN_DIR already holds checkpoints from a stopped job, the run restarts
# from the latest one, so the same command continues a preempted run.
#SBATCH --job-name=kynema-sgf-case
#SBATCH --account=hfm
#SBATCH --exclusive
#SBATCH --output=%x-%j.out

set -euo pipefail

: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"
: "${INPUT:?Set INPUT to the input file}"
: "${RUN_DIR:?Set RUN_DIR to the run directory}"
EXTRA_ARGS=${EXTRA_ARGS:-}
PRE_RUN=${PRE_RUN:-}

INPUT=$(readlink -f "${INPUT}")
BENCHMARKS_VERSION=${BENCHMARKS_VERSION:-$(git -C "$(dirname "${INPUT}")" describe --always --dirty --abbrev=12 2>/dev/null || echo unknown)}
EXE=$(readlink -f "${KYNEMA_SGF_EXE}")
mkdir -p "${RUN_DIR}"
cd "${RUN_DIR}"
INPUT_LOCAL=$(basename "${INPUT}")
if [[ "$(dirname "${INPUT}")" != "$(pwd -P)" ]]; then
    cp -n "${INPUT}" .
fi
export INPUT_LOCAL

RESTART_ARG=""
LATEST_CHK=$(ls -d chk[0-9]* 2>/dev/null | sort -V | tail -n 1 || true)
if [[ -n "${LATEST_CHK}" ]]; then
    RESTART_ARG="io.restart_file=${LATEST_CHK}"
fi

export OMP_NUM_THREADS=1

{
    echo "job:        ${SLURM_JOB_ID} (${SLURM_JOB_NAME})"
    echo "date:       $(date -Iseconds)"
    echo "nodes:      ${SLURM_JOB_NUM_NODES}"
    echo "ranks:      ${SLURM_NTASKS}"
    echo "qos:        ${SLURM_JOB_QOS:-unknown}"
    echo "executable: ${EXE}"
    echo "input:      ${INPUT}"
    echo "overrides:  ${EXTRA_ARGS}"
    echo "benchmarks: ${BENCHMARKS_VERSION:-unknown}"
    echo "pre-run:    ${PRE_RUN:-none}"
    echo "restart:    ${LATEST_CHK:-none}"
    if [[ -f "$(dirname "${KYNEMA_SGF_EXE}")/build_info.txt" ]]; then
        echo
        cat "$(dirname "${KYNEMA_SGF_EXE}")/build_info.txt"
    fi
} >> "run_info.txt"

if [[ -n "${PRE_RUN}" ]]; then
    bash -c "${PRE_RUN}" >> "pre_run.${SLURM_JOB_ID}.log" 2>&1
fi

# shellcheck disable=SC2086
# The usual Kestrel CPU layout: block distribution, ranks bound to their
# locality domains, and the job stopped if any rank exits with an error
srun --ntasks="${SLURM_NTASKS}" --distribution=block:block --cpu-bind=rank_ldom \
    --kill-on-bad-exit=1 \
    "${EXE}" "${INPUT_LOCAL}" ${RESTART_ARG} ${EXTRA_ARGS} \
    > "kynema_sgf.${SLURM_JOB_ID}.log" 2>&1
