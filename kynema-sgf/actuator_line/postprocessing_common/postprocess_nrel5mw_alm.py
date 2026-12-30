#!/usr/bin/env python3
"""Postprocess a monthly regression run of the NREL 5MW actuator line cases.

Works for both turbine models that restart from the convective ABL precursor:

* NREL5MW_ALM_BD      (OpenFAST with BeamDyn blades), and
* NREL5MW_ALM_KYNEMA  (Kynema-FMB).

It computes the quantities in NREL5MW_ALM_BD/results with the settings of that
case's postprocessing notebooks, and plots them against those reference
results:

* turbine time series and their mean over the 200-500 s window after the
  turbine starts (the reference results average 300-900 s of a 1000 s run) (OpenFAST_v40_Results): GenPwr, RotThrust, RotTorq, RotSpeed,
  BldPitch1.  Kynema-FMB writes generator torque (GenTq) instead of rotor
  torque, so RotTorq is left empty for it.
* blade sectional loads, mean over the same window (OpenFAST_SectionalLoading;
  OpenFAST only, from the AeroDyn nodal outputs).
* wake profiles at x/D = 1..9 on the hub-height and streamwise planes,
  averaged over the same window (AVGPlanes), using amr-wind-frontend's
  postproengine as the notebook did.

The reference results came from an OpenFAST v4.0.2 run.  For the Kynema-FMB
case they are a code-to-code comparison, not a reference for the same model.

Output (in --out-dir):
  turbine_timeseries.csv, turbine_mean.csv, turbine_report.csv
  sectional_loads_mean_rpts.csv            (OpenFAST only)
  HHProfiles/XY_wake_0N.csv, XZProfiles/XZ_wake_0N.csv
  nrel5mw_alm.pdf

Requires numpy, pandas, matplotlib, netCDF4 and, for the wake profiles,
amr-wind-frontend (--amrwind-frontend or $AMRWIND_FRONTEND) with xarray and
pyyaml or ruamel.yaml.
"""

import argparse
import glob
import os
import sys
from functools import partial

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "regression_tools"))
from plot_record import RecordingPdfPages  # noqa: E402
DEFAULT_REF = os.path.join(HERE, "..", "NREL5MW_ALM_BD", "results")

D = 126.0            # rotor diameter [m]
UINF = 11.4          # velocity scale used for the reference wake plots [m/s]
TURB_VARS = ["BldPitch1", "RotSpeed", "RotThrust", "RotTorq", "GenPwr"]
SEC_VARS = ["Alpha", "Phi", "Cl", "Cd", "Fx", "Fy"]


# --------------------------------------------------------------------------
# Turbine output readers
# --------------------------------------------------------------------------
def find_openfast_out(run_dir):
    files = glob.glob(os.path.join(run_dir, "T0_*", "openfast-cpp", "*", "*.out"))
    return files[0] if files else None


def read_openfast_out(fname):
    """Read an OpenFAST text output file into a DataFrame."""
    with open(fname) as f:
        lines = f.readlines()
    for i, line in enumerate(lines):
        if line.split() and line.split()[0] == "Time":
            names = line.split()
            start = i + 2          # skip the units line
            break
    else:
        raise ValueError(f"no channel header in {fname}")
    data = np.loadtxt(lines[start:])
    return pd.DataFrame(data, columns=names)


def read_kynema_fmb(run_dir, label="T0"):
    """Read Kynema-FMB's turbine_time_series.nc into a DataFrame."""
    import netCDF4

    fname = os.path.join(run_dir, f"kynema_fmb_{label}", "turbine_time_series.nc")
    with netCDF4.Dataset(fname) as ds:
        names = [str(n) for n in ds["channel_names"][:]]
        data = np.asarray(ds["time_series_channel_outputs"][:, :])
    # Channel names carry units, e.g. "GenPwr (kW)"
    cols = [n.split(" (")[0].strip() for n in names]
    df = pd.DataFrame(data, columns=cols)
    # Rows that were never written (buffered output at a crash) are zero
    return df[~((df["Time"] == 0.0) & (df.index > 0))].reset_index(drop=True)


def turbine_dataframe(run_dir, model, t0):
    if model == "openfast":
        df = read_openfast_out(find_openfast_out(run_dir))
    else:
        df = read_kynema_fmb(run_dir)
        df["RotTorq"] = np.nan
    # Turbine time starts at 0 when the turbine run starts; shift if needed
    if df["Time"].iloc[0] >= t0 - 1.0:
        df["Time"] = df["Time"] - t0
    return df


# --------------------------------------------------------------------------
# Wake profiles (same setup as NREL5MW_ALM_BD/postprocessing/AVGPlanes.py)
# --------------------------------------------------------------------------
def interpXY(xD):
    x0, y0 = D * 4.0, D * 2.0
    return [[D * xD + x0, y + y0] for y in np.linspace(-D * 2, D * 2, int(D * 4 + 1))]


def interpXZ(xD):
    x0 = D * 4.0
    return [[D * xD + x0, y] for y in np.linspace(1, D * 2, int(D * 2))]


