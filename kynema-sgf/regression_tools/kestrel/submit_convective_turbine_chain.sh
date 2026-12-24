#!/bin/bash
# Submit the convective ABL precursor and the NREL 5MW actuator line cases that
# restart from it, as one chain of Kestrel jobs:
#
#   convective_abl          atmospheric_boundary_layer/convective_abl_nrel5mw
#        |  (afterok)
#        +-- NREL5MW_ALM_BD      actuator_line/NREL5MW_ALM_BD (OpenFAST, BeamDyn)
#        +-- NREL5MW_ALM_KYNEMA  actuator_line/NREL5MW_ALM_KYNEMA (Kynema-FMB)
#
# The turbine cases run their benchmark inputs (NREL5MW_ALM_BD.inp,
# NREL5MW_ALM_KYNEMA.inp) with the command-line overrides that suite.json lists
# under "regression_overrides" (500 s and a larger time step); FULL_BENCHMARK=1
# runs the full benchmark instead.
#
# Run it on a login node: it downloads the OpenFAST turbine model, which needs
# internet access. Each turbine job first runs prepare_boundary_restart.py to
# point its input at the precursor's checkpoint and boundary planes and to
# recompute the forcing and wall-function values from the precursor's
# statistics, then runs the solver.
#
#   KYNEMA_SGF_EXE=... RUN_ROOT=/scratch/$USER/regression/2026-12 \
#   REGRESSION_PYTHON=... AMRWIND_FRONTEND=... ./submit_convective_turbine_chain.sh
#
# Required environment variables:
#   KYNEMA_SGF_EXE     kynema_sgf executable (built with OpenFAST and Kynema-FMB)
#   RUN_ROOT           directory for this chain; one subdirectory per case
#   REGRESSION_PYTHON  python with numpy and netCDF4 (see setup_python_env.sh)
#   AMRWIND_FRONTEND   amr-wind-frontend clone (for the OpenFAST model download)
#
# Optional environment variables:
#   ROSCO_LIB          ROSCO libdiscon.so (default: libdiscon.so next to
#                      KYNEMA_SGF_EXE, as build_kynema_sgf.sh links it)
#   FMB_KYNEMA_SGF_EXE kynema_sgf executable for the Kynema-FMB case only
#                      (default KYNEMA_SGF_EXE); see the case's README for
#                      when this is needed
#   QOS                normal (default) or standby for the regular runs
#   PARTITION          Slurm partition (default: the cluster's default), e.g.
#                      hbw for the high-bandwidth nodes, which run the turbine
#                      cases faster and allow two days
#   CASES              turbine cases to run (default "bd fmb")
#   FULL_BENCHMARK=1   run the turbine cases without the regression overrides:
#                      the full 1000 s benchmark, for a new benchmark record
#   BENCHMARKS_VERSION kynema-benchmarks commit the inputs come from, recorded
#                      in chain_info.txt and each run_info.txt (default: git
#                      describe of this checkout; set it when the scripts were
#                      copied without the .git directory)
#   PRECURSOR_JOB      job id of a precursor already submitted to RUN_ROOT;
#                      the turbine jobs wait for it instead of a new one
#   SKIP_PRECURSOR=1   the precursor in RUN_ROOT has already finished
#   DEPENDENCY         extra dependency for the precursor, e.g. afterok:<build>
#   TAVG               precursor averaging window and restart time, "T1 T2"
#                      (default "15000 16000")
#   PRECURSOR_NODES, PRECURSOR_TASKS, PRECURSOR_TIME   (default 8, 768, 16:00:00)
#   TURBINE_NODES, TURBINE_TASKS, TURBINE_TIME         (default 10, 1040, 24:00:00)
#   PRECURSOR_EXTRA_ARGS, TURBINE_EXTRA_ARGS           input overrides, e.g.
#                      for a short test on a coarse grid
#   JOB_PREFIX         job name prefix (default "reg")

set -euo pipefail

: "${KYNEMA_SGF_EXE:?Set KYNEMA_SGF_EXE to the kynema_sgf executable}"
: "${RUN_ROOT:?Set RUN_ROOT to the directory for this chain}"
: "${REGRESSION_PYTHON:?Set REGRESSION_PYTHON (see setup_python_env.sh)}"
: "${AMRWIND_FRONTEND:?Set AMRWIND_FRONTEND (see setup_python_env.sh)}"

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
SGF=$(cd "${SCRIPT_DIR}/../.." && pwd -P)    # the kynema-sgf benchmarks folder
RUN_CASE=${SCRIPT_DIR}/run_case.sbatch
PREPARE=${SGF}/regression_tools/prepare_boundary_restart.py

