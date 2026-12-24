<!-- This file is automatically compiled into the website. Please copy linked files into .website_src/ paths to enable website rendering -->

# Actuator line NREL5MW in convectively unstable ABL 

This benchmark problem describes the simulation of a single NREL5MW turbine using an actuator line model in a turbulent, slightly convective unstable atmospheric boundary layer.

**Contents**

- [Simulation description and setup](#simulation-description-and-setup)
- [Postprocessing](#postprocessing)
- [Code performance](#code-performance)
- [Results](#results)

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

An OpenFAST turbine model is used to represent the aerodynamic, structural, and turbine controller dynamics.  The [ROSCO controller](https://github.com/NREL/ROSCO) is used to govern the turbine operation.  The NREL5MW turbine is placed in a 5km x 5km x 2km domain with a total mesh size of 70.5 million elements.  The background mesh resolution is 10m, with two levels of refinement to reach 2.5m resolution at the rotor disk.  For the blade-resolved problem, an additional two levels of refinement are used in the AMR-Wind domain.

![domain](results/images/NREL5MW_domain.png)

This atmospheric inflow for this case is generated via the [convectively unstable](../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md) benchmark case.


## Code performance

Full details provided in [**performance documentation**](performance/README.md).

The job was run on an HPC cluster using 8 nodes/896 CPU's and run for 23.3 hours wall-time:

| Parameter       | Value |
|---              |---  |
| Number of nodes | 8   |
| Number of CPUs  | 896 |
| Wall-time       | 23.3 hours|
| CPU-hours       | 20862     | 

## Postprocessing

Full details provided in [**postprocessing documentation**](postprocessing/README.md).

A full set of postprocessing scripts is provided to extract results and images from the AMR-Wind simulations.  These scripts and notebooks will provide the ability to generate
- velocity contour visualizations
- turbine performance results
- blade loading profiles
- downstream wake profiles

## Results

Full details provided in [**results documentation**](results/README.md).

A description of the AMR-Wind results is included in the results documentation.  When appropriate, these will include comparisons against results from other codes and other simulation fidelities of the same NREL5MW turbine case.

![Hub-height XY wake profile](results/images/WakeProfile_XY_300_900.png)
![XZ wake profile](results/images/WakeProfile_XZ_300_900.png)

## Monthly regression run

[`input_files/NREL5MW_ALM_BD_regression.inp`](input_files/NREL5MW_ALM_BD_regression.inp)
is the variant used for the monthly Kynema-SGF regression runs. It runs after
the monthly run of the [convective ABL precursor](../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md#monthly-regression-run),
restarting from that run's checkpoint at 15,000 s and reading its boundary
planes, so the whole chain is rerun from scratch each month. The flow and
turbine settings are those of `NREL5MW_ALM_BD_OFv402.inp`, with these
differences:

- the restart and boundary-plane paths, the body force, the wall-function
  values and `avg_theta.dat` are filled in from the precursor run by
  [`prepare_boundary_restart.py`](../../regression_tools/prepare_boundary_restart.py),
  which computes them over 15,000–16,000 s as the setup notebook did;
- the OpenFAST model is the r-test **v5.0.0** NREL 5MW model, set up with
  [`setup/nrel5mw_v500_rosco.yaml`](setup/nrel5mw_v500_rosco.yaml): the same
  edits as the v4.0.2 recipe. Kynema-SGF main builds against OpenFAST 3.5.x or
  4.1 and later, so the v4.0.2 model of the reference cannot be used with a
  current build. The new model also takes v5.0.0's defaults, for example tight
  module coupling, so expect small differences from the reference;
- only the met mast and the hub-height (`turbhh_`) and streamwise (`turbsw_`)
  planes are sampled; the other planes are not used by the postprocessing;
- 500 s of turbine time (15,000–15,500 s) instead of 1000 s, averaged over
  200–500 s instead of 300–900 s. The wake reaches the farthest profile
  (x/D = 9) in about 150 s, and every month sees the same inflow from the
  precursor, so the shorter window is enough to compare one month with the
  next. The comparison with the reference results, averaged over 300–900 s,
  is looser;
- a time step 1.8 times larger, 0.031 s (36 OpenFAST steps instead of 20), so
  the blade tip moves about one finest cell (2.5 m) per step instead of half
  a cell. The sampling and actuator output intervals are scaled to keep their
  spacing in time;
- checkpoints every 250 s, one plot file at the end, and current option names.

The same chain runs the [Kynema-FMB version](../NREL5MW_ALM_KYNEMA/README.md)
of this case.

### Running on Kestrel

[`submit_convective_turbine_chain.sh`](../../regression_tools/kestrel/submit_convective_turbine_chain.sh)
submits the precursor and both turbine cases as one chain of jobs, downloads
and sets up the OpenFAST model, and points it at the build's ROSCO library. See
[regression_tools](../../regression_tools/README.md) for the build and Python
environment it uses.

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build>
export REGRESSION_PYTHON=<venv python> AMRWIND_FRONTEND=<amr-wind-frontend>
RUN_ROOT=/scratch/$USER/regression/<month> QOS=standby \
    ../../regression_tools/kestrel/submit_convective_turbine_chain.sh
```

Each turbine case runs on 10 nodes (1040 ranks) by default. The reference run
took 23.3 h on 896 Flight cores for its 1000 s (58,080 steps), 1.44 s per step.
With Kynema-SGF v4.4.1 and the reference's time step, a step took 2.4 s on
Kestrel's standard nodes (the solve 2.1 s against 1.2 s) and about 1.5 s on
the high-bandwidth (`hbw`) nodes. The regression run has 16,134 steps: about
11 h on standard nodes, within the one-day limit of the normal and standby
QOS, or about 7 h on hbw nodes (`PARTITION=hbw`), about 7,000 core-hours
(estimated; the larger time step can take a few more solver iterations per
step).

The runs write checkpoints every 250 s, only for continuing a stopped job.
Resubmitting a turbine job continues the flow from its latest checkpoint, but
the turbine needs more: for the OpenFAST case, set
`Actuator.T0.openfast_start_time` to the checkpoint time and
`Actuator.T0.openfast_restart_file` to the OpenFAST checkpoint written with it.
For the Kynema-FMB case, set `Actuator.T0.kynema_fmb_restart_step` to the step
in the name of its checkpoint (`kynema_fmb_<step>_T0.chk`, steps counted from
the turbine start), written with each flow checkpoint.

### Postprocessing

[`postprocess_nrel5mw_alm.py`](../postprocessing_common/postprocess_nrel5mw_alm.py)
computes the turbine means, blade sectional loads and wake profiles over
200–500 s after the turbine starts (`--tavg`; the reference results average
300–900 s), as the OpenFAST_v40_Results, OpenFAST_SectionalLoading and
AVGPlanes notebooks do, and plots them against [`results`](results) in
`nrel5mw_alm.pdf`. It needs the same Python packages as the convective ABL
postprocessing and a clone of amr-wind-frontend.

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend>
```
