"""Shared helpers for the ABL line-plot scripts.

These scripts were ported from the plot routines used for the AMR-Wind methods
paper (Kuhn et al., 2025, Wind Energy). The planar-average statistics are read
and time-averaged with ABLTools (https://github.com/mchurchf/ABLTools).
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys
from pathlib import Path

import numpy as np

COMMON_DIR = Path(__file__).resolve().parent
STYLE_FILE = COMMON_DIR / "project.mplstyle"


def build_parser(description: str, case_dir: Path) -> argparse.ArgumentParser:
    """Return an argument parser with the options shared by every ABL case."""

    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "stats_dir",
        help="Directory holding the abl_statistics* files "
        "(usually <run directory>/post_processing)",
    )
    parser.add_argument(
        "--format",
        choices=["netcdf", "ascii"],
        default="netcdf",
        help="Format of the ABL statistics files (default: netcdf)",
    )
    parser.add_argument(
        "--abltools",
        default=os.environ.get("ABLTOOLS_PYTHON"),
        help="Path to the python directory of ABLTools "
        "(default: $ABLTOOLS_PYTHON)",
    )
    parser.add_argument(
        "--ref-dir",
        default=str(case_dir / "results" / "reference_data"),
        help="Directory with the digitized reference data "
        "(default: <case>/results/reference_data)",
    )
    parser.add_argument(
        "--out-dir",
        default=".",
        help="Directory for the PDF and CSV outputs (default: current directory)",
    )
    parser.add_argument(
        "--label",
        default="Kynema-SGF",
        help="Legend label for the simulation (default: Kynema-SGF)",
    )
    parser.add_argument(
        "--tstart", type=float, help="Start of the averaging window [s]"
    )
    parser.add_argument("--tend", type=float, help="End of the averaging window [s]")
    latex = parser.add_mutually_exclusive_group()
    latex.add_argument(
        "--latex",
        dest="latex",
        action="store_true",
        default=None,
        help="Render text with LaTeX (default: on if latex is installed)",
    )
    latex.add_argument("--no-latex", dest="latex", action="store_false")
    return parser


def import_abltools(path: str | None):
    """Import the ABLTools modules used here and return (readData, planarAverageTools)."""

    if path:
        sys.path.insert(0, str(Path(path).expanduser()))
    try:
        import readData
        from planarAverageTools import planarAverageTools
    except ImportError as err:
        raise SystemExit(
            "Could not import ABLTools. Clone https://github.com/mchurchf/ABLTools "
            "and pass its python directory with --abltools or $ABLTOOLS_PYTHON."
        ) from err
    return readData, planarAverageTools


def setup_matplotlib(use_latex: bool | None):
    """Apply the shared style; fall back to mathtext when LaTeX is unavailable."""

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.style.use(STYLE_FILE)
    if use_latex is None:
        use_latex = shutil.which("latex") is not None
    if not use_latex:
        plt.rcParams.update(
            {"text.usetex": False, "font.family": "serif", "mathtext.fontset": "cm"}
        )
    return plt


class Stats:
    """Planar-average statistics of one run, with the cell and face heights."""

    def __init__(self, readData, stats_dir: str, fmt: str):
        z, t, data, profile_data = readData.planarAveragesAMRWind(stats_dir, fmt)
        self.z_cell = z
        self.t = t
        self.data = data
        self.profile_data = profile_data
        self.dz = z[1] - z[0]
        self.nz_cell = len(z)
        self.nz_face = len(z) + 1
        self.z_face = np.arange(self.nz_face) * self.dz

    def zi_history(self, z_min: float = 0.0) -> np.ndarray:
        """Inversion height at each output time: the height of the largest
        vertical gradient of the planar-averaged potential temperature.

        Used in place of the ``zi`` written by the code: in CPU builds from
        August 2025 (Kynema-SGF #1726) until #2139 (v4.4.1), ``ABLStats::compute_zi``
        stored the x index instead of the z index, so ``zi`` is a constant
        (n_x / 2) dz.
        """

        theta = self.profile_data[:, :, 4]
        grad = np.gradient(theta, self.z_cell, axis=1)
        grad[:, self.z_cell < z_min] = -np.inf
        return self.z_cell[np.argmax(grad, axis=1)]

    def window_mean(self, planarAverageTools, t_start, t_end, z0, kappa):
        """Average over [t_start, t_end] as a single window and compute surface-layer data."""

        if t_start < self.t[0] or t_end > self.t[-1]:
            print(
                f"Warning: averaging window [{t_start}, {t_end}] s extends past the "
                f"statistics time range [{self.t[0]}, {self.t[-1]}] s"
            )
        window = planarAverageTools(
            self.t,
            self.z_cell,
            self.z_face,
            self.dz,
            self.nz_cell,
            self.nz_face,
            self.data,
            self.profile_data,
        )
        window.setUpTimeWindowMean(t_start, t_end, t_end - t_start)
        window.timeWindowMeanAMRWind()
        window.computeHAZ(z0, kappa)
        return window


def load_reference(ref_dir: str, name: str) -> np.ndarray:
    """Load one digitized reference curve (two comma-separated columns)."""

    return np.loadtxt(Path(ref_dir) / name, delimiter=",")


def sort_by_column(data: np.ndarray, col: int) -> np.ndarray:
    """Return a copy of the digitized data sorted by one column."""

    return data[np.argsort(data[:, col])]


def write_columns(path: Path, columns: dict):
    """Write equal-length arrays as the columns of a CSV file."""

    names = list(columns)
    rows = np.column_stack([np.asarray(columns[n], dtype=float) for n in names])
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(names)
        writer.writerows(rows.tolist())


def write_scalars(path: Path, scalars: dict):
    """Write named scalar quantities as a two-column CSV file."""

    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["quantity", "value"])
        for name, value in scalars.items():
            writer.writerow([name, float(value)])