ROSCO_LIB=${ROSCO_LIB:-$(dirname "${KYNEMA_SGF_EXE}")/libdiscon.so}
ROSCO_LIB=$(readlink -f "${ROSCO_LIB}")
QOS=${QOS:-normal}
CASES=${CASES:-bd fmb}
TAVG=${TAVG:-15000 16000}
PRECURSOR_NODES=${PRECURSOR_NODES:-8}
PRECURSOR_TASKS=${PRECURSOR_TASKS:-768}
PRECURSOR_TIME=${PRECURSOR_TIME:-16:00:00}
TURBINE_NODES=${TURBINE_NODES:-10}
TURBINE_TASKS=${TURBINE_TASKS:-1040}
TURBINE_TIME=${TURBINE_TIME:-24:00:00}
JOB_PREFIX=${JOB_PREFIX:-reg}

[[ -f "${ROSCO_LIB}" ]] || { echo "ROSCO library ${ROSCO_LIB} not found; set ROSCO_LIB" >&2; exit 1; }
"${REGRESSION_PYTHON}" -c "import numpy, netCDF4" \
    || { echo "${REGRESSION_PYTHON} lacks numpy or netCDF4" >&2; exit 1; }

mkdir -p "${RUN_ROOT}"
RUN_ROOT=$(cd "${RUN_ROOT}" && pwd -P)
PRECURSOR_DIR=${RUN_ROOT}/convective_abl
BENCHMARKS_VERSION=${BENCHMARKS_VERSION:-$(git -C "${SGF}" describe --always --dirty --abbrev=12 2>/dev/null || echo unknown)}
export KYNEMA_SGF_EXE BENCHMARKS_VERSION

overrides() {
    # overrides <suite case id>: the case's regression_overrides as key=value
    [[ "${FULL_BENCHMARK:-0}" == 1 ]] && return 0
    "${REGRESSION_PYTHON}" -c 'import json, sys
case = [c for c in json.load(open(sys.argv[1]))["cases"] if c["id"] == sys.argv[2]][0]
print(" ".join(f"{k}={v}" for k, v in case.get("regression_overrides", {}).items()))' \
        "${SGF}/regression_tools/suite.json" "$1"
}

submit() {
    # submit <job name> <nodes> <tasks> <time> <dependency or ""> ; INPUT,
    # RUN_DIR, EXTRA_ARGS and PRE_RUN come from the environment
    local dep=()
    [[ -n "$5" ]] && dep=(--dependency="$5")
    local part=()
    [[ -n "${PARTITION:-}" ]] && part=(--partition="${PARTITION}")
    sbatch --parsable --export=ALL --qos="${QOS}" "${part[@]}" --job-name="$1" \
        --nodes="$2" --ntasks="$3" --time="$4" "${dep[@]}" \
        --chdir="${RUN_DIR}" "${RUN_CASE}"
}

# --- Precursor -------------------------------------------------------------
if [[ "${SKIP_PRECURSOR:-0}" == 1 ]]; then
    PJOB=""
    echo "precursor: using finished run in ${PRECURSOR_DIR}"
elif [[ -n "${PRECURSOR_JOB:-}" ]]; then
    PJOB=${PRECURSOR_JOB}
    echo "precursor: waiting for job ${PJOB}"
else
    mkdir -p "${PRECURSOR_DIR}"
    PJOB=$(INPUT=${SGF}/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files/convective_abl_regression.inp \
        RUN_DIR=${PRECURSOR_DIR} EXTRA_ARGS=${PRECURSOR_EXTRA_ARGS:-} PRE_RUN="" \
        submit "${JOB_PREFIX}-convective-abl" "${PRECURSOR_NODES}" "${PRECURSOR_TASKS}" \
        "${PRECURSOR_TIME}" "${DEPENDENCY:-}")
    echo "precursor: job ${PJOB} in ${PRECURSOR_DIR}"
fi
TDEP=${PJOB:+afterok:${PJOB}}

# --- Turbine cases ---------------------------------------------------------
read -r T1 T2 <<< "${TAVG}"
PREPARE_CMD="\"${REGRESSION_PYTHON}\" \"${PREPARE}\" \"\${INPUT_LOCAL}\" --precursor-dir \"${PRECURSOR_DIR}\" --tavg ${T1} ${T2}"

