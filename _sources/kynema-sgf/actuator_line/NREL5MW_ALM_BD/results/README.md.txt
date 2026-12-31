# NREL5MW results

The results of the NREL5MW ALM simulation are shown here: first the current
benchmark run, then the archived runs it replaced. Many of the scripts and
notebooks used to create the results are documented in the
[postprocessing](../postprocessing/README.md) section, where we describe the
settings and parameters used.

**Contents**

- [Current run: Kynema-SGF v4.4.1 (December 2026)](#current-run-kynema-sgf-v441-december-2026)
- [Archived runs](#archived-runs)
  - [AMR-Wind with OpenFAST v4.0.2 (March 2025)](#archived-runs)

## Current run: Kynema-SGF v4.4.1 (December 2026)

The current benchmark run used Kynema-SGF v4.4.1 (SHA 8b31a92), OpenFAST
v5.0.0 and ROSCO 2.9.0, with the inputs `input_files/NREL5MW_ALM_BD.inp` as in
kynema-benchmarks [#67](https://github.com/Kynema/kynema-benchmarks/pull/67).
The inputs in the repository can be newer; see the
[benchmark runs](../README.md#benchmark-runs-and-input-versions) for changes
since this run. The case was run once with OpenFAST (BeamDyn) and once with the
turbine modeled by [Kynema-FMB](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/actuator_line/NREL5MW_ALM_KYNEMA/README.md), whose
input differs only in the turbine block. Both runs used the archived run's
0.0172 s time step, ran on Kestrel in December 2026, and restarted from a new
run of the [convective ABL precursor](../../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md)
with the same build. They are compared with the archived AMR-Wind run below,
which is still the reference for the comparisons.

These runs differ from the archived reference run in three ways:

- the inflow comes from a new precursor run, so it is a different realization
  of the same turbulence;
- the OpenFAST case uses the r-test v5.0.0 NREL 5MW model, not v4.0.2;
- the Kynema-FMB case uses a different structural and controller
  implementation of the same turbine.

Expect agreement in the means, not in the time histories.

The monthly regression runs the same input for 500 s with a 0.031 s step and
averages over 200–500 s; this full-length run is the record of how the case
compares with the reference.

### Turbine means

Means over 300–900 s, with the difference from the reference in parentheses.
Kynema-FMB writes generator torque, not rotor torque, so it has no `RotTorq`.

|                                 |BldPitch1          |RotSpeed              |RotThrust              |RotTorq                  |GenPwr                  |
|---                              |---                |---                   |---                    |---                      |---                     |
|Reference (OpenFAST v4.0.2)      |2.668 deg          |11.770 rpm            |564.884 kN             |3127.292 kN-m            |3653.283 kW             |
|Kynema-SGF v4.4.1 + OpenFAST     |2.704 deg (+1.3%)  |11.846 rpm (+0.64%)   |567.148 kN (+0.40%)    |3134.258 kN-m (+0.22%)   |3677.735 kW (+0.67%)    |
|Kynema-SGF v4.4.1 + Kynema-FMB   |2.894 deg (+8.5%)  |11.877 rpm (+0.91%)   |568.598 kN (+0.66%)    |–                        |3746.519 kW (+2.6%)     |

The OpenFAST case agrees with the reference to within 1.3% in every quantity.
The Kynema-FMB case runs slightly faster and pitches about 0.2 deg more, and
makes 2.6% more power. That is a code-to-code difference, not a check against
the same model.

The monthly regression runs average over 200–500 s. Over that window the same
runs give these means:

|                                 |BldPitch1          |RotSpeed              |RotThrust              |RotTorq                  |GenPwr                  |
|---                              |---                |---                   |---                    |---                      |---                     |
|Kynema-SGF v4.4.1 + OpenFAST     |2.822 deg (+5.8%)  |11.849 rpm (+0.67%)   |567.804 kN (+0.52%)    |3168.810 kN-m (+1.3%)    |3717.630 kW (+1.8%)     |
|Kynema-SGF v4.4.1 + Kynema-FMB   |2.964 deg (+11.1%) |11.880 rpm (+0.94%)   |571.539 kN (+1.2%)     |–                        |3798.886 kW (+4.0%)     |

The shorter window alone moves power and torque by about 1%, thrust and
rotor speed by under 0.5%, and blade pitch by about 0.1 deg (3–4%, because
the pitch is small).

![Turbine time series](images/KynemaSGF_v441_turbine.png)

### Blade loading and wake profiles

The mean blade sectional loads of the OpenFAST case lie on the reference:

![Sectional loads](images/KynemaSGF_v441_sectional.png)

The wake profiles agree in depth and width at every distance:

![Hub-height wake profiles](images/KynemaSGF_v441_wake_XY.png)
![Streamwise wake profiles](images/KynemaSGF_v441_wake_XZ.png)

The new runs have a slightly lower freestream on the hub-height plane and a
slightly faster flow above the rotor on the streamwise plane. Both differences
are present outside the wake, so they most likely come from the new precursor
run rather than from the turbine.

The processed data (turbine means, blade sectional loads and wake profiles,
over both windows) is in
[`KynemaSGF_v441_1000s`](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/actuator_line/NREL5MW_ALM_BD/results/KynemaSGF_v441_1000s).

### Cost

Both runs ran on 10 nodes (1,040 ranks) of Kestrel's high-bandwidth partition
(`hbw`), for 58,081 steps.

| Run                 | Wall-time | Time per step | Core-hours |
|---                  |---        |---            |---         |
| OpenFAST (BeamDyn)  | 26.1 h    | 1.62 s        | 27,100     |
| Kynema-FMB          | 24.9 h    | 1.54 s        | 25,900     |

Writing the velocity data at the actuator points
(`fast_velocity_data/T0.nc`, `kynema_fmb_velocity_data/T0.nc`) took 0.3% of
the run.

## Archived runs

These runs were replaced by a newer benchmark run. Their results are kept for
reference; their inputs are in the kynema-benchmarks commit linked with each
run.

### Archived: AMR-Wind with OpenFAST v4.0.2 (March 2025)

Run with AMR-Wind v3.4.0-16-g26063277, OpenFAST v4.0.2 and ROSCO 2.9 on
Sandia's Flight cluster (see the [performance documentation](../performance/README.md)),
with `input_files/NREL5MW_ALM_BD_OFv402.inp` and the setup notebook
`setup/SetupALM_OFv402.ipynb` at kynema-benchmarks
[f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/actuator_line/NREL5MW_ALM_BD).
It was replaced by the [current run](#current-run-kynema-sgf-v441-december-2026)
because current Kynema-SGF no longer builds against OpenFAST v4.0.2. These are
still the reference results that the current and monthly runs are compared
with (`OpenFAST_v402_out`, `HHProfiles_300_900`, `XZProfiles_300_900`).

#### Contour visualizations

Instantaneous velocity contours of the domain and near the turbine are created using the [InstantaneousAvgPlanes](../postprocessing/InstantaneousAvgPlanes.ipynb) scripts.
The horizontal velocity contours at the hub-height (z=90m) plane at 900 seconds after the start of the simulation are shown here:

![turbine domain](images/XYdomain_INST_15900.png)

Similarly, the instantaneous horizontal velocity flow near the turbine (at the hub-height z=90m plane) at 900 seconds after the start of the simulation is depicted in the image below.  The turbine hub-height center sits at (x,y)=(0,0) in this coordinate system:

![instantaneous HH](images/turbineHH_INST_15900.png)

The same image in streamwise plane gives a view of the vertical structure in the wake.

![instantaneous SW](images/turbineSW_INST_15900.png)

#### Turbine results

The time-history and time-averaged turbine performance is extracted and calculated from the OpenFAST output in the [OpenFAST_v40_Results](../postprocessing/OpenFAST_v40_Results.ipynb) scripts.  In this case, we assume that a 300 second initialization period is sufficient for the initial transients to decay and for the far wake region develop.  Averaged, 10-minute statistics from t=300s to t=900s are given in the table below

|BldPitch1    |RotSpeed    |RotThrust  |RotTorq       |GenPwr|
|---          | ----       |---        |---           |--- |
|2.668 deg    |11.700 rpm  |564.884 kN |3127.292 kN-m |3653.283 kW|

The full time history of the turbine power, rotor thrust, rotor speed, blade pitch, and rotor torque are also shown here:

![GenPwr](images/OpenFAST_T0_GenPwr.png)
![RotThrust](images/OpenFAST_T0_RotThrust.png)
![RotSpeed](images/OpenFAST_T0_RotSpeed.png)
![BldPitch1](images/OpenFAST_T0_BldPitch1.png)
![RotTorq](images/OpenFAST_T0_RotTorq.png)

#### Blade loading profiles

The averaged blade loading profiles and aerodynamic properties as a function of the blade span are calculated in the [OpenFAST_SectionalLoading](../postprocessing/OpenFAST_SectionalLoading.ipynb) scripts.  These include the angle of attack (AOA), inflow angle (Phi), lift/drag (Cl/Cd), and streamwise/tangential force (Fx/Fy) loading profiles shown here:

![AOA](images/OpenFAST_T0_AOA.png)
![ClCd](images/OpenFAST_T0_ClCd.png)
![FxFy](images/OpenFAST_T0_FxFy.png)


#### Wake profile results

The time averaged wake profiles are calculated in the [AVGPlanes](../postprocessing/AVGPlanes.ipynb) script.  Contours of the 10-minute averaged velocities, on both the hub-height and streamwise planes show the overall wake structure:

![avg HH](images/turbineHH_AVG_300_900.png)
![avg SW](images/turbineSW_AVG_300_900.png)

Profiles of the wake velocity, normalized against $U_\infty$=11.4 m/s, are extracted from x/D = 1, 2, 3,...,9: 

![Hub-height XY wake profile](images/WakeProfile_XY_300_900.png)
![XZ wake profile](images/WakeProfile_XZ_300_900.png)
