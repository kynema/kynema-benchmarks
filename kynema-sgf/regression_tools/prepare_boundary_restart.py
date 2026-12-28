#!/usr/bin/env python3
"""Fill a turbine input file from the precursor run it restarts from.

A turbine case that restarts from an ABL precursor needs inputs that come
from that precursor's output: the checkpoint to restart from, the boundary
plane files, the mean driving force, the wall-function reference values and
the mean temperature profile.  The benchmark setup notebooks computed these
with amr-wind-frontend's ``boundaryplane_restart``.  This script does the same
from a precursor run directory, so a monthly regression chain can rerun the
precursor and the turbine cases without editing inputs by hand:

* ``io.restart_file``: the precursor checkpoint written at ``--restart-time``
* ``ABL.bndry_file``: the precursor's boundary plane directory
* ``BodyForce.magnitude``: ``abl_forcing_x/y`` averaged over ``--tavg``
* ``ABL.wf_velocity``, ``ABL.wf_vmag``, ``ABL.wf_theta``: mean ``u``, ``v``,
  ``hvelmag`` and ``theta`` at the lowest cell, averaged over ``--tavg``; only
  when the input sets ``ABL.inflow_outflow_mode = true``, the only case in
  which Kynema-SGF reads them (otherwise the wall function uses plane averages)
* the ``ABLMeanBoussinesq`` temperature profile file: mean ``theta`` profile
  averaged over ``--tavg``

The time averages use the trapezoid rule on the samples inside the window,
the same as ``postproamrwindabl.timeaverage``.  Extra ``--set KEY=VALUE``
options set any other input, e.g. the controller library path.

The input file is edited in place; each change is printed and appended to
``prepare_boundary_restart.log`` next to it.

Requires numpy and netCDF4.
"""

import argparse
import datetime
import glob
import os
import re
import sys

import numpy as np

try:
    import netCDF4
except ImportError:
    sys.exit("prepare_boundary_restart.py needs the netCDF4 python package")


def timeaverage(t, dat, t1, t2):
    """Trapezoid time average over [t1, t2] (same as postproamrwindabl)."""
    mask = (t >= t1) & (t <= t2)
    tf = t[mask]
    df = dat[mask, ...]
    if len(tf) < 2:
        raise ValueError(f"fewer than two samples in [{t1}, {t2}]")
    dt = np.diff(tf)
    mid = 0.5 * (df[1:, ...] + df[:-1, ...])
    if mid.ndim == 1:
        total = np.sum(dt * mid)
    else:
        total = np.sum(dt[:, None] * mid, axis=0)
    return total / (tf[-1] - tf[0])


def find_stats_file(precursor_dir, t1, t2):
    """Return the ABL statistics file in precursor_dir that covers [t1, t2]."""
    candidates = sorted(
        glob.glob(os.path.join(precursor_dir, "post_processing", "abl_statistics*.nc"))
    )
    for fname in candidates:
        with netCDF4.Dataset(fname) as ds:
            t = np.asarray(ds["time"][:])
        if len(t) and t[0] <= t1 and t[-1] >= t2:
            return fname
    raise FileNotFoundError(
        f"no abl_statistics*.nc in {precursor_dir}/post_processing covers "
        f"t = {t1} to {t2} (found: {candidates})"
    )


def find_checkpoint(precursor_dir, restart_time, tol=1.0e-6):
    """Return the checkpoint directory whose header time is restart_time."""
    found = []
    for chk in sorted(glob.glob(os.path.join(precursor_dir, "chk[0-9]*"))):
        header = os.path.join(chk, "Header")
        if not os.path.isfile(header):
            continue
        with open(header) as f:
            lines = f.readlines()
        # Header lines: version, number of levels, step, time, dt, ...
        time = float(lines[3])
        found.append((chk, time))
        if abs(time - restart_time) <= tol * max(1.0, abs(restart_time)):
            return os.path.abspath(chk)
    raise FileNotFoundError(
        f"no checkpoint in {precursor_dir} at t = {restart_time}; found "
        + ", ".join(f"{os.path.basename(c)} (t={t:g})" for c, t in found)
    )


def fmt(x):
    return repr(float(x))


def set_input(lines, key, value):
    """Set key = value in the input lines, keeping any trailing comment."""
    pattern = re.compile(r"^(\s*)" + re.escape(key) + r"(\s*=\s*)([^#]*?)(\s*#.*)?$")
    for i, line in enumerate(lines):
        m = pattern.match(line.rstrip("\n"))
        if m:
            old = m.group(3).strip()
            comment = m.group(4) or ""
            lines[i] = f"{m.group(1)}{key}{m.group(2)}{value}{comment}\n"
            return old
    lines.append(f"{key:<40} = {value}\n")
    return None


