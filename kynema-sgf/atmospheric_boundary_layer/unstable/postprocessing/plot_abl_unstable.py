#!/usr/bin/env python3
"""Plot unstable ABL profiles against Sullivan and Patton (2011).

Ported from the AMR-Wind methods paper plot routine (unstable.py). The
calculations are unchanged; paths and the averaging window are now arguments,
and the computed profiles, time series and scalars are also written to CSV
files for regression comparisons.

Usage:
    python plot_abl_unstable.py <run>/post_processing --abltools <ABLTools>/python

Outputs in --out-dir:
    abl_unstable.pdf             profiles compared with the reference data
    abl_unstable_profiles.csv    time-averaged profiles at the cell heights
    abl_unstable_timeseries.csv  inversion height history
    abl_unstable_scalars.csv     boundary-layer scalars

z_i is the height of the largest gradient of the averaged potential
temperature at each output time, averaged over the window; the code's own
zi and w* are kept as z_i_stats and w_star_stats (see
ablplots.Stats.zi_history).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

CASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CASE_DIR.parent / "postprocessing_common"))
sys.path.insert(0, str(CASE_DIR.parents[1] / "regression_tools"))
import ablplots  # noqa: E402

# Large-eddy turnover time used by Sullivan and Patton (2011) [s]. The
# averaging window is centered on t = 15.4 T and is 15 T wide.
T_EDDY = 534.0
T_START = (15.4 - 7.5) * T_EDDY
T_END = (15.4 + 7.5) * T_EDDY

# Parameters used by the paper plot routine.
KAPPA = 0.4
Z0 = 0.1
Q_S = 0.24  # surface temperature flux [K m/s]
MU = 0.0
RHO = 1.0
C_K = 0.1
# SGS length scale for the subgrid TKE estimate. The paper routine used 20 m
# for this 10 m case; it is kept here so results match the paper figures.
SGS_LENGTH = 20.0
# Inversion height used to normalize the temperature flux profile [m].
ZI_FLUX_NORM = 1050.0

REF_LABEL = "Sullivan and Patton (2011)"


def load_reference(ref_dir):
    """Load the digitized curves; column 0 is the value and column 1 the height."""

    names = {
        "theta": "Fig2-PotentialTemperature-1024.csv",
        "wT": "Fig3-VerticalTemperatureFlux-1024.csv",
        "zi": "Fig4-InversionHeight-1024.csv",
        "var_h": "Fig6-HorizontalVariance-1024.csv",
        "var_v": "Fig6-VerticalVariance-1024.csv",
        "skewness_v": "Fig9-Skewness-1024.csv",
    }
    return {key: ablplots.load_reference(ref_dir, name) for key, name in names.items()}


def main():
    parser = ablplots.build_parser(__doc__.splitlines()[0], CASE_DIR)
    args = parser.parse_args()
    t_start = T_START if args.tstart is None else args.tstart
    t_end = T_END if args.tend is None else args.tend

    readData, planarAverageTools = ablplots.import_abltools(args.abltools)
    plt = ablplots.setup_matplotlib(args.latex)
    from plot_record import RecordingPdfPages

    ref = load_reference(args.ref_dir)
    stats = ablplots.Stats(readData, args.stats_dir, args.format)
    w = stats.window_mean(planarAverageTools, t_start, t_end, Z0, KAPPA)

    z = w.zCell
    # The inversion height is taken from the temperature profiles, not from
    # the code's zi (see ablplots.Stats.zi_history). The code's w* uses its
    # zi, so it is rescaled: w* is proportional to zi^(1/3) at fixed Q_s.
    zi_t = stats.zi_history()
    in_window = (stats.t >= t_start) & (stats.t <= t_end)
    zi = float(np.mean(zi_t[in_window]))
    w_star = w.wStar[0] * np.cbrt(zi / w.zi[0])
    z_min_flux = z[np.argmin(w.wtheta_r_cell[0])]
    k_sfs = np.square((1.0 / (C_K * SGS_LENGTH)) * ((w.mueff_cell[0] - MU) / RHO))

    wtheta_total_norm = (w.wtheta_r_cell[0] + w.wtheta_sfs_cell[0]) / Q_S
    var_h_norm = (w.uu_r_cell[0] + w.vv_r_cell[0] + (4.0 / 3.0) * k_sfs) / w_star**2
    var_v_norm = (w.ww_r_cell[0] + (2.0 / 3.0) * k_sfs) / w_star**2
    skewness = w.www_r_cell[0] / np.power(w.ww_r_cell[0], 1.5)

    scalars = {
        "t_start": t_start,
        "t_end": t_end,
        "z_i": zi,
        "w_star": w_star,
        "z_i_over_w_star": zi / w_star,
        "z_min_resolved_flux": z_min_flux,
        "z_i_stats": w.zi[0],
        "w_star_stats": w.wStar[0],
    }
    for name, value in scalars.items():
        print(f"{name:>20s} = {float(value):.6g}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ablplots.write_columns(
        out_dir / "abl_unstable_profiles.csv",
        {
            "z": z,
            "U_h": w.hvelmag_cell[0],
            "wind_dir": w.windDir_cell[0],
            "theta": w.theta_cell[0],
            "wtheta_total_over_Qs": wtheta_total_norm,
            "uh_var_total_over_wstar2": var_h_norm,
            "w_var_total_over_wstar2": var_v_norm,
            "w_skewness_resolved": skewness,
        },
    )
    ablplots.write_columns(
        out_dir / "abl_unstable_timeseries.csv",
        {"t": stats.t, "t_over_T": stats.t / T_EDDY, "z_i": zi_t, "z_i_stats": stats.data[:, 5]},
    )
    ablplots.write_scalars(out_dir / "abl_unstable_scalars.csv", scalars)

    legend = [args.label, REF_LABEL]
    ref_style = {"linestyle": (0, (5, 5)), "color": "k"}

    def page(x, y, xlabel, ylabel, xlim, ylim, ref_curve=None):
        fig = plt.figure()
        plt.plot(x, y)
        if ref_curve is not None:
            plt.plot(ref_curve[:, 0], ref_curve[:, 1], **ref_style)
            plt.legend(legend)
        if xlim:
            plt.xlim(xlim)
        if ylim:
            plt.ylim(ylim)
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        pdf.savefig(fig)
        plt.close(fig)

    z_label = r"$z (\mathrm{m})$"
    zi_label = r"$z/z_i$"
    with RecordingPdfPages(out_dir / "abl_unstable.pdf", run_label=args.label) as pdf:
        page(w.hvelmag_cell[0], z, r"$U_h (\mathrm{m/s})$", z_label, [1.0, 1.62], [0.0, 1500.0])
        page(w.windDir_cell[0], z, r"$\varphi (^{\circ})$", z_label, None, [0.0, 1500.0])
        page(
            w.theta_cell[0], z, r"$\theta (\mathrm{K})$", z_label,
            [301.8, 309.5], [0.0, 1500.0], ref["theta"],
        )
        page(
            wtheta_total_norm[2:], z[2:] / ZI_FLUX_NORM,
            r"$\langle w^{\prime} \theta^{\prime} \rangle / Q_s$", zi_label,
            [-0.2, 1.2], [0.0, 1.4], ref["wT"],
        )
        page(
            stats.t / T_EDDY, zi_t, r"$t / T$", r"$z_i (\mathrm{m})$",
            [3.0, 25.0], [1000.0, 1200.0], ref["zi"],
        )
        page(
            var_h_norm, z / zi, r"$\langle u_h^{{\prime}2}\rangle_{tot} / w^{*2}$", zi_label,
            [0.0, 0.8], [0.0, 1.1], ref["var_h"],
        )
        page(
            var_v_norm, z / zi, r"$\langle w^{{\prime}2}\rangle_{tot} / w^{*2}$", zi_label,
            [0.0, 0.5], [0.0, 1.1], ref["var_v"],
        )
        page(
            skewness, z / zi,
            r"$\langle w^{{\prime}3} \rangle / \langle \left(w^{{\prime}2}\right)^{3/2} \rangle$",
            zi_label, [-0.1, 1.3], [0.0, 1.2], ref["skewness_v"],
        )

    print(f"Wrote outputs to {out_dir.resolve()}")


if __name__ == "__main__":
    main()
