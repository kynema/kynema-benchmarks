#!/usr/bin/env python3
"""Check the benchmark inputs the monthly suite does not cover.

The monthly runs check their own inputs (collect_results.py), and
compare_inputs.py compares the full benchmark inputs and their close variants
with them. The inputs left, listed in input_checks.json (verification and
validation cases, other channel variants), are checked here: each is run for
one time step with the month's build, and its log is read for

- the error a run stops on (a conflict between options, a missing file),
- the deprecation warnings Kynema-SGF prints for old option names,
- the options AMReX lists as unused at the end of the run.

One step, not incflo.dry_run: a dry run skips the projections, so options read
only there (nodal_proj.*) would be listed as unused.

Each check runs in its own work directory, a copy of the case directory made
of links (cp -rs), so files the input names relative to where it runs are
found and nothing is written into the benchmark directory. Run it inside a job
allocation (kestrel/check_inputs.sbatch); the checks run one after another.

    python check_inputs.py --exe <env>/kynema_sgf --work-dir <dir> \\
        [--month 2027-01] [--only <id> ...] [--launcher "srun -n {n} --distribution=block:block --cpu-bind=rank_ldom --kill-on-bad-exit=1"]

It writes input_checks.json in the work directory (and, with --month, in the
results directory beside the monthly records), prints a summary, and exits
with status 1 if any check found a problem.
"""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SGF_DIR = HERE.parent
sys.path.insert(0, str(HERE))
from collect_results import ERROR_RE, parse_logs  # noqa: E402

DEFAULT_RESULTS = SGF_DIR / "regression_results"
# options the checker sets: read by every run, so they never show as unused
ONE_STEP = ["time.max_step=1", "time.plot_interval=-1", "time.checkpoint_interval=-1"]
# a rank that throws at startup (an OpenFAST model it cannot read, say) can
# leave the others waiting: stop the run this long after its log shows an error
ERROR_GRACE = 30


