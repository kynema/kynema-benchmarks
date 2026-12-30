#!/usr/bin/env python3
"""Compare a monthly regression input with the full benchmark input it reduces.

The regression inputs are cheaper variants of the benchmark inputs: a coarser
mesh, a shorter run, other output and sampling, paths filled in at run time.
Anything else that differs (physics, numerics, initial and boundary
conditions, model settings) should be deliberate and documented. This script
compares the two key by key and sorts each difference into a category:

  mesh            amr.n_cell, grid sizes, blocking factors, refinement
  time            stop time, max step, fixed time step
  output          plot, checkpoint and statistics output, verbosity, io.*
  postprocessing  incflo.post_processing and the keys of its samplers
  paths           restart and boundary files, OpenFAST models, controller
                  libraries: anything whose value is a path or placeholder
  not_read        set in only one input, and the name appears nowhere in the
                  Kynema-SGF source given with --source (AMReX options such
                  as amr.* and geometry.* are not checked): an option this
                  version ignores (the input still carrying it should drop it)
  renamed         an option under a new name with the same value (or a unit
                  conversion of it), e.g. ABL.reference_temperature ->
                  transport.reference_temperature
  documented      listed in the case's "input_differences" in suite.json,
                  with the reason
  unexpected      everything else

Unexpected differences are the ones to review. Run it for one case or for the
whole suite:

    python compare_inputs.py                     # every case with full_inputs
    python compare_inputs.py --case abl_stable --all-categories

Each case in suite.json names its regression input ("regression_input") and
the full input or inputs it reduces ("full_inputs", in run order: later files,
such as a sampling stage that restarts the spin-up, override earlier ones),
relative to the case directory. Files included with FILE = are read in place.

A case can instead run its benchmark input itself, made cheaper by
command-line overrides ("regression_overrides", option -> value, which the
run scripts pass after the input file). Its regression input is then the
benchmark input, and its full input defaults to the same file, so the
comparison shows exactly the overrides. Each override still needs its reason
in input_differences.

A case can also list "related_inputs": other inputs in the repository that
are close variants of it (another resolution, a run without the turbine, an
older model) and so are covered by its monthly run except where they differ.
Each is compared with the regression input, the input the monthly run
actually exercises, and its differences are reported separately; a variant
run in stages is given as a list of files. The case's input_differences
apply to them too, and "related_differences" (by input, joined with " + " for
stages, then option pattern) documents what is particular to one of them.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SGF_DIR = HERE.parent

MESH = ("amr.n_cell", "amr.max_grid_size*", "amr.blocking_factor*", "amr.max_level",
        "amr.grid_eff", "amr.n_error_buf", "tagging.*", "geometry.prob_lo", "geometry.prob_hi")
TIME = ("time.stop_time", "time.max_step", "time.fixed_dt", "time.init_shrink",
        "time.regrid_interval")
OUTPUT = ("time.plot_*", "time.checkpoint_*", "time.enforce_plot_*", "io.*", "*.output_*",
          "*stats_output_*", "*.verbose", "*verbose", "incflo.post_processing")
PATH_KEYS = ("io.restart_file", "ABL.bndry_file", "*_file", "*_file_name", "*_filename",
             "*.controller_shared_library_path", "*.openfast_input_file", "*_input_file")
# Options read by AMReX rather than Kynema-SGF, so not in its source tree
AMREX_PREFIXES = ("amr.", "geometry.", "amrex.", "particles.", "fab.", "vismf.", "eb2.")
# Unit conversions between old and new option names: (old, new, factor),
# new value = old value * factor.
CONVERSIONS = (
    ("*.rot_speed_rpm", "*.rot_speed_radps", 2 * math.pi / 60),
    ("*.yaw_deg", "*.yaw_rad", math.pi / 180),
)


def parse(path: Path) -> dict:
    """Keys and values of an AMReX input file, with FILE = includes read in."""

    out = {}
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = (s.strip() for s in line.split("=", 1))
        value = " ".join(value.split())
        if key == "FILE":
            out.update(parse(path.parent / value.strip("\"'")))
        else:
            out[key] = value
    return out


def _tokens(value: str) -> list:
    return [t.strip("\"'") for t in value.split()]


def _num(token: str):
    t = token.lower()
    if t in ("true", ".true."):
        return 1.0
    if t in ("false", ".false."):
        return 0.0
    try:
        return float(token)
    except ValueError:
        return None


def same_value(a: str | None, b: str | None, factor: float = 1.0) -> bool:
    if a is None or b is None:
        return a is b
    ta, tb = _tokens(a), _tokens(b)
    if len(ta) != len(tb):
        return False
    for x, y in zip(ta, tb):
        nx, ny = _num(x), _num(y)
        if nx is not None and ny is not None:
            if not math.isclose(nx * factor, ny, rel_tol=1e-6, abs_tol=1e-12):
                return False
        elif x != y:
            return False
    return True


def _match(key: str, patterns) -> bool:
    return any(fnmatch.fnmatchcase(key, p) for p in patterns)


def _looks_like_path(value: str | None) -> bool:
    if not value:
        return False
    v = value.strip("\"'")
    return "/" in v or re.fullmatch(r"[A-Z][A-Z0-9_]+", v) is not None


def postprocessing_prefixes(params: dict) -> set:
    """Labels of the post-processors and their samplers, as key prefixes."""

    prefixes = set()
    for label in _tokens(params.get("incflo.post_processing", "")):
        prefixes.add(label + ".")
        for sub in _tokens(params.get(f"{label}.labels", "")):
            prefixes.add(f"{label}.{sub}.")
    return prefixes


def _last(key: str) -> str:
    return key.rsplit(".", 1)[-1]


def source_names(src: Path) -> set:
    """String literals in a Kynema-SGF source tree: the option names it reads."""

    names = set()
    for path in list(src.rglob("*.cpp")) + list(src.rglob("*.H")) + list(src.rglob("*.h")):
        names.update(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', path.read_text(errors="ignore")))
    return names


def compare(full: dict, reg: dict, documented: dict | None = None, known: set | None = None) -> list:
    """Differences between the full and regression inputs, one dict each."""

    documented = documented or {}
    post = postprocessing_prefixes(full) | postprocessing_prefixes(reg)
    keys = sorted(set(full) | set(reg))
    diffs = {k: {"key": k, "full": full.get(k), "regression": reg.get(k)}
             for k in keys if not same_value(full.get(k), reg.get(k))}

    # renamed options: a key only in the full input and one only in the
    # regression input with the same value, matched by a known conversion or
    # by the last part of the name
    def is_post(k):
        return k == "incflo.post_processing" or any(k.startswith(p) for p in post)

    only_full = [k for k in diffs if k in full and k not in reg and not is_post(k)]
    only_reg = [k for k in diffs if k in reg and k not in full and not is_post(k)]
    for old in only_full:
        for new in only_reg:
            factor = None
            for p_old, p_new, f in CONVERSIONS:
                if (fnmatch.fnmatchcase(old, p_old) and fnmatch.fnmatchcase(new, p_new)
                        and old.rsplit(".", 1)[0] == new.rsplit(".", 1)[0]):
                    factor = f
            if factor is None and _last(old) == _last(new):
                factor = 1.0
            if factor is not None and same_value(full[old], reg[new], factor):
                for k in (old, new):
                    diffs[k]["category"] = "renamed"
                    diffs[k]["note"] = f"{old} -> {new}"
                break

    for k, d in diffs.items():
        if d.get("category"):
            continue
        reason = next((r for p, r in documented.items() if fnmatch.fnmatchcase(k, p)), None)
        one_sided = (k in full) != (k in reg)
        if reason:
            d["category"], d["note"] = "documented", reason
        elif (known is not None and one_sided and _last(k) not in known and not is_post(k)
              and not k.startswith(AMREX_PREFIXES) and not _match(k, MESH)):
            d["category"] = "not_read"
        elif is_post(k):
            d["category"] = "postprocessing"
        elif _match(k, MESH):
            d["category"] = "mesh"
        elif _match(k, TIME):
            d["category"] = "time"
        elif _match(k, PATH_KEYS) or _looks_like_path(d["full"]) or _looks_like_path(d["regression"]):
            d["category"] = "paths"
        elif _match(k, OUTPUT):
            d["category"] = "output"
        else:
            d["category"] = "unexpected"
    return list(diffs.values())


def _stages(entry) -> list:
    return entry if isinstance(entry, list) else [entry]


def _counts(diffs: list) -> dict:
    counts = {}
    for d in diffs:
        counts[d["category"]] = counts.get(d["category"], 0) + 1
    return counts


def compare_case(case: dict, known: set | None = None) -> dict | None:
    """Compare a suite case's inputs; None when it names no full inputs."""

    overrides = case.get("regression_overrides", {})
    full_inputs = case.get("full_inputs") or ([case["regression_input"]] if overrides else None)
    if not full_inputs or not case.get("regression_input"):
        return None
    base = SGF_DIR / case["case_dir"]

    def read(names):
        params = {}
        for name in names:
            params.update(parse(base / name))
        return params

    reg = {**read([case["regression_input"]]), **overrides}
    diffs = compare(read(full_inputs), reg, case.get("input_differences"), known)
    related = []
    for entry in case.get("related_inputs", []):
        names = _stages(entry)
        # the case's own documented differences apply too: they explain how the
        # regression input departs from the inputs it is based on
        documented = {**case.get("input_differences", {}),
                      **case.get("related_differences", {}).get(" + ".join(names), {})}
        rdiffs = compare(read(names), reg, documented, known)
        related.append({"inputs": names, "counts": _counts(rdiffs), "differences": rdiffs})
    return {"regression_input": case["regression_input"], "full_inputs": full_inputs,
            "regression_overrides": overrides,
            "counts": _counts(diffs), "differences": diffs, "related": related}


