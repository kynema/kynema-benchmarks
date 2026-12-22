#!/usr/bin/env python3
"""Postprocess the convective ABL (NREL 5MW inflow) run.

Scripted version of the AVG_horiz_profiles, AVG_metmast, ABL_temporal_spectra
and wavenumber spectra (postpro_windspectra.yaml) notebooks in this directory.
It calls the same amr-wind-frontend functions with the same settings, so its
CSV files have the same names and columns as those in ../results, and it plots
each result against ../results in one PDF for review.

Usage:
    python postprocess_convective_abl.py <run directory> \
        --amrwind-frontend <amr-wind-frontend clone> --out-dir <output directory>

The run directory holds the post_processing directory of the run. The
integral length scale and instantaneous plane notebooks are not scripted.
"""

import argparse
import glob
import os
import sys
import warnings

import numpy as np

CASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Turbine geometry used for the reported heights (NREL 5MW)
Z_HUB = 90.0
ROTOR_D = 126.0
REPORT_HEIGHTS = [Z_HUB - 0.5 * ROTOR_D, Z_HUB, Z_HUB + 0.5 * ROTOR_D]

# Profiles saved by AVG_horiz_profiles.ipynb: statsprofiles key -> CSV columns
PROFILES = {
    "Uhoriz": ["Uhoriz"],
    "Temperature": ["T"],
    "WindDir": ["WindDir"],
    "TI_TKE": ["TI_TKE"],
    "ReStresses": ["uu", "uv", "uw", "vv", "vw", "ww"],
    "Tfluxes": ["uT", "vT", "wT"],
}

# Met mast averaging windows from AVG_metmast.ipynb: name -> seconds after t_start
METMAST_WINDOWS = {"0120": 120.0, "0600": 600.0, "1000": 1000.0}

SPECTRA_HEIGHTS = {"027": 27.0, "090": 90.0}


def spectrapoints():
    """Plane indices of the points used for the temporal spectra."""
    pts = []
    for x in [0, 100, 200, 300, 400, 500]:
        for y in [0, 100, 200, 300, 400, 500]:
            pts.append((x, y, 0))
    return pts


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir", help="run directory (holds post_processing/)")
    p.add_argument("--amrwind-frontend", default=os.environ.get("AMRWIND_FRONTEND"),
                   help="amr-wind-frontend clone (default: $AMRWIND_FRONTEND)")
    p.add_argument("--out-dir", default="convective_abl_postpro", help="output directory")
    p.add_argument("--ref-dir", default=os.path.join(CASE_DIR, "results"),
                   help="reference results to plot against (default: the case's results directory)")
    p.add_argument("--tstart", type=float, default=15000.0, help="start of the averaging window [s]")
    p.add_argument("--tend", type=float, default=20000.0, help="end of the averaging window [s]")
    p.add_argument("--label", default="Kynema-SGF", help="legend label for this run")
    p.add_argument("--skip-spectra", action="store_true", help="skip the temporal and wavenumber spectra")
    return p.parse_args()


def find_one(pattern, what):
    files = sorted(glob.glob(pattern))
    if not files:
        sys.exit(f"No {what} found: {pattern}")
    if len(files) > 1:
        print(f"Several {what} found, using the first: {files}")
    return files[0]


def import_frontend(path):
    if not path:
        sys.exit("Give the amr-wind-frontend clone with --amrwind-frontend or $AMRWIND_FRONTEND")
    for p in (path, os.path.join(path, "utilities")):
        if p not in sys.path:
            sys.path.insert(0, p)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import postproamrwindabl as ppabl
        import postproengine as ppeng
    return ppabl, ppeng


def write_csv(path, columns):
    names = list(columns)
    data = np.column_stack([np.asarray(columns[n], dtype=float) for n in names])
    np.savetxt(path, data, delimiter=",", header=",".join(names), comments="", fmt="%.10g")


def zi_from_theta(statsfile, avgt):
    """Inversion height averaged over [t0, t1]: at each output time, the height
    of the largest gradient of the planar-averaged potential temperature.

    Used in place of the code's zi: in CPU builds from August 2025
    (kynema/kynema-sgf#1726) until kynema/kynema-sgf#2139 (v4.4.1),
    ABLStats::compute_zi stored the x index instead of the z index, so zi
    is the constant (n_x / 2) dz.
    """
    import netCDF4

    with netCDF4.Dataset(statsfile) as nc:
        t = np.asarray(nc["time"][:])
        z = np.asarray(nc["mean_profiles"]["h"][:])
        theta = np.asarray(nc["mean_profiles"]["theta"][:])
    keep = (t >= avgt[0]) & (t <= avgt[1])
    grad = np.gradient(theta[keep], z, axis=1)
    return float(np.mean(z[np.argmax(grad, axis=1)]))


