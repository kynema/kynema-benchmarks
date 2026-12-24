.. role:: raw-html(raw)
   :format: html

Actuator line models
=================================

.. image:: actuator_line/NREL5MW_ALM_BD/results/images/turbineHH_INST_15900.png
   :alt: Hub-height horizontal velocity contours for the NREL5MW ALM turbine
   :align: center

Cases marked :raw-html:`<a class="kr-suite-tag" href="regression/index.html" title="Monthly regression results">monthly regression</a>` run every month in the
Kynema-SGF regression suite; the tag links to their latest results.

* `Flexible NREL 5MW <actuator_line/NREL5MW_ALM_BD/README.html>`__: Actuator line simulation of the NREL5MW reference turbine, coupled to the OpenFAST BeamDyn aeroelastic solver and ROSCO turbine controller :raw-html:`<a class="kr-suite-tag" href="regression/cases/alm_nrel5mw_openfast.html" title="Monthly regression results">monthly regression</a>`

  * `Benchmark runs and input versions <actuator_line/NREL5MW_ALM_BD/README.html#benchmark-runs-and-input-versions>`__
  * `Simulation setup <actuator_line/NREL5MW_ALM_BD/README.html#simulation-description-and-setup>`__
  * `Postprocessing <actuator_line/NREL5MW_ALM_BD/README.html#postprocessing>`__
  * `Code performance <actuator_line/NREL5MW_ALM_BD/README.html#code-performance>`__
  * `Results <actuator_line/NREL5MW_ALM_BD/README.html#results>`__
  * `Archived runs <actuator_line/NREL5MW_ALM_BD/results/README.html#archived-runs>`__
     
* `Rigid NREL 5MW <actuator_line/NREL5MW_ALM_RIGID/README.html>`__: Actuator line simulation of the NREL5MW reference turbine, with rigid blades and fixed turbine control.
  
  * `Simulation Setup <actuator_line/NREL5MW_ALM_RIGID/README.html#simulation-description-and-setup>`__
  * `Performance <actuator_line/NREL5MW_ALM_RIGID/README.html#code-performance>`__
  * `Postprocessing <actuator_line/NREL5MW_ALM_RIGID/README.html#postprocessing>`__
  * `Results <actuator_line/NREL5MW_ALM_RIGID/README.html#results>`__

* `NREL 5MW with Kynema-FMB <regression/cases/alm_nrel5mw_kynema_fmb.html>`__: The flexible NREL5MW case with the turbine structure modeled by Kynema-FMB instead of OpenFAST. :raw-html:`<a class="kr-suite-tag" href="regression/cases/alm_nrel5mw_kynema_fmb.html" title="Monthly regression results">monthly regression</a>`

  * `Inputs and postprocessing <https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/actuator_line/NREL5MW_ALM_KYNEMA>`__
  * `Results (with the OpenFAST case) <actuator_line/NREL5MW_ALM_BD/results/README.html#current-run-kynema-sgf-v4-4-1-december-2026>`__

`View these cases in the github repository
<https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/actuator_line>`__