def _short(v: str | None, n: int = 38) -> str:
    v = "–" if v is None else v
    return v if len(v) <= n else v[: n - 1] + "…"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--case", help="suite case id (default: every case with full_inputs)")
    p.add_argument("--all-categories", action="store_true",
                   help="list every difference, not only renamed, documented and unexpected ones")
    p.add_argument("--source", type=Path,
                   help="Kynema-SGF source tree (its src directory) of the version being tested, to "
                        "find options that version does not read")
    p.add_argument("--json", type=Path, help="also write the comparison to this JSON file")
    args = p.parse_args()

    suite = json.loads((HERE / "suite.json").read_text())
    cases = [c for c in suite["cases"] if not args.case or c["id"] == args.case]
    if not cases:
        raise SystemExit(f"unknown case {args.case}")
    known = source_names(args.source) if args.source else None
    if known is not None and not known:
        raise SystemExit(f"no source files under {args.source}")
    shown = None if args.all_categories else {"unexpected", "documented", "renamed", "not_read"}
    report, n_unexpected = {}, 0
    for case in cases:
        result = compare_case(case, known)
        if result is None:
            print(f"{case['id']}: no full_inputs in suite.json, skipped\n")
            continue
        report[case["id"]] = result
        groups = [(" + ".join(result["full_inputs"]), result)]
        reg_label = result["regression_input"] + (" + regression_overrides" if result["regression_overrides"] else "")
        groups += [(" + ".join(r["inputs"]) + " (related)", r) for r in result["related"]]
        for label, res in groups:
            counts = ", ".join(f"{k} {v}" for k, v in sorted(res["counts"].items()))
            print(f"{case['id']}: {reg_label} vs {label}")
            print(f"  {counts or 'identical'}")
            for d in sorted(res["differences"], key=lambda d: (d["category"] != "unexpected", d["category"], d["key"])):
                if shown and d["category"] not in shown:
                    continue
                note = f"  ({d['note']})" if d.get("note") else ""
                print(f"  {d['category']:<14} {d['key']:<44} {_short(d['full']):<38} -> {_short(d['regression'])}{note}")
                n_unexpected += d["category"] == "unexpected"
            print()
    if args.json:
        args.json.write_text(json.dumps(report, indent=1) + "\n")
    print(f"{n_unexpected} unexpected difference(s)")
    return 1 if n_unexpected else 0


if __name__ == "__main__":
    sys.exit(main())
