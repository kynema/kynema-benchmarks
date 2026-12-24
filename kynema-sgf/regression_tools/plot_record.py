"""Record the curves of postprocessing figures for the regression website.

The case postprocessing scripts write their comparison plots with
matplotlib's ``PdfPages``. ``RecordingPdfPages`` is a drop-in replacement
that also saves the data of every plotted line, one entry per axes, to a JSON
file next to the PDF (``<name>_plots.json``). The website dashboard draws the
current and previous months from these files, so the plots on the website are
the same plots the scripts make.

A line counts as the run when its label is ``run_label`` or it has no label;
every other labelled line is reference data. Lines whose labels are only set
through ``ax.legend([...])`` get those labels in plotting order.

Usage in a script::

    sys.path.insert(0, str(<kynema-sgf dir> / "regression_tools"))
    from plot_record import RecordingPdfPages

    with RecordingPdfPages(out_dir / "case.pdf", run_label=args.label) as pdf:
        ...
        pdf.savefig(fig)
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

MAX_POINTS = 600
SIG_DIGITS = 6

_TEX = [
    (r"\\mathrm\{([^{}]*)\}", r"\1"),
    (r"\\text\{([^{}]*)\}", r"\1"),
    (r"\^\{\\circ\}", "°"),
    (r"\^\{\\prime\}", "′"),
    (r"\{\{\\prime\}2\}", "′²"),
    (r"\{\\prime\}", "′"),
    (r"\\prime", "′"),
    (r"\\langle", "⟨"),
    (r"\\rangle", "⟩"),
    (r"\\left|\\right", ""),
    (r"\\varphi", "φ"),
    (r"\\infty", "∞"),
    (r"\^\*", "*"),
    (r"\\sqrt", "√"),
    (r"\^2", "²"),
    (r"\^3", "³"),
    (r"\^\{2\}", "²"),
    (r"\^\{3\}", "³"),
    (r"\^\{3/2\}", "^(3/2)"),
    (r"_\{([^{}]*)\}", r"_\1"),
    (r"\\,", " "),
]


_GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "eta": "η",
    "theta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "phi": "φ", "psi": "ψ", "omega": "ω", "Delta": "Δ",
    "Phi": "Φ", "Omega": "Ω",
}


def plain_label(text: str) -> str:
    """Turn a matplotlib mathtext label into plain text for the website."""

    if not text:
        return ""
    out = text
    for pattern, repl in _TEX:
        out = re.sub(pattern, repl, out)
    out = re.sub(r"\\([A-Za-z]+)", lambda m: _GREEK.get(m.group(1), m.group(1)), out)
    out = out.replace("$", "").replace("{", "").replace("}", "").replace("\\", "")
    out = out.replace("^′", "′").replace("′3", "′³").replace("^*2", "*²").replace("^*", "*")
    return re.sub(r"\s+", " ", out).strip()


def _round(values: np.ndarray) -> list:
    values = np.asarray(values, dtype=float)
    out = []
    for v in values:
        if not np.isfinite(v):
            out.append(None)
        elif v == 0.0:
            out.append(0.0)
        else:
            out.append(float(f"{v:.{SIG_DIGITS}g}"))
    return out


def _thin(x: np.ndarray, y: np.ndarray):
    n = len(x)
    if n <= MAX_POINTS:
        return x, y
    idx = np.unique(np.linspace(0, n - 1, MAX_POINTS).astype(int))
    return x[idx], y[idx]


_SLUG_SUBS = {**{v: k for k, v in _GREEK.items()}, "°": "deg", "′": "p", "²": "2", "³": "3", "∞": "inf", "√": "sqrt"}


def _slug(text: str) -> str:
    """Plot id: stable from month to month, so it only uses the labels."""

    for sym, name in _SLUG_SUBS.items():
        text = text.replace(sym, f" {name} ")
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]


def _monotonic(values) -> bool:
    v = np.array([x for x in values if x is not None], dtype=float)
    if v.size < 3:
        return False
    d = np.diff(v)
    return bool(np.all(d > 0) or np.all(d < 0))


def is_profile(series: list, ylabel: str) -> bool:
    """True when the run curves are functions of y (vertical profiles)."""

    runs = [s for s in series if s["role"] == "run"]
    if not runs or not all(_monotonic(s["y"]) for s in runs):
        return False
    if not all(_monotonic(s["x"]) for s in runs):
        return True
    return ylabel.strip().lower().startswith(("z", "height"))


def _is_guide(ln) -> bool:
    """An unlabeled constant line (axhline, axvline): a marker, not data."""

    if not ln.get_label().startswith("_"):
        return False
    x = np.asarray(ln.get_xdata(), dtype=float)
    y = np.asarray(ln.get_ydata(), dtype=float)
    return x.size <= 2 or np.ptp(x) == 0 or np.ptp(y) == 0


def _data_lines(ax) -> list:
    return [ln for ln in ax.get_lines()
            if len(np.atleast_1d(ln.get_xdata())) > 1 and not _is_guide(ln)]


def _labels(ax, lines) -> list:
    """Line labels; unlabeled lines take the legend's texts or, failing that,
    the labels of a panel of the same figure with as many lines (subplots
    that share one legend)."""

    labels = [ln.get_label() for ln in lines]
    if not all(lab.startswith("_") for lab in labels):
        return labels
    legend = ax.get_legend()
    if legend is not None:
        texts = [t.get_text() for t in legend.get_texts()]
        return texts + labels[len(texts):]
    for other in ax.figure.axes:
        if other is ax:
            continue
        other_lines = _data_lines(other)
        other_labels = [ln.get_label() for ln in other_lines]
        if len(other_lines) == len(lines) and not any(lab.startswith("_") for lab in other_labels):
            return other_labels
    return labels


def _is_run(label: str, run_label: str | None) -> bool:
    if label.startswith("_"):
        return True
    if run_label is None:
        return False
    return label == run_label or label.startswith((run_label + ",", run_label + " "))


def axes_record(ax, run_label: str | None, title: str) -> dict | None:
    """Return the lines of one axes, or None when it holds no data lines."""

    lines = _data_lines(ax)
    if not lines:
        return None
    labels = _labels(ax, lines)

    series = []
    for n, (ln, lab) in enumerate(zip(lines, labels)):
        x = np.asarray(ln.get_xdata(), dtype=float)
        y = np.asarray(ln.get_ydata(), dtype=float)
        if x.size != y.size:
            continue
        x, y = _thin(x, y)
        unlabeled = lab.startswith("_")
        role = "run" if _is_run(lab, run_label) else "reference"
        series.append({
            "label": f"line {n + 1}" if unlabeled else lab,
            "role": role,
            "x": _round(x),
            "y": _round(y),
        })
    if not any(s["role"] == "run" for s in series):
        return None

    xlabel = plain_label(ax.get_xlabel())
    ylabel = plain_label(ax.get_ylabel())
    if not ylabel:
        # shared y axis: the label sits on the first axes of the row
        for other in ax.figure.axes:
            if other.get_ylabel() and other.get_shared_y_axes().joined(ax, other):
                ylabel = plain_label(other.get_ylabel())
                break
    # Name the plot after the dependent variable: the x label for vertical
    # profiles (y is a height), the y label for histories and other curves.
    name = plain_label(ax.get_title()) or ((xlabel if is_profile(series, ylabel) else ylabel) or xlabel or ylabel)
    return {
        # keep the quantity whole: shorten the figure title instead
        "id": "_".join(filter(None, [_slug(title)[:36].rstrip("_"), _slug(name)])) or "plot",
        "title": f"{title}: {name}" if title and name and title != name else (title or name),
        "xlabel": xlabel,
        "ylabel": ylabel,
        "xlim": _round(ax.get_xlim()),
        "ylim": _round(ax.get_ylim()),
        "xlog": ax.get_xscale() == "log",
        "ylog": ax.get_yscale() == "log",
        "profile": is_profile(series, ylabel),
        "series": series,
    }


class RecordingPdfPages(PdfPages):
    """``PdfPages`` that also records the plotted curves to JSON."""

    def __init__(self, filename, *args, run_label: str | None = None, **kwargs):
        super().__init__(filename, *args, **kwargs)
        self._json_path = Path(filename).with_name(Path(filename).stem + "_plots.json")
        self._run_label = run_label
        self._plots = []

    def savefig(self, figure=None, **kwargs):
        import matplotlib.pyplot as plt

        fig = figure if figure is not None else plt.gcf()
        if isinstance(fig, int):
            fig = plt.figure(fig)
        suptitle = fig._suptitle.get_text() if getattr(fig, "_suptitle", None) else ""
        page = len({p["page"] for p in self._plots}) + 1
        for ax in fig.axes:
            rec = axes_record(ax, self._run_label, plain_label(suptitle))
            if rec is None:
                continue
            rec["page"] = page
            ids = {p["id"] for p in self._plots}
            base, k = rec["id"], 2
            while rec["id"] in ids:
                rec["id"] = f"{base}_{k}"
                k += 1
            self._plots.append(rec)
        return super().savefig(figure, **kwargs)

    def close(self):
        super().close()
        with open(self._json_path, "w") as f:
            json.dump({"run_label": self._run_label, "plots": self._plots}, f, separators=(",", ":"))
