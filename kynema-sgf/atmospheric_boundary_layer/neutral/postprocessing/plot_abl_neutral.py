#!/usr/bin/env python3
"""Plot neutral ABL profiles against Berg et al. (2020).

Ported from the AMR-Wind methods paper plot routine (neutral.py). The
calculations are unchanged; paths, the averaging window, the Berg et al. mesh
to compare with, and the surface-layer constants are now arguments, and the
computed profiles and scalars are also written to CSV files for regression
comparisons. The paper routine's search for the best-matching time window
only printed diagnostics and is left out.

Usage:
    python plot_abl_neutral.py <run>/post_processing --abltools <ABLTools>/python

Outputs in --out-dir:
    abl_neutral.pdf             profiles compared with the reference data
    abl_neutral_profiles.csv    time-averaged profiles at the cell heights
    abl_neutral_scalars.csv     boundary-layer scalars
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR.parent / "postprocessing_common"))
sys.path.insert(0, str(CASE_DIR.parents[1] / "regression_tools"))
import ablplots  # noqa: E402

# Eddy turnover time used by the paper routine [s]. The averaging window is
# 55-65 T_E, the window Berg et al. (2020) used.
T_EDDY = 1700.0
T_START = 55.0 * T_EDDY
T_END = 65.0 * T_EDDY

# Surface-layer constants for phi_m. They only enter the near-wall shear
# estimate and the scaling of phi_m. The case uses kappa = 0.41 and
# z0 = 0.05 m; the paper routine used 0.4 and 0.1.
KAPPA = 0.41
Z0 = 0.05

# Bulk parameters of the Berg et al. (2020) runs (their Table 2): boundary
# layer height h, inversion height z_i [m], friction velocity [m/s] and eddy
# turnover time T_E [s]. Their profiles are plotted against z/z_i.
BERG = {
    "A": {"h": 348.0, "zi": 399.0, "u_star": 0.230, "T_E": 1733.0, "mesh": "128x128x64"},
    "B": {"h": 353.0, "zi": 395.0, "u_star": 0.229, "T_E": 1722.0, "mesh": "256x256x128"},
    "C": {"h": 338.0, "zi": 372.0, "u_star": 0.225, "T_E": 1648.0, "mesh": "512x512x256"},
    "D": {"h": 321.0, "zi": 350.0, "u_star": 0.221, "T_E": 1579.0, "mesh": "1024x1024x512"},
}

REF_FILES = {
    "wind_speed": "Fig10-HorizontalWindSpeed-{}.csv",
    "wind_dir": "Fig10-WindDirection-{}.csv",
    "phi_m": "Fig10-phiM-{}.csv",
    "theta": "Fig11-PotentialTemperature-{}.csv",
    "uw_r": "Fig9-uw-Resolved-{}.csv",
    "vw_r": "Fig9-vw-Resolved-{}.csv",
}


def load_reference(ref_dir, grid, z_cell):
    """Load the digitized curves for one Berg et al. mesh.

    The files hold (value, z/z_i). As in the paper routine, heights are
    converted to meters with that mesh's z_i, sorted, and interpolated to the
    simulation's cell heights. Returns arrays of (z in m, value).
    """

    zi = BERG[grid]["zi"]
    ref = {}
    for key, pattern in REF_FILES.items():
        raw = ablplots.load_reference(ref_dir, pattern.format(grid))
        raw = ablplots.sort_by_column(np.column_stack([raw[:, 0], zi * raw[:, 1]]), 1)
        ref[key] = np.column_stack([z_cell, np.interp(z_cell, raw[:, 1], raw[:, 0])])
    return ref


def main():
    parser = ablplots.build_parser(__doc__.splitlines()[0], CASE_DIR)
    parser.add_argument(
        "--berg-grid", choices=sorted(BERG), default="C",
        help="Berg et al. (2020) mesh to compare with (default: C, as in the "
        "paper; the regression input uses mesh B's grid)",
    )
    parser.add_argument("--kappa", type=float, default=KAPPA, help=f"von Karman constant (default {KAPPA})")
    parser.add_argument("--z0", type=float, default=Z0, help=f"roughness length [m] (default {Z0})")
    args = parser.parse_args()
    t_start = T_START if args.tstart is None else args.tstart
    t_end = T_END if args.tend is None else args.tend

    readData, planarAverageTools = ablplots.import_abltools(args.abltools)
    plt = ablplots.setup_matplotlib(args.latex)
    from plot_record import RecordingPdfPages

    stats = ablplots.Stats(readData, args.stats_dir, args.format)
    w = stats.window_mean(planarAverageTools, t_start, t_end, args.z0, args.kappa)
    w.compute_zi()
    w.computeEddyTurnOverTime()

    berg = BERG[args.berg_grid]
    ref = load_reference(args.ref_dir, args.berg_grid, w.zCell)

    z = w.zCell
    zi_g = w.zig[0]
    u_star = w.uStar[0]
    shear_r_norm = np.sqrt(np.square(w.uw_r_cell[0]) + np.square(w.vw_r_cell[0])) / np.square(u_star)

    scalars = {
        "t_start": t_start,
        "t_end": t_end,
        "z_i_max_theta_gradient": zi_g,
        "z_i": zi_g,  # the code's zi is wrong in some builds; see ablplots.Stats.zi_history
        "z_i_stats": w.zi[0],
        "u_star": u_star,
        "T_E": w.eddyTurnOverTime[0],
        "t_start_over_T_E": t_start / w.eddyTurnOverTime[0],
        "t_end_over_T_E": t_end / w.eddyTurnOverTime[0],
        "z_min_resolved_heat_flux": z[np.argmin(w.wtheta_r_cell[0])],
    }
    for name, value in scalars.items():
        print(f"{name:>26s} = {float(value):.6g}")
    print(f"{'Berg ' + args.berg_grid + ' z_i, u*, T_E':>26s} = {berg['zi']:g}, {berg['u_star']:g}, {berg['T_E']:g}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ablplots.write_columns(
        out_dir / "abl_neutral_profiles.csv",
        {
            "z": z,
            "z_over_zi": z / zi_g,
            "U_h": w.windSpeed_cell[0],
            "wind_dir": w.windDir_cell[0],
            "theta": w.theta_cell[0],
            "phi_m": w.phi_m_cell_log[0],
            "uw_resolved": w.uw_r_cell[0],
            "vw_resolved": w.vw_r_cell[0],
            "shear_resolved_over_ustar2": shear_r_norm,
        },
    )
    ablplots.write_scalars(out_dir / "abl_neutral_scalars.csv", scalars)

    legend = [args.label, f"Berg et al. (2020), mesh {args.berg_grid}"]
    ref_style = {"linestyle": (0, (5, 5)), "color": "k"}
    zi_ref = berg["zi"]

    def page(x, xref, xlabel, xlim, ylim):
        fig = plt.figure()
        plt.plot(x, z / zi_g)
        plt.plot(xref[:, 1], xref[:, 0] / zi_ref, **ref_style)
        if xlim:
            plt.xlim(xlim)
        plt.ylim(ylim)
        plt.xlabel(xlabel)
        plt.ylabel(r"$z/z_i$")
        plt.legend(legend)
        pdf.savefig(fig)
        plt.close(fig)

    shear_ref = np.column_stack(
        [ref["uw_r"][:, 0], np.sqrt(np.square(ref["uw_r"][:, 1]) + np.square(ref["vw_r"][:, 1]))]
    )
    with RecordingPdfPages(out_dir / "abl_neutral.pdf", run_label=args.label) as pdf:
        page(w.windDir_cell[0], ref["wind_dir"], r"$\varphi (^{\circ})$", [0.0, 25.0], [0.0, 1.4])
        page(w.windSpeed_cell[0], ref["wind_speed"], r"$U_h (\mathrm{m/s})$", [2.0, 6.0], [0.0, 1.4])
        page(w.phi_m_cell_log[0], ref["phi_m"], r"$\phi_m$", [0.0, 2.0], [0.0, 0.2])
        page(w.theta_cell[0], ref["theta"], r"$\theta (\mathrm{K})$", [290.25, 291.75], [0.0, 1.4])
        page(shear_r_norm, shear_ref, r"Total Resolved Shear Stress", None, [0.0, 1.4])

    print(f"Wrote outputs to {out_dir.resolve()}")


if __name__ == "__main__":
    main()
