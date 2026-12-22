#!/usr/bin/env python
"""Plot instantaneous slices of the stable, neutral and unstable ABL cases.

The figures follow the slice figures of the AMR-Wind methods paper
(``plot_routines/abl-pcolor.sh`` in AMRWindPaper_data_plots): a vertical x-z
slice through the middle of the domain (temperature and velocity components)
and horizontal slices at the paper's heights, with the paper's color maps and
color ranges. The paper cut its slices from plot files with yt; here they come
from the ``slices`` plane samplers in each case's regression input, so no plot
files are needed.

    python plot_abl_slices.py <case> <run directory> --out-dir <output directory>

<case> is stable, neutral or unstable. By default the last sampled time is
plotted; --time picks the sample nearest to a given time. Writes
``abl_<case>_xz_slices.png`` and ``abl_<case>_z_slices.png``.
"""

import argparse
import glob
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import netCDF4  # noqa: E402
import numpy as np  # noqa: E402

# Field name, color map, paper's color range and label.
THETA = "temperature", "magma"
U, V, W = "velocityx", "velocityy", "velocityz"
LABELS = {
    "temperature": r"$\theta$ (K)",
    "velocityx": r"$u$ (m/s)",
    "velocityy": r"$v$ (m/s)",
    "velocityz": r"$w$ (m/s)",
}

# For each case: the x-z panels (field, color map, range), the horizontal
# panels (offset index, field, color map, range), the boundary-layer height
# used to label the horizontal planes (None: label by z), and the number of
# columns of horizontal panels. A range is (min, max), {"span": width}
# centered on the plane mean, or None for the data range.
CASES = {
    "stable": {
        "title": "Stable ABL",
        "xz": [
            ("temperature", "magma", (262.0, 266.0)),
            ("velocityx", "viridis", (0.0, 10.0)),
            ("velocityy", "viridis", (0.0, 4.0)),
            ("velocityz", "viridis", (-1.0, 1.0)),
        ],
        "z": [
            # The paper used 263.6-264.0 K after 9 h; this 4 h run is warmer, so
            # its 0.4 K span is centered on the plane mean.
            (0, "temperature", "magma", {"span": 0.4}),
            (0, "velocityx", "viridis", None),
            (0, "velocityy", "viridis", None),
        ],
        "z_i": None,
        "z_cols": 3,
    },
    "neutral": {
        "title": "Neutral ABL",
        "xz": [
            ("temperature", "magma", (290.0, 293.0)),
            ("velocityx", "viridis", (0.0, 6.0)),
            ("velocityy", "viridis", (-0.5, 3.0)),
            ("velocityz", "viridis", (-1.0, 1.0)),
        ],
        "z": [
            (0, "velocityx", "viridis", (2.0, 5.0)),
            (0, "velocityz", "viridis", (-1.0, 1.0)),
            (1, "velocityx", "viridis", (4.5, 6.0)),
            (1, "velocityz", "viridis", (-1.0, 1.0)),
        ],
        "z_i": 372.0,
        "z_cols": 2,
    },
    "unstable": {
        "title": "Unstable ABL",
        "xz": [
            # The paper used 304-310 K for a longer run; the mixed layer of this
            # 6000 s run is near 301 K.
            ("temperature", "magma", (300.5, 311.0)),
            ("velocityx", "viridis", (-4.0, 6.0)),
            ("velocityy", "viridis", (-4.0, 4.0)),
        ],
        "z": [
            (0, "velocityz", "viridis", (-2.5, 2.5)),
            (1, "velocityz", "viridis", (-2.5, 2.5)),
            (2, "velocityz", "viridis", (-2.5, 2.5)),
            (3, "velocityz", "viridis", (-2.5, 2.5)),
        ],
        "z_i": 1088.0,
        "z_cols": 2,
    },
}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("case", choices=sorted(CASES))
    p.add_argument("run_dir", help="run directory (or its post_processing directory)")
    p.add_argument("--out-dir", default=".")
    p.add_argument("--time", type=float, default=None, help="time to plot (default: last)")
    p.add_argument(
        "--auto-limits",
        action="store_true",
        help="scale colors to the data instead of the paper's ranges",
    )
    p.add_argument("--dpi", type=int, default=150)
    return p.parse_args()


def find_sample(run_dir, time):
    """Return (file, index, time) of the requested sample.

    A run continued from a checkpoint writes a new slices<step>.nc, so all
    files are searched.
    """
    ppdir = os.path.join(run_dir, "post_processing")
    if not os.path.isdir(ppdir):
        ppdir = run_dir
    files = sorted(glob.glob(os.path.join(ppdir, "slices*.nc")))
    if not files:
        raise SystemExit(f"no slices*.nc in {ppdir}")
    best = None
    for f in files:
        with netCDF4.Dataset(f) as nc:
            times = np.asarray(nc["time"][:])
        for i, t in enumerate(times):
            key = -t if time is None else abs(t - time)
            if best is None or key <= best[0]:
                best = (key, f, i, float(t))
    return best[1:]