def profiles_and_report(ppabl, statsfile, avgt, out_dir, tag):
    df = ppabl.loadnetcdffile(statsfile)
    report = ppabl.printReport(df, heights=REPORT_HEIGHTS, avgt=avgt,
                               span=(REPORT_HEIGHTS[0], REPORT_HEIGHTS[-1]))
    report["zi_stats"] = report["zi"]
    report["zi"] = zi_from_theta(statsfile, avgt)
    for var, cols in PROFILES.items():
        prof = ppabl.CalculatedProfile.fromdict(ppabl.statsprofiles[var], df, {}, avgt=avgt)
        z, data = prof.calculate()
        data = np.asarray(data)
        for i, col in enumerate(cols):
            values = data if data.ndim == 1 else data[:, i]
            write_csv(os.path.join(out_dir, f"avgprofile_{tag}_{col}.csv"), {"z": z, col: values})

    cols = ["Uhoriz", "WindDir", "TI_TKE", "TI_horiz", "Alpha", "Alpha-Fit", "ObukhovL", "Veer", "Veer-Fit"]
    table = {"z": REPORT_HEIGHTS}
    for c in cols:
        table[c] = [float(v) for v in report[c]]
    write_csv(os.path.join(out_dir, "report_heights.csv"), table)
    with open(os.path.join(out_dir, "report_scalars.csv"), "w") as f:
        f.write("quantity,value\n")
        f.write(f"t_start,{avgt[0]}\nt_end,{avgt[1]}\n")
        f.write(f"ustar,{float(report['ustar']):.10g}\nzi,{float(report['zi']):.10g}\n")
        f.write(f"zi_stats,{float(report['zi_stats']):.10g}\n")
    df.close()
    return report


def run_engine(ppeng, yamldict):
    ppeng.driver(yamldict, verbose=False)


def metmast(ppeng, ppdir, tstart, out_dir):
    ncfile = find_one(os.path.join(ppdir, "metmast_*.nc"), "met mast file")
    tasks = []
    for name, length in METMAST_WINDOWS.items():
        tasks.append({
            "name": f"metmast_{name}",
            "ncfile": [ncfile],
            "group": "virtualmast",
            "varnames": ["velocityx", "velocityy", "velocityz", "temperature"],
            "average": {"tavg": [tstart, tstart + length],
                        "savefile": os.path.join(out_dir, f"avgmast_{name}.csv")},
        })
    run_engine(ppeng, {"globalattributes": {"verbose": False, "executeorder": ["linesampler"]},
                       "linesampler": tasks})


def plane_time_indices(ncfile, avgt):
    """Indices of the plane file's samples in [avgt[0], avgt[1]), as a list."""

    import netCDF4
    import numpy as np

    with netCDF4.Dataset(ncfile) as nc:
        times = np.asarray(nc.variables["time"][:], dtype=float)
    eps = 1e-6 * max(1.0, abs(avgt[1]))
    idx = np.flatnonzero((times >= avgt[0] - eps) & (times < avgt[1] - eps))
    if idx.size < 2:
        raise SystemExit(f"{ncfile}: fewer than two samples between {avgt[0]} and {avgt[1]} s "
                         f"(file has {times[0]:g}-{times[-1]:g} s)")
    return [int(i) for i in idx]


