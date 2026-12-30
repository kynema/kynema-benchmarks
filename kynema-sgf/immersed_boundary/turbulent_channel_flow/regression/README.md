# Monthly regression run (not yet in the suite)

This directory holds a monthly-regression version of the $Re_\tau = 180$
case. The case is not yet in the Kynema-SGF regression suite
(`regression_tools/suite.json`): its immersed-boundary settings will be
updated first, and it will be added then. Run the commands below from the
case directory (`immersed_boundary/turbulent_channel_flow`).

`regression/channel_re180_ib_regression.inp`
is `cases/re180-default/inputs.inp` with `cases/base.inp` written in, because
the regression scripts copy only the input file into the run directory. It
writes no plot files and keeps checkpoints every $10^{-2}$ s, only for
continuing a stopped job. The physics, mesh, spin-up and statistics window are
those of the validation case.

## Running on Kestrel

```bash
export KYNEMA_SGF_EXE=<kynema_sgf from the build>
sbatch --nodes=1 --ntasks=104 --time=48:00:00 --qos=normal --job-name=channel-re180 \
    --export=ALL,INPUT=$PWD/regression/channel_re180_ib_regression.inp,RUN_DIR=<run directory> \
    ../../regression_tools/kestrel/run_case.sbatch
```

The time step shrinks as the flow accelerates from the initial profile (CFL
0.95). The initial perturbation is deterministic, so the rank count does not
change the initial condition. Resubmitting the same command continues a
stopped run from its latest checkpoint.

The sampler outputs take tens of GB in the run directory; only the
postprocessing output is kept.

## Postprocessing

`python/regression_postprocess.py` reads
the sampler output of a run directory with the readers of `analyze.py` and
writes:

- `channel_re180_ib.pdf` and `channel_re180_ib_plots.json`: $u^+$ and the
  streamwise, spanwise and wall-normal RMS velocity against the DNS, and the
  bulk velocity over the statistics window;
- `channel_re180_ib_scalars.csv`: $u_\tau$ from the wall velocity gradient
  (`--utau-source gradU` of `analyze.py`) and the $Re_\tau$ it gives, the bulk
  and centerline $u^+$, the drift of the bulk velocity between the first and
  last quarters of the window (as `drift.py` computes it), and the peak
  streamwise RMS velocity and its $y^+$;
- `channel_re180_ib_profiles.csv`: the folded profiles;
- `channel_re180_ib_slices.png`: the streamwise velocity on the plane nearest
  $y^+ = 10$ above the lower wall and on the center plane, from the last
  sampler output.

Profiles are scaled with $u_\tau$ from the imposed pressure gradient, as
`analyze.py` does by default.

```bash
python python/regression_postprocess.py re180-default <run directory> \
    --out-dir <output directory> --nprocs 16
```

Each worker process holds one sampler output, about 0.5 GB.

