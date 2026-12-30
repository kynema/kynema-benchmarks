"""Postprocess a monthly regression run of the turbulent channel flow.

Reads the ``channel_stats`` sampler output of one run directory (a run of
``regression/channel_re180_ib_regression.inp``) with the readers of
``analyze.py`` and writes, to ``--out-dir``:

- ``channel_<case>.pdf`` and ``channel_<case>_plots.json``: mean velocity and
  the streamwise, spanwise and wall-normal RMS velocity in wall units against
  the DNS data, and the bulk velocity over the statistics window. The JSON
  holds the plotted curves for the regression website.
- ``channel_<case>_scalars.csv``: friction velocity from the wall velocity
  gradient and the Re_tau it gives, bulk and centerline velocity, the drift of
  the bulk velocity over the window, and the peak streamwise RMS velocity.
- ``channel_<case>_profiles.csv``: the folded profiles, as ``analyze.py``
  writes them.
- ``channel_<case>_slices.png``: streamwise velocity on the sampling plane
  nearest y+ = 10 above the lower wall and on the center plane, from the last
  sampler output.

Usage:
    python regression_postprocess.py re180-default <run dir> --out-dir <dir>
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as a  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "regression_tools"))
from plot_record import RecordingPdfPages  # noqa: E402

RUN_LABEL = "Kynema-SGF"
REGRESSION_CASES = ("re180-default", "re395-default")


def output_time(particle_dir: Path) -> float | None:
    """Time of a sampler output, from its sampling_info.yaml."""

    info = particle_dir.parent / "sampling_info.yaml"
    if info.exists():
        m = re.search(r"^\s*time\s*:\s*([-+0-9.eE]+)", info.read_text(), re.M)
        if m:
            return float(m.group(1))
    return None


def output_sums(particle_dir: Path) -> tuple:
    """Per-plane sums of one output, its bulk velocity and its time."""

    planes, counts, sums, squares = a.snapshot_sums(particle_dir)
    return planes, counts, sums, squares, output_time(particle_dir)


def bulk_velocity(delta: float, planes: np.ndarray, u_mean: np.ndarray) -> float:
    """Trapezoidal wall-to-wall average of the plane-mean streamwise velocity."""

    zz = np.r_[-delta, planes, delta]
    uu = np.r_[0.0, u_mean, 0.0]
    return float(np.sum(0.5 * (uu[1:] + uu[:-1]) * np.diff(zz)) / (2 * delta))


def statistics(case: a.Case, run_dir: Path, nprocs: int) -> dict:
    """Plane statistics over all outputs, and the bulk velocity of each one."""

    outputs = a.sampling_outputs(run_dir)
    workers = max(1, min(nprocs, len(outputs)))
    print(f"{case.name}: averaging {len(outputs)} sampler output(s) with {workers} worker(s), "
          f"{outputs[0].parent.name} to {outputs[-1].parent.name}", flush=True)
    planes, times, ub = None, [], []
    with ProcessPoolExecutor(max_workers=workers) as executor:
        for particle_dir, (z, n, s, q, t) in zip(outputs, executor.map(output_sums, outputs)):
            if planes is None:
                planes, counts, sums, squares = z, n, s, q
            elif not np.array_equal(planes, z):
                raise a.AnalysisError(f"{particle_dir}: sampling planes differ between outputs.")
            else:
                counts, sums, squares = counts + n, sums + s, squares + q
            times.append(t)
            ub.append(bulk_velocity(case.delta, z, s[:, 0] / n))
    mean = sums / counts[:, None]
    var = np.maximum(squares / counts[:, None] - mean**2, 0.0)
    return {"z": planes, "mean": mean, "var": var, "num_outputs": len(outputs),
            "times": times, "bulk": np.array(ub), "last": outputs[-1]}


def plot_slices(case: a.Case, particle_dir: Path, u_tau: float, output: Path) -> None:
    header = a.parse_header(particle_dir)
    data = a.load_real_data(particle_dir, header)
    ux = data[:, header["ndim"] + header["real_var_names"].index("velocityx")]
    x, y, z = data[:, 0], data[:, 1], np.round(data[:, 2], a.PLANE_DECIMALS)
    planes = np.unique(z)
    viscous_length = a.VISCOSITY / (a.DENSITY * u_tau)
    near = planes[np.argmin(np.abs((planes + case.delta) / viscous_length - 10.0))]
    center = planes[np.argmin(np.abs(planes))]
    lx, ly = x.max() - x.min(), y.max() - y.min()
    fig, axes = plt.subplots(2, 1, figsize=(8, 8.4), constrained_layout=True)
    for ax, zp in zip(axes, (near, center)):
        sel = z == zp
        xi, yi, ui = x[sel], y[sel], ux[sel] / u_tau
        order = np.lexsort((xi, yi))
        nx = np.unique(xi).size
        ny = sel.sum() // nx
        grid = ui[order].reshape(ny, nx)
        span = np.percentile(np.abs(grid - grid.mean()), 99)
        im = ax.imshow(grid, origin="lower", extent=(0, lx / case.delta, 0, ly / case.delta),
                       cmap="RdBu_r", vmin=grid.mean() - span, vmax=grid.mean() + span)
        yplus = (zp + case.delta) / viscous_length
        where = "channel center" if zp == center else f"y+ = {yplus:.1f}"
        ax.set_title(f"$u/u_\\tau$, {where}")
        ax.set_xlabel("$x/\\delta$")
        ax.set_ylabel("$y/\\delta$ (spanwise)")
        fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle(f"Turbulent channel, Re$_\\tau$ = {case.re_tau}, immersed-boundary walls")
    fig.savefig(output, dpi=130)
    plt.close(fig)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("case", choices=REGRESSION_CASES)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--nprocs", type=int,
                   default=int(os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count() or 1)))
    args = p.parse_args()

    case = a.CASES[args.case]
    tag = f"re{case.re_tau}_ib"
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    stats = statistics(case, args.run_dir, max(args.nprocs, 1))
    folded = a.fold_statistics(case, stats)
    u_tau = a.friction_velocity(case, folded, "gradP")
    u_tau_wall = a.friction_velocity(case, folded, "gradU")
    viscous_length = a.VISCOSITY / (a.DENSITY * u_tau)
    result = {
        "y": folded["y"],
        "y_plus": folded["y"] / viscous_length,
        "U_plus": folded["u_mean"] / u_tau,
        "urms_plus": folded["rms"][:, 0] / u_tau,
        "vrms_plus": folded["rms"][:, 1] / u_tau,
        "wrms_plus": folded["rms"][:, 2] / u_tau,
    }
    a.write_profiles(result, out / f"channel_{tag}_profiles.csv")

    # u+ and the RMS velocities against the DNS, one quantity per figure
    t_star = case.delta / u_tau
    with RecordingPdfPages(out / f"channel_{tag}.pdf", run_label=RUN_LABEL) as pdf:
        dns = a.read_reference(f"Re{case.re_tau}_MeanVelocity")
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.semilogx(dns[:, 0], dns[:, 1], "ko", fillstyle="none", ms=5, label=a.DNS_LABELS[case.re_tau])
        ax.semilogx(result["y_plus"], result["U_plus"], "C3-", lw=2, label=RUN_LABEL)
        ax.set(xlabel="$y^+$", ylabel="$u^+$", title="Mean velocity $u^+$",
               xlim=(1, case.re_tau), ylim=(0, 20 if case.re_tau == 180 else 25))
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
        pdf.savefig(fig)
        plt.close(fig)
        for comp, key, name in (("U", "urms_plus", "streamwise"), ("V", "vrms_plus", "spanwise"),
                                ("W", "wrms_plus", "wall-normal")):
            dns = a.read_reference(f"Re{case.re_tau}_RMS_{comp}")
            fig, ax = plt.subplots(figsize=(7, 5))
            ax.plot(dns[:, 0], dns[:, 1], "ko", fillstyle="none", ms=5, label=a.DNS_LABELS[case.re_tau])
            ax.plot(result["y_plus"], result[key], "C3-", lw=2, label=RUN_LABEL)
            sym = {"U": "u", "V": "v", "W": "w"}[comp]
            ax.set(xlabel="$y^+$", ylabel=f"${sym}'^+$", title=f"RMS {name} velocity ${sym}'^+$",
                   xlim=(0, case.re_tau), ylim=(0, 3.2))
            ax.grid(True, alpha=0.3)
            ax.legend()
            pdf.savefig(fig)
            plt.close(fig)
        times = np.array([t if t is not None else np.nan for t in stats["times"]])
        if np.all(np.isfinite(times)) and len(times) > 1:
            fig, ax = plt.subplots(figsize=(7, 4))
            ax.plot(times / t_star, stats["bulk"] / u_tau, "C3-", lw=2, label=RUN_LABEL)
            ax.set(xlabel="$t/t^*$", ylabel="$U_b/u_\\tau$", title="Bulk velocity $U_b/u_\\tau$")
            ax.grid(True, alpha=0.3)
            pdf.savefig(fig)
            plt.close(fig)

    ub = stats["bulk"]
    nq = max(len(ub) // 4, 1)
    drift = 100.0 * (ub[-nq:].mean() / ub[:nq].mean() - 1.0)
    i_peak = int(np.argmax(result["urms_plus"]))
    scalars = {
        "u_tau_imposed": u_tau,
        "u_tau_wall": u_tau_wall,
        "Re_tau_wall": case.delta * a.DENSITY * u_tau_wall / a.VISCOSITY,
        "U_bulk_plus": ub.mean() / u_tau,
        "U_center_plus": result["U_plus"][-1],
        "U_bulk_drift_pct": drift,
        "urms_plus_peak": result["urms_plus"][i_peak],
        "y_plus_urms_peak": result["y_plus"][i_peak],
        "num_outputs": stats["num_outputs"],
    }
    with open(out / f"channel_{tag}_scalars.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "value"])
        for k, v in scalars.items():
            w.writerow([k, f"{v:.6g}"])
    for k, v in scalars.items():
        print(f"  {k:18s} {v:.5g}")

    plot_slices(case, stats["last"], u_tau, out / f"channel_{tag}_slices.png")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