def spectra(ppeng, ppdir, statsfile, avgt, out_dir):
    ppeng.spectrapoints = spectrapoints
    windspectra = []
    wavenumber = []
    for tag, z in SPECTRA_HEIGHTS.items():
        ncfile = find_one(os.path.join(ppdir, f"XYdomain_{tag}_*.nc"), f"XY plane file at {z} m")
        group = f"Farm_XYdomain{tag}"
        # The reference used every 5th step of every-step output over the
        # averaging window, without its last time; this run writes every 5th
        # step, so take the file's samples in the window, all but the last.
        timeindices = plane_time_indices(ncfile, avgt)
        windspectra.append({
            "name": f"spectraZ{tag}",
            "ncfile": ncfile,
            "group": group,
            "pointlocationfunction": "postproengine.spectrapoints",
            "csvfile": os.path.join(out_dir, f"time_spectra_Z{tag}.csv"),
            "timeindices": timeindices,
            "kaimal": {"ustarsource": "ablstatsfile", "ablstatsfile": statsfile, "avgt": list(avgt),
                       "csvfile": os.path.join(out_dir, f"kaimal_Z{tag}.csv"), "z": z},
        })
        wavenumber.append({
            "name": f"Spectra_{tag}",
            "ncfile": ncfile,
            "group": group,
            "trange": list(avgt),
            "csvfile": os.path.join(out_dir, f"wavenumberspectra_Z{tag}.csv"),
            "remove_endpoint_x": True,
            "remove_endpoint_y": True,
        })
    run_engine(ppeng, {"globalattributes": {"verbose": False, "executeorder": ["windspectra"]},
                       "windspectra": windspectra})
    run_engine(ppeng, {"globalattributes": {"verbose": False, "executeorder": ["wavenumber_spectra"]},
                       "wavenumber_spectra": wavenumber})


def read_csv(path):
    import pandas as pd
    return pd.read_csv(path) if os.path.exists(path) else None


