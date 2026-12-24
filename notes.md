# Notes and additional cases

More information regarding the benchmark cases is provided
below, including downloading the meshes, contributing to the Kynema
Benchmarks project, and the authors of the benchmark cases.


## Additional published cases

Additional simulations have been performed for verification and validation of this CFD tool.
We provide the input files for the published cases:

- See the [verification cases in github repository](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/verification)
- See the [validation cases in the github repository](https://github.com/Kynema/kynema-benchmarks/tree/main/kynema-sgf/validation)


## Downloading meshes

The meshes for many of the benchmark cases (Phase VI rotor, NACA 0021 airfoil, etc), are available from the github release page [https://github.com/Kynema/kynema-benchmarks/releases/tag/mesh_assets](https://github.com/Kynema/kynema-benchmarks/releases/tag/mesh_assets).  For convenience, we have included the download script `downloadmeshes.sh` to automatically download the meshes from the release page, uncompress them, and place them in the correct directories.  Use the script in the following manner:

```bash
$ git clone --recursive git@github.com:Kynema/kynema-benchmarks.git
$ cd kynema-benchmarks
$ ./util/downloadmeshes.sh
```

Note that meshes for only a particular subset of cases can be downloaded using the `--filter` option.  For instance, to download only the NACA 0021 airfoil cases, run the following:  

```bash
$ ./util/downloadmeshes.sh --filter naca0021
```

```{admonition} Note
Additional methods for distributing the mesh files are currently being investigated.  Please check back later regarding the use of DVC or other approaches for version-tracking of large binaries.
```

## Contributing to kynema-benchmarks

```{admonition} Note
For now, contributing to this repository is strictly an internal exercise for the DOE HFM project.	
Public contributions from the research community will be sought and incorporated starting in 2025.
```

### Updating a benchmark

The benchmarks are a living reference. They are updated now and then, and
up-to-date information comes first, for users who want to run with the latest
code version. Older runs are kept for reference.

- **Each case folder holds the inputs for the latest code version.** Older
  inputs are kept in version control, not as extra files. When the monthly
  regression or a user finds that an input needs a change, for example for
  compatibility with a newer code version, change the case's main input. Don't
  change only the variant the monthly regression runs. A regression variant
  should be the main input with command-line overrides where possible
  (`regression_overrides` in `kynema-sgf/regression_tools/suite.json`), so the
  fix reaches both.
- **Each benchmark run names the inputs it used.** That's the kynema-benchmarks
  commit, or the pull request that added the inputs, along with the code
  versions. The inputs can be updated without rerunning the benchmark, so they
  can be newer than the last run. When they change without a new run, list
  the change under "Input changes since the current run" in the case's
  "Benchmark runs and input versions" table.
- **When a new benchmark run replaces an older one, archive the older run.**
  Make the new run the "Current" row of the table and its results the first
  section of the results page. Move the older run's results under "Archived
  runs", with its code versions, the date, why it was replaced, and a link to
  a kynema-benchmarks commit with its inputs. Link only commits on `main`:
  pull requests are squashed or rebased onto `main`, so commits on a pull
  request branch don't last.

## Credits

The following people contributed to the development of the Kynema benchmark cases.

|   |   |
|---|---|
| Shreyas Bidadi       | National Renewable Energy Laboratory |
| Lawrence Cheung      | Sandia National Laboratories |
| Nate deVelder        | Sandia National Laboratories |
| Marc Henry de Frahan | National Renewable Energy Laboratory |
| Wyatt Horne          | Sandia National Laboratories |
| Michael Kuhn         | National Renewable Energy Laboratory |
| Bumseok Lee          | National Renewable Energy Laboratory |
| Neil Matula          | Sandia National Laboratories |
| Prakash Mohan        | National Renewable Energy Laboratory |
| Matteo Polimeno      | National Renewable Energy Laboratory |
| Ganesh Vijayakumar   | National Renewable Energy Laboratory |
| Gopal Yalla          | Sandia National Laboratories |
