#!/usr/bin/env python3
"""Collect one monthly regression run into a record for the website.

Reads the solver logs of a finished run (``kynema_sgf.<job>.log`` and
``run_info.txt``, as written by ``kestrel/run_case.sbatch``) and the outputs
of the case's postprocessing script, and writes

    <results-dir>/<month>/<case>.json

with the run's cost, the universal checks, the case's scalar metrics and
the curves of its comparison plots. The checks are: whether the run finished
and reached its stop time (or max_step), any NaN or Inf in the logs or
ZERO_ITER_STEPS consecutive steps in which every linear solve reports 0
iterations (how a NaN usually shows), the
spread of the CFL number (fixed time step) or of the time step (adaptive),
and, for every linear solve in the log, its iterations, residuals and how
many steps reached the iteration cap; and input-file problems the log
reports (deprecated options, options nothing read, the error a conflicting
input stops on). The record also holds the comparison of the case's regression
input with the full benchmark input it reduces (``compare_inputs.py``); with
``--source`` it also marks options that version of Kynema-SGF does not read.
Commit the new month's files in a pull request; the website builds the
regression dashboard from them.

Example (after running the case and its postprocessing script):

    python collect_results.py --case abl_neutral --month 2027-01 \\
        --run-dir /scratch/$USER/regression/2027-01/abl_neutral \\
        --post-dir /scratch/$USER/regression/2027-01/abl_neutral/postpro
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_inputs  # noqa: E402
DEFAULT_RESULTS = HERE.parent / "regression_results"

STEP_RE = re.compile(r"^Step:\s+(\d+)\s+dt:\s+(\S+)\s+Time:\s+(\S+)\s+to\s+(\S+)")
CFL_RE = re.compile(r"^CFL:\s+(\S+)")
WALL_RE = re.compile(r"WallClockTime in Evolve\(\) for step (\d+):.*Total:\s+(\S+)")
SOLVER_RE = re.compile(r"^\s+([A-Za-z_][A-Za-z0-9_]*)\s+(\d+)\s+(\S+)\s+(\S+)\s*$")
FINALIZED_RE = re.compile(r"^AMReX \(.*\) finalized")
# NaN or Inf printed as a number (not inside a name such as ResNormInf or
# inflow), and the message of a floating-point exception
NONFINITE_RE = re.compile(r"(?<![\w.])[-+]?(nan|inf|infinity)(?![\w(])", re.I)
FPE_RE = re.compile(r"Erroneous arithmetic operation|floating point exception|SIGFPE", re.I)

# A NaN often does not reach the log: the linear solves instead report 0
# iterations (and zero residuals) and the run keeps going, fast. This many
# consecutive steps in which every solve in the table reports 0 iterations
# count as a NaN.
ZERO_ITER_STEPS = 10

# Input-file problems the solver reports: options it reads under an old name
# (a deprecation warning), options nothing read (AMReX lists them at
# finalization), and the error a conflicting input stops on.
DEPRECATED_RE = re.compile(r"deprecat", re.I)
UNUSED_HEADER = "Unused ParmParse Variables:"
UNUSED_RE = re.compile(r"^\s*\[TOP\]::(\S+?)\(nvals")
ERROR_RE = re.compile(r"what\(\):\s*(.+)|^(?:amrex::Abort::\d+::\s*|ERROR:\s*)(.+)")

# MLMG's default iteration cap (MLMGOptions::m_max_iter)
DEFAULT_MAXITER = 200
# Linear solves in the log table: MAC_projection and Nodal_projection read
# mac_proj.* and nodal_proj.*; a diffusion solve <field>_solve,
# <field><n>_solve or <field>_multicomponent_solve reads diffusion.*, then
# <field>_diffusion.* (DiffusionOps.cpp, icns_diffusion.H).
DIFFUSION_SOLVE_RE = re.compile(r"^(.+?)(\d+|_multicomponent)?_solve$")


def to_float(text):
    try:
        v = float(text)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def read_run_info(run_dir: Path) -> dict:
    """Header of the last job in run_info.txt (each job appends a block).

    A block is the job header followed by the build's build_info.txt, which
    has its own "date:" line, so keep the first value of each key.
    """

    path = run_dir / "run_info.txt"
    if not path.exists():
        return {}
    blocks = re.split(r"^(?=job:)", path.read_text(), flags=re.M)
    info = {}
    for line in blocks[-1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info.setdefault(key.strip(), value.strip())
    return info


def read_params(run_dir: Path, info: dict) -> dict:
    """The run's input parameters: its input file, then the command-line
    overrides recorded in run_info.txt (run_case.sbatch copies the input
    into the run directory, where PRE_RUN may have edited it)."""

    params = {}
    name = Path(info.get("input", "")).name
    inputs = [run_dir / name] if name and (run_dir / name).exists() else sorted(run_dir.glob("*.inp"))
    for inp in inputs:
        for line in inp.read_text(errors="replace").splitlines():
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                key, value = line.split("=", 1)
                params[key.strip()] = value.strip()
    key = None
    for item in info.get("overrides", "").split():
        if "=" in item:
            key, value = item.split("=", 1)
            params[key] = value
        elif key is not None:  # further values of a list, e.g. amr.n_cell=256 128 256
            params[key] += " " + item
    return params


def param_float(params, key, default):
    v = to_float(params.get(key, "").split()[0]) if params.get(key) else None
    return default if v is None else v


def solver_prefixes(name: str) -> list:
    """Input prefixes of a solve in the log table, later ones overriding."""

    if name == "MAC_projection":
        return ["mac_proj"]
    if name == "Nodal_projection":
        return ["nodal_proj"]
    m = DIFFUSION_SOLVE_RE.match(name)
    if m:
        return ["diffusion", f"{m.group(1)}_diffusion"]
    return []


def solver_cap(name: str, params: dict):
    """(iteration cap, fixed_iters) of a solve from its MLMG options."""

    cap, fixed = DEFAULT_MAXITER, False
    for prefix in solver_prefixes(name):
        if f"{prefix}.maxiter" in params:
            cap = int(param_float(params, f"{prefix}.maxiter", cap))
        if f"{prefix}.do_fixed_iters" in params:
            fixed = params[f"{prefix}.do_fixed_iters"].lower() in ("1", "true")
    return cap, fixed


def parse_logs(run_dir: Path) -> dict:
    logs = sorted(run_dir.glob("kynema_sgf.*.log"), key=os.path.getmtime)
    if not logs:
        raise SystemExit(f"no kynema_sgf.*.log in {run_dir}")
    steps = {}  # step -> record; a restarted job overwrites the steps it repeats
    finalized = False
    nonfinite = {"count": 0, "first": None}
    deprecated, unused, errors = [], set(), []
    for log in logs:
        cur = None
        finalized = False
        in_unused = False
        with open(log, errors="replace") as f:
            for lineno, line in enumerate(f, 1):
                if line.startswith(UNUSED_HEADER):
                    in_unused = True
                    continue
                if in_unused:
                    m = UNUSED_RE.match(line)
                    if m:
                        unused.add(m.group(1))
                        continue
                    in_unused = False
                if DEPRECATED_RE.search(line):
                    text = line.strip()[:240]
                    if text not in deprecated:
                        deprecated.append(text)
                m = ERROR_RE.search(line)
                if m:
                    text = (m.group(1) or m.group(2)).strip()[:240]
                    if text not in errors:
                        errors.append(text)
                if NONFINITE_RE.search(line) or FPE_RE.search(line):
                    nonfinite["count"] += 1
                    if nonfinite["first"] is None:
                        nonfinite["first"] = f"{log.name}:{lineno}: {line.strip()[:160]}"
                m = STEP_RE.match(line)
                if m:
                    cur = {"dt": to_float(m.group(2)), "t": to_float(m.group(4)), "solvers": {}}
                    steps[int(m.group(1))] = cur
                    continue
                if cur is None:
                    continue
                m = CFL_RE.match(line)
                if m:
                    cur["cfl"] = to_float(m.group(1))
                    continue
                m = SOLVER_RE.match(line)
                if m:
                    cur["solvers"][m.group(1)] = (int(m.group(2)), to_float(m.group(3)), to_float(m.group(4)))
                    continue
                m = WALL_RE.search(line)
                if m:
                    cur["wall"] = to_float(m.group(2))
                    continue
                if FINALIZED_RE.match(line):
                    finalized = True
    return {"logs": [p.name for p in logs], "steps": steps, "finalized": finalized,
            "nonfinite": nonfinite,
            "inputs": {"deprecated": deprecated, "unused": sorted(unused), "errors": errors}}


def summarize(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {
        "min": min(values),
        "max": max(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        # spread relative to the mean, for the variability check
        "cv": statistics.pstdev(values) / abs(statistics.fmean(values))
        if statistics.fmean(values) else None,
    }


def zero_iteration_runs(steps: dict) -> dict:
    """Stretches of at least ZERO_ITER_STEPS consecutive steps in which every
    linear solve reports 0 iterations: the silent form of a NaN."""

    stretches, start, prev, length = [], None, None, 0

    def close():
        if length >= ZERO_ITER_STEPS:
            stretches.append((start, length))

    for n in sorted(steps):
        its = [v[0] for v in steps[n]["solvers"].values()]
        zero = bool(its) and all(i == 0 for i in its)
        if zero and length and n == prev + 1:
            length += 1
        else:
            close()
            start, length = n, 1 if zero else 0
        prev = n
    close()
    return {
        "threshold": ZERO_ITER_STEPS,
        "stretches": len(stretches),
        "steps": sum(n for _, n in stretches),
        "first_step": stretches[0][0] if stretches else None,
        "first_time": steps[stretches[0][0]]["t"] if stretches else None,
    }


def stop_check(parsed: dict, params: dict) -> dict:
    """Did the run reach time.stop_time or time.max_step, whichever is set
    and comes first?"""

    stop_time = param_float(params, "time.stop_time", -1.0)
    max_step = int(param_float(params, "time.max_step", -1))
    final_step = max(parsed["steps"]) if parsed["steps"] else None
    final_time = parsed["steps"][final_step]["t"] if final_step is not None else None
    reached = None
    if stop_time > 0 or max_step > 0:
        by_time = stop_time > 0 and final_time is not None and final_time >= stop_time * (1 - 1e-9) - 1e-12
        by_step = max_step > 0 and final_step is not None and final_step >= max_step
        reached = bool(by_time or by_step)
    return {
        "stop_time": stop_time if stop_time > 0 else None,
        "max_step": max_step if max_step > 0 else None,
        "final_step": final_step,
        "final_time": final_time,
        "reached": reached,
    }


def checks_and_performance(parsed: dict, params: dict, info: dict, cores_per_node: int) -> tuple:
    steps = [parsed["steps"][k] for k in sorted(parsed["steps"])]
    walls = [s.get("wall") for s in steps if s.get("wall") is not None]
    nodes = int(info["nodes"]) if info.get("nodes", "").isdigit() else None
    ranks = int(info["ranks"]) if info.get("ranks", "").isdigit() else None
    wall_s = sum(walls)
    perf = {
        "steps": len(walls),
        "wall_s": wall_s,
        "s_per_step_mean": statistics.fmean(walls) if walls else None,
        "s_per_step_median": statistics.median(walls) if walls else None,
        "nodes": nodes,
        "ranks": ranks,
        "core_hours": wall_s * nodes * cores_per_node / 3600.0 if nodes else None,
    }

    solvers = {}
    for name in sorted({n for s in steps for n in s["solvers"]}):
        rows = [s["solvers"][name] for s in steps if name in s["solvers"]]
        iters = [r[0] for r in rows]
        rel = [r[2] / r[1] for r in rows if r[1] and r[2] is not None and r[1] > 0]
        entry = {
            "iters_mean": statistics.fmean(iters),
            "iters_max": max(iters),
            "final_residual_max": max((r[2] for r in rows if r[2] is not None), default=None),
            "relative_residual_max": max(rel) if rel else None,
        }
        cap, fixed = solver_cap(name, params)
        entry["iteration_cap"] = cap
        if fixed:
            entry["fixed_iters"] = True  # always runs to the cap; not a convergence failure
        else:
            entry["cap_hits"] = sum(1 for i in iters if i >= cap)
        solvers[name] = entry

    last = steps[-1] if steps else {}
    fixed_dt = param_float(params, "time.fixed_dt", -1.0)
    # steps with a non-finite dt or CFL are counted by the NaN check
    checks = {
        "completed": parsed["finalized"],
        "final_time": last.get("t"),
        "stop": stop_check(parsed, params),
        "nonfinite": parsed["nonfinite"],
        "zero_iterations": zero_iteration_runs(parsed["steps"]),
        "inputs": parsed["inputs"],
        "dt_mode": "fixed" if fixed_dt > 0 else "adaptive",
        "fixed_dt": fixed_dt if fixed_dt > 0 else None,
        "target_cfl": param_float(params, "time.cfl", 0.5) if fixed_dt <= 0 else None,
        "dt": summarize([s.get("dt") for s in steps]),
        "cfl": summarize([s.get("cfl") for s in steps]),
        "solvers": solvers,
        "logs": parsed["logs"],
    }
    return perf, checks


def read_metrics(post_dir: Path, case: dict) -> dict:
    metrics = {}
    for name in case.get("scalars_csv", []):
        path = post_dir / name
        if not path.exists():
            print(f"WARNING: {path} not found")
            continue
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                v = to_float(row.get("value", ""))
                if v is not None:
                    metrics[row["quantity"]] = v
    report = case.get("turbine_report_csv")
    if report:
        path = post_dir / report
        if path.exists():
            with open(path, newline="") as f:
                for row in csv.DictReader(f):
                    for col, suffix in [("run", "mean"), ("reference", "reference"), ("difference_pct", "diff_pct")]:
                        v = to_float(row.get(col, ""))
                        if v is not None:
                            metrics[f"{row['quantity']}_{suffix}"] = v
        else:
            print(f"WARNING: {path} not found")
    return metrics


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--case", required=True, help="case id from suite.json")
    p.add_argument("--month", required=True, help="YYYY-MM of the release the run belongs to")
    p.add_argument("--run-dir", required=True, help="run directory with the logs and run_info.txt")
    p.add_argument("--post-dir", required=True, help="output directory of the case's postprocessing script")
    p.add_argument("--results-dir", default=str(DEFAULT_RESULTS), help="where the monthly records go")
    p.add_argument("--note", default="", help="free-text note shown with this month's results")
    p.add_argument("--benchmarks-version", default=None,
                   help="kynema-benchmarks commit of the run's inputs, if run_info.txt does not record it")
    p.add_argument("--source", type=Path,
                   help="src directory of the Kynema-SGF source the run was built from, for "
                        "the input comparison (see compare_inputs.py)")
    args = p.parse_args()

    if not re.fullmatch(r"\d{4}-\d{2}", args.month):
        raise SystemExit("--month must look like 2027-01")
    suite = json.loads((HERE / "suite.json").read_text())
    cases = {c["id"]: c for c in suite["cases"]}
    if args.case not in cases:
        raise SystemExit(f"unknown case {args.case}; known: {', '.join(cases)}")
    case = cases[args.case]
    run_dir, post_dir = Path(args.run_dir), Path(args.post_dir)

    info = read_run_info(run_dir)
    benchmarks_version = args.benchmarks_version or info.get("benchmarks")
    if benchmarks_version in (None, "", "unknown"):
        benchmarks_version = None
        print("WARNING: the kynema-benchmarks commit of the inputs is not recorded; "
              "give it with --benchmarks-version")
    parsed = parse_logs(run_dir)
    perf, checks = checks_and_performance(parsed, read_params(run_dir, info), info, suite["cores_per_node"])

    plots_path = post_dir / case["plots_json"]
    plots = json.loads(plots_path.read_text())["plots"] if plots_path.exists() else []
    if not plots:
        print(f"WARNING: no plots in {plots_path}")

    record = {
        "case": args.case,
        "month": args.month,
        "collected": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_date": info.get("date"),
        "kynema_sgf_sha": info.get("kynema-sgf SHA"),
        "benchmarks_version": benchmarks_version,
        "build": info.get("build"),
        "job": info.get("job"),
        "qos": info.get("qos"),
        "note": args.note,
        "performance": perf,
        "checks": checks,
        "metrics": read_metrics(post_dir, case),
        "plots": plots,
    }
    known = compare_inputs.source_names(args.source) if args.source else None
    diff = compare_inputs.compare_case(case, known)
    if diff is not None:
        routine = {"mesh", "time", "output", "postprocessing", "paths"}
        record["input_diff"] = {
            "regression_input": diff["regression_input"],
            "full_inputs": diff["full_inputs"],
            "source_checked": known is not None,
            "counts": diff["counts"],
            "differences": [d for d in diff["differences"] if d["category"] not in routine],
            "related": [{"inputs": r["inputs"], "counts": r["counts"],
                         "differences": [d for d in r["differences"] if d["category"] not in routine]}
                        for r in diff["related"]],
        }
    out = Path(args.results_dir) / args.month / f"{args.case}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, separators=(",", ":")) + "\n")
    s = perf["s_per_step_mean"]
    print(f"{args.case} {args.month}: {perf['steps']} steps, "
          f"{s:.3g} s/step" if s else f"{args.case} {args.month}: no timed steps", end="")
    print(f", completed={checks['completed']}, reached stop={checks['stop']['reached']}, "
          f"NaN/Inf lines={checks['nonfinite']['count']}, "
          f"all-zero-iteration steps={checks['zero_iterations']['steps']}, "
          f"input issues={sum(len(v) for v in checks['inputs'].values())}, "
          f"cap hits={sum(v.get('cap_hits', 0) for v in checks['solvers'].values())}, "
          f"{len(record['metrics'])} metrics, {len(plots)} plots -> {out}")


if __name__ == "__main__":
    main()
