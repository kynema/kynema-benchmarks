"""Sphinx extension: the Kynema-SGF monthly regression dashboard.

Reads the suite definition (``kynema-sgf/regression_tools/suite.json``) and
the monthly run records (``kynema-sgf/regression_results/<YYYY-MM>/<case>.json``,
written by ``regression_tools/collect_results.py``), compares each month with
the one before it, and

* generates one page per case under ``kynema-sgf/regression/cases/``,
* writes the data the dashboard scripts draw from to
  ``_static/regression/`` in the built site, together with each case's image
  or video.

Set ``KYNEMA_REGRESSION_RESULTS`` to build from another results directory
(for example a local preview data set).
"""

from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

GENERATED_DIR = "kynema-sgf/regression/cases"


def _repo_root(app) -> Path:
    return Path(app.srcdir).resolve().parent


def _sgf_dir(app) -> Path:
    return _repo_root(app) / "kynema-sgf"


def _results_dir(app) -> Path:
    env = os.environ.get("KYNEMA_REGRESSION_RESULTS")
    return Path(env).resolve() if env else _sgf_dir(app) / "regression_results"


# --------------------------------------------------------------------------
# Comparisons
# --------------------------------------------------------------------------


def _clean(xs, ys):
    pts = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    return [p[0] for p in pts], [p[1] for p in pts]


def _monotonic(v):
    if len(v) < 3:
        return False
    d = [b - a for a, b in zip(v, v[1:])]
    return all(x > 0 for x in d) or all(x < 0 for x in d)


def _interp(xq, xs, ys):
    """Linear interpolation of (xs, ys) at xq; None outside the range."""

    if xs[0] > xs[-1]:
        xs, ys = xs[::-1], ys[::-1]
    if xq < xs[0] or xq > xs[-1]:
        return None
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= xq:
            lo = mid
        else:
            hi = mid
    if xs[hi] == xs[lo]:
        return ys[lo]
    w = (xq - xs[lo]) / (xs[hi] - xs[lo])
    return ys[lo] + w * (ys[hi] - ys[lo])


def _independent(series, profile=False, lims=None):
    """Return (indep, dep, window) for a series: vertical profiles use y.

    window is the plotted range of the independent axis, from lims =
    (xlim, ylim), or None; points outside it are not compared, so parts of
    a curve the figure leaves out (above the boundary layer, say) do not
    count.
    """

    x, y = _clean(series["x"], series["y"])
    xlim, ylim = lims if lims else (None, None)
    if profile or (_monotonic(y) and not _monotonic(x)):
        return y, x, _window(ylim)
    return x, y, _window(xlim)


def _window(lim):
    if not lim or len(lim) != 2 or None in lim:
        return None
    return (min(lim), max(lim))


def _inside(xq, window):
    return window is None or window[0] <= xq <= window[1]


def rel_l2(a, b, profile=False, lims=None):
    """Relative L2 difference of curve a from curve b over their overlap."""

    ia, da, window = _independent(a, profile, lims)
    ib, db, _ = _independent(b, profile, lims)
    if len(ia) < 3 or len(ib) < 2:
        return None
    order = sorted(range(len(ib)), key=lambda k: ib[k])
    ib = [ib[k] for k in order]
    db = [db[k] for k in order]
    num = den = 0.0
    n = 0
    for xq, ya in zip(ia, da):
        if not _inside(xq, window):
            continue
        yb = _interp(xq, ib, db)
        if yb is None:
            continue
        num += (ya - yb) ** 2
        den += yb ** 2
        n += 1
    if n < 3 or den == 0.0:
        return None
    return math.sqrt(num / den)


def rel_l2_vs_reference(run, ref, profile=False, lims=None):
    """Relative L2 difference of the run at the reference points."""

    ir, dr, window = _independent(ref, profile, lims)
    iu, du, _ = _independent(run, profile, lims)
    if len(ir) < 2 or len(iu) < 3:
        return None
    order = sorted(range(len(iu)), key=lambda k: iu[k])
    iu = [iu[k] for k in order]
    du = [du[k] for k in order]
    num = den = 0.0
    n = 0
    for xq, yr in zip(ir, dr):
        if not _inside(xq, window):
            continue
        yu = _interp(xq, iu, du)
        if yu is None:
            continue
        num += (yu - yr) ** 2
        den += yr ** 2
        n += 1
    if n < 2 or den == 0.0:
        return None
    return math.sqrt(num / den)


