# Regression tools

Scripts for the monthly large-scale Kynema-SGF regression runs.

## Building Kynema-SGF on Kestrel

[`kestrel/build_kynema_sgf.sh`](kestrel/build_kynema_sgf.sh) builds Kynema-SGF
for Kestrel CPU nodes with
[kynema-manager](https://github.com/kynema/kynema-manager). It enables MPI,
NetCDF, Hypre, OpenFAST (5.0.0, with ROSCO) and Kynema-FMB, which covers the
features used by the benchmark cases. It needs an existing kynema-manager clone
(default `/scratch/$USER/kynema-manager`).

```bash
sbatch kestrel/build_kynema_sgf.sh
```

Settings are passed as environment variables (see the top of the script). The
most useful are `KYNEMA_SGF_REF`, the branch, tag or commit to build (default
`main`), and `BUILD_NAME`, which names the Spack environment
`env_kynema-sgf-<BUILD_NAME>` (default `regression-<date>`). For example:

```bash
KYNEMA_SGF_REF=v4.1.0 BUILD_NAME=v4.1.0 sbatch --export=ALL kestrel/build_kynema_sgf.sh
```

To check that the specs concretize before submitting, run it on a login node
with `CONCRETIZE_ONLY=1`; a later build reuses that environment.

Kynema-SGF is built from a clone inside the environment, checked out at the
requested ref. When the build finishes, the environment holds

- `kynema_sgf`: a link to the executable (use it as `KYNEMA_SGF_EXE` in the job
  scripts of the cases), and
- `build_info.txt`: the Kynema-SGF and kynema-manager commits and the concrete
  specs of Kynema-SGF, Kynema-FMB, OpenFAST and ROSCO, and
- `libdiscon.so`: a link to the ROSCO controller library, which the turbine
  cases load at run time.

Kynema-FMB, OpenFAST and the other dependencies are not pinned to commits:
`build_info.txt` records what was built.

## Running a case on Kestrel

[`kestrel/run_case.sbatch`](kestrel/run_case.sbatch) runs one input file in a
run directory. The node count, rank count, wall time and QOS are given when
submitting; each case's README gives them. It records the job, the executable
and the build's `build_info.txt` in `run_info.txt`, and when the run directory
already holds checkpoints it restarts from the latest one, so resubmitting
continues a run that was stopped (for example on standby). `PRE_RUN` gives a
command to run in the run directory before the solver starts; the turbine
chain below uses it to fill in the input from the precursor's output.

## Python environment on Kestrel

The setup and postprocessing scripts need Python with numpy, scipy, pandas,
xarray, netCDF4, matplotlib and pyyaml, and a clone of
[amr-wind-frontend](https://github.com/Exawind/amr-wind-frontend). Kestrel's
system Python has none of these.
[`kestrel/setup_python_env.sh`](kestrel/setup_python_env.sh) creates a virtual
environment and the clone (default in `/scratch/$USER/regression-python`) and
prints the two variables the other scripts use:

```bash
./kestrel/setup_python_env.sh
export REGRESSION_PYTHON=/scratch/$USER/regression-python/venv/bin/python
export AMRWIND_FRONTEND=/scratch/$USER/regression-python/amr-wind-frontend
```

## Turbine cases that restart from a precursor

[`prepare_boundary_restart.py`](prepare_boundary_restart.py) fills in a turbine
input from the precursor run it restarts from: the checkpoint at the restart
time, the boundary plane directory, the body force averaged over a window of
the precursor's statistics, and the mean temperature profile file. It also
sets the wall-function reference values (`ABL.wf_*`) when the input turns on
`ABL.inflow_outflow_mode`, the only case in which Kynema-SGF reads them. It does what amr-wind-frontend's `boundaryplane_restart` did in
the cases' setup notebooks, and gives the same values.

[`kestrel/submit_convective_turbine_chain.sh`](kestrel/submit_convective_turbine_chain.sh)
submits the convective ABL precursor and the two NREL 5MW actuator line cases
(OpenFAST with BeamDyn, and Kynema-FMB) as one chain: the turbine jobs start
when the precursor finishes, and each first runs `prepare_boundary_restart.py`.
Run it on a login node, since it downloads the OpenFAST turbine model:

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build>
export REGRESSION_PYTHON=... AMRWIND_FRONTEND=...
RUN_ROOT=/scratch/$USER/regression/<month> QOS=standby \
    ./kestrel/submit_convective_turbine_chain.sh
```

The turbine jobs run the cases' benchmark inputs with the
`regression_overrides` of `suite.json`; `FULL_BENCHMARK=1` leaves them out
and runs the full benchmark. Node counts, wall times, the averaging window and
further input overrides can be set through environment variables (see the top
of the script), for example to run a short test of the whole chain on a
coarse grid. The chain records the kynema-benchmarks commit of the inputs in
`chain_info.txt` and in each `run_info.txt`; when the scripts are copied to
the cluster without the `.git` directory, give it as `BENCHMARKS_VERSION`
(for example `$(git rev-parse --short=12 HEAD)` where the files were synced
from). `run_case.sbatch` records it the same way. The website shows it with
each run and links the case's inputs at that commit, because the inputs in the
repository may be newer than the last run; `collect_results.py
--benchmarks-version` sets it when `run_info.txt` does not have it.

## Monthly results and the website

[`suite.json`](suite.json) lists the cases of the monthly suite: their
description, image or video, postprocessing outputs and headline metrics.
Its `comparison` entry says, in bold under the description on the case's
page, whether disagreement with the reference data is expected and how the
monthly input differs from the full benchmark; `abbreviated` marks cases that
are shorter or coarser than their full benchmark. The
website's regression dashboard (Kynema-SGF Benchmarks → Monthly regression
suite) is built from it.

The postprocessing scripts write their figures with `RecordingPdfPages`
([`plot_record.py`](plot_record.py)), a drop-in `PdfPages` that also saves the
curves of every comparison plot to `<pdf name>_plots.json`. After a case is
run and postprocessed, collect the month's record with

```bash
python collect_results.py --case abl_stable --month 2027-01 \
    --run-dir /path/to/run --post-dir /path/to/postprocessing/output
```

which reads the solver logs and `run_info.txt` of the run (cost, time step,
CFL, linear-solver iterations) and the postprocessing outputs (curves and
scalars), and writes `kynema-sgf/regression_results/<month>/<case>.json`. The
month's records are added in one pull request. When the website is built, the
`kynema_regression` Sphinx extension (`.website_src/_ext`) compares each month
with the previous one and the reference data and generates the dashboard and
a page per case. To preview the website with records from another directory,
set `KYNEMA_REGRESSION_RESULTS` to it when running `sphinx-build`.

### Run checks

`collect_results.py` records these checks for every run, from the logs, the
input file in the run directory and the overrides in `run_info.txt`:

- **Completed**: the last log ends with AMReX's `finalized` line.
- **Reached stop**: the last step reached `time.stop_time` or `time.max_step`,
  whichever is set and comes first.
- **NaN/Inf**: no line of the logs prints a NaN or Inf as a number, and none
  reports a floating-point exception. A NaN often does not reach the log;
  instead every linear solve reports 0 iterations and zero residuals and the
  run keeps going, fast. 10 or more consecutive steps in which every solve in
  the solver table reports 0 iterations (`ZERO_ITER_STEPS` in
  `collect_results.py`) also fail this check.
- **Iteration caps**: for every linear solve in the log's solver table, how
  many steps reached the solve's iteration cap. The cap is the `maxiter` of
  the solve's MLMG options: `mac_proj` and `nodal_proj` for the projections,
  and `diffusion` then `<field>_diffusion` for the diffusion solves
  (`velocity_solve`, `temperature_solve`, ...), with MLMG's default of 200.
  Solves with `do_fixed_iters` always run to the cap and are not counted.
- **Time-step variability**: with a fixed time step (`time.fixed_dt > 0`), the
  range and spread (standard deviation over mean) of the CFL number; with an
  adaptive one, those of the time step.

A run whose record fails any of the first four checks, or the input checks below, is marked *Needs
attention* on the dashboard, with the reasons; the time-step variability is
shown with every run.

### Input checks

The monthly runs double as checks of their input files against the version
of Kynema-SGF they ran. `collect_results.py` reads three things from the
solver log:

- **Input errors**: the message a run stops on, such as a conflict between
  two options.
- **Deprecated options**: the warnings Kynema-SGF prints for options it still
  reads under an old name.
- **Options not read by the code**: the list AMReX prints at the end of a run
  ("Unused ParmParse Variables"): removed, renamed or misspelled options.

It then compares the case's regression input with the full benchmark input
it reduces, with `compare_inputs.py`. `suite.json` names both for each case
(`regression_input`, `full_inputs`). A case can instead run its benchmark
input itself with command-line overrides (`regression_overrides`, option to
value), as the NREL 5MW actuator line cases do; the run scripts pass them
after the input file, and the comparison is then between the benchmark input
and the same input with the overrides. A fix to such an input reaches the
monthly run and the benchmark at once. The comparison sorts every difference
into mesh, time, output, post-processing, paths (restart and boundary files,
models, libraries), renamed options, options the code does not read, and
differences documented in the case's `input_differences` (with the reason);
anything else is *unexpected*. A run with an input error, a deprecated or
unread option, or an unexpected difference needs attention. Give
`--source <Kynema-SGF checkout>/src`, the source the run was built from, to
find options that version does not read (`build_kynema_sgf.sh` leaves it in
the Spack environment as `kynema-sgf/src`):

```bash
python collect_results.py --case abl_stable --month 2027-01 \
    --run-dir <run> --post-dir <postprocessing> --source <env>/kynema-sgf/src
```

`compare_inputs.py` also runs on its own, for one case or the whole suite,
and exits with status 1 if any difference is unexpected:

```bash
python compare_inputs.py --source <env>/kynema-sgf/src
python compare_inputs.py --case alm_nrel5mw_openfast --all-categories
```

Full benchmark inputs that have a separate regression variant are not run;
they are compared through that variant. A case can also list `related_inputs`: close
variants of it elsewhere in the repository, such as the neutral case's
D-grid refinement study, the precursor runs without a turbine, or the rigid
OpenFAST model. Each is compared with the regression input, the input the
monthly run exercises, so the run covers it except where the comparison
shows a difference. The case's `input_differences` apply to them too, and
`related_differences` documents what is particular to one of them. Their
differences are shown on the case page but do not mark the run as needing
attention. When a full or related input is updated, rerun the comparison.

The benchmark inputs the suite neither runs nor compares (verification and
validation cases, the other channel variants) are listed in
`input_checks.json`. After the monthly runs, `check_inputs.py` runs each of
them for one time step with the same build and reads its log for the same
three things: input errors, deprecated options and options not read. One step,
not `incflo.dry_run`: a dry run skips the projections, so the options read only
there (`nodal_proj.*`) would be listed as unused. Each check runs in a copy of
its case directory made of links, so nothing is written into the benchmarks.
An option a case sets only for its own postprocessing, which the solver does
not read, goes in the check's `expected_unused` list: it is reported apart and
does not count as an issue. All of them fit in one node for well under an hour:

```bash
cd kestrel
sbatch --qos=standby --export=ALL,KYNEMA_SGF_EXE=<env>/kynema_sgf,WORK_DIR=<dir>,MONTH=2027-01,PYTHON=<venv>/bin/python \
    check_inputs.sbatch
```

The report, `input_checks.json`, goes in the work directory and, with
`MONTH`, beside that month's records. `check_inputs.py` refuses an input the
suite already covers; when a case joins the suite, remove its inputs from
`input_checks.json`.
