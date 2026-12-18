# Regression tools

Scripts for the monthly large-scale Kynema-SGF regression runs.

## Building Kynema-SGF on Kestrel

[`kestrel/build_kynema_sgf.sh`](kestrel/build_kynema_sgf.sh) builds Kynema-SGF
for Kestrel CPU nodes with
[kynema-manager](https://github.com/kynema/kynema-manager). It enables MPI,
NetCDF, Hypre, OpenFAST (5.0.0, with ROSCO) and Kynema-FMB, which covers the
features used by the benchmark cases. It needs an existing kynema-manager clone
(default `/scratch/$USER/kynema-manager`).

```bash
sbatch kestrel/build_kynema_sgf.sh
```

Settings are passed as environment variables (see the top of the script). The
most useful are `KYNEMA_SGF_REF`, the branch, tag or commit to build (default
`main`), and `BUILD_NAME`, which names the Spack environment
`env_kynema-sgf-<BUILD_NAME>` (default `regression-<date>`). For example:

```bash
KYNEMA_SGF_REF=v4.1.0 BUILD_NAME=v4.1.0 sbatch --export=ALL kestrel/build_kynema_sgf.sh
```

To check that the specs concretize before submitting, run it on a login node
with `CONCRETIZE_ONLY=1`; a later build reuses that environment.

Kynema-SGF is built from a clone inside the environment, checked out at the
requested ref. When the build finishes, the environment holds

- `kynema_sgf`: a link to the executable (use it as `KYNEMA_SGF_EXE` in the job
  scripts of the cases), and
- `build_info.txt`: the Kynema-SGF and kynema-manager commits and the concrete
  specs of Kynema-SGF, Kynema-FMB, OpenFAST and ROSCO.

Kynema-FMB, OpenFAST and the other dependencies are not pinned to commits:
`build_info.txt` records what was built.

## Running a case on Kestrel

[`kestrel/run_case.sbatch`](kestrel/run_case.sbatch) runs one input file in a
run directory. The node count, rank count, wall time and QOS are given when
submitting; each case's README gives them. It records the job, the executable
and the build's `build_info.txt` in `run_info.txt`, and when the run directory
already holds checkpoints it restarts from the latest one, so resubmitting
continues a run that was stopped (for example on standby).
