# Actuator line NREL5MW with Kynema-FMB in convectively unstable ABL

This case is the [NREL5MW actuator line case](../NREL5MW_ALM_BD/README.md)
with the turbine modeled by [Kynema-FMB](https://github.com/kynema/kynema-fmb)
instead of OpenFAST: the same domain, mesh, inflow from the
[convective ABL precursor](../../atmospheric_boundary_layer/convective_abl_nrel5mw/README.md),
and ROSCO controller settings. The turbine is defined by
[`NREL-5MW-aero.yaml`](input_files/NREL-5MW-aero.yaml) (structure and
aerodynamics) and [`DISCON.IN`](input_files/DISCON.IN) with
[`Cp_Ct_Cq.NREL5MW.txt`](input_files/Cp_Ct_Cq.NREL5MW.txt) (controller).

There are no reference results for this case yet. Its results are compared
with the OpenFAST case's results, which is a code-to-code comparison, not a
check against the same model. A full-length (1000 s) run of this case with
Kynema-SGF v4.4.1 is documented with the
[OpenFAST case's results](../NREL5MW_ALM_BD/results/README.md#kynema-sgf-v441-full-length-runs-december-2026).

## Inputs

- [`NREL_ALM_KYNEMA.inp`](input_files/NREL_ALM_KYNEMA.inp): the original input.
  It predates some interface changes: current Kynema-SGF requires
  `num_struct_nodes_tower`, and the controller library path is hard-coded.
- [`NREL5MW_ALM_KYNEMA_regression.inp`](input_files/NREL5MW_ALM_KYNEMA_regression.inp):
  the monthly regression variant. It differs from the OpenFAST case's
  regression input only in the turbine block, so it also runs 500 s with the
  larger time step. It sets `num_struct_nodes_tower = 11` (the tower has no
  actuator points, as before), takes two Kynema-FMB steps per flow step
  (`dt = 0.0155` s, close to the reference's 0.0172 s), and the ROSCO library
  path is filled in at run time.

## Monthly regression run

This case runs in the same chain as the OpenFAST case, after the convective
ABL precursor; see
[the OpenFAST case](../NREL5MW_ALM_BD/README.md#monthly-regression-run) for how
the chain is submitted and how the inputs are filled in from the precursor. It
costs about the same as the OpenFAST case: with the reference's time step, a
step took 1.5 s on 10 hbw nodes, against 1.57 s for the OpenFAST case.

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
reads it and computes the turbine means and wake profiles over 200–500 s, as
for the OpenFAST case. Kynema-FMB reports generator torque (`GenTq`), not rotor
torque, and has no blade sectional outputs, so those are not compared.

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend>
```