def get_input(lines, key):
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=\s*([^#]*)")
    for line in lines:
        m = pattern.match(line)
        if m:
            return m.group(1).strip()
    return None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("input", help="turbine input file to edit in place")
    parser.add_argument("--precursor-dir", required=True, help="precursor run directory")
    parser.add_argument(
        "--tavg", nargs=2, type=float, default=[15000.0, 16000.0],
        metavar=("T1", "T2"), help="averaging window [s] (default: 15000 16000)",
    )
    parser.add_argument(
        "--restart-time", type=float, default=None,
        help="time of the checkpoint to restart from [s] (default: T1)",
    )
    parser.add_argument("--stats-file", default=None, help="ABL statistics file (default: search)")
    parser.add_argument(
        "--set", action="append", default=[], metavar="KEY=VALUE",
        help="set any other input (repeatable)",
    )
    args = parser.parse_args()

    t1, t2 = args.tavg
    restart_time = t1 if args.restart_time is None else args.restart_time
    precursor_dir = os.path.abspath(args.precursor_dir)
    input_file = os.path.abspath(args.input)
    input_dir = os.path.dirname(input_file)

    stats_file = args.stats_file or find_stats_file(precursor_dir, t1, t2)
    chk = find_checkpoint(precursor_dir, restart_time)
    bndry = os.path.join(precursor_dir, "bndry_file")
    if not os.path.isdir(bndry):
        sys.exit(f"boundary plane directory {bndry} not found")

    with netCDF4.Dataset(stats_file) as ds:
        t = np.asarray(ds["time"][:])
        fx = timeaverage(t, np.asarray(ds["abl_forcing_x"][:]), t1, t2)
        fy = timeaverage(t, np.asarray(ds["abl_forcing_y"][:]), t1, t2)
        mp = ds["mean_profiles"]
        zname = "hmapped" if "hmapped" in mp.variables else "h"
        z = np.asarray(mp[zname][:])
        prof = {
            v: timeaverage(t, np.asarray(mp[v][:, :]), t1, t2)
            for v in ("u", "v", "theta", "hvelmag")
        }

    with open(input_file) as f:
        lines = f.readlines()

    theta_name = get_input(lines, "ABLMeanBoussinesq.temperature_profile_filename") or "avg_theta.dat"
    theta_file = os.path.join(input_dir, theta_name)
    with open(theta_file, "w") as f:
        f.write("%i \n" % len(z))
        for zi, th in zip(z, prof["theta"]):
            f.write("%12.8e %12.8e \n" % (zi, th))

    changes = [
        ("io.restart_file", chk),
        ("ABL.bndry_file", bndry),
        ("BodyForce.magnitude", f"{fmt(fx)} {fmt(fy)} 0.0"),
        ("ABLMeanBoussinesq.read_temperature_profile", "true"),
        ("ABLMeanBoussinesq.temperature_profile_filename", theta_name),
    ]
    inflow_outflow = (get_input(lines, "ABL.inflow_outflow_mode") or "").lower() in ("true", "1")
    if inflow_outflow:
        changes += [
            ("ABL.wf_velocity", f"{fmt(prof['u'][0])} {fmt(prof['v'][0])}"),
            ("ABL.wf_vmag", fmt(prof["hvelmag"][0])),
            ("ABL.wf_theta", fmt(prof["theta"][0])),
        ]
    for kv in args.set:
        key, sep, value = kv.partition("=")
        if not sep:
            sys.exit(f"--set needs KEY=VALUE, got {kv!r}")
        changes.append((key.strip(), value.strip()))

    log = [
        f"# {datetime.datetime.now().isoformat(timespec='seconds')} prepare_boundary_restart.py",
        f"#   precursor:  {precursor_dir}",
        f"#   statistics: {stats_file}",
        f"#   averaging:  {t1:g} to {t2:g} s; restart at {restart_time:g} s",
        f"#   wrote {theta_file} ({len(z)} heights)",
    ]
    for key, value in changes:
        old = set_input(lines, key, value)
        log.append(f"{key} = {value}    (was: {old})")

    with open(input_file, "w") as f:
        f.writelines(lines)
    with open(os.path.join(input_dir, "prepare_boundary_restart.log"), "a") as f:
        f.write("\n".join(log) + "\n")
    print("\n".join(log))


if __name__ == "__main__":
    main()
