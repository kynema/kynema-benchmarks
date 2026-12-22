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
check against the same model.

## Inputs

- [`NREL_ALM_KYNEMA.inp`](input_files/NREL_ALM_KYNEMA.inp): the original input.
  It predates some interface changes: current Kynema-SGF requires
  `num_struct_nodes_tower`, and the controller library path is hard-coded.
- [`NREL5MW_ALM_KYNEMA_regression.inp`](input_files/NREL5MW_ALM_KYNEMA_regression.inp):
  the monthly regression variant. It differs from the OpenFAST case's
  regression input only in the turbine block. It sets
  `num_struct_nodes_tower = 11` (the tower has no actuator points, as before),
  and the ROSCO library path is filled in at run time.

## Monthly regression run

This case runs in the same chain as the OpenFAST case, after the convective
ABL precursor; see
[the OpenFAST case](../NREL5MW_ALM_BD/README.md#monthly-regression-run) for how
the chain is submitted and how the inputs are filled in from the precursor. The
cost has not been measured; the flow solver's share is the same as for the
OpenFAST case (about 20 h on 10 Kestrel nodes, estimated).

### Kynema-SGF build: controller fix

Kynema-SGF up to at least 14b94f90 (December 2026) never enables the
Kynema-FMB controller, so ROSCO is not loaded: the blades stay at zero pitch,
there is no generator torque, the `GenTq` and `GenPwr` channels are missing,
and nothing in the log says so. The fix is
[kynema/kynema-sgf#2147](https://github.com/kynema/kynema-sgf/pull/2147)
(branch `fix-fmb-controller-enable` of
[mbkuhn/kynema-sgf](https://github.com/mbkuhn/kynema-sgf)). Until the release
being tested includes it, run this case with a build of that branch, brought up
to date with the release, and the other cases with the release build:

```bash
KYNEMA_SGF_URL=https://github.com/mbkuhn/kynema-sgf.git \
KYNEMA_SGF_REF=fix-fmb-controller-enable BUILD_NAME=<release>-fmbfix \
    sbatch --export=ALL ../../regression_tools/kestrel/build_kynema_sgf.sh
```

and pass its executable to the chain script as `FMB_KYNEMA_SGF_EXE`. The
build is recorded in the run's `run_info.txt`. Once the release has the fix,
drop `FMB_KYNEMA_SGF_EXE` and this section.

Kynema-FMB writes the turbine time series to
`kynema_fmb_T0/turbine_time_series.nc`, with OpenFAST-style channel names.
[`postprocess_nrel5mw_alm.py`](../postprocessing_common/postprocess_nrel5mw_alm.py)
reads it and computes the turbine means and wake profiles over 300–900 s, as
for the OpenFAST case. Kynema-FMB reports generator torque (`GenTq`), not rotor
torque, and has no blade sectional outputs, so those are not compared.

```bash
python ../postprocessing_common/postprocess_nrel5mw_alm.py <run directory> \
    --amrwind-frontend <amr-wind-frontend>
```