def plot_comparisons(plot, prev_plot):
    runs = [s for s in plot["series"] if s["role"] == "run"]
    refs = [s for s in plot["series"] if s["role"] == "reference"]
    profile = bool(plot.get("profile"))
    lims = (plot.get("xlim"), plot.get("ylim"))
    out = {"vs_previous": None, "vs_reference": {}}
    if prev_plot is not None:
        prev_runs = {s["label"]: s for s in prev_plot["series"] if s["role"] == "run"}
        diffs = [rel_l2(s, prev_runs[s["label"]], profile, lims) for s in runs if s["label"] in prev_runs]
        diffs = [d for d in diffs if d is not None]
        out["vs_previous"] = max(diffs) if diffs else None
    if len(runs) == 1:
        for ref in refs:
            d = rel_l2_vs_reference(runs[0], ref, profile, lims)
            if d is not None:
                out["vs_reference"][ref["label"]] = d
    else:
        # several run curves (e.g. averaging windows "Kynema-SGF, 600 s"):
        # compare each with the reference of the same suffix, report the worst
        def suffix(label):
            sep = "," if "," in label else " "
            return label.split(sep, 1)[1].strip() if sep in label else None

        refs_by_suffix = {suffix(r["label"]): r for r in refs if suffix(r["label"])}
        worst = {}
        for run in runs:
            ref = refs_by_suffix.get(suffix(run["label"]))
            if ref is None:
                continue
            d = rel_l2_vs_reference(run, ref, profile, lims)
            name = ref["label"].split("," if "," in ref["label"] else " ", 1)[0]
            if d is not None and d > worst.get(name, -1.0):
                worst[name] = d
        out["vs_reference"].update(worst)
    return out


def pct_change(new, old):
    if new is None or old in (None, 0):
        return None
    return 100.0 * (new - old) / abs(old)


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------


def load_records(results: Path, case_ids):
    records = {cid: [] for cid in case_ids}
    if not results.is_dir():
        return records
    for month_dir in sorted(p for p in results.iterdir() if p.is_dir()):
        for path in sorted(month_dir.glob("*.json")):
            rec = json.loads(path.read_text())
            cid = rec.get("case", path.stem)
            if cid in records:
                records[cid].append(rec)
    for cid in records:
        records[cid].sort(key=lambda r: r["month"])
    return records


def _g(v):
    return f"{v:.6g}" if isinstance(v, (int, float)) else "?"


def run_issues(checks, input_diff=None):
    """Reasons a run needs attention, from its record's checks and the
    comparison of its input with the full benchmark input.

    Records collected before a check existed lack its fields and pass it.
    """

    issues = []
    if not checks.get("completed"):
        issues.append("did not finish")
    stop = checks.get("stop") or {}
    if stop.get("reached") is False:
        if stop.get("stop_time"):
            issues.append(f"stopped at t = {_g(stop.get('final_time'))} of {_g(stop['stop_time'])}")
        else:
            issues.append(f"stopped at step {stop.get('final_step')} of {stop.get('max_step')}")
    nonfinite = checks.get("nonfinite") or {}
    if nonfinite.get("count"):
        n = nonfinite["count"]
        issues.append(f"NaN/Inf in the log ({n} line{'s' if n != 1 else ''})")
    zero = checks.get("zero_iterations") or {}
    if zero.get("steps"):
        issues.append(f"NaN suspected: every linear solve reports 0 iterations for {zero['steps']} steps "
                      f"from step {zero['first_step']} (t = {_g(zero.get('first_time'))})")
    for name, s in checks.get("solvers", {}).items():
        if s.get("cap_hits"):
            issues.append(f"{name.replace('_', ' ')} reached its {s.get('iteration_cap')}-iteration cap "
                          f"at {s['cap_hits']} step{'s' if s['cap_hits'] != 1 else ''}")
    inputs = checks.get("inputs") or {}
    if inputs.get("errors"):
        issues.append(f"stopped on an input error: {inputs['errors'][0]}")
    if inputs.get("deprecated"):
        n = len(inputs["deprecated"])
        issues.append(f"{n} deprecated option{'s' if n != 1 else ''} in the input")
    if inputs.get("unused"):
        n = len(inputs["unused"])
        issues.append(f"{n} input option{'s' if n != 1 else ''} not read by the code")
    n = ((input_diff or {}).get("counts") or {}).get("unexpected", 0)
    if n:
        issues.append(f"{n} unexpected difference{'s' if n != 1 else ''} from the full benchmark input")
    return issues


