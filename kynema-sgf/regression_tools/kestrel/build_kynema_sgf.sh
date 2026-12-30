#!/bin/bash
# Build Kynema-SGF on Kestrel CPU nodes for the monthly regression runs, with
# MPI, NetCDF, Hypre, OpenFAST (with ROSCO) and Kynema-FMB, using
# kynema-manager (https://github.com/kynema/kynema-manager).
#
# Submit it as a job (it can also be run directly on a compute node):
#   sbatch build_kynema_sgf.sh
#
# Settings, all optional, passed as environment variables:
#   KYNEMA_MANAGER   kynema-manager clone (default /scratch/$USER/kynema-manager)
#   BUILD_NAME       name of the build (default regression-<YYYYmmdd>); the Spack
#                    environment is $KYNEMA_MANAGER/environments/env_kynema-sgf-$BUILD_NAME
#   KYNEMA_SGF_REF   kynema-sgf branch, tag or commit to build (default main)
#   KYNEMA_SGF_URL   kynema-sgf repository (default https://github.com/Kynema/kynema-sgf.git)
#   SPECS            Spack specs to build (default below)
#   BUILD_JOBS       parallel build jobs (default: cores available)
#   CONCRETIZE_ONLY  set to 1 to stop after concretizing (quick check on a
#                    login node before submitting the build)
#
# When it finishes, $ENV_DIR/kynema_sgf links to the executable and
# $ENV_DIR/build_info.txt records the commits and the concrete specs.
#SBATCH --job-name=build-kynema-sgf
#SBATCH --account=hfm
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --time=02:00:00
#SBATCH --output=build-kynema-sgf-%j.out

set -euo pipefail

KYNEMA_MANAGER=${KYNEMA_MANAGER:-/scratch/${USER}/kynema-manager}
BUILD_NAME=${BUILD_NAME:-regression-$(date +%Y%m%d)}
KYNEMA_SGF_REF=${KYNEMA_SGF_REF:-main}
KYNEMA_SGF_URL=${KYNEMA_SGF_URL:-https://github.com/Kynema/kynema-sgf.git}
SPECS=${SPECS:-"kynema-sgf@main+mpi+netcdf+hypre+openfast+kynema-fmb openfast@5.0.0+rosco"}
BUILD_JOBS=${BUILD_JOBS:-$(nproc)}
ENV_DIR=${KYNEMA_MANAGER}/environments/env_kynema-sgf-${BUILD_NAME}

echo "+ build ${BUILD_NAME}: kynema-sgf ${KYNEMA_SGF_REF}"
echo "+ specs: ${SPECS}"
echo "+ environment: ${ENV_DIR}"

if [[ ! -d "${KYNEMA_MANAGER}" ]]; then
    echo "kynema-manager not found at ${KYNEMA_MANAGER}" >&2
    exit 1
fi

module load cray-python > /dev/null 2>&1 || true
cd "${KYNEMA_MANAGER}"
# start.sh is not written for "set -u"
set +u
source start.sh
spack-start
set -u

if [[ ! -f "${ENV_DIR}/spack.yaml" ]]; then
    # shellcheck disable=SC2086
    spack manager create-env -d "${ENV_DIR}" -s ${SPECS}
fi
spack env activate -d "${ENV_DIR}"

# Build kynema-sgf from a clone checked out at the requested ref, so the exact
# commit is known.
SRC_DIR=${ENV_DIR}/kynema-sgf
if [[ ! -d "${SRC_DIR}/.git" ]]; then
    git clone --recursive "${KYNEMA_SGF_URL}" "${SRC_DIR}"
fi
git -C "${SRC_DIR}" fetch --tags origin
git -C "${SRC_DIR}" checkout --detach "${KYNEMA_SGF_REF}" 2>/dev/null \
    || git -C "${SRC_DIR}" checkout --detach "origin/${KYNEMA_SGF_REF}"
git -C "${SRC_DIR}" submodule update --init --recursive
spack develop --no-clone -p "${SRC_DIR}" kynema-sgf@=main

spack concretize -f
if [[ "${CONCRETIZE_ONLY:-0}" == 1 ]]; then
    spack find -c -l
    exit 0
fi
spack install -j "${BUILD_JOBS}"

EXE=$(spack location -i kynema-sgf)/bin/kynema_sgf
ln -sfn "${EXE}" "${ENV_DIR}/kynema_sgf"

# The turbine cases load the ROSCO controller at run time; link it next to the
# executable so the run scripts find it.
if ROSCO_PREFIX=$(spack location -i rosco 2>/dev/null); then
    ROSCO_LIB=$(find "${ROSCO_PREFIX}" -name 'libdiscon.so' | head -n 1)
    if [[ -n "${ROSCO_LIB}" ]]; then
        ln -sfn "${ROSCO_LIB}" "${ENV_DIR}/libdiscon.so"
    fi
fi

{
    echo "build:          ${BUILD_NAME}"
    echo "date:           $(date -Iseconds)"
    echo "requested ref:  ${KYNEMA_SGF_REF}"
    echo "kynema-sgf SHA: $(git -C "${SRC_DIR}" rev-parse HEAD)"
    echo "executable:     ${EXE}"
    echo "kynema-manager: $(git -C "${KYNEMA_MANAGER}" rev-parse HEAD)"
    echo
    spack find -lv kynema-sgf kynema-fmb openfast rosco
} > "${ENV_DIR}/build_info.txt"

if ldd "${EXE}" | grep -q "not found"; then
    echo "Missing shared libraries:" >&2
    ldd "${EXE}" | grep "not found" >&2
    exit 1
fi

cat "${ENV_DIR}/build_info.txt"
echo "KYNEMA_SGF_EXE=${ENV_DIR}/kynema_sgf"
if [[ -e "${ENV_DIR}/libdiscon.so" ]]; then
    echo "ROSCO_LIB=${ENV_DIR}/libdiscon.so"
fi
