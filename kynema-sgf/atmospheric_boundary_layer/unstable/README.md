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
