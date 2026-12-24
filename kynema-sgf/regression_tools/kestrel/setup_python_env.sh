#!/bin/bash
# Set up the Python environment the regression tools use on Kestrel: a virtual
# environment with the packages the setup and postprocessing scripts import,
# plus a clone of amr-wind-frontend. Run it once on a login node (it needs
# internet access); rerun it to update.
#
#   ./setup_python_env.sh
#
# Environment variables (all optional):
#   REGRESSION_PY_DIR   where to put both (default /scratch/$USER/regression-python)
#   PYTHON_MODULE       Kestrel python module to build the venv from
#                       (default python/3.12.12)
#   FRONTEND_REF        amr-wind-frontend branch or commit (default main)
#
# Afterwards, point the regression scripts at it:
#   export REGRESSION_PYTHON=$REGRESSION_PY_DIR/venv/bin/python
#   export AMRWIND_FRONTEND=$REGRESSION_PY_DIR/amr-wind-frontend

set -euo pipefail

REGRESSION_PY_DIR=${REGRESSION_PY_DIR:-/scratch/${USER}/regression-python}
PYTHON_MODULE=${PYTHON_MODULE:-python/3.12.12}
FRONTEND_REF=${FRONTEND_REF:-main}
FRONTEND_URL=https://github.com/Exawind/amr-wind-frontend.git

module load "${PYTHON_MODULE}"
mkdir -p "${REGRESSION_PY_DIR}"
cd "${REGRESSION_PY_DIR}"

if [[ ! -x venv/bin/python ]]; then
    python3 -m venv venv
fi
venv/bin/python -m pip install --upgrade pip
venv/bin/python -m pip install --upgrade \
    numpy scipy pandas xarray netCDF4 matplotlib pyyaml ruamel.yaml

if [[ ! -d amr-wind-frontend/.git ]]; then
    git clone --recursive "${FRONTEND_URL}" amr-wind-frontend
fi
git -C amr-wind-frontend fetch --quiet origin
git -C amr-wind-frontend checkout --quiet "${FRONTEND_REF}"
if git -C amr-wind-frontend symbolic-ref -q HEAD >/dev/null; then
    git -C amr-wind-frontend pull --quiet --ff-only
fi
git -C amr-wind-frontend submodule update --init --recursive --quiet

# Check that a compute node can use the venv without the module loaded
module unload "${PYTHON_MODULE}"
venv/bin/python -c "import numpy, scipy, pandas, xarray, netCDF4, matplotlib, yaml, ruamel.yaml"

{
    echo "date:              $(date -Iseconds)"
    echo "python module:     ${PYTHON_MODULE}"
    echo "amr-wind-frontend: $(git -C amr-wind-frontend rev-parse HEAD)"
    venv/bin/python -m pip freeze
} > env_info.txt

echo
echo "export REGRESSION_PYTHON=${REGRESSION_PY_DIR}/venv/bin/python"
echo "export AMRWIND_FRONTEND=${REGRESSION_PY_DIR}/amr-wind-frontend"
