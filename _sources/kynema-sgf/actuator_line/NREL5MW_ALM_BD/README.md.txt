<!-- This file is automatically compiled into the website. Please copy linked files into .website_src/ paths to enable website rendering -->

# Actuator line NREL5MW in convectively unstable ABL 

This benchmark problem describes the simulation of a single NREL5MW turbine using an actuator line model in a turbulent, slightly convective unstable atmospheric boundary layer.

**Contents**

- [Benchmark runs and input versions](#benchmark-runs-and-input-versions)
- [Simulation description and setup](#simulation-description-and-setup)
- [Postprocessing](#postprocessing)
- [Code performance](#code-performance)
- [Results](#results)
- [Monthly regression run](#monthly-regression-run)

## Benchmark runs and input versions

The inputs in this folder are kept up to date for the latest Kynema-SGF. They
can be newer than the last benchmark run: when the inputs change without a
new run, for example to keep them working with a newer code version, the
changes are listed below. Each run names the kynema-benchmarks version of the
inputs it used.

| Run | Code versions | Inputs | Results |
|---  |---            |---     |---      |
| **Current** (December 2026) | Kynema-SGF v4.4.1, OpenFAST v5.0.0, ROSCO 2.9.0 | `input_files/NREL5MW_ALM_BD.inp` as in kynema-benchmarks [#67](https://github.com/Kynema/kynema-benchmarks/pull/67) | [results](results/README.md#current-run-kynema-sgf-v441-december-2026) |
| Archived (March 2025) | AMR-Wind v3.4.0-16-g26063277, OpenFAST v4.0.2, ROSCO 2.9 | `input_files/NREL5MW_ALM_BD_OFv402.inp` at kynema-benchmarks [f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/actuator_line/NREL5MW_ALM_BD) | [results](results/README.md#archived-runs) |

Input changes since the current run, with no effect on the results:

- **Five options the code does not read removed** (kynema-benchmarks #67,
  after the run). They are `ABL.wf_velocity`, `ABL.wf_vmag` and
  `ABL.wf_theta`, which Kynema-SGF reads only with
  `ABL.inflow_outflow_mode = true`, which this case has never set, the
  archived run included; `ABL.bndry_planes`, read only when writing boundary
  planes; and `ABLForcing.abl_forcing_height`, read only by `ABLForcing`
  where this case uses `BodyForce`. The monthly regression lists them as
  options not read.

## Simulation description and setup

Full details provided in [**setup documentation**](setup/README.md).

The characteristics of the NREL5MW turbine used in this study are are defined in the technical report [NREL/TP-500-38060](https://www.nrel.gov/docs/fy09osti/38060.pdf).  The basic properties are included below

| Turbine property | Value |
| ---              | ---   |
| Rotor diameter   | 126 m |
| Hub-height       | 90 m  |
| Rated power      | 5 MW  |
| Rated wind speed  | 11.4 m/s |
| Rated rotor speed | 12.1 rpm |
| Cut in wind speed | 3 m/s |
| Cut out wind speed | 25 m/s |

An OpenFAST turbine model is used to represent the aerodynamic, structural, and turbine controller dynamics.  The [ROSCO controller](https://github.com/NREL/ROSCO) is used to govern the turbine operation.  The NREL5MW turbine is placed in a 5km x 5km x 2km domain with a total mesh size of 70.5 million elements.  The background mesh resolution is 10m, with two levels of refinement to reach 2.5m resolution at the rotor disk.  For the blade-resolved problem, an additional two levels of refinement are used in the Kynema-SGF domain.

![domain](results/images/NREL5MW_domain.png)

This atmospheric inflow for this case is generated via the [convectively unstable](../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md) benchmark case.

The same case with the turbine modeled by Kynema-FMB instead of OpenFAST is
[NREL5MW_ALM_KYNEMA](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/actuator_line/NREL5MW_ALM_KYNEMA/README.md).

## Postprocessing

[`postprocess_nrel5mw_alm.py`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/actuator_line/postprocessing_common/postprocess_nrel5mw_alm.py)
computes the turbine means, blade sectional loads and wake profiles of a run,
and plots them against the reference results in [`results`](results/README.md)
in `nrel5mw_alm.pdf`. It averages over 200–500 s after the turbine starts by
default, the window of the monthly regression run; use `--tavg 300 900` for
the full benchmark. It needs numpy, pandas, matplotlib and netCDF4, and a
clone of [amr-wind-frontend](https://github.com/Exawind/amr-wind-frontend) for
the wake profiles.

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend> --tavg 300 900
```

The Jupyter notebooks and scripts described in the
[**postprocessing documentation**](postprocessing/README.md) processed the
archived run. The script follows their settings, and they also make the
contour visualizations, which the script does not.

## Code performance

The current run used 10 nodes (1,040 ranks) of the high-bandwidth (`hbw`)
partition of NLR's Kestrel cluster, for 1000 s of turbine time (58,081 steps of
0.0172 s):

| Parameter       | Value |
|---              |---  |
| Number of nodes | 10  |
| Number of CPUs  | 1,040 |
| Wall-time       | 26.1 hours |
| CPU-hours       | 27,100 |
| Time per step   | 1.62 s |

On Kestrel's standard nodes a step took 2.4 s. The archived run took
23.3 hours on 8 nodes (896 CPUs) of Sandia's Flight cluster, 1.44 s per step;
see the [**performance documentation**](performance/README.md) of that run.

## Results

Full details provided in [**results documentation**](results/README.md).

The results documentation compares the current run with the archived
AMR-Wind run, the reference for this case: turbine means and time series,
blade loading and wake profiles.

![Hub-height XY wake profile](results/images/KynemaSGF_v441_wake_XY.png)
![XZ wake profile](results/images/KynemaSGF_v441_wake_XZ.png)

## Monthly regression run

The monthly Kynema-SGF regression suite runs
[`input_files/NREL5MW_ALM_BD.inp`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/actuator_line/NREL5MW_ALM_BD/input_files/NREL5MW_ALM_BD.inp) itself,
made cheaper by command-line overrides. They are listed with their reasons
under `regression_overrides` and `input_differences` in
[`suite.json`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/suite.json):

- 500 s of turbine time (15,000–15,500 s) instead of 1000 s, averaged over
  200–500 s instead of 300–900 s. The wake reaches the farthest profile
  (x/D = 9) in about 150 s, and every month sees the same inflow from the
  precursor, so the shorter window is enough to compare one month with the
  next. Over that window the benchmark run's means differ from its 300–900 s
  means by about 1% in power and torque and under 0.5% in thrust and rotor
  speed (see the [results](results/README.md#current-run-kynema-sgf-v441-december-2026));
- a time step 1.8 times larger, 0.031 s (36 OpenFAST steps instead of 20), so
  the blade tip moves about one finest cell (2.5 m) per step instead of half
  a cell. The sampling and actuator output intervals are scaled to keep their
  spacing in time;
- one plot file at the end.

So a fix to the input reaches both the monthly run and the benchmark. The
monthly run comes after the monthly run of the
[convective ABL precursor](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/README.md#monthly-regression-run),
restarting from its checkpoint at 15,000 s and reading its boundary planes, so
the whole chain is rerun from scratch each month. The same chain runs the
[Kynema-FMB version](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/actuator_line/NREL5MW_ALM_KYNEMA/README.md) of this case.

### Running on Kestrel

[`submit_convective_turbine_chain.sh`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/kestrel/submit_convective_turbine_chain.sh)
submits the precursor and both turbine cases as one chain of jobs, downloads
and sets up the OpenFAST model, points it at the build's ROSCO library, and
fills in the precursor with
[`prepare_boundary_restart.py`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/prepare_boundary_restart.py).
See [regression_tools](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/README.md) for the build and
Python environment it uses.

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build>
export REGRESSION_PYTHON=<venv python> AMRWIND_FRONTEND=<amr-wind-frontend>
RUN_ROOT=/scratch/$USER/regression/<month> QOS=standby \
    ../../regression_tools/kestrel/submit_convective_turbine_chain.sh
```

`FULL_BENCHMARK=1` leaves out the regression overrides and runs the full
benchmark. Each turbine case runs on 10 nodes (1040 ranks) by default. The
monthly run has 16,134 steps of about 1.7 s on the high-bandwidth nodes
(`PARTITION=hbw`), about 8 h and 8,000 core-hours, or about 11 h on standard
nodes, within the one-day limit of the normal and standby QOS.

The runs write checkpoints every 250 s, only for continuing a stopped job.
Resubmitting a turbine job continues the flow from its latest checkpoint, but
the turbine needs more: for the OpenFAST case, set
`Actuator.T0.openfast_start_time` to the checkpoint time and
`Actuator.T0.openfast_restart_file` to the OpenFAST checkpoint written with it.
For the Kynema-FMB case, set `Actuator.T0.kynema_fmb_restart_step` to the step
in the name of its checkpoint (`kynema_fmb_<step>_T0.chk`, steps counted from
the turbine start), written with each flow checkpoint.

Postprocess the monthly run with the default window:

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend>
```
