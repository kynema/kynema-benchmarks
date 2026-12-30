#!/usr/bin/env python3
"""Plot the mechanical energy of the breaking-wave case against reference data.

Reads the WaveEnergy output (we*.txt) and, when present, the free-surface
sampler output (fs*.nc) of a run. The total mechanical energy,
E_T = E_K + E_P, is normalized by its first value and plotted against
t* = t / sqrt(lambda / g), as in Fig. 20 of Kuhn et al. (2023), together with
Iafrati (2009) and two uniform-mesh AMR-Wind runs from 2023 at the finest AMR
resolution (512 x 256 x 512, upwind and minmod interface fluxes).

Usage:
    python plot_breaking_waves.py <run directory>/post_processing --out-dir <dir>

Outputs in --out-dir:
    breaking_waves.pdf              energy history and wave profiles
    breaking_waves_energy.csv       t, t*, E_K, E_P, E_T* of the run
    breaking_waves_scalars.csv      E_T* at fixed times, breaking onset, decay
                                    rate, and differences from the references
    breaking_waves_profiles.csv     free-surface height on the center line at
                                    the profile times (if fs*.nc exist)
"""

from __future__ import annotations

import argparse
import csv
import glob
import os
import sys
from pathlib import Path

import numpy as np

CASE_DIR = Path(__file__).resolve().parents[1]

G = 9.81
WAVELENGTH = 1.0
T_STAR = np.sqrt(WAVELENGTH / G)

# Times at which E_T* is reported and compared with the references [s].
REPORT_TIMES = [0.5, 1.0, 1.25, 1.5, 2.0, 2.5]
# E_T* threshold used to define the onset of breaking-dominated decay.
ONSET_LEVEL = 0.8
# Window of the breaking-dominated decay used for the mean rate [t*].
DECAY_WINDOW = (3.5, 6.0)
# Times of the wave profiles [s].
PROFILE_TIMES = [0.0, 0.5, 0.8, 0.9, 1.0, 1.1, 1.2, 1.5, 2.0, 2.5]

REFERENCES = {
    "iafrati": ("reference_eps04_Iafrati.csv", "Iafrati (2009)"),
    "uniform_upwind": ("kynema_uniform512_upwind.csv", "Uniform 1.95 mm, upwind (2023)"),
    "uniform_minmod": ("kynema_uniform512_minmod.csv", "Uniform 1.95 mm, minmod (2023)"),
}


def read_wave_energy(stats_dir):
    """Read and merge every we*.txt file (one per start or restart)."""

    rows = []
    for fname in sorted(glob.glob(os.path.join(stats_dir, "we*.txt"))):
        data = np.atleast_2d(np.genfromtxt(fname, skip_header=1))
        if data.size:
            rows.append(data[:, :4])
    if not rows:
        raise SystemExit(f"No we*.txt files in {stats_dir}")
    data = np.concatenate(rows)
    # Keep the last entry for each time (later files win after a restart)
    data = data[np.argsort(data[:, 1], kind="stable")]
    _, keep = np.unique(data[::-1, 1], return_index=True)
    data = data[::-1][keep]
    return data[:, 1], data[:, 2], data[:, 3]


def read_profiles(stats_dir, label):
    """Read the free-surface sampler output; returns (times, x, eta[t, x]) or None."""

    files = sorted(glob.glob(os.path.join(stats_dir, "fs*.nc")))
    if not files:
        return None
    import netCDF4

    times, etas, x = [], [], None
    for fname in files:
        with netCDF4.Dataset(fname) as ds:
            pts = ds[label]["points"][:]
            times.append(np.asarray(ds["time"][:]))
            etas.append(np.asarray(pts[:, :, 2]))
            x = np.asarray(pts[0, :, 0])
    t = np.concatenate(times)
    eta = np.concatenate(etas)
    order = np.argsort(t, kind="stable")
    return t[order], x, eta[order]


def load_reference(ref_dir, name):
    """Two columns with a header: t*, E_T*."""

    return np.loadtxt(Path(ref_dir) / name, delimiter=",", skiprows=1)


def value_at(t, y, t_query):
    if t_query < t[0] or t_query > t[-1]:
        return np.nan
    return float(np.interp(t_query, t, y))


def onset_time(tstar, e, level):
    """First t* at which E_T* falls below level."""

    below = np.nonzero(e < level)[0]
    if below.size == 0:
        return np.nan
    i = below[0]
    if i == 0:
        return float(tstar[0])
    return float(np.interp(level, [e[i], e[i - 1]], [tstar[i], tstar[i - 1]]))


