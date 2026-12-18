# Reference data: neutral ABL

Data digitized from the figures of

Berg, J., E. G. Patton, and P. P. Sullivan, 2020: Large-Eddy Simulation of
Conditionally Neutral Boundary Layers: A Mesh Resolution Sensitivity Study.
J. Atmos. Sci., 77, https://doi.org/10.1175/JAS-D-19-0252.1.

The files are those used for the AMR-Wind methods paper. Each has two
comma-separated columns, the value and then the height normalized by that
mesh's inversion height $z_i$. The suffix is Berg et al.'s mesh:

| Mesh | Grid points | $\Delta x$, $\Delta z$ (m) | $z_i$ (m) | $u_*$ (m/s) | $T_E$ (s) |
| --- | --- | --- | --- | --- | --- |
| A | 128 × 128 × 64 | 20, 14 | 399 | 0.230 | 1733 |
| B | 256 × 256 × 128 | 10, 7 | 395 | 0.229 | 1722 |
| C | 512 × 512 × 256 | 5, 3.5 | 372 | 0.225 | 1648 |
| D | 1024 × 1024 × 512 | 2.5, 1.75 | 350 | 0.221 | 1579 |

(bulk values from their Table 2; profiles averaged over 55–65 $T_E$)

| File | Quantity | Value column |
| --- | --- | --- |
| `Fig10-HorizontalWindSpeed-*.csv` | horizontal wind speed | m/s |
| `Fig10-WindDirection-*.csv` | wind direction | degrees |
| `Fig10-phiM-*.csv` | nondimensional shear $\phi_m$ | - |
| `Fig11-PotentialTemperature-*.csv` | potential temperature | K |
| `Fig9-uw-Resolved-*.csv` | resolved $\langle u'w' \rangle$ | $u_*^2$ |
| `Fig9-vw-Resolved-*.csv` | resolved $\langle v'w' \rangle$ | $u_*^2$ |

The `*_berg.csv` files in [`results`](..) are a separate digitization used by
the benchmark notebooks.
