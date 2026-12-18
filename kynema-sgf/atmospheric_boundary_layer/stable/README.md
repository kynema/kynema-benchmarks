The stable ABL case was previously run for the AMR-Wind paper, to demonstrate that it works with the latest release of AMR-Wind, the input file was modified to run for 100 timesteps and is logged under `performance/run_info` directories. This case was run on kestrel, using 20 CPU nodes.

## Postprocessing

[`postprocessing/plot_abl_stable.py`](postprocessing/plot_abl_stable.py) plots the time-averaged
profiles against case C of Sullivan et al. (2016). It was ported from the plot routines for the
AMR-Wind methods paper (Kuhn et al., 2025) and keeps their calculations. It also
writes the computed profiles and scalars to CSV files, so results from different
code versions can be compared.

Requirements:

- Python 3 with `numpy`, `matplotlib` and `netCDF4`
- [ABLTools](https://github.com/mchurchf/ABLTools), which reads and averages the
  ABL statistics. Pass its `python` directory with `--abltools` or set
  `ABLTOOLS_PYTHON`. Note: in the current ABLTools `python/readData.py`,
  `findBoundingIndices` has no body, so the module fails to import. Add a
  `pass` (or `raise NotImplementedError`) to that function until it is fixed
  upstream; the function is not used here.
- LaTeX is used for labels when `latex` is on the path; use `--no-latex` to
  turn it off.

Run it on the `post_processing` directory of a run:

```bash
python postprocessing/plot_abl_stable.py <run directory>/post_processing \
    --abltools <ABLTools>/python --out-dir <output directory>
```

The averaging window defaults to hour 8 to 9 (28800 to 32400 s), as in Sullivan et al. (2016); change it with `--tstart` and
`--tend`. Use `--format ascii` for ASCII statistics files.

Outputs:

- `abl_stable.pdf`: wind speed, velocity components, wind direction, potential
  temperature, total momentum and temperature fluxes, and resolved TKE
- `abl_stable_profiles.csv`: the plotted profiles at the cell heights
- `abl_stable_scalars.csv`: averaging window, $u_*$, $z_i$ (maximum temperature
  gradient), surface temperature flux, surface temperature and Obukhov length

The digitized reference data is in [`results/reference_data`](results/reference_data).

## Monthly regression run

[`input_files/abl_stable_256_regression.inp`](input_files/abl_stable_256_regression.inp)
is a cheaper variant for the monthly Kynema-SGF regression runs. It starts from
the initial condition in the input file, not from a checkpoint. Compared with
`abl_stable.inp`:

- the grid is $256^3$ ($\Delta x = 1.5625$ m) with $\Delta t = 0.125$ s
  (initial CFL about 0.68);
- the run stops after 4 h of simulated time (115,200 steps);
- near-surface velocity perturbations (`ABL.deltaU = ABL.deltaV = 0.5` m/s,
  peaking at 50 m) shorten the laminar spin-up;
- plot files are written every 2 h and checkpoints every hour (only for
  restarting a job that was stopped);
- options renamed since the paper runs use their current names.

The results are not converged in time like the paper's hour 8 to 9 average, so
they are compared with a baseline Kynema-SGF run of this same input, not with
Sullivan et al. (2016). Average over hour 3 to 4:

```bash
python postprocessing/plot_abl_stable.py <run directory>/post_processing \
    --abltools <ABLTools>/python --tstart 10800 --tend 14400 --out-dir <output directory>
```

The random temperature perturbations are seeded by MPI rank, so the initial
condition depends on the number of ranks. The input sets 1024 boxes
(`amr.max_grid_size = 32`, `amr.max_grid_size_z = 16`); run with **1024 MPI
ranks** (for example 10 Kestrel CPU nodes) so that every run starts from the same
initial condition. If the rank count changes, start a new baseline.

The cost has not been measured at this size. Scaled from the 512³ timing in [`performance/README.md`](performance/README.md)
it is roughly 0.6 s per step on 1024 ranks, about 18 h of wall time and 20k
core-hours; measure it with the scaling test in [`performance/README.md`](performance/README.md) before relying on it.