def plot_all(out_dir, ref_dir, tag, report, label, with_spectra):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, os.path.join(CASE_DIR, "..", "..", "regression_tools"))
    from plot_record import RecordingPdfPages

    zi = float(report["zi"])
    pdf_path = os.path.join(out_dir, "convective_abl.pdf")
    ref_tag = "5000s"

    def overlay(ax, col, prefix, ref_prefix, xlabel, scale=1.0):
        new = read_csv(os.path.join(out_dir, f"{prefix}_{col}.csv"))
        ref = read_csv(os.path.join(ref_dir, f"{ref_prefix}_{col}.csv"))
        if ref is not None:
            ax.plot(ref[col] * scale, ref["z"] / zi, "k-", lw=1.5, label="Reference")
        if new is not None:
            ax.plot(new[col] * scale, new["z"] / zi, "--", color="tab:blue", lw=1.2, label=label)
        for h in REPORT_HEIGHTS:
            ax.axhline(h / zi, color="gray", lw=0.5, ls=":")
        ax.set_xlabel(xlabel)
        ax.grid(ls=":", lw=0.5)

    with RecordingPdfPages(pdf_path, run_label=label) as pdf:
        fig, axs = plt.subplots(1, 4, figsize=(14, 5), sharey=True)
        for ax, (col, xl) in zip(axs, [("Uhoriz", "$U_h$ [m/s]"), ("WindDir", "Wind direction [deg]"),
                                       ("T", "T [K]"), ("TI_TKE", "TI (TKE)")]):
            overlay(ax, col, f"avgprofile_{tag}", f"avgprofile_{ref_tag}", xl)
        axs[0].set_ylabel("$z/z_i$")
        axs[0].set_ylim(0, 1.5)
        axs[0].legend()
        fig.suptitle("Horizontally averaged profiles")
        pdf.savefig(fig)
        plt.close(fig)

        fig, axs = plt.subplots(1, 6, figsize=(16, 5), sharey=True)
        for ax, col in zip(axs, ["uu", "uv", "uw", "vv", "vw", "ww"]):
            overlay(ax, col, f"avgprofile_{tag}", f"avgprofile_{ref_tag}", f"{col} [m$^2$/s$^2$]")
        axs[0].set_ylabel("$z/z_i$")
        axs[0].set_ylim(0, 1.5)
        axs[0].legend()
        fig.suptitle("Resolved Reynolds stresses")
        pdf.savefig(fig)
        plt.close(fig)

        fig, axs = plt.subplots(1, 3, figsize=(12, 5), sharey=True)
        for ax, col in zip(axs, ["uT", "vT", "wT"]):
            overlay(ax, col, f"avgprofile_{tag}", f"avgprofile_{ref_tag}", f"{col} [K m/s]")
        axs[0].set_ylabel("$z/z_i$")
        axs[0].set_ylim(0, 1.5)
        axs[0].legend()
        fig.suptitle("Resolved temperature fluxes")
        pdf.savefig(fig)
        plt.close(fig)

        fig, axs = plt.subplots(1, 3, figsize=(14, 5), sharey=True)
        for name in METMAST_WINDOWS:
            for src, style, lab in [(ref_dir, "-", "Reference"), (out_dir, "--", label)]:
                d = read_csv(os.path.join(src, f"avgmast_{name}.csv"))
                if d is None:
                    continue
                uh = np.sqrt(d["velocityx_avg"] ** 2 + d["velocityy_avg"] ** 2)
                wd = 270 - np.degrees(np.arctan2(d["velocityy_avg"], d["velocityx_avg"]))
                axs[0].plot(uh, d["z"], style, label=f"{lab}, {int(name)} s")
                axs[1].plot(wd, d["z"], style)
                axs[2].plot(d["temperature_avg"], d["z"], style)
        for ax, xl in zip(axs, ["$U_h$ [m/s]", "Wind direction [deg]", "T [K]"]):
            ax.set_xlabel(xl)
            ax.grid(ls=":", lw=0.5)
        axs[0].set_ylabel("z [m]")
        axs[0].legend(fontsize=7)
        fig.suptitle("Virtual met mast, averaged from the start of the window")
        pdf.savefig(fig)
        plt.close(fig)

        if with_spectra:
            for tag_z, z in SPECTRA_HEIGHTS.items():
                fig, axs = plt.subplots(1, 3, figsize=(14, 4), sharey=True)
                new = read_csv(os.path.join(out_dir, f"time_spectra_Z{tag_z}.csv"))
                ref = read_csv(os.path.join(ref_dir, f"time_spectra_Z{tag_z}.csv"))
                kai = read_csv(os.path.join(out_dir, f"kaimal_Z{tag_z}.csv"))
                for ax, comp in zip(axs, ["Suu", "Svv", "Sww"]):
                    if kai is not None:
                        ax.loglog(kai["f"], kai[comp], color="gray", lw=2, label="Kaimal")
                    if ref is not None:
                        ax.loglog(ref["f"], ref[comp], "k-", lw=1, label="Reference")
                    if new is not None:
                        ax.loglog(new["f"], new[comp], "--", color="tab:blue", lw=1, label=label)
                    ax.set_xlabel("f [Hz]")
                    ax.set_title(comp)
                    ax.set_xlim(1e-4, 2)
                    ax.set_ylim(1e-5, 1e-2)
                axs[0].legend()
                fig.suptitle(f"Temporal spectra, z = {z:.0f} m")
                pdf.savefig(fig)
                plt.close(fig)

            fig, axs = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
            for ax, (tag_z, z) in zip(axs, SPECTRA_HEIGHTS.items()):
                new = read_csv(os.path.join(out_dir, f"wavenumberspectra_Z{tag_z}.csv"))
                ref = read_csv(os.path.join(ref_dir, f"wavenumberspectra_Z{tag_z}.csv"))
                for col, color in [("energy", "tab:blue"), ("horiz", "tab:red"), ("vertical", "tab:green")]:
                    if ref is not None:
                        ax.loglog(ref["kmag"], ref[col], "-", color=color, lw=1, label=f"Reference {col}")
                    if new is not None:
                        ax.loglog(new["kmag"], new[col], "--", color=color, lw=1, label=f"{label} {col}")
                ax.set_xlabel("$\\kappa_h$ [1/m]")
                ax.set_title(f"z = {z:.0f} m")
            axs[0].legend(fontsize=7)
            fig.suptitle("Wavenumber spectra")
            pdf.savefig(fig)
            plt.close(fig)
    return pdf_path


def main():
    args = parse_args()
    ppabl, ppeng = import_frontend(args.amrwind_frontend)
    ppdir = os.path.join(args.run_dir, "post_processing")
    statsfile = find_one(os.path.join(ppdir, "abl_statistics*.nc"), "ABL statistics file")
    os.makedirs(args.out_dir, exist_ok=True)
    avgt = [args.tstart, args.tend]
    tag = f"{int(round(args.tend - args.tstart))}s"

    report = profiles_and_report(ppabl, statsfile, avgt, args.out_dir, tag)
    metmast(ppeng, ppdir, args.tstart, args.out_dir)
    if not args.skip_spectra:
        spectra(ppeng, ppdir, statsfile, avgt, args.out_dir)
    pdf = plot_all(args.out_dir, args.ref_dir, tag, report, args.label, not args.skip_spectra)
    print(f"Wrote results to {args.out_dir} and {pdf}")


if __name__ == "__main__":
    main()
