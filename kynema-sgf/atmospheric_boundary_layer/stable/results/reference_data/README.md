# Reference data: stable ABL

Data digitized from the figures of case C (the finest mesh) in

Sullivan, P. P., J. C. Weil, E. G. Patton, H. J. J. Jonker, and D. V. Mironov,
2016: Turbulent Winds and Temperature Fronts in Large-Eddy Simulations of the
Stable Atmospheric Boundary Layer. J. Atmos. Sci., 73, 1815–1840,
https://doi.org/10.1175/JAS-D-15-0339.1.

Each file has two comma-separated columns, the value and then the height, in
the normalization of the source figure. `plot_abl_stable.py` converts them to
dimensional units with $z_i = 197.5$ m and $u_* = 0.255$ m/s.

| File | Quantity | Units |
| --- | --- | --- |
| `Fig1-HorizontalWindSpeed-C.csv` | horizontal wind speed | m/s, z in m |
| `Fig1-theta-C.csv` | potential temperature | K, z in m |
| `Fig4-uVel-C.csv`, `Fig4-vVel-C.csv` | velocity components | m/s, z in m |
| `Fig6-uw-C.csv`, `Fig6-vw-C.csv` | total momentum fluxes | $u_*^2$, $z/z_i$ |
| `Fig7-TKE-Total-C.csv`, `Fig7-TKE-SGS-C.csv` | total and subgrid TKE | $u_*^2$, $z/z_i$ |
| `Fig8-w_theta-C.csv` | total vertical temperature flux | $\|Q_s\|$, $z/z_i$ |

The files were digitized by M. Churchfield for the AMR-Wind methods paper.
