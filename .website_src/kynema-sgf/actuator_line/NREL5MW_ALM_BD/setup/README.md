# Setting up the single turbine NREL5MW case in Kynema-SGF

These steps set up the current inputs, `input_files/NREL5MW_ALM_BD.inp`, for
the latest Kynema-SGF. The inputs and setup of the archived AMR-Wind run with
OpenFAST v4.0.2 are in kynema-benchmarks
[f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/actuator_line/NREL5MW_ALM_BD/setup).

**Contents**

- [Prerequisites](#prerequisites)
- [Step 1: create the run directory](#step-1-create-the-run-directory)
- [Step 2: download the openfast model](#step-2-download-the-openfast-model)
- [Step 3: fill in the precursor](#step-3-fill-in-the-precursor)
- [Step 4: submit the run](#step-4-submit-the-run)
- [Turbine and mesh settings](#turbine-and-mesh-settings)
- [Optional: using the jupyter notebook](#optional-using-the-jupyter-notebook)

## Prerequisites

1.  Download the benchmarks repository

	```bash
	$ git clone --recursive git@github.com:Kynema/kynema-benchmarks.git BENCHMARKDIR
	```

    Here the optional argument `BENCHMARKDIR` is the location where you'd like the
    benchmark repository to be cloned.  If it is not provided, then the repo will be cloned into `kynema-benchmarks` in the current directory.

2.  Run the [slightly convective ABL benchmark](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/atmospheric_boundary_layer/convective_abl_nrel5mw) case.

    The NREL5MW case depends on initial conditions and boundary
    condition data which is generated during that ABL benchmark case,
    so it needs to be run before the NREL5MW case can be run.

3.  Build Kynema-SGF with OpenFAST and ROSCO.

    The turbine model is the OpenFAST v5.0.0 NREL5MW model, so build
    Kynema-SGF against OpenFAST v5.0.0 (or a version that reads its
    files), and build the ROSCO controller library, `libdiscon.so`.

4.  Download the [AMR-Wind front end](https://github.com/Exawind/amr-wind-frontend) tool.

	The AMR-Wind front end tool has useful utilities which can be used
    for setting up the OpenFAST turbine model and postprocessing
    results.  It is available on github and can be downloaded via

	```bash
	$ git clone --recursive git@github.com:Exawind/amr-wind-frontend.git AMRWINDFEDIR
	```

    where `AMRWINDFEDIR` is the location you'd like the tool to be
    located.  For the basic use of front end tool, the usual python 3
    libraries (numpy, scipy, pandas, etc.) are required; step 3 also
    needs netCDF4.

## Step 1: create the run directory

Prepare a location where this case can be run.  This will likely be a location on the HPC where larger jobs can be run, and where lots of data (many gigabytes) can be stored.  First create the directory: 

```bash
$ mkdir RUNDIR
```

Note that `RUNDIR` can be an arbitrary name or location chosen to be convenient for the user or HPC system.  Then copy the necessary input files into `RUNDIR`

```bash
$ cp BENCHMARKDIR/kynema-sgf/actuator_line/NREL5MW_ALM_BD/input_files/NREL5MW_ALM_BD.inp RUNDIR
$ cp BENCHMARKDIR/kynema-sgf/actuator_line/NREL5MW_ALM_BD/setup/nrel5mw_v500_rosco.yaml RUNDIR
```

## Step 2: download the openfast model

By default, the NREL5MW files required for the single turbine simulation are not included with the benchmarking repository.  However, they can be easily downloaded using some provided utilities.  First navigate to the run directory:

```bash
$ cd RUNDIR
```

Edit the file `nrel5mw_v500_rosco.yaml` and change the `DLL_FileName` parameter to point to the ROSCO library location:
```yaml
  ServoFile:
    DLL_FileName: ROSCO_LIB_PATH
```

Then use the [`downloadOFmodel.py`](https://github.com/Exawind/amr-wind-frontend/blob/main/utilities/downloadOFmodel.py) to download all of the required turbine files.

```bash
$ AMRWINDFEDIR/utilities/downloadOFmodel.py nrel5mw_v500_rosco.yaml
```

The `downloadOFmodel.py` will pull the necessary files straight from the OpenFAST r-test repo, ensure files are from the right OpenFAST version, and make edits to the OpenFAST parameters so that the turbine is correctly configured for this case.

Then change the name of the directory to match what is used in the input file
```bash
$ mv NREL5MW_v500_ROSCO/ T0_NREL5MW_v500_ROSCO/
```

## Step 3: fill in the precursor

The input file restarts from the precursor's checkpoint at 15,000 s and reads
its boundary planes. It also needs the precursor's mean driving force
(`BodyForce.magnitude`) and its mean temperature profile (`avg_theta.dat`),
averaged over 15,000–16,000 s. The body force in the input is from an earlier
precursor run. (The wall function takes its reference values from plane
averages of the flow, so the `ABL.wf_*` values of the archived setup are not
needed: Kynema-SGF reads them only with `ABL.inflow_outflow_mode = true`.)
[`prepare_boundary_restart.py`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/prepare_boundary_restart.py)
computes these from the precursor run directory, sets the checkpoint and
boundary-plane paths (`PRECURSOR_DIR` in the input), and writes
`avg_theta.dat`:

```bash
$ python BENCHMARKDIR/kynema-sgf/regression_tools/prepare_boundary_restart.py \
    NREL5MW_ALM_BD.inp --precursor-dir PRECURSORDIR --tavg 15000 16000
```

where `PRECURSORDIR` is the directory where the precursor was run. It edits
the input in place and logs each change in `prepare_boundary_restart.log`.

## Step 4: submit the run

On many HPC platforms, a submission script needs to be used to launch the case.  For slurm based systems, a submit script like this `submit.sh` file is used:
```bash
#!/bin/bash
#SBATCH --nodes=10
#SBATCH --time=36:00:00        # Wall clock time (HH:MM:SS)
#SBATCH --job-name=NREL5MW     # Name of job

# Load any required modules here
#module purge
#module load ...

export EXE=/path/to/kynema_sgf

srun -n $SLURM_NTASKS $EXE NREL5MW_ALM_BD.inp
```

The current benchmark run used 10 nodes (1,040 ranks) of NLR's Kestrel and
took 26 hours (see the [code performance](../README.md#code-performance)).
Then, for slurm based queueing systems, submit the run with a command like:  
```
$ sbatch submit.sh
```

On Kestrel,
[`submit_convective_turbine_chain.sh`](https://github.com/Kynema/kynema-benchmarks/blob/main/kynema-sgf/regression_tools/kestrel/submit_convective_turbine_chain.sh)
does steps 1–4, and the precursor run, as one chain of jobs; with
`FULL_BENCHMARK=1` it runs this benchmark rather than the shorter monthly
regression run. See the case's [monthly regression run](../README.md#monthly-regression-run).

## Turbine and mesh settings

In this section we provide some explanations and context for the turbine and mesh parameter settings used in the simulation.

### Mesh and domain

![domain](../results/images/NREL5MW_domain.png)

The domain that is used in the NREL5MW case is the same as in the precursor ABL, namely one that has dimensions of 5120m x 5120m x 1920m.  The turbine base location is at (x,y) = (1800, 1800).  The background (level 0) grid uses a 10m resolution which is refined twice to reach 2.5m resolution at the rotor, for a total mesh size of approximately 70.5M.  Note that for the blade-resolved version of this run, two additional refinement zones are used, so the resolution at the rotor disk is 0.625m.

|Level | grid size |
| ---  | ---     |
| 0    | 10 m    |
| 1    | 5 m     |
| 2    | 2.5 m   |


### OpenFAST settings

The following changes need to be made to the default NREL5MW model.  These changes are automatically made by `nrel5mw_v500_rosco.yaml`

**OpenFAST FST file**

|Parameter | Value | Comment |
|---       | ---   | ---     |
| DT       | 0.0008608815426997245 | Typically DT=0.005, but a smaller value is used for beamdyn |
| DT_Out   | 0.0215220385675       | Output OpenFAST data at 25 times `DT`     |
| CompElast | 2    | Use beamdyn module for structural modeling |
| CompInflow| 2    | Inflow is defined from external source (Kynema-SGF)            |
| OutFileFmt| 3    |             |
| AirDens   | 1.00 | A density of 1.00 kg/m^3 was used in the precursor            |

**ElastoDyn file**

|Parameter | Value | Comment |
|---       | ---   | ---     |
| NacYaw   | 30.0  | This will align the turbine with the flow from 240 degrees (South-West) |
| YawDOF   | False | Fix the turbine yaw position in time |


**AeroDyn file**

|Parameter | Value | Comment |
|---       | ---   | ---     |
| Wake_Mod | 0     | Required when coupling OpenFAST with Kynema-SGF|
| UA_Mod   | 0     | Turn off unsteady aerodynamics model|

Some of these changes are necessary when coupling OpenFAST with Kynema-SGF, and many of these parameters are chosen to maintain consistency with the blade-resolved version of the NREL5MW run.  

Several of the settings related to blade-element momentum theory and unsteady aerodynamics model remain unchanged from the OpenFAST defaults.  For instance, the tip-loss and hub-loss models are not used in this simulation:

```
--- BEM algorithm 
True                   TipLoss     - Use the Prandtl tip-loss model? (flag) [unused when Wake_Mod=0 or 3]
True                   HubLoss     - Use the Prandtl hub-loss model? (flag) [unused when Wake_Mod=0 or 3]
True                   TanInd      - Include tangential induction in BEMT calculations? (flag) [unused when Wake_Mod=0 or 3]
False                  AIDrag      - Include the drag term in the axial-induction calculation? (flag) [unused when Wake_Mod=0 or 3]
False                  TIDrag      - Include the drag term in the tangential-induction calculation? (flag) [unused when Wake_Mod=0,3 or TanInd=FALSE]
"Default"              IndToler    - Convergence tolerance for BEMT nonlinear solve residual equation {or "default"} (-) [unused when Wake_Mod=0 or 3]
100                    MaxIter     - Maximum number of iteration steps (-) [unused when Wake_Mod=0]
```

Note that with `UA_Mod=0`, these unsteady aerodynamics model settings are not used:

```
======  Unsteady Airfoil Aerodynamics Options  ====================================================
False                  AoA34       - Sample the angle of attack (AoA) at the 3/4 chord or the AC point {default=True} [always used]
3                      UA_Mod      - Unsteady Aero Model Switch (switch) {0=Quasi-steady (no UA), 2=B-L Gonzalez, 3=B-L Minnema/Pierce, 4=B-L HGM 4-states, 5=B-L HGM+vortex 5 states, 6=Oye, 7=Boeing-Vertol}
True                   FLookup     - Flag to indicate whether a lookup for f' will be calculated (TRUE) or whether best-fit exponential equations will be used (FALSE); if FALSE S1-S4 must be provided in airfoil input files (flag) [used only when UA_Mod>0]
0                      UAStartRad  - Starting radius for dynamic stall (fraction of rotor radius [0.0,1.0]) [used only when UA_Mod>0; if line is missing UAStartRad=0]
1                      UAEndRad    - Ending radius for dynamic stall (fraction of rotor radius [0.0,1.0]) [used only when UA_Mod>0; if line is missing UAEndRad=1]
```

**Beamdyn changes**

In addition to the changes listed above, we also remove one of the blade stations from the beamdyn blade definition files.  The second blade station is removed, so the total number of key points drops from 49 to 48.  This is also handled automatically through the `downloadOFmodel.py` step above.


<!--
```yaml
  FSTFile:
    DT: 0.0008608815426997245 # Typically 0.005, make smaller for beamdyn
    DT_Out: 0.0215220385675
    CompElast:  2  # use beamdyn
    CompInflow: 2
    OutFileFmt: 3
    AirDens:    1.000
  EDFile:
    NacYaw:   30.0
    YawDOF:   False
  AeroFile:
    Wake_Mod: 0
```
-->

### ALM settings

When using the actuator line method in Kynema-SGF, several additional parameters need to be set for this case.  The number of actuator line points along the length of the blade and tower needs to be set, as well as the magnitude of epsilon, which sets the amount of smearing required for the applied force at each actuator force point.  These settings are defined through these parameters in the input file:

```
Actuator.T0.num_points_blade             = 25                  
Actuator.T0.num_points_tower             = 11                  
Actuator.T0.epsilon                      = 2.0 2.0 2.0
Actuator.T0.epsilon_tower                = 2.0 2.0 2.0
```

## Optional: using the jupyter notebook

The Jupyter notebook [SetupALM_OFv402.ipynb](SetupALM_OFv402.ipynb) generated
the input of the archived run, `NREL5MW_ALM_BD_OFv402.inp`, along with
`NREL5MW_ALM_BD_noturb.inp` (no turbine) and `NREL5MW_BR.inp` (blade
resolved). The current input was derived from it: the v5.0.0 OpenFAST model,
fewer sampling planes, and current option names (see the header of
`NREL5MW_ALM_BD.inp`). The notebook is still the way to see and change the
refinement regions or sampling planes; it writes inputs in the archived
run's form, which need the same updates before they run with current
Kynema-SGF.

To run the notebook:

First, the location of the AMR-Wind front end directory (and the utilities subdirectory) should be provided in the `amrwindfedirs` list here: 
```python
# Add any possible locations of amr-wind-frontend here
amrwindfedirs = ['/projects/wind_uq/lcheung/amrwind-frontend',
                 '/projects/wind_uq/lcheung/amrwind-frontend/utilities',
                ]
```

Secondly, the location of the precursor directory and the inputfile from the precursor run should be supplied in the `precursordir` directory and the `precursorsetup` input file, respectively.

```python
# Location of precursor run with boundary data
precursordir  = '/gpfs/lcheung/HFM/exawind-benchmarks/convective_abl'
precursorsetup= precursordir+'/neutral_abl_bndry.inp'
```

The location of the input files and openfast files will be set in the `farmrundir` variable: 
```python
farmrundir       = '../input_files' # Put all AMR-Wind input files here
```

The Jupyter notebook will take care of downloading the turbine model so **Step 2** above does not need to be executed, just set `downloadturbmodel=True` and `addturbdef = True`.

Once the notebook is executed, it will generate a set of three input files defined by these variables:

```python
outputfile       = 'NREL5MW_ALM_BD_OFv402.inp'   # Input file for AMR-Wind run with OpenFAST ALM turbine 
noturboutputfile = 'NREL5MW_ALM_BD_noturb.inp'   # Input file for AMR-Wind run with no turbine present
BRoutputfile     = 'NREL5MW_BR.inp'              # AMR-Wind input file for the blade-resolved run with ExaWind hybrid solver
```
