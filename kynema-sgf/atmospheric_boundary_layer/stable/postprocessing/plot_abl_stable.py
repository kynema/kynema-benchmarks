#!/usr/bin/env python3
"""Plot stable ABL profiles against Sullivan et al. (2016).

Ported from the AMR-Wind methods paper plot routine (stable.py). The
calculations are unchanged; paths and the averaging window are now arguments,
and the computed profiles and scalars are also written to CSV files for
regression comparisons.

Usage:
    python plot_abl_stable.py <run>/post_processing --abltools <ABLTools>/python

Outputs in --out-dir:
    abl_stable.pdf           profiles compared with the reference data
    abl_stable_profiles.csv  time-averaged profiles at the cell heights
    abl_stable_scalars.csv   surface-layer and boundary-layer scalars
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR.parent / "postprocessing_common"))
sys.path.insert(0, str(CASE_DIR.parents[1] / "regression_tools"))
import ablplots  # noqa: E402

# Averaging window: hour 8 to 9, as in Sullivan et al. (2016).
T_START = 8.0 * 3600.0
T_END = 9.0 * 3600.0

# Parameters used by the paper plot routine for the 512^3 run.
KAPPA = 0.4
Z0 = 0.1
ZI_MIN_HEIGHT = 50.0  # lowest height searched for the inversion height [m]

# Bulk parameters of case C of Sullivan et al. (2016), used to dimensionalize
# the digitized data.
REF_ZI = 197.5
REF_USTAR = 0.255
REF_CASE = "C"
REF_LABEL = "Sullivan et al. (2016)"


def load_reference(ref_dir, z_cell):
    """Load the digitized data, dimensionalize it and interpolate it to z_cell.

    Each returned array has the height in column 0 and the value in column 1.
    """

    def load(name):
        return ablplots.load_reference(ref_dir, f"{name}-{REF_CASE}.csv")

    raw = {
        "windSpeed": load("Fig1-HorizontalWindSpeed"),
        "uVel": load("Fig4-uVel"),
        "vVel": load("Fig4-vVel"),
        "theta": load("Fig1-theta"),
        "uw_total": load("Fig6-uw"),
        "vw_total": load("Fig6-vw"),
        "tke_total": load("Fig7-TKE-Total"),
        "tke_SGS": load("Fig7-TKE-SGS"),
        "Tw_total": load("Fig8-w_theta"),
    }

    # Heights of the flux and TKE figures are normalized by z_i; the stresses
    # and TKE are normalized by u*^2. The temperature flux stays normalized.
    for key in ["uw_total", "vw_total", "tke_total", "tke_SGS", "Tw_total"]:
        raw[key][:, 1] *= REF_ZI
    for key in ["uw_total", "vw_total", "tke_total", "tke_SGS"]:
        raw[key][:, 0] *= REF_USTAR**2

    ref = {}
    for key, data in raw.items():
        data = ablplots.sort_by_column(data, 1)
        ref[key] = np.column_stack([z_cell, np.interp(z_cell, data[:, 1], data[:, 0])])

    ref["windDir"] = np.column_stack(
        [
            z_cell,
            np.arctan2(ref["vVel"][:, 1], ref["uVel"][:, 1]) * 180.0 / np.pi,
        ]
    )
    return ref


def main():
    parser = ablplots.build_parser(__doc__.splitlines()[0], CASE_DIR)
    args = parser.parse_args()
    t_start = T_START if args.tstart is None else args.tstart
    t_end = T_END if args.tend is None else args.tend

    readData, planarAverageTools = ablplots.import_abltools(args.abltools)
    plt = ablplots.setup_matplotlib(args.latex)
    from plot_record import RecordingPdfPages

    stats = ablplots.Stats(readData, args.stats_dir, args.format)
    ref = load_reference(args.ref_dir, stats.z_cell)

    w = stats.window_mean(planarAverageTools, t_start, t_end, Z0, KAPPA)
    w.compute_zi(ZI_MIN_HEIGHT)
    w.computeEddyTurnOverTime()

    z = w.zCell
    uw_total = w.uw_r_cell[0] + w.uw_sfs_cell[0]
    vw_total = w.vw_r_cell[0] + w.vw_sfs_cell[0]
    k_resolved = 0.5 * (w.uu_r_cell[0] + w.vv_r_cell[0] + w.ww_r_cell[0])
    wtheta_total_norm = (w.wtheta_r_cell[0] + w.wtheta_sfs_cell[0]) / np.abs(w.q[0])

    scalars = {
        "t_start": t_start,
        "t_end": t_end,
        "u_star": w.uStar[0],
        "z_i_max_gradient": w.zig[0],
        "Q_s": w.q[0],
        "theta_s": w.theta_surf[0],
        "L": w.L[0],
    }
    for name, value in scalars.items():
        print(f"{name:>18s} = {float(value):.6g}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ablplots.write_columns(
        out_dir / "abl_stable_profiles.csv",
        {
            "z": z,
            "U_h": w.windSpeed_cell[0],
            "u": w.u_cell[0],
            "v": w.v_cell[0],
            "wind_dir": w.windDir_cell[0],
            "theta": w.theta_cell[0],
            "uw_total": uw_total,
            "vw_total": vw_total,
            "k_resolved": k_resolved,
            "wtheta_total_over_absQs": wtheta_total_norm,
        },
    )
    ablplots.write_scalars(out_dir / "abl_stable_scalars.csv", scalars)

    legend = [args.label, REF_LABEL]
    ref_style = {"color": "black", "linestyle": (0, (5, 5))}
    sim_style = {"color": "#EE2E2F"}

    # (simulation x, z, reference key, x label, xlim, ylim, skip lowest cells)
    plots = [
        (w.windSpeed_cell[0], "windSpeed", r"$U_h (\mathrm{m/s})$", None, [0.0, 300.0], 0),
        (w.u_cell[0], "uVel", r"$u (\mathrm{m/s})$", None, None, 0),
        (w.v_cell[0], "vVel", r"$v (\mathrm{m/s})$", None, None, 0),
        (w.windDir_cell[0], "windDir", r"$\varphi (^{\circ})$", None, None, 0),
        (w.theta_cell[0], "theta", r"$\theta (\mathrm{K})$", [262.5, 267.0], [0.0, 300.0], 0),
        (
            uw_total,
            "uw_total",
            r"$\langle u^{\prime} w^{\prime} \rangle (\mathrm{m}^2/\mathrm{s}^2)$",
            None,
            [1.0, 300.0],
            2,
        ),
        (
            vw_total,
            "vw_total",
            r"$\langle v^{\prime} w^{\prime} \rangle (\mathrm{m}^2/\mathrm{s}^2)$",
            None,
            [0.0, 300.0],
            2,
        ),
        (k_resolved, "k_resolved", r"$k_{\mathrm{resolved}} (\mathrm{m}^2/\mathrm{s}^2)$", None, [0.0, 300.0], 0),
        (
            wtheta_total_norm,
            "Tw_total",
            r"$\langle \theta^{\prime} w^{\prime} \rangle / |Q_s|$",
            None,
            [0.0, 300.0],
            2,
        ),
    ]

    with RecordingPdfPages(out_dir / "abl_stable.pdf", run_label=args.label) as pdf:
        for x, ref_key, xlabel, xlim, ylim, skip in plots:
            fig = plt.figure()
            plt.plot(x[skip:], z[skip:], **sim_style)
            if ref_key == "k_resolved":
                ref_x = ref["tke_total"][:, 1] - ref["tke_SGS"][:, 1]
                ref_z = ref["tke_total"][:, 0]
            else:
                ref_x = ref[ref_key][:, 1]
                ref_z = ref[ref_key][:, 0]
            plt.plot(ref_x, ref_z, **ref_style)
            if xlim:
                plt.xlim(xlim)
            if ylim:
                plt.ylim(ylim)
            plt.xlabel(xlabel)
            plt.ylabel(r"$z (\mathrm{m})$")
            plt.legend(legend)
            pdf.savefig(fig)
            plt.close(fig)

    print(f"Wrote outputs to {out_dir.resolve()}")


if __name__ == "__main__":
    main()
