# Breaking waves

A steep third-order Stokes wave (steepness $\epsilon = 0.4$) propagates in a
doubly periodic domain and breaks as a spilling breaker. The case follows
Section 5.3 of Kuhn et al. (2023), which follows Iafrati (2009). It exercises
the two-phase volume-of-fluid solver with mass–momentum consistent advection,
two-phase transport, and the pressure projections at a density ratio of 800.
When the breaking wave entrains air, near $t = 0.8$ s, the projections become
hard to converge: this is the case's main test of the linear solvers.

## Simulation setup

| Parameter | Value |
| --- | --- |
| Wavelength $\lambda$ | 1 m |
| Domain | $\lambda \times \lambda/2 \times \lambda$, periodic in $x$ and $y$, slip walls in $z$ |
| Still water depth | $\lambda/2$ (still water level at $z = 0$) |
| Reynolds number $\rho_w g^{1/2} \lambda^{3/2} / \mu_w$ | $10^4$ |
| Density ratio $\rho_a/\rho_w$ | 1/800 |
| Viscosity ratio $\mu_a/\mu_w$ | 0.04 |
| Surface tension, turbulence model | none, laminar |
| Mesh | uniform $128 \times 64 \times 128$, $\Delta x = 7.81$ mm |
| Advection | WENO-Z, upwind interface momentum flux |
| Time step | adaptive, CFL 0.95 |
| Pressure projections | GMRES with BoomerAMG (hypre), settings of the 2023 uniform runs |
| End time | 2.5 s ($t^* = t/\sqrt{\lambda/g} = 7.8$) |

[`input_files/breaking_waves_regression.inp`](input_files/breaking_waves_regression.inp)
is the monthly regression input. Compared with the paper's input it:

- uses a uniform grid at the paper's AMR base resolution instead of two
  levels of refinement that follow the interface (finest $\Delta x =
  1.95$ mm). With refinement, the projections failed when air bubbles formed
  at $t = 0.80$ s, with every native solver option tried;
- runs at CFL 0.95 instead of 0.45;
- solves both projections with GMRES preconditioned by BoomerAMG, with the
  settings of the 2023 uniform $512 \times 256 \times 512$ runs. Kynema-SGF's
  own multigrid diverges at $t = 0.93$ s on this grid (and at 0.82 s on a
  $256 \times 128 \times 256$ grid);
- uses current option names, writes the wave energy every step and the
  free-surface height on the center line every 0.05 s, writes plot files every
  0.5 s and checkpoints every 0.25 s (only for continuing a stopped job), and
  stops at 2.5 s.

## Quantities of interest

The `WaveEnergy` post-processor writes the kinetic and potential energy of the
water (Eq. 56 of the paper). Their sum, normalized by its initial value, is
compared against:

- Iafrati (2009), an ensemble average over several realizations, digitized
  for the paper;
- two AMR-Wind runs from 2023 on a uniform $512 \times 256 \times 512$ mesh
  (the finest AMR resolution) with the upwind and the minmod interface flux,
  run to 5 s.

These are in [`results/reference_data`](results/reference_data). The energy
decays slowly until breaking starts near $t = 0.9$ s, then quickly until about
2.5 s. A single realization is not expected to match the ensemble average
closely (see the paper), and the regression grid is four times coarser than
the uniform-mesh runs, so the references bound the result rather than match
it. The monthly check compares each run with the previous month's.

## Postprocessing

```bash
python postprocessing/plot_breaking_waves.py <run directory>/post_processing \
    --out-dir <output directory>
```

It writes `breaking_waves.pdf` (energy history and wave profiles),
`breaking_waves_energy.csv`, `breaking_waves_profiles.csv` and
`breaking_waves_scalars.csv`. The scalars are $E_T^*$ at 0.5, 1, 1.25, 1.5, 2
and 2.5 s and its difference from each reference, the $t^*$ at which $E_T^*$
falls below 0.8 (onset of breaking-dominated decay), and the mean
$\mathrm{d}E_T^*/\mathrm{d}t^*$ over $t^* = 3.5$–6. It needs numpy, matplotlib
and netCDF4.

## Monthly regression run

### Running on Kestrel

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build, with hypre>
sbatch --nodes=1 --ntasks=104 --time=04:00:00 --qos=normal --job-name=breaking-waves \
    --export=ALL,INPUT=$PWD/input_files/breaking_waves_regression.inp,RUN_DIR=<run directory> \
    ../../regression_tools/kestrel/run_case.sbatch
```

The baseline run (December 2026, Kynema-SGF v4.4.1) took 1,578 steps and
47 minutes on one node, 1.8 s per step, about 80 core-hours. The time step
averaged $1.6 \times 10^{-3}$ s. Through the bubble formation the MAC
projection converged in 1 iteration and the nodal projection in at most 6.
Resubmitting the same command continues a stopped run from its latest
checkpoint.

### Baseline results

$E_T^*$, the total energy of the water normalized by its initial value:

| $t$ (s) | Regression run | Uniform 1.95 mm, upwind | Uniform 1.95 mm, minmod | Iafrati (2009) |
| --- | --- | --- | --- | --- |
| 0.5 | 0.959 | 0.955 | 0.965 | 0.962 |
| 1.0 | 0.854 | 0.834 | 0.868 | 0.810 |
| 1.5 | 0.593 | 0.569 | 0.575 | 0.596 |
| 2.0 | 0.382 | 0.338 | 0.379 | 0.392 |

$E_T^*$ falls below 0.8 at $t^* = 3.43$ (3.45 and 3.59 for the uniform runs,
3.21 for Iafrati), and decays at $-0.157$ per unit $t^*$ over $t^* = 3.5$–6
($-0.163$ and $-0.171$; $-0.131$).

## References

- Kuhn, M. B., G. Deskos, and M. A. Sprague, 2023: A mass–momentum
  consistent coupling for mesh-adaptive two-phase flow simulations. Computers
  and Fluids, 252, 105770, https://doi.org/10.1016/j.compfluid.2022.105770.
- Iafrati, A., 2009: Numerical study of the effects of the breaking intensity
  on wave breaking flows. J. Fluid Mech., 622, 371–411,
  https://doi.org/10.1017/S0022112008005302.
