The unstable ABL case was previously run for the AMR-Wind paper, to demonstrate that it works with the latest release of AMR-Wind, the input file was modified to run for 100 timesteps and is logged under `performance/run_info` directories. This case was run on kestrel, using 20 CPU nodes.

## Postprocessing

[`postprocessing/plot_abl_unstable.py`](postprocessing/plot_abl_unstable.py) plots the time-averaged
profiles against the $1024^3$ mesh of Sullivan and Patton (2011). It was ported from the plot routines for the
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
python postprocessing/plot_abl_unstable.py <run directory>/post_processing \
    --abltools <ABLTools>/python --out-dir <output directory>
```

The averaging window defaults to $t/T \in [7.9, 22.9]$ with $T = 534$ s (4218.6 to 12228.6 s); change it with `--tstart` and
`--tend`. Use `--format ascii` for ASCII statistics files.

Outputs:

- `abl_unstable.pdf`: wind speed, wind direction, potential temperature, total
  temperature flux, inversion height history, velocity variances and vertical
  velocity skewness
- `abl_unstable_profiles.csv`: the plotted profiles at the cell heights
- `abl_unstable_timeseries.csv`: inversion height history
- `abl_unstable_scalars.csv`: averaging window, $z_i$, $w_*$, $z_i/w_*$ and the
  height of minimum resolved temperature flux

The digitized reference data is in [`results/reference_data`](results/reference_data).

## Monthly regression run

[`input_files/abl_unstable_regression.inp`](input_files/abl_unstable_regression.inp)
is a shorter variant for the monthly Kynema-SGF regression runs. It starts from
the initial condition in the input file, not from a checkpoint. It keeps the
grid and time step of `abl_unstable.inp`, and:

- stops at 6000 s (12,000 steps) instead of 20,000 s;
- adds near-surface velocity perturbations (`ABL.deltaU = ABL.deltaV = 0.5`
  m/s, peaking at 50 m) to shorten the spin-up;
- writes plot files and checkpoints every 3000 s (checkpoints only for
  restarting a job that was stopped);
- uses the current names of options renamed since the paper runs.

The results are compared with a baseline Kynema-SGF run of this same input, not
with Sullivan and Patton (2011). Average over 3000 to 6000 s ($t/T$ from about
5.6 to 11.2):

```bash
python postprocessing/plot_abl_unstable.py <run directory>/post_processing \
    --abltools <ABLTools>/python --tstart 3000 --tend 6000 --out-dir <output directory>
```

The random temperature perturbations are seeded by MPI rank, so the initial
condition depends on the number of ranks. The input sets 1792 boxes
(`amr.max_grid_size = 32`); run with **1792 MPI ranks** (for example 18 Kestrel
CPU nodes) so that every run starts from the same initial condition. If the rank
count changes, start a new baseline.

A 300-step test of this input on 18 Kestrel nodes (1792 ranks, Kynema-SGF
14b94f90, December 2026) took 0.75 s per step, so the 12,000 steps take about
2.5 h of wall time, about 4.7k core-hours. The MAC and nodal projections took 5
and 4 iterations per step, and the CFL number stayed near 0.1. (The 2024 timing
in [`performance/README.md`](performance/README.md), 3.9 s per step on 20 nodes, is from an older
AMR-Wind.)
