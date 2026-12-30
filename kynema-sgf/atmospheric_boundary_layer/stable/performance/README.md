This input file was used to run the stable case that will appear in the AMR-Wind paper. To demonstrate that this case runs with the latest release of AMR-Wind, a 100 timestep run was performed using 20 nodes on kestrel. The relevant output from this run is:

```
Time spent in InitData():    9.398286066
Time spent in Evolve():      225.6947159
```

leading to an average wall-clock time per time step of 2.26s.
## Scaling test for the regression input

[`scaling_test`](scaling_test) measures the cost of
`input_files/abl_stable_256_regression.inp` at several node counts on Kestrel
CPU nodes, so the rank count for the monthly run can be chosen. Each point runs
300 time steps without plot files or checkpoints. Jobs use the normal QOS;
set `QOS=standby` to submit them on standby instead, as the regular monthly
runs will be.

```bash
cd scaling_test
export KYNEMA_SGF_EXE=<path to kynema_sgf built with MPI and NetCDF>
export KYNEMA_SGF_ENV=<optional script that loads its modules or Spack env>
./submit_scaling.sh
```

The points are 1, 2, 3, 5, 10 and 20 nodes with 104, 208, 256, 512, 1024 and
2048 ranks; edit `POINTS` in `submit_scaling.sh` to change them. Each run writes
to `scaling_test/runs/N<nodes>_R<ranks>/`. When the jobs finish,

```bash
./summarize_scaling.sh
```

prints the mean wall time per step (after the first 50 steps) and the projected
wall time and node-hours for the full 115,200-step run. Jobs on the standby
partitions are limited to 1 day, so pick a layout that finishes the full run
well within that, then set `amr.max_grid_size` and the rank count in the README
to match.

December 2026 results (Kynema-SGF 14b94f90; mean of steps 51-300):

| Nodes | Ranks | s/step | Full run (h) | Node-hours |
|------:|------:|-------:|-------------:|-----------:|
| 1 | 104 | 1.190 | 38.1 | 38 |
| 2 | 208 | 0.563 | 18.0 | 36 |
| 3 | 256 | 0.420 | 13.4 | 40 |
| 5 | 512 | 0.240 | 7.7 | 38 |
| 10 | 1024 | 0.432 | 13.8 | 138 |
| 20 | 2048 | 0.267 | 8.5 | 171 |

The monthly run uses 512 ranks on 5 nodes.
