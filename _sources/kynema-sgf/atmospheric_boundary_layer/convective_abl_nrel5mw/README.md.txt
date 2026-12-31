<!-- This file is automatically compiled into the website. Please copy linked files into .website_src/ paths to enable website rendering -->

# Convectively unstable ABL for wind turbine simulations

This benchmark problem is a slightly convective unstable atmospheric boundary
layer that is used as an inflow for the [actuator line
NREL5MW](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/actuator_line/NREL5MW_ALM_BD) and [geometry resolved NREL5MW](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-driver/NREL_5MW_Turbine)
benchmark cases. The conditions and details of the case are summarized below:

- Hub-height wind speed: 11.4 m/s
- Hub-height wind direction: 240 degrees SW
- Surface roughness: 0.01 m
- Surface temperature flux: 0.005 K-m/s
- Domain size: 5120m x 5120m x 1920m 
- Mesh size: 512 x 512 x 192
- Total mesh size: 50331648 cells

**Contents**

- [Simulation setup](#simulation-setup)
- [Benchmark runs and input versions](#benchmark-runs-and-input-versions)
- [Performance](#performance)
- [Results](#results) (current run)
- [Archived runs](#archived-runs)
- [Monthly regression run](#monthly-regression-run)

## Simulation Setup

Full details of the simulation setup are provided in [**setup documentation**](setup/README.md).

The case was set up using the [AMR-Wind frontend](https://github.com/Exawind/amr-wind-frontend) with the notebook [convectiveABL_setup.ipynb](setup/convectiveABL_setup.ipynb).  This allows the locations of the refinement regions and sampling planes to be setup properly relative to the location of the NREL5MW turbine.

Input files are in the [input_files](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files) directory.  There are two stages to this run:

1. Spin-up of the precursor: Use the [convective_abl.inp](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files/convective_abl.inp) input file to run the case from t=0 to 15,000 seconds.

2. Capture the boundary plane and sampling plane data: Use [convective_abl_bndry.inp](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files/convective_abl_bndry.inp) to run the case from t=15,000 to 20,000 seconds to output the data needed to run the turbine cases.

[`convective_abl_regression.inp`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files/convective_abl_regression.inp)
runs both stages as one job, as the monthly regression runs do (see
[Monthly regression run](#monthly-regression-run)).

## Benchmark runs and input versions

The page shows the current run first. Replaced runs are kept under
[Archived runs](#archived-runs). Their inputs are in the git history of
kynema-benchmarks, at the version listed.

| Run | Code | Machine | Inputs (kynema-benchmarks version) |
| --- | --- | --- | --- |
| **Current** (December 2026) | Kynema-SGF v4.4.1 ([8b31a9246](https://github.com/kynema/kynema-sgf/commit/8b31a9246c57b58450f81dbdbbcbbaf50b238042)) | NREL Kestrel, 8 standard nodes, 768 ranks | `convective_abl_regression.inp` (one job, 0 to 20,000 s), as in [#67](https://github.com/Kynema/kynema-benchmarks/pull/67) |
| Archived (2024) | AMR-Wind v3.1.4-17-gf67a52dd ([f67a52dd](https://github.com/Exawind/amr-wind/commit/f67a52dd6aa1882595d16700527470bc8097cb13)) | Sandia Flight, 8 nodes, 896 CPUs | `convective_abl.inp` and `convective_abl_bndry.inp` (two stages), at [f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files) |

The two runs have the same grid, time step and physics. The current run
differs in how it was run, not in the flow:

- it runs as one job, with no checkpoint restart at 15,000 s;
- its random initial perturbations differ, since they are seeded by MPI rank;
- it samples only what the scripted postprocessing uses: the met mast, and the
  27 m and 90 m XY planes. It leaves out the rotor, side-view and 153 m planes.

The NREL 5MW actuator line cases' current runs restart from the current run.

Input changes since the current run, with no effect on the results:

- **Two-stage inputs brought up to current option names** (#67). This applies
  to `convective_abl.inp` and `convective_abl_bndry.inp`:
  - `ABL.reference_temperature` and `BoussinesqBuoyancy.reference_temperature`
    are now `transport.reference_temperature`;
  - options the code does not read, or that repeat the default, are removed.

  With these changes the two-stage inputs differ from the current run's input
  only in staging and sampling. They have not been run with Kynema-SGF.

## Performance

The current run, on NREL's Kestrel (two Intel Xeon Sapphire Rapids CPUs, 104
cores per node):

| Parameter | Value |
| --- | --- |
| Number of nodes | 8 (standard partition) |
| MPI ranks | 768 |
| Time steps | 40,000 (0 to 20,000 s) |
| Wall time | 7.2 hours |
| Time per step | 0.645 s |
| Core-hours | 5,960 |

The archived run's 15,000 s spin-up took 5.4 hours on 896 Flight cores, about
0.65 s per step (see [Archived runs](#archived-runs)).

## Results

Statistics are computed over $t \in [15000, 20000]$ s with
[`postprocessing/postprocess_convective_abl.py`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/postprocessing/postprocess_convective_abl.py),
which scripts the profile, met mast and spectra notebooks with the same
settings. The processed data are in
[`results/KynemaSGF_v441`](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/results/KynemaSGF_v441). The figures compare the
current run with the archived run.

Horizontally averaged statistics at the bottom tip, hub height and top tip of
the NREL 5MW, with the archived run's values in parentheses:

| z | Horizontal velocity | Wind direction | TI (TKE) | Shear exponent | Veer |
| --- | --- | --- | --- | --- | --- |
| 27 m | 9.90 m/s (9.89) | 239.76 deg (239.74) | 8.35 % (8.29) | 0.129 (0.130) | 0.0080 deg/m (0.0087) |
| 90 m | 11.40 m/s (11.40) | 240.00 deg (240.00) | 6.27 % (6.17) | 0.082 (0.082) | 0.0014 deg/m (0.0006) |
| 153 m | 11.92 m/s (11.90) | 240.13 deg (240.02) | 5.53 % (5.38) | 0.077 (0.069) | 0.0026 deg/m (0.0001) |

Over the rotor disk, the fitted shear exponent is 0.095 (0.094) and the veer is
0.0022 deg/m (0.0015). Other quantities:

- $u^*$ = 0.469 m/s (0.468)
- $z_i$ = 805 m (803). This is the height of the largest gradient of the
  planar-averaged potential temperature, averaged over the window.
- Obukhov length = -2433 m (-2447), computed at z = 27 m.

### Horizontal profiles

![Mean profiles](results/images/convective_v441_profiles.png)

![Resolved Reynolds stresses](results/images/convective_v441_stresses.png)

![Resolved vertical heat flux](results/images/convective_v441_heatflux.png)

### Met mast profiles

![Met mast average](results/images/convective_v441_metmast.png)

### Spectra

Temporal spectra from the 27 m and 90 m XY planes, with the Kaimal spectrum:

![Temporal spectra](results/images/convective_v441_temporal_spectra.png)

2D wavenumber spectra of the same planes:

![Wavenumber spectra](results/images/convective_v441_wavenumber_spectra.png)

The integral length scales and instantaneous flow visualizations are not
scripted, and were not repeated for the current run. See the archived run.

## Archived runs

### Archived: AMR-Wind f67a52dd on Flight (2024)

Run with the two-stage inputs at kynema-benchmarks
[f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files).
Its processed data are in [`results`](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/results), and the figures were made with
the notebooks in [`postprocessing`](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/postprocessing).

#### Performance (archived run)

Full details are in the [**performance documentation**](performance/README.md).

The simulation was run on the Sandia Flight HPC cluster using the following resources: 

| Parameter       | Value |
|---              |---  |
| Number of nodes | 8   |
| Number of CPUs  | 896 |
| Wall-time       | 5.4 hours|
| CPU-hours       | 4821.7 |  


#### Results (archived run)

Statistics from the ABL are calculated over the time interval $t \in [15000 , 20000]s$ using scripts and notebooks from the [postprocessing](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/postprocessing) directory. The results are saved to the [results](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/results/) directory.  

Horizontally averaged statistics are computed in the
[AVG_horiz_profiles.ipynb](postprocessing/AVG_horiz_profiles.ipynb) notebook and
are summarized in the following table at the bottom-tip, hub-height, and top-tip
location of the NREL5MW:

| z | Horizontal Velocity | Wind Direction | TI (TKE) | Shear Exponent | Veer|
|--|--|--|--|--|--|
|27 m  | 9.89 m/s  | 239.74 deg | 8.29 % | 0.1300 | 0.0087 deg/m
|90 m  | 11.40 m/s  | 240.00 deg | 6.17 % | 0.0815 | 0.0006 deg/m
|153 m  | 11.90 m/s  | 240.02 deg | 5.38 % | 0.0693 | 0.0001 deg/m

The veer and shear exponent over the rotor disk are 0.0015 deg/m and 0.0944, respectively. The corresponding friction velocity, $u^*$, inversion height, $z_i$, and Obukhov length-scale for this simulation are:

 - $u^*$ = 0.468 m/s
 - $z_i$ = 803.133 m
 - Obukhov Length = -2447.446 m (computed at z=27 m)  


##### Flow Visualizations

An instantaneous hub-height visualization of the horizontal velocity at $t=15,000s$ is included below. 
![HH WS contour](results/XYdomain_15000.png)

##### Horizontal Profiles

Horizontally averaged profiles are computed in the [AVG_horiz_profiles.ipynb](postprocessing/AVG_horiz_profiles.ipynb) Jupyter notebook are shown below. 

**Note**: The python routines for computing horizontal profiles from the statistics file(s) generated by AMR-Wind rely on importing the [postproamrwindabl](https://github.com/Exawind/amr-wind-frontend/blob/main/postproamrwindabl.py) module from the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library. It is not necessary to import the entire AMR-Wind front end library to compute the horizontal profiles.  If necessary, download the module files and edit the lines in the python code which define `postproamrwinddir` to include the location of that module:
```python
# Location of postproamrwindabl module inside the amr-wind-frontend
postproamrwinddir = '~/src/amr-wind-frontend/'
import sys, os, shutil, io
if postproamrwinddir not in sys.path:
    sys.path.append(postproamrwinddir)
```

###### Horizontal velocity:
![Uhoriz_Profile](postprocessing/figures/AVG_horiz_profiles_Uhoriz.png)

###### Temperature:
![T_Profile](postprocessing/figures/AVG_horiz_profiles_T.png)

###### Wind Direction:
![winddir_profile](postprocessing/figures/AVG_horiz_profiles_WindDir.png)

###### Turbulence Intensity (TKE):
![TI_profile](postprocessing/figures/AVG_horiz_profiles_TI.png)

###### Resolved Reynolds stresses:
![uw_profile](postprocessing/figures/AVG_horiz_profiles_RE.png)

###### Resolved Temperature Fluxes:
![vw_profile](postprocessing/figures/AVG_horiz_profiles_uT.png)

##### Metmast Profiles

Averaged wind profiles from a virtual metmast at the turbine location are computed in the [AVG_metmast.ipynb](postprocessing/AVG_metmast.ipynb) Jupyter notebook and are shown below.

![Met mast average](results/avgmetmast_0600.png)

**Note**: The path to the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library must be provided in the [AVG_metmast.ipynb](postprocessing/AVG_metmast.ipynb) Jupyter notebook.  If necessary, download the library and edit the lines which define `amrwindfedirs` to include any locations of that library, e.g.,
```python
# Add any possible locations of amr-wind-frontend here
amrwindfedirs = ['/projects/wind_uq/lcheung/amrwind-frontend/',
                 '/ccs/proj/cfd162/lcheung/amrwind-frontend/']
import sys, os, shutil, io
for x in amrwindfedirs: sys.path.insert(1, x)
```

##### Wavenumber Spectra

Two-dimensional (2D) wavenumber spectra are computed from the XY planes sampled from AMR-Wind using the [post-processing engine](https://github.com/Exawind/amr-wind-frontend/tree/main/postproengine) in the the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library. The [yaml file](https://github.com/Kynema/kynema-benchmarks/blob/main/amr-wind/atmospheric_boundary_layer/convective_abl_nrel5mw/postprocessing/postpro_windspectra.yaml) for computing 2D wavenumber spectra of vertical planes sampled in this benchmark case can be called using the [ppengine.py](https://github.com/Exawind/amr-wind-frontend/blob/main/utilities/ppengine.py) utility as
```
python ppengine.py postpro_windspectra.yaml
```
Details of the 2D wavenumber computation can be found in the [documentation](https://github.com/Exawind/amr-wind-frontend/tree/main/postproengine/doc) for the post-processing engine.
The [ABL_wavenumber_spectra.ipynb](postprocessing/ABL_wavenumber_spectra.ipynb) Jupyter notebook plots the energy, horizontal, and vertical 2D wavenumber spectra, which are reported below at the bottom-tip and hub-height locations of the NREL5MW: 

![wavenumber_spectra](postprocessing/figures/ABL_wavenumber_spectra.png)

##### Temporal Spectra

Temporal spectra are computed from the XY planes sampled from AMR-Wind using the [post-processing engine](https://github.com/Exawind/amr-wind-frontend/tree/main/postproengine) in the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library. The [ABL_temporal_spectra.ipynb](postprocessing/ABL_temporal_spectra.ipynb) Jupyter notebook can be used to compute the temporal spectra and to plot the results against a Kaimal spectra. 
Details of the temporal spectra computation can be found in the [documentation](https://github.com/Exawind/amr-wind-frontend/tree/main/postproengine/doc) for the post-processing engine. 

**Note**: The path to the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library must be provided in the [ABL_temporal_spectra.ipynb](postprocessing/ABL_temporal_spectra.ipynb) Jupyter notebook.  If necessary, download the library and edit the lines which define `amrwindfedirs` to include any locations of that library, e.g.,
```python
# Add any possible locations of amr-wind-frontend here
amrwindfedirs = ['/projects/wind_uq/lcheung/amrwind-frontend/',
                 '/ccs/proj/cfd162/lcheung/amrwind-frontend/']
import sys, os, shutil, io
for x in amrwindfedirs: sys.path.insert(1, x)
```
The streamwise, lateral, and vertical temporal spectra sampled from XY planes at the bottom-tip and hub-height locations of the NREL5MW are reported below:

###### z = 27m
![temporal_spectra_27](postprocessing/figures/ABL_temporal_spectra_z27.png)

###### z = 90m
![temporal_spectra_90](postprocessing/figures/ABL_temporal_spectra_z90.png)

##### Integral Length scale 

The longitudinal and latitudinal integral length scales are computed in the [ABL_integral_lengthscale.ipynb](postprocessing/ABL_integral_lengthscale.ipynb) notebook, resulting in 

- Longitudinal length scale = 539.61 m 
- Latitudinal length scale  = 97.13 m

The computation of the integral length scale relies on the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library to compute the two-point correlation. 

**Note**: The path to the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) library and the AMR-Wind front end [utilities](https://github.com/Exawind/amr-wind-frontend/tree/main/utilities) must be provided in the [ABL_integral_lengthscale.ipynb](postprocessing/ABL_integral_lengthscale.ipynb) notebook. If necessary, download the library and edit the lines which define `amrwindfedirs` to include any locations of that library, e.g.,
```python
# Add any possible locations of amr-wind-frontend here
amrwindfedirs = ['/projects/wind_uq/lcheung/amrwind-frontend/',
                 '/ccs/proj/cfd162/lcheung/amrwind-frontend/']
import sys, os, shutil
for x in amrwindfedirs: sys.path.insert(1, x)
for x in amrwindfedirs: sys.path.insert(1, x+'/utilities')  
```
The two-point correlation, $R_{ij}$, as a function of longitudinal and latitudinal separation distance $\boldsymbol{\xi}$ are shown below at multiple locations, $\boldsymbol{x}$, on the XY-plane at z=90m:

![intL_long](postprocessing/figures/ABL_integral_lengthscale_long.png)
![intL_lat](postprocessing/figures/ABL_integral_lengthscale_lat.png)

## Monthly regression run

[`input_files/convective_abl_regression.inp`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/input_files/convective_abl_regression.inp)
is the variant used for the monthly Kynema-SGF regression runs. It has the same
grid, time step and physics as the two inputs above, but runs as one job from
t = 0 to 20,000 s, starting from the input-file initial condition with no
checkpoint restart between the stages:

- the boundary planes (`xlo`, `ylo`) are written from 15,000 s, as before;
- the virtual met mast is sampled every step and the 27 m and 90 m XY planes
  every 2.5 s (5 steps), both from 15,000 s. The temporal spectra in the
  reference used every 5th step as well. The rotor, side-view, hub-height and
  153 m planes are left out, since no postprocessing uses them;
- plot files are written every 5000 s and checkpoints every 5000 s (only for
  continuing a stopped job);
- options renamed since the reference run use their current names, and unused
  options are removed. One of them, `CoriolisForcing.turn_off_vertical_force`,
  was never read by any code version, so the reference run also used the full
  3-D Coriolis force.

### Running on Kestrel

Build Kynema-SGF with [`build_kynema_sgf.sh`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/kestrel/build_kynema_sgf.sh)
and run with [`run_case.sbatch`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/kestrel/run_case.sbatch):

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build>
sbatch --nodes=8 --ntasks=768 --time=16:00:00 --qos=normal --job-name=convective-abl \
    --export=ALL,INPUT=$PWD/input_files/convective_abl_regression.inp,RUN_DIR=<run directory> \
    ../../regression_tools/kestrel/run_case.sbatch
```

The input sets 1536 boxes (`amr.max_grid_size = 32`). Run with **768 MPI ranks**
(two boxes each, 96 per node on 8 nodes) so that every run starts from the
same initial condition: the random perturbations are seeded by MPI rank. If the
rank count changes, start a new baseline. Resubmitting the same command
continues a stopped run from its latest checkpoint. Use `--qos=standby` for the
regular monthly runs.

The NREL 5MW actuator line cases restart from this run. To run them as well,
submit the whole chain with
[`submit_convective_turbine_chain.sh`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/kestrel/submit_convective_turbine_chain.sh)
instead (see the [NREL 5MW case](../../actuator_line/NREL5MW_ALM_BD/README.md#monthly-regression-run)).

The December 2026 run took 7.2 h (0.645 s per step) and about 6,000
core-hours on 8 standard Kestrel nodes. The run writes about 80 GB of boundary planes, 40 GB
of XY planes and 25 GB of plot files.

### Postprocessing

[`postprocessing/postprocess_convective_abl.py`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/postprocessing/postprocess_convective_abl.py)
is a scripted version of the profile, met mast and spectra notebooks. It calls
the same [amr-wind-frontend](https://github.com/Exawind/amr-wind-frontend)
functions with the same settings, writes CSV files with the same names and
columns as those in [`results`](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw/results), and plots each against `results` in
`convective_abl.pdf`.

Requirements: Python 3 with `numpy`, `scipy`, `matplotlib`, `netCDF4`,
`xarray`, `pandas` and `pyyaml` (or `ruamel.yaml`), and a clone of
amr-wind-frontend.

```bash
python postprocessing/postprocess_convective_abl.py <run directory> \
    --amrwind-frontend <amr-wind-frontend> --out-dir <output directory>
```

Besides the profile, met mast and spectra CSV files, it writes
`report_heights.csv` (the [results table](#results) at 27, 90 and 153 m, with the fitted
shear exponent and veer over the rotor) and `report_scalars.csv` ($u_*$ and
$z_i$). $z_i$ is the height of the largest gradient of the planar-averaged
potential temperature, averaged over the window; the code's own `zi` is kept as
`zi_stats` because CPU builds from August 2025 until v4.4.1
([kynema/kynema-sgf#2139](https://github.com/kynema/kynema-sgf/pull/2139)) write
a wrong constant there (see the [unstable case](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/atmospheric_boundary_layer/unstable/README.md)). `--skip-spectra` skips the slower spectra. The integral length scale
and instantaneous-plane notebooks are not scripted.
