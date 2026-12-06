# VSM basin section and fault-duration comparison

`compute_basin.jl` generates a regular grid, computes the pre/post-fault equilibria from the current model parameters, and simulates each grid cell's center. `plot.py` colors each cell by that calculation and overlays the physical fault trajectories. No external point archive or saved time-domain results are needed.

- `settings.toml`: grid bounds/counts, fault durations, observation horizons and classification thresholds.
- `compute_basin.jl`: equilibrium calculation, grid generation, cell classification and fault trajectories.
- `plot.py`: computed cells and trajectories to PDF, PNG, and SVG in the manuscript layout.
- `data/`: the saved 123 × 63 VSM manuscript section, the 0.10 s and 0.40 s trajectories, and the effective run settings.
- `figures/`: the manuscript figure uses the name `vsm_basin_fault_duration`.

## Compute and plot

Draw the bundled manuscript figure from the repository root after the environment setup in the top-level README:

```bash
python studies/basin/plot.py
```

For new calculations, the default is VSM (`vsm`), a 123 × 63 grid (7,749 simulations), and fault trajectories of 0.15 s and 0.50 s. The grid covers −2.25 to −0.20 rad and −0.55 to 0.08 Hz. Its bounds are cell edges; the simulated points are cell centers. Each cell's single sampled outcome represents its full area, not a verification of all states inside it.

### Recalculate the manuscript data

Use a separate output location for the recalculation:

```bash
OPENBLAS_NUM_THREADS=1 JULIA_NUM_THREADS=8 julia +1.12.5 --project=. studies/basin/compute_basin.jl --preset paper --data .work/basin-paper
python studies/basin/plot.py --data .work/basin-paper --figures .work/figures
```

The `paper` preset in `settings.toml` simulates the centers of all 123 × 63 equal-sized cells (7,749 simulations) over those same grid bounds. It uses VSM, an L3 admittance magnitude of 1.19 p.u., a Bus 5 load conductance of 2.605 p.u., and fault durations of 0.10 s and 0.40 s. The base model supplies the other physical parameters. Each run records its effective settings in `run_record.toml`.

`plot.py` checks the configured grid and both trajectories, then writes `vsm_basin_fault_duration` in PNG, PDF, and SVG at 89 × 49 mm. The frequency axis shown in this figure starts at −0.50 Hz. The calculator and plotter use `studies/basin/data` when `--data` is omitted.

### Simulation options

All cells are first simulated for 30 s. Only unresolved cells continue from the same final state to 60 s. Classification after extension uses the complete 0–60 s history. Fault trajectories use the same horizon policy and are plotted through 30 s after clearing. A run prints progress and elapsed wall time. `runtime_s` in the cell/trajectory CSVs provides timing for subsequent resolution choices; it is not total wall time for a threaded batch.

For an initial coarse calculation, without replacing other results:

```bash
OPENBLAS_NUM_THREADS=1 JULIA_NUM_THREADS=8 julia +1.12.5 --project=. studies/basin/compute_basin.jl --nx 15 --ny 9 --data /tmp/gfm-basin-coarse
```

`--nx` and `--ny` override the angle/frequency cell counts. Set physical bounds in `settings.toml`. `--horizon` and `--max-horizon` override the initial and extended observation times; require `0 < horizon <= max-horizon`. Equal horizons disable extension. `--case droop_fast,droop_slow,vsm` selects control cases. `--mode section` calculates only the grid; `--mode trajectories` calculates only the fault paths. Use the default `all` mode to produce both the grid and trajectories required by the manuscript plot.

The calculator refuses to overwrite existing results. Use `--data` to select an output directory for a new calculation. A single case writes directly to that directory. A batch of cases requires a separate `--data` directory and writes one subdirectory per case. The plotter accepts the same `--data` directory and one `--case`.

## Saved results

A complete run saves the following files:

- `run_record.toml`: current physical parameters, control case and effective settings, including command-line overrides.
- `pre_root.csv`, `post_root.csv`, `roots.csv`: full equilibrium states, their projected coordinates, residuals and largest real eigenvalues. Both roots must be stable.
- `section.csv`: grid indices, centers, cell edges, classification, actual observation time, extension flag, solver status, runtime, individual GFM labels and full initial/final states.
- `trajectory_<duration>.csv`, `trajectories.csv`: fault/post-fault projections and per-trajectory classification/timing.

The bundled manuscript `section.csv` contains the centers, edges, outcomes and individual GFM labels for all 7,749 cells. The bundled run record lists the grid used under `options.effective_settings.grid`.

Completed cells are flushed during calculation. On successful completion, the section is sorted in grid order. An interrupted batch may leave a partial CSV. The manuscript plot requires all configured cells and both trajectories.

## Section and classification

Only the internal angles and frequency coordinates of GFMs at buses 2/3/7 are changed from the post-fault equilibrium. Their angle offsets are preserved. All electrical, controller and other GFM states start at that equilibrium. Network voltages are reconstructed algebraically; all differential states then evolve. Plot coordinates are arithmetic means of the remote group's unwrapped internal angles relative to Bus 6 and frequency deviations from 60 Hz.

Recovery requires all GFMs to satisfy the final phase-error, tail frequency and tail phase-width thresholds. Phase error is measured modulo 2π, so recovery after a phase slip is included. Persistent negative/positive rotation requires a net shift exceeding two turns and rotation in the same direction in all three tail windows, plus a minimum tail-average rotation rate. A rotating individual GFM is sufficient for the corresponding group label. Otherwise the point is unresolved. Solver failures have a separate label. The thresholds are explicit in `settings.toml`; an unresolved point is never silently assigned to either basin.

The grid uses blue for recovery and orange for negative running. Positive running, unresolved and numerical failures have separate colors/legend entries if present. There is no Mixed-triangle band. These are finite-time classifications, not proofs of asymptotic attraction. In particular, the physical fault trajectories are projections of full-state motions outside this prescribed initial-state section: the background color beneath a clearing marker does not determine that trajectory's outcome.