def wake_profiles(run_dir, out_dir, frontend, trange):
    if frontend:
        sys.path.insert(1, frontend)
    import postproengine as ppeng

    for x in range(1, 10):
        setattr(ppeng, f"interpXY{x}", partial(interpXY, x))
        setattr(ppeng, f"interpXZ{x}", partial(interpXZ, x))

    def ncfiles(prefix):
        files = sorted(glob.glob(os.path.join(run_dir, "post_processing", f"{prefix}_*.nc")))
        if not files:
            raise FileNotFoundError(f"no {prefix}_*.nc in {run_dir}/post_processing")
        return files

    hh_dir = os.path.join(out_dir, "HHProfiles")
    xz_dir = os.path.join(out_dir, "XZProfiles")
    os.makedirs(hh_dir, exist_ok=True)
    os.makedirs(xz_dir, exist_ok=True)

    def interp(kind, x, savedir):
        return {
            "pointlocationfunction": f"postproengine.interp{kind}{x}",
            "pointcoordsystem": "A1A2",
            "varnames": ["velocityx_avg", "velocityy_avg", "velocityz_avg"],
            "savefile": os.path.join(savedir, f"{kind}_wake_{x:02d}.csv"),
        }

    yamldict = {
        "globalattributes": {"verbose": False, "udfmodules": [], "executeorder": ["avgworkflow"]},
        "avgworkflow": {
            "avgplanes": [
                {
                    "name": "turbHH",
                    "ncfile": ncfiles("turbhh"),
                    "tavg": list(trange),
                    "varnames": ["velocityx", "velocityy", "velocityz"],
                    "interpolate": [interp("XY", x, hh_dir) for x in range(1, 10)],
                },
                {
                    "name": "turbSW",
                    "ncfile": ncfiles("turbsw"),
                    "tavg": list(trange),
                    "varnames": ["velocityx", "velocityy", "velocityz"],
                    "interpolate": [interp("XZ", x, xz_dir) for x in range(1, 10)],
                },
            ]
        },
    }
    ppeng.driver(yamldict, verbose=False)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("run_dir", help="turbine run directory")
    parser.add_argument("--model", choices=["auto", "openfast", "kynema-fmb"], default="auto")
    parser.add_argument("--out-dir", default=None, help="default: <run_dir>/regression_postpro")
    parser.add_argument("--ref-dir", default=DEFAULT_REF, help="reference results (NREL5MW_ALM_BD/results)")
    parser.add_argument("--amrwind-frontend", default=os.environ.get("AMRWIND_FRONTEND"))
    parser.add_argument("--t0", type=float, default=15000.0, help="solver time when the turbine starts [s]")
    parser.add_argument("--tavg", nargs=2, type=float, default=[200.0, 500.0],
                        metavar=("T1", "T2"), help="averaging window after t0 [s] (default 200 500)")
    parser.add_argument("--label", default=None, help="legend label for this run")
    parser.add_argument("--skip-wake", action="store_true", help="skip the wake profiles")
    args = parser.parse_args()

    run_dir = os.path.abspath(args.run_dir)
    out_dir = os.path.abspath(args.out_dir or os.path.join(run_dir, "regression_postpro"))
    ref_dir = os.path.abspath(args.ref_dir)
    os.makedirs(out_dir, exist_ok=True)
    t1, t2 = args.tavg

    model = args.model
    if model == "auto":
        model = "openfast" if find_openfast_out(run_dir) else "kynema-fmb"
    label = args.label or f"{os.path.basename(run_dir)} ({model})"
    print(f"run: {run_dir}\nmodel: {model}\naveraging: {t1:g}-{t2:g} s after t = {args.t0:g} s")

    # --- Turbine time series and means ---
    df = turbine_dataframe(run_dir, model, args.t0)
    keep = ["Time"] + [v for v in TURB_VARS if v in df.columns]
    if model == "kynema-fmb" and "GenTq" in df.columns:
        keep.append("GenTq")
    df[keep].to_csv(os.path.join(out_dir, "turbine_timeseries.csv"), index=False, float_format="%.15f")
    win = df[(df["Time"] >= t1) & (df["Time"] <= t2)]
    if len(win) == 0:
        print(f"WARNING: turbine output ends at {df['Time'].iloc[-1]:g} s, before the window")
    mean = win[keep].mean()
    mean.to_frame().T.to_csv(os.path.join(out_dir, "turbine_mean.csv"), index=False, float_format="%.15f")

    ref_ts = pd.read_csv(os.path.join(ref_dir, "OpenFAST_v402_out", "NREL5MW.csv"))
    ref_mean = pd.read_csv(os.path.join(ref_dir, "OpenFAST_v402_out", "NREL5MW_mean.csv")).iloc[0]
    report = pd.DataFrame(
        {
            "quantity": TURB_VARS,
            "run": [mean.get(v, np.nan) for v in TURB_VARS],
            "reference": [ref_mean[v] for v in TURB_VARS],
        }
    )
    report["difference_pct"] = 100.0 * (report["run"] - report["reference"]) / report["reference"].abs()
    report.to_csv(os.path.join(out_dir, "turbine_report.csv"), index=False, float_format="%.6g")
    print(report.to_string(index=False))

    # --- Sectional loads (OpenFAST nodal outputs) ---
    sec = None
    if model == "openfast":
        ofout = find_openfast_out(run_dir)
        bladefile = glob.glob(os.path.join(run_dir, "T0_*", "openfast", "5MW_Baseline",
                                           "NRELOffshrBsline5MW_AeroDyn_blade.dat"))
        if bladefile:
            rpts = np.genfromtxt(bladefile[0], skip_header=6, skip_footer=2)[:, 0]
            sec = {"rpts": rpts}
            for s in SEC_VARS:
                cols = [f"AB1N{i:03d}{s}" for i in range(1, len(rpts) + 1)]
                sec[s] = [win[c].mean() if c in win else np.nan for c in cols]
            sec = pd.DataFrame(sec)
            sec.to_csv(os.path.join(out_dir, "sectional_loads_mean_rpts.csv"), index=False, float_format="%.15f")
        else:
            print(f"WARNING: AeroDyn blade file not found next to {ofout}; skipping sectional loads")

    # --- Wake profiles ---
    if not args.skip_wake:
        wake_profiles(run_dir, out_dir, args.amrwind_frontend, (args.t0 + t1, args.t0 + t2))

    # --- Plots ---
    pdfname = os.path.join(out_dir, "nrel5mw_alm.pdf")
    with RecordingPdfPages(pdfname, run_label=label) as pdf:
        units = {"GenPwr": "kW", "RotThrust": "kN", "RotSpeed": "rpm", "BldPitch1": "deg", "RotTorq": "kN-m"}
        fig, axs = plt.subplots(len(TURB_VARS), 1, figsize=(10, 12), sharex=True)
        for ax, v in zip(axs, ["GenPwr", "RotThrust", "RotTorq", "RotSpeed", "BldPitch1"]):
            ax.plot(ref_ts["Time"], ref_ts[v], "k-", lw=0.6, label="reference (OpenFAST v4.0.2, mean over 300-900 s)")
            if v in df and np.isfinite(df[v]).any():
                ax.plot(df["Time"], df[v], "r-", lw=0.6, label=label)
            ax.axvspan(t1, t2, color="0.9", zorder=0)
            ax.set_ylabel(f"{v} [{units[v]}]")
        axs[0].legend(loc="upper right", fontsize=8)
        axs[-1].set_xlabel("Time after turbine start [s]")
        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)

        if sec is not None:
            ref_sec = pd.read_csv(os.path.join(ref_dir, "OpenFAST_v402_out", "NREL5MW_SECLOADS_mean_rpts.csv"))
            fig, axs = plt.subplots(3, 2, figsize=(10, 10))
            for ax, s in zip(axs.flat, SEC_VARS):
                ax.plot(ref_sec["rpts"], ref_sec[s], "k-", label="reference (300-900 s)")
                ax.plot(sec["rpts"], sec[s], "r--", label=label)
                ax.set_xlabel("Blade span r [m]")
                ax.set_ylabel(s)
            axs[0, 0].legend(fontsize=8)
            fig.suptitle(f"Mean blade sectional loads, {t1:g}-{t2:g} s")
            fig.tight_layout()
            pdf.savefig(fig)
            plt.close(fig)

        if not args.skip_wake:
            for kind, sub, refsub, yfunc, ylabel in [
                ("XY", "HHProfiles", "HHProfiles_300_900", lambda a2: (a2 - 2 * D) / D, "y/D"),
                ("XZ", "XZProfiles", "XZProfiles_300_900", lambda a2: a2, "z [m]"),
            ]:
                fig, axs = plt.subplots(1, 9, figsize=(18, 5), sharey=True)
                for x, ax in zip(range(1, 10), axs):
                    for d, style, lab in [(os.path.join(ref_dir, refsub), "k-", "reference (300-900 s)"),
                                          (os.path.join(out_dir, sub), "r--", label)]:
                        f = os.path.join(d, f"{kind}_wake_{x:02d}.csv")
                        if os.path.exists(f):
                            w = pd.read_csv(f)
                            uh = np.sqrt(w["velocityx_avg"] ** 2 + w["velocityy_avg"] ** 2) / UINF
                            ax.plot(uh, yfunc(w["a2"]), style, lw=1, label=lab)
                    ax.set_title(f"x/D={x}")
                    ax.set_xlabel(r"$U/U_\infty$")
                axs[0].set_ylabel(ylabel)
                axs[0].legend(fontsize=7)
                fig.suptitle(f"{kind} wake profiles, mean over {t1:g}-{t2:g} s")
                fig.tight_layout()
                pdf.savefig(fig)
                plt.close(fig)
    print(f"wrote {pdfname}")


if __name__ == "__main__":
    main()