def timestep_note(checks):
    """The variability to note: CFL for a fixed time step, dt for an adaptive one."""

    mode = checks.get("dt_mode")
    if mode is None:  # older record: infer from the time step
        dt = checks.get("dt") or {}
        mode = "fixed" if dt and dt.get("min") == dt.get("max") else "adaptive"
    quantity = "cfl" if mode == "fixed" else "dt"
    stats = checks.get(quantity) or {}
    return {
        "mode": mode,
        "fixed_dt": checks.get("fixed_dt") if mode == "fixed" else None,
        "target_cfl": checks.get("target_cfl") if mode == "adaptive" else None,
        "quantity": quantity,
        "min": stats.get("min"),
        "max": stats.get("max"),
        "mean": stats.get("mean"),
        "cv": stats.get("cv"),
    }


def case_status(latest, comparisons, suite):
    if latest is None:
        return "pending"
    if run_issues(latest["checks"], latest.get("input_diff")):
        return "attention"
    perf = comparisons.get("perf_change_pct")
    curve = comparisons.get("curve_change_max")
    if (perf is not None and abs(perf) > suite["performance_change_flag_pct"]) or (
        curve is not None and curve > suite["curve_change_flag"]
    ):
        return "changed"
    return "ok"


def build_case(case, recs, suite):
    """Per-month comparisons and the case's dashboard summary."""

    months = []
    prev = None
    for rec in recs:
        prev_plots = {p["id"]: p for p in prev["plots"]} if prev else {}
        plots_cmp = {p["id"]: plot_comparisons(p, prev_plots.get(p["id"])) for p in rec["plots"]}
        changes = [c["vs_previous"] for c in plots_cmp.values() if c["vs_previous"] is not None]
        worst = max(plots_cmp.items(), key=lambda kv: kv[1]["vs_previous"] or -1)[0] if changes else None
        perf, pperf = rec["performance"], prev["performance"] if prev else {}
        cmp = {
            "previous_month": prev["month"] if prev else None,
            "perf_change_pct": pct_change(perf.get("s_per_step_mean"), pperf.get("s_per_step_mean")),
            "core_hours_change_pct": pct_change(perf.get("core_hours"), pperf.get("core_hours")),
            "nodes_changed": bool(prev) and perf.get("nodes") != pperf.get("nodes"),
            "curve_change_max": max(changes) if changes else None,
            "curve_change_plot": worst,
            "plots": plots_cmp,
            "metric_change_pct": {
                k: pct_change(v, prev["metrics"].get(k)) for k, v in rec["metrics"].items()
            } if prev else {},
        }
        months.append({"record": rec, "comparison": cmp})
        prev = rec

    latest = months[-1] if months else None
    history = [
        {
            "month": m["record"]["month"],
            "sha": m["record"].get("kynema_sgf_sha"),
            "benchmarks_version": m["record"].get("benchmarks_version"),
            "s_per_step": m["record"]["performance"].get("s_per_step_mean"),
            "core_hours": m["record"]["performance"].get("core_hours"),
            "wall_s": m["record"]["performance"].get("wall_s"),
            "steps": m["record"]["performance"].get("steps"),
            "nodes": m["record"]["performance"].get("nodes"),
            "ranks": m["record"]["performance"].get("ranks"),
            "completed": m["record"]["checks"].get("completed"),
            "cap_hits": sum(s.get("cap_hits", 0) for s in m["record"]["checks"].get("solvers", {}).values()),
            "issues": run_issues(m["record"]["checks"], m["record"].get("input_diff")),
            "timestep": timestep_note(m["record"]["checks"]),
            "metrics": {mm["key"]: m["record"]["metrics"].get(mm["key"]) for mm in case["metrics"]},
            "curve_change_max": m["comparison"]["curve_change_max"],
        }
        for m in months
    ]
    summary = {
        "id": case["id"],
        "title": case["title"],
        "area": case["area"],
        "metrics_def": case["metrics"],
        "history": history,
        "status": case_status(latest["record"] if latest else None,
                              latest["comparison"] if latest else {}, suite),
    }
    if latest:
        summary["latest"] = {
            "month": latest["record"]["month"],
            "sha": latest["record"].get("kynema_sgf_sha"),
            "benchmarks_version": latest["record"].get("benchmarks_version"),
            "note": latest["record"].get("note", ""),
            "comparison": {k: v for k, v in latest["comparison"].items() if k != "plots"},
        }
    return months, summary