def run_until_done(cmd, run_dir, log_path, timeout):
    """Run cmd; return its exit status, "timeout" or "stopped after an error"."""

    start = time.time()
    error_seen = None
    with open(log_path, "w") as log:
        proc = subprocess.Popen(cmd, cwd=run_dir, stdout=log, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            time.sleep(2)
            now = time.time()
            if error_seen is None:
                with open(log_path, errors="replace") as f:
                    if any(ERROR_RE.search(line) for line in f):
                        error_seen = now
            late = now - start > timeout
            if late or (error_seen is not None and now - error_seen > ERROR_GRACE):
                proc.terminate()
                try:
                    proc.wait(30)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                return "timeout" if late else "stopped after an error"
    return proc.returncode


def suite_inputs() -> set:
    """Inputs the monthly suite runs or compares, relative to kynema-sgf/."""

    suite = json.loads((HERE / "suite.json").read_text())
    covered = set()
    for case in suite["cases"]:
        names = [case.get("regression_input")] + case.get("full_inputs", [])
        for entry in case.get("related_inputs", []):
            names += entry if isinstance(entry, list) else [entry]
        for name in filter(None, names):
            covered.add(os.path.normpath(f"{case['case_dir']}/{name}"))
    return covered


def prepare(check: dict, work: Path) -> tuple:
    """Make the linked copy of the case directory; return (cwd, input name)."""

    mirror = check.get("mirror") or os.path.dirname(check["inputs"][0])
    cwd = check.get("cwd") or mirror
    if os.path.commonpath([mirror, cwd]) != os.path.normpath(mirror):
        raise SystemExit(f"{check['id']}: cwd {cwd} is not inside {mirror}")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    tree = work / "tree"
    subprocess.run(["cp", "-rs", str((SGF_DIR / mirror).resolve()), str(tree)], check=True)
    run_dir = tree / os.path.relpath(cwd, mirror)
    run_dir.mkdir(parents=True, exist_ok=True)
    inputs = [tree / os.path.relpath(name, mirror) for name in check["inputs"]]
    if len(inputs) == 1:
        return run_dir, os.path.relpath(inputs[0], run_dir)
    (run_dir / "check_inputs.inp").write_text(
        "".join(f"FILE = {os.path.relpath(p, run_dir)}\n" for p in inputs))
    return run_dir, "check_inputs.inp"


def run_check(check: dict, args) -> dict:
    run_dir, input_name = prepare(check, args.work_dir / check["id"])
    n = check.get("nprocs", 8)
    cmd = shlex.split(args.launcher.format(n=n)) + [str(args.exe), input_name] + ONE_STEP
    cmd += check.get("args", [])
    start = time.time()
    rc = run_until_done(cmd, run_dir, run_dir / "kynema_sgf.check.log", args.timeout)
    parsed = parse_logs(run_dir)
    found = parsed["inputs"]
    # options a case sets on purpose for its own postprocessing, not for the solver
    expected = set(check.get("expected_unused", []))
    found["expected_unused"] = [o for o in found["unused"] if o in expected]
    found["unused"] = [o for o in found["unused"] if o not in expected]
    if rc != 0 or not parsed["finalized"] or found["errors"]:
        status = "error"
    elif found["deprecated"] or found["unused"]:
        status = "issues"
    else:
        status = "ok"
    # messages that end in ":" carry their reason on the next line (OpenFAST's do)
    lines = (run_dir / "kynema_sgf.check.log").read_text(errors="replace").splitlines()
    for i, err in enumerate(found["errors"]):
        if err.endswith(":"):
            at = next((j for j, line in enumerate(lines) if err in line), None)
            nxt = next((line.strip() for line in lines[at + 1:] if line.strip()), "") if at is not None else ""
            found["errors"][i] = f"{err} {nxt[:240]}".strip()
    if status == "error" and not found["errors"]:
        found["errors"] = [f"stopped before finishing (exit status {rc}); see the log"]
    return {"id": check["id"], "inputs": check["inputs"], "nprocs": n, "status": status,
            "exit_status": rc, "steps": len(parsed["steps"]), "seconds": round(time.time() - start, 1),
            "log": str(run_dir / "kynema_sgf.check.log"), **found}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--exe", type=Path, required=True, help="kynema_sgf executable")
    p.add_argument("--work-dir", type=Path, required=True, help="where the checks run")
    p.add_argument("--month", help="YYYY-MM: also write the report beside that month's records")
    p.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    p.add_argument("--only", nargs="+", help="check ids to run (default: all)")
    p.add_argument("--launcher", default="srun -n {n} --distribution=block:block --cpu-bind=rank_ldom --kill-on-bad-exit=1", help="MPI launcher; {n} is the rank count")
    p.add_argument("--timeout", type=float, default=1200, help="seconds allowed for one check")
    args = p.parse_args()
    args.exe = args.exe.resolve()

    checks = json.loads((HERE / "input_checks.json").read_text())["checks"]
    covered = suite_inputs()
    for check in checks:
        both = covered.intersection(os.path.normpath(n) for n in check["inputs"])
        if both:
            raise SystemExit(f"{check['id']}: {', '.join(sorted(both))} is covered by the monthly suite")
    if args.only:
        unknown = set(args.only) - {c["id"] for c in checks}
        if unknown:
            raise SystemExit(f"unknown check(s): {', '.join(sorted(unknown))}")
        checks = [c for c in checks if c["id"] in args.only]

    results = []
    report = {"executable": str(args.exe), "month": args.month, "checks": results}
    for check in checks:
        r = run_check(check, args)
        results.append(r)
        # written after each check, so a job that runs out of time keeps what it found
        (args.work_dir / "input_checks.json").write_text(json.dumps(report, indent=2) + "\n")
        detail = "; ".join(r["errors"][:1] + [f"{len(r['deprecated'])} deprecated"] * bool(r["deprecated"])
                           + [f"unused: {', '.join(r['unused'])}"] * bool(r["unused"]))
        print(f"{r['id']:<36} {r['status']:<7} {r['seconds']:>6.0f} s  {detail}", flush=True)

    text = json.dumps(report, indent=2) + "\n"
    (args.work_dir / "input_checks.json").write_text(text)
    if args.month:
        out = args.results_dir / args.month
        out.mkdir(parents=True, exist_ok=True)
        (out / "input_checks.json").write_text(text)
    bad = [r for r in results if r["status"] != "ok"]
    print(f"\n{len(results) - len(bad)} of {len(results)} inputs clean")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
