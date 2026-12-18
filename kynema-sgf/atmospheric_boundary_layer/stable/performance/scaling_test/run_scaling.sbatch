#!/bin/bash
# One point of the strong-scaling test for the stable ABL regression input
# (abl_stable_256_regression.inp) on Kestrel CPU nodes. Normally submitted by
# submit_scaling.sh, which sets --nodes and --ntasks for each point.
#
# Required environment variable:
#   KYNEMA_SGF_EXE   path to a kynema_sgf executable built with MPI and NetCDF
# Optional:
#   KYNEMA_SGF_ENV   script to source before running (modules or a Spack env)
#   NSTEPS           time steps to run (default 300)
#SBATCH --job-name=stable256-scaling
#SBATCH --account=hfm
#SBATCH --qos=standby
#SBATCH --time=01:00:00
#SBATCH --exclusive
#SBATCH --output=%x-%j.out

set -euo pipefail

: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"
NSTEPS=${NSTEPS:-300}
SCRIPT_DIR=${SLURM_SUBMIT_DIR}
INPUT=$(cd "${SCRIPT_DIR}/../../input_files" && pwd)/abl_stable_256_regression.inp

if [[ -n "${KYNEMA_SGF_ENV:-}" ]]; then
    # shellcheck disable=SC1090
    source "${KYNEMA_SGF_ENV}"
fi

export OMP_NUM_THREADS=1

RUN_DIR="${SCRIPT_DIR}/runs/N${SLURM_JOB_NUM_NODES}_R${SLURM_NTASKS}"
mkdir -p "${RUN_DIR}"
cd "${RUN_DIR}"

{
    echo "job ${SLURM_JOB_ID}: ${SLURM_JOB_NUM_NODES} nodes, ${SLURM_NTASKS} ranks, ${NSTEPS} steps"
    echo "executable: ${KYNEMA_SGF_EXE}"
    echo "input: ${INPUT}"
} > run_info.txt

# Plot files and checkpoints are turned off: only the time stepping, the ABL
# statistics and the sampling are timed, as in a production run.
srun --ntasks="${SLURM_NTASKS}" --cpu-bind=cores \
    "${KYNEMA_SGF_EXE}" "${INPUT}" \
    time.max_step="${NSTEPS}" \
    time.plot_time_interval=-1 \
    time.checkpoint_time_interval=-1 \
    > kynema_sgf.log 2>&1