def read_plane(nc, group, field, itime):
    """Return (data[k, j, i], coords[k, j, i, 3]) for one sample."""
    g = nc.groups[group]
    shape = tuple(int(n) for n in g.ijk_dims[::-1])
    data = np.asarray(g[field][itime, :]).reshape(shape)
    coords = np.asarray(g["coordinates"][:]).reshape(shape + (3,))
    return data, coords


def extent(a, b):
    """imshow extent for cell-centered sample coordinates a (columns), b (rows)."""
    da = (a.max() - a.min()) / max(a.shape[-1] - 1, 1)
    db = (b.max() - b.min()) / max(b.shape[0] - 1, 1)
    return [a.min() - da / 2, a.max() + da / 2, b.min() - db / 2, b.max() + db / 2]


def panel(fig, ax, data, ext, cmap, limits, label, title):
    if isinstance(limits, dict):
        mid = float(np.nanmean(data))
        limits = (mid - limits["span"] / 2, mid + limits["span"] / 2)
    vmin, vmax = limits if limits else (np.nanmin(data), np.nanmax(data))
    im = ax.imshow(data, origin="lower", extent=ext, cmap=cmap, vmin=vmin, vmax=vmax,
                   interpolation="nearest")
    ax.set_title(title, fontsize=10)
    ax.set_aspect("equal")
    cb = fig.colorbar(im, ax=ax, shrink=0.9, pad=0.02)
    cb.set_label(label, fontsize=9)
    cb.formatter.set_useOffset(False)
    cb.update_ticks()
    cb.ax.tick_params(labelsize=8)
    ax.tick_params(labelsize=8)


def plot_xz(nc, itime, t, cfg, args, path):
    rows = cfg["xz"]
    _, coords = read_plane(nc, "xz_plane", rows[0][0], itime)
    x, z = coords[0, :, :, 0], coords[0, :, :, 2]
    ext = extent(x, z)
    aspect = (ext[3] - ext[2]) / (ext[1] - ext[0])
    width = 7.5
    fig, axes = plt.subplots(len(rows), 1, figsize=(width, len(rows) * (width * aspect + 0.8)),
                             squeeze=False, constrained_layout=True)
    y0 = coords[0, 0, 0, 1]
    for ax, (field, cmap, limits) in zip(axes[:, 0], rows):
        data, _ = read_plane(nc, "xz_plane", field, itime)
        panel(fig, ax, data[0], ext, cmap, None if args.auto_limits else limits,
              LABELS[field], LABELS[field].split(" (")[0] + f" at y = {y0:.0f} m")
        ax.set_ylabel("z (m)", fontsize=9)
    axes[-1, 0].set_xlabel("x (m)", fontsize=9)
    fig.suptitle(f"{cfg['title']}, t = {t:,.0f} s", fontsize=11)
    fig.savefig(path, dpi=args.dpi)
    plt.close(fig)


def plot_z(nc, itime, t, cfg, args, path):
    items = cfg["z"]
    ncol = cfg["z_cols"]
    nrow = -(-len(items) // ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.2 * ncol, 3.6 * nrow), squeeze=False,
                             constrained_layout=True)
    for ax, (k, field, cmap, limits) in zip(axes.flat, items):
        data, coords = read_plane(nc, "z_plane", field, itime)
        x, y = coords[k, :, :, 0], coords[k, :, :, 1]
        zk = coords[k, 0, 0, 2]
        where = f"z = {zk:.1f} m" if cfg["z_i"] is None else f"z/z_i = {zk / cfg['z_i']:.2f}"
        panel(fig, ax, data[k], extent(x, y), cmap, None if args.auto_limits else limits,
              LABELS[field], LABELS[field].split(" (")[0] + f" at {where}")
        ax.set_xlabel("x (m)", fontsize=9)
        ax.set_ylabel("y (m)", fontsize=9)
    for ax in list(axes.flat)[len(items):]:
        ax.set_visible(False)
    fig.suptitle(f"{cfg['title']}, t = {t:,.0f} s", fontsize=11)
    fig.savefig(path, dpi=args.dpi)
    plt.close(fig)


def main():
    args = parse_args()
    cfg = CASES[args.case]
    path, itime, t = find_sample(args.run_dir, args.time)
    print(f"{args.case}: t = {t} s from {path} (sample {itime})")
    os.makedirs(args.out_dir, exist_ok=True)
    with netCDF4.Dataset(path) as nc:
        for name, fn in (("xz", plot_xz), ("z", plot_z)):
            out = os.path.join(args.out_dir, f"abl_{args.case}_{name}_slices.png")
            fn(nc, itime, t, cfg, args, out)
            print("wrote", out)


if __name__ == "__main__":
    main()
