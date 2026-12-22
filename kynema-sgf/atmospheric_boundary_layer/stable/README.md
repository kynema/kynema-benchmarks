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
(`amr.max_grid_size = 32`, `amr.max_grid_size_z = 16`); run with **512 MPI
ranks on 5 Kestrel CPU nodes** so that every run starts from the same initial
condition. If the rank count changes, start a new baseline.

```bash
sbatch --nodes=5 --ntasks=512 --time=16:00:00 --qos=standby --job-name=abl-stable \
    --export=ALL,KYNEMA_SGF_EXE=<kynema_sgf>,INPUT=input_files/abl_stable_256_regression.inp,RUN_DIR=<run directory> \
    ../../regression_tools/kestrel/run_case.sbatch
```

The scaling test of December 2026 (Kynema-SGF 14b94f90, 250 steps per layout)
measured 0.24 s per step on 5 nodes: about 7.7 h of wall time and 4,000
core-hours for the full run. 512 ranks was the cheapest layout and also the
fastest; 1024 ranks on 10 nodes (0.43 s per step) and 2048 ranks on 20 nodes
(0.27 s per step) were slower or no faster at several times the cost.
The scaling test timed only the first few hundred steps, before the turbulence
develops. The December 2026 baseline run on 5 nodes averaged 0.35 s per step:
11.3 h of wall time and 5.9k core-hours. The MAC projection took 5 to 6
iterations per step and the nodal projection 4, and the CFL number reached
0.80.

### Slices

The input's `slices` sampler writes an x-z plane through the middle of the
domain and a horizontal plane at z = 99.6 m every 1800 s, as in the slice figures of the AMR-Wind methods paper
(`abl-pcolor.sh` in
[AMRWindPaper_data_plots](https://github.com/mbkuhn/AMRWindPaper_data_plots)),
so no plot files are needed.
[`plot_abl_slices.py`](../postprocessing_common/plot_abl_slices.py) plots the
last sample with the paper's color maps and ranges. The run is 4 h long, while the paper's horizontal slices are from 9 h runs, so the 0.4 K temperature range of the horizontal slice is centered on its mean:

```bash
python ../postprocessing_common/plot_abl_slices.py stable <run directory> --out-dir <output directory>
```

The figures from the December 2026 baseline (Kynema-SGF 14b94f90):

![x-z slices](results/images/abl_stable_xz_slices.png)

![Horizontal slices](results/images/abl_stable_z_slices.png)