setup_bd() {
    local dir=${RUN_ROOT}/NREL5MW_ALM_BD case=${SGF}/actuator_line/NREL5MW_ALM_BD
    mkdir -p "${dir}"
    cp "${case}/input_files/NREL5MW_ALM_BD.inp" "${dir}/"
    if [[ ! -d "${dir}/T0_NREL5MW_v500_ROSCO" ]]; then
        sed "s|ROSCO_LIB_PATH|${ROSCO_LIB}|" "${case}/setup/nrel5mw_v500_rosco.yaml" \
            > "${dir}/nrel5mw_v500_rosco.yaml"
        (cd "${dir}" && "${REGRESSION_PYTHON}" \
            "${AMRWIND_FRONTEND}/utilities/downloadOFmodel.py" nrel5mw_v500_rosco.yaml \
            > downloadOFmodel.log 2>&1 \
            && mv NREL5MW_v500_ROSCO T0_NREL5MW_v500_ROSCO) \
            || { echo "OpenFAST model setup failed; see ${dir}/downloadOFmodel.log" >&2; exit 1; }
    fi
    BJOB=$(INPUT=${dir}/NREL5MW_ALM_BD.inp RUN_DIR=${dir} \
        EXTRA_ARGS="$(overrides alm_nrel5mw_openfast) ${TURBINE_EXTRA_ARGS:-}" PRE_RUN="${PREPARE_CMD}" \
        submit "${JOB_PREFIX}-alm-bd" "${TURBINE_NODES}" "${TURBINE_TASKS}" "${TURBINE_TIME}" "${TDEP}")
    echo "NREL5MW_ALM_BD: job ${BJOB} in ${dir}"
}

setup_fmb() {
    local dir=${RUN_ROOT}/NREL5MW_ALM_KYNEMA case=${SGF}/actuator_line/NREL5MW_ALM_KYNEMA
    mkdir -p "${dir}"
    cp "${case}/input_files/NREL5MW_ALM_KYNEMA.inp" \
        "${case}/input_files/NREL-5MW-aero.yaml" "${case}/input_files/DISCON.IN" \
        "${case}/input_files/Cp_Ct_Cq.NREL5MW.txt" "${dir}/"
    FJOB=$(KYNEMA_SGF_EXE=${FMB_KYNEMA_SGF_EXE:-${KYNEMA_SGF_EXE}} \
        INPUT=${dir}/NREL5MW_ALM_KYNEMA.inp RUN_DIR=${dir} \
        EXTRA_ARGS="$(overrides alm_nrel5mw_kynema_fmb) ${TURBINE_EXTRA_ARGS:-}" \
        PRE_RUN="${PREPARE_CMD} --set Actuator.T0.controller_shared_library_path=${ROSCO_LIB}" \
        submit "${JOB_PREFIX}-alm-fmb" "${TURBINE_NODES}" "${TURBINE_TASKS}" "${TURBINE_TIME}" "${TDEP}")
    echo "NREL5MW_ALM_KYNEMA: job ${FJOB} in ${dir}"
}

for c in ${CASES}; do
    case "${c}" in
        bd)  setup_bd ;;
        fmb) setup_fmb ;;
        *)   echo "unknown case ${c} (use bd, fmb)" >&2; exit 1 ;;
    esac
done

{
    echo "date:       $(date -Iseconds)"
    echo "executable: ${KYNEMA_SGF_EXE}"
    [[ -n "${FMB_KYNEMA_SGF_EXE:-}" ]] && echo "fmb exe:    ${FMB_KYNEMA_SGF_EXE}"
    echo "rosco:      ${ROSCO_LIB}"
    echo "qos:        ${QOS}"
    echo "partition:  ${PARTITION:-default}"
    echo "precursor:  ${PJOB:-finished} (${PRECURSOR_DIR})"
    echo "alm-bd:     ${BJOB:-not run}"
    echo "alm-fmb:    ${FJOB:-not run}"
    echo "tavg:       ${TAVG}"
    echo "full run:   $([[ "${FULL_BENCHMARK:-0}" == 1 ]] && echo yes || echo "no (regression overrides)")"
    echo "benchmarks: ${BENCHMARKS_VERSION}"
    echo
} >> "${RUN_ROOT}/chain_info.txt"
