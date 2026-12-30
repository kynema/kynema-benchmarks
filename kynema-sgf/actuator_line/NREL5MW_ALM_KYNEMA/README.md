# Actuator line NREL5MW with Kynema-FMB in convectively unstable ABL

This case is the [NREL5MW actuator line case](../NREL5MW_ALM_BD/README.md)
with the turbine modeled by [Kynema-FMB](https://github.com/kynema/kynema-fmb)
instead of OpenFAST: the same domain, mesh, inflow from the
[convective ABL precursor](../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md),
and ROSCO controller settings. The turbine is defined by
[`NREL-5MW-aero.yaml`](input_files/NREL-5MW-aero.yaml) (structure and
aerodynamics) and [`DISCON.IN`](input_files/DISCON.IN) with
[`Cp_Ct_Cq.NREL5MW.txt`](input_files/Cp_Ct_Cq.NREL5MW.txt) (controller).

There are no reference results for this model. Its results are compared with
the OpenFAST case's, which is a code-to-code comparison, not a check against
the same model.

## Benchmark runs and input versions

The input in this folder is kept up to date for the latest Kynema-SGF, and can
be newer than the last benchmark run; changes since that run are listed below.

| Run | Code versions | Inputs | Results |
|---  |---            |---     |---      |
| **Current** (December 2026) | Kynema-SGF v4.4.1, Kynema-FMB 5724f54, ROSCO 2.9.0 | `input_files/NREL5MW_ALM_KYNEMA.inp` as in kynema-benchmarks [#67](https://github.com/Kynema/kynema-benchmarks/pull/67) | [with the OpenFAST case's results](../NREL5MW_ALM_BD/results/README.md#current-run-kynema-sgf-v441-december-2026) |

Input changes since the current run, with no effect on the results:

- **Five options the code does not read removed** (kynema-benchmarks #67,
  after the run). They are `ABL.wf_velocity`, `ABL.wf_vmag` and
  `ABL.wf_theta`, which Kynema-SGF reads only with
  `ABL.inflow_outflow_mode = true`, which this case has never set, the
  archived run included; `ABL.bndry_planes`, read only when writing boundary
  planes; and `ABLForcing.abl_forcing_height`, read only by `ABLForcing`
  where this case uses `BodyForce`. The monthly regression lists them as
  options not read.

The original input, `NREL_ALM_KYNEMA.inp`, which has no documented results, is
at kynema-benchmarks
[f97c5e5](https://github.com/Kynema/kynema-benchmarks/tree/f97c5e54a4b2c71517e382f3c808e4477961596e/kynema-sgf/actuator_line/NREL5MW_ALM_KYNEMA/input_files).
The header of the current input lists what changed from it.

## Inputs

- [`NREL5MW_ALM_KYNEMA.inp`](input_files/NREL5MW_ALM_KYNEMA.inp): the case
  input, 1000 s of turbine time. It differs from the OpenFAST case's input
  only in the turbine block. It sets `num_struct_nodes_tower = 11` (the tower
  has no actuator points), and the ROSCO library path (`ROSCO_LIB`) is filled
  in at run time. Fill in the precursor as for the
  [OpenFAST case](../NREL5MW_ALM_BD/setup/README.md#step-3-fill-in-the-precursor),
  adding `--set Actuator.T0.controller_shared_library_path=<libdiscon.so>`.
- [`NREL-5MW-aero.yaml`](input_files/NREL-5MW-aero.yaml),
  [`DISCON.IN`](input_files/DISCON.IN) and
  [`Cp_Ct_Cq.NREL5MW.txt`](input_files/Cp_Ct_Cq.NREL5MW.txt): the turbine and
  controller files, copied next to the input.

## Monthly regression run

The monthly regression runs `NREL5MW_ALM_KYNEMA.inp` with the same overrides
as the OpenFAST case (500 s and a 1.8 times larger flow step, listed under
`regression_overrides` in [`suite.json`](../../regression_tools/suite.json)),
plus two Kynema-FMB steps per flow step (`Actuator.T0.dt = 0.0155` s, close to
the benchmark's 0.0172 s). It runs in the same chain as the OpenFAST case,
after the convective ABL precursor; see
[the OpenFAST case](../NREL5MW_ALM_BD/README.md#monthly-regression-run) for how
the chain is submitted and how the inputs are filled in from the precursor. It
costs a little less than the OpenFAST case: the benchmark run took 1.54 s per
step on 10 hbw nodes, against 1.62 s.

### Kynema-SGF version: v4.4.1 or later

Kynema-SGF before v4.4.1 never enables the Kynema-FMB controller, so ROSCO is
not loaded: the blades stay at zero pitch, there is no generator torque, the
`GenTq` and `GenPwr` channels are missing, and nothing in the log says so.
[kynema/kynema-sgf#2147](https://github.com/kynema/kynema-sgf/pull/2147), in
v4.4.1, fixed it. Run this case with v4.4.1 or later. (The chain script's
`FMB_KYNEMA_SGF_EXE` can still give this case a different build from the
others.)

Kynema-FMB writes the turbine time series to
`kynema_fmb_T0/turbine_time_series.nc`, with OpenFAST-style channel names.
[`postprocess_nrel5mw_alm.py`](../postprocessing_common/postprocess_nrel5mw_alm.py)
reads it and computes the turbine means and wake profiles over 200–500 s
(`--tavg 300 900` for the full benchmark), as for the OpenFAST case. Kynema-FMB reports generator torque (`GenTq`), not rotor
torque, and has no blade sectional outputs, so those are not compared.

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend>
```