def write_static(app, exception):
    if exception is not None or app.builder.format != "html":
        return
    data = app.env.kynema_regression
    out = Path(app.outdir) / "_static" / "regression"
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)
    sgf = _sgf_dir(app)

    summaries = []
    for case in data["suite"]["cases"]:
        visual = None
        if case.get("visual"):
            v = dict(case["visual"])
            for key in ("src", "poster"):
                if v.get(key):
                    src = sgf / v[key]
                    if src.exists():
                        dest = media / f"{case['id']}_{key}{src.suffix}"
                        shutil.copyfile(src, dest)
                        v[key] = f"media/{dest.name}"
                    else:
                        v[key] = None
            visual = v if v.get("src") else None
        info = {k: case.get(k) for k in ("id", "title", "area", "description", "features",
                                          "reference", "website_page", "case_dir", "comparison")}
        info["visual"] = visual
        info["github"] = ("https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/"
                          + case["case_dir"])
        summary = dict(data["summaries"][case["id"]], **info)
        summaries.append(summary)
        detail = {"case": info, "summary": summary, "months": data["months"][case["id"]],
                  "references_note": case.get("reference")}
        (out / f"case_{case['id']}.js").write_text(
            "window.KYNEMA_REGRESSION_CASE = " + json.dumps(detail, separators=(",", ":")) + ";\n")

    suite = {k: v for k, v in data["suite"].items() if k != "cases"}
    suite["demo"] = data["demo"]
    (out / "summary.js").write_text(
        "window.KYNEMA_REGRESSION = " + json.dumps({"suite": suite, "cases": summaries},
                                                  separators=(",", ":")) + ";\n")


CASE_PAGE = """{title}
{underline}

.. raw:: html

   <div id="kr-case" data-case="{id}"></div>
   <script src="../../../_static/regression/summary.js"></script>
   <script src="../../../_static/regression/case_{id}.js"></script>
"""


def generate(app):
    suite = json.loads((_sgf_dir(app) / "regression_tools" / "suite.json").read_text())
    results = _results_dir(app)
    ids = [c["id"] for c in suite["cases"]]
    records = load_records(results, ids)
    months, summaries = {}, {}
    for case in suite["cases"]:
        months[case["id"]], summaries[case["id"]] = build_case(case, records[case["id"]], suite)

    gen = Path(app.srcdir) / GENERATED_DIR
    gen.mkdir(parents=True, exist_ok=True)
    keep = set()
    for case in suite["cases"]:
        path = gen / f"{case['id']}.rst"
        text = CASE_PAGE.format(title=case["title"], underline="=" * len(case["title"]), id=case["id"])
        if not path.exists() or path.read_text() != text:
            path.write_text(text)
        keep.add(path.name)
    for path in gen.glob("*.rst"):
        if path.name not in keep:
            path.unlink()
    toc = ".. toctree::\n   :hidden:\n\n" + "".join(f"   cases/{c['id']}\n" for c in suite["cases"])
    toc_path = gen / "toctree.inc"
    if not toc_path.exists() or toc_path.read_text() != toc:
        toc_path.write_text(toc)

    app.env.kynema_regression = {
        "suite": suite,
        "months": months,
        "summaries": summaries,
        "demo": bool(os.environ.get("KYNEMA_REGRESSION_DEMO")),
    }


def env_merge_info(app, env, docnames, other):  # pragma: no cover - parallel builds
    if not hasattr(env, "kynema_regression"):
        env.kynema_regression = other.kynema_regression


def setup(app):
    static = Path(__file__).resolve().parent / "kynema_regression_static"
    app.connect("builder-inited", generate)
    app.connect("build-finished", write_static)
    app.connect("env-merge-info", env_merge_info)
    app.config.html_static_path.append(str(static))
    app.add_css_file("regression/regression.css")
    app.add_js_file("regression/regression.js")
    return {"version": "0.1", "parallel_read_safe": True, "parallel_write_safe": True}