def decay_rate(tstar, e, window):
    """Least-squares slope of E_T* against t* over the window."""

    mask = (tstar >= window[0]) & (tstar <= window[1])
    if mask.sum() < 2 or tstar[-1] < window[1]:
        return np.nan
    return float(np.polyfit(tstar[mask], e[mask], 1)[0])


def write_columns(path, columns):
    names = list(columns)
    rows = np.column_stack([np.asarray(columns[n], dtype=float) for n in names])
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(names)
        writer.writerows(rows.tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stats_dir", help="post_processing directory of the run")
    parser.add_argument(
        "--ref-dir",
        default=str(CASE_DIR / "results" / "reference_data"),
        help="Directory with the reference energy histories",
    )
    parser.add_argument("--out-dir", default=".", help="Directory for the outputs")
    parser.add_argument("--label", default="Kynema-SGF", help="Legend label for the run")
    parser.add_argument("--sampler", default="center", help="Free-surface sampler label")
    args = parser.parse_args()

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(CASE_DIR.parents[1] / "regression_tools"))
    from plot_record import RecordingPdfPages

    t, ek, ep = read_wave_energy(args.stats_dir)
    et = ek + ep
    tstar = t / T_STAR
    estar = et / et[0]

    refs = {key: load_reference(args.ref_dir, name) for key, (name, _) in REFERENCES.items()}

    scalars = {"t_end": t[-1], "E_T0": et[0]}
    for tq in REPORT_TIMES:
        e_run = value_at(tstar, estar, tq / T_STAR)
        scalars[f"E_star_t{tq:g}"] = e_run
        for key, ref in refs.items():
            scalars[f"E_star_t{tq:g}_minus_{key}"] = e_run - value_at(ref[:, 0], ref[:, 1], tq / T_STAR)
    scalars["onset_tstar_E_below_0.8"] = onset_time(tstar, estar, ONSET_LEVEL)
    scalars["decay_rate_tstar_3.5_6"] = decay_rate(tstar, estar, DECAY_WINDOW)
    for key, ref in refs.items():
        scalars[f"onset_tstar_{key}"] = onset_time(ref[:, 0], ref[:, 1], ONSET_LEVEL)
        scalars[f"decay_rate_{key}"] = decay_rate(ref[:, 0], ref[:, 1], DECAY_WINDOW)
    for name, value in scalars.items():
        print(f"{name:>40s} = {float(value):.6g}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_columns(
        out_dir / "breaking_waves_energy.csv",
        {"t": t, "t_star": tstar, "E_K": ek, "E_P": ep, "E_T_star": estar},
    )
    with open(out_dir / "breaking_waves_scalars.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["quantity", "value"])
        for name, value in scalars.items():
            writer.writerow([name, float(value)])

    profiles = read_profiles(args.stats_dir, args.sampler)
    with RecordingPdfPages(out_dir / "breaking_waves.pdf", run_label=args.label) as pdf:
        fig, ax = plt.subplots(figsize=(6, 5))
        ax.plot(tstar, estar, "r-", label=args.label)
        styles = {"iafrati": "k-", "uniform_upwind": "b--", "uniform_minmod": "g:"}
        for key, ref in refs.items():
            ax.plot(ref[:, 0], ref[:, 1], styles[key], label=REFERENCES[key][1])
        ax.set_xlim(0.0, max(8.0, tstar[-1]))
        ax.set_ylim(0.0, 1.05)
        ax.set_xlabel(r"$t^* = t / \sqrt{\lambda / g}$")
        ax.set_ylabel(r"$E_T^* = E_T / E_T(0)$")
        ax.legend()
        pdf.savefig(fig)
        plt.close(fig)

        if profiles is not None:
            pt, x, eta = profiles
            cols = {"x": x}
            fig, ax = plt.subplots(figsize=(6, 7))
            for n, tq in enumerate(PROFILE_TIMES):
                if tq > pt[-1] + 1e-6:
                    continue
                i = int(np.argmin(np.abs(pt - tq)))
                cols[f"eta_t{pt[i]:.3f}"] = eta[i]
                ax.plot(x, eta[i] + 0.1 * n, "k-", lw=1)
                ax.text(1.01, 0.1 * n, f"t = {pt[i]:.2f} s", va="center", fontsize=8)
            ax.set_xlabel(r"$x$ (m)")
            ax.set_ylabel(r"$\eta + 0.1 n$ (m)")
            pdf.savefig(fig)
            plt.close(fig)
            write_columns(out_dir / "breaking_waves_profiles.csv", cols)

    print(f"Wrote outputs to {out_dir.resolve()}")


if __name__ == "__main__":
    main()
