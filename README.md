<img src="assets/icon.svg" width="64" height="64" alt="">

# battery-flight-sim

Which personal aircraft layout flies longest on a real battery cell, and what stops it: energy, power or heat?

Links a battery cell (measured Molicel INR21700-P45B; P50B, P60B and Amprius SA88 from maker data) to a buildable pack, a mission and an aircraft weight model. A design counts
only if it survives a normal day, a worn battery, a hot day and both together, and can lose a motor or a battery pack at any
moment, fly 3 more minutes and land.

## Flight time at a glance

Simulation only. The aircraft has not been built, tested or flown. [HTML version](docs/infographic/flight-time.html), details in [HANDOFF.md](HANDOFF.md#continued-flight-time-campaign).

![Infographic: the build target flies 25:35 in adverse airflow and 26:55 in nominal airflow, limited by voltage when landing after a battery pack fails](docs/infographic/flight-time.png)

## Run

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python run.py fetch        # public data, checksums enforced
.venv/Scripts/python run.py validate     # scorecard against measurements; also fits the heat model
.venv/Scripts/python run.py anchors      # weight model against published drive units and aircraft
.venv/Scripts/python run.py newcell      # fit a cell from the maker's discharge curves, score it on the rates left out
.venv/Scripts/python run.py size         # best design per layout, weight and airframe scenario
.venv/Scripts/python run.py choices      # minutes lost or gained by a shell, parachute, lighter pilot, pack type, pack count, landing distance, rotor position
.venv/Scripts/python run.py budget       # heaviest battery housing that still flies 20, 25 or 30 min (3 min)
.venv/Scripts/python run.py protect      # fire-protection designs, weighed part by part and flown (4 min; `protect stack` redoes only the SA88 housing, 1 min)
.venv/Scripts/python run.py loads        # load per cell for the lab request (20 s)
.venv/Scripts/python run.py stress 280   # 96 random airframes: how often does each layout win?
.venv/Scripts/python run.py stress 280 96 P45B 90 measured "eight packs"  # other cell, retirement, wear, or any name from choices
WORKERS=3 .venv/Scripts/python run.py stress 280 96 SA88 90 measured "stack, six packs, cooled, corner first"  # best design; WORKERS = processes, default 6
.venv/Scripts/python run.py options      # P45B, P50B, P60B, retired at 80 or 90%, measured and harsh wear
.venv/Scripts/python run.py wear_fetch   # flight-duty ageing data, 1.5 GB
.venv/Scripts/python run.py wear         # resistance growth against capacity left, measured (35 s)
.venv/Scripts/python run.py finalists    # one-at-a-time sensitivities and DFN cross-check
.venv/Scripts/python run.py loading_fit  # electrode model fitted on thin electrodes (5 min)
.venv/Scripts/python run.py loading_test # its prediction of thick electrodes, scored (it fails)
.venv/Scripts/python run.py cellmap      # flight time against cell capacity, resistance, specific energy (3 min)
.venv/Scripts/python -m pytest -q
```

## Reproduce the Batlib comparison

The exploratory study in [HANDOFF.md](HANDOFF.md#batlib-flight-study) uses two separate inputs.
Set `BATLIB_ROOT` to the Batlib tree containing **both** `docs/flight` and `src/battlab/flight`.
The default is `~/.t3/tools/agni-simulators/batlib`. These folders were uncommitted on the other machine.
Use the result files, fitted parameters and VTC6 records identified in [batlib_controls.json](docs/memory/sim-agent/batlib_controls.json).
For the separate lithium-metal study, set `BATTERY_STUDY` to the `study` directory of
[battery-energy-density at 5e7d639](https://github.com/dsanimm/battery-energy-density/tree/5e7d6398b18b427d8ecc55a4d4c64565b8c43bfc/study).
The local default is `data/batlib-published/study`. Use the corrected continuous-flight release.

Run the following after the normal environment and cell-data setup above. Each line uses a separate interpreter
because the two projects have different modules called `mission`. The aircraft uncertainty draws are the saved
`results/stress_280_SA88_90_stack_six_packs_cooled_corner_first.json` inputs.

```
.venv/Scripts/python -m pip install pandas==3.1.2
.venv/Scripts/python batlib_flight.py all
.venv/Scripts/python batlib_pouch.py controls
.venv/Scripts/python batlib_pouch.py grid
.venv/Scripts/python batlib_pouch.py thin
.venv/Scripts/python batlib_pouch.py depth
.venv/Scripts/python batlib_pouch.py joint_depth
.venv/Scripts/python batlib_pouch.py decision
.venv/Scripts/python batlib_pouch.py sensitivity
.venv/Scripts/python batlib_pouch.py fine
.venv/Scripts/python batlib_pouch.py source
.venv/Scripts/python batlib_pouch.py held
.venv/Scripts/python batlib_pouch.py stack
.venv/Scripts/python batlib_pouch.py cooling
.venv/Scripts/python batlib_pouch.py double
.venv/Scripts/python batlib_pouch.py weaker
```

Outputs go to [docs/memory/sim-agent](docs/memory/sim-agent). Each JSONL line represents one design or one
transferred ageing state. Use `--resume` only for an interrupted sweep with unchanged inputs and code.
The `decision` step uses the completed depth sweeps. The cooling steps use the installed six-pack layout.
`double` doubles heat transfer and `weaker` repeats that case with all five assumed activation energies halved.
The first runner checks ten Batlib missions and six aged-cell replays. The second checks 21 published DFN duties before the transfer.
Solver versions, reference data hashes and the release revision are in [pouch_controls.json](docs/memory/sim-agent/pouch_controls.json).
All stages use local CPU time. No cell, fire or aircraft qualification follows from these screens.

## Reproduce the 17% power study

Run `.venv/Scripts/python power_study.py` after the Batlib aircraft comparison. It reads the saved
`aircraft.json`, `sa88_batlib.json`, the 96 airframe draws above and the original project cell and heat inputs.
No new Batlib checkout is needed if those inputs are present. Results are in [the study](HANDOFF.md#reducing-sa88-aircraft-power-by-17)
and [the numerical output folder](docs/memory/sim-agent).

- `power_sweep.json` summarizes the search. Load `power_grid.npz` with NumPy using `rows`, `columns` and `groups`.
- `power_cases.json` contains components, thresholds, matched-loading refinement, the static comparison, auxiliary
  loads and the paired model sensitivities. `bench` is 6:1 at 120 m/s, `balanced` is 8:1 at 120 m/s,
  `grid_bench` is 8:1 at 108 m/s and `fine` is 8:1 at 125.7 m/s. Suffix `_both` applies the hot RPM and
  gearbox load sensitivities to the candidate and comparator.
- `power_missions.json`, `power_endings.json` and `power_worlds.json` give durations, failures and paired variations.
  A battery-only duration does not mean a design fits or is flyable.
- [The five-round idea record](docs/memory/sim-agent/power_ideas.json) contains the hypotheses and blind judgments.
  It is a separate decision record and is not regenerated by the numerical runner.

## Reproduce the AM40 study

Run `.venv/Scripts/python am40_study.py` from this directory after the power study. It reads the
[61×17 test inputs and sources](docs/memory/sim-agent/am40_input.json), saved H aircraft, Batlib duty,
power comparison and 96 background draws. It uses the same local cell and heat data. No network is needed.
See the [aircraft comparison and its limitations](HANDOFF.md#mad-am40-with-61-inch-propellers).

[am40_results.json](docs/memory/sim-agent/am40_results.json) holds bus loads, battery durations, fine
landing checks, a loiter speed search, pack-size and voltage sensitivities, and paired airframe variations.
In `cases`, `stock_frame` keeps H's drag and download, `coax` reduces them, and `stagger` changes rotor locations.
Suffixes `355` and `400` select MAD's static tables. Actual battery voltage varies. `airframe_only` keeps
H's original propulsion and applies the same drag and download changes as `coax`. Durations are in seconds.
The battery model cannot establish the drive's voltage limits or its suitability for crewed flight.

## Reproduce the drag and rotor interference study

Run `.venv/Scripts/python aero_study.py` after the power study. It reuses the H loads, protected
SA88 pack, two AM40 tables and the [UIUC airfoil measurements](docs/memory/sim-agent/aero_polars.json).
The airfoil input contains the lift and drag sweeps from Appendix B, printed pages 114–119 of
[Selig and McGranahan's NREL report](https://m-selig.ae.illinois.edu/pubs/SeligMcGranahan-2004-NREL-SR-500-34515-SixNRLAirfoils.pdf#page=135).
The source URL, PDF SHA-256, figure numbers, Reynolds numbers and run IDs are included. Each point
is [angle in degrees, lift coefficient, drag coefficient]. No network download is needed.

- [Airframe decisions and limits](HANDOFF.md#airframe-drag-and-rotor-interference) and
  [the five idea rounds](docs/memory/sim-agent/aero_ideas.json) explain the compared changes.
- [aero_results.json](docs/memory/sim-agent/aero_results.json) holds the caps, cases, battery
  replays, overlap bound, angle and gap checks, blade screen and model assumptions. `cases.centered`
  and `cases.envelope_15_0.15` include dense checks of the 25-minute plan. The latter selects the
  adverse consumption separately in each phase. `sections` is an independent numerical check of
  blade assumptions and does not set the mission demand.
- [aero_grid.npz](docs/memory/sim-agent/aero_grid.npz) has parallel arrays `phase_deg` and
  `heading_deg` and six reductions per row in `labels` order. For example,
  `stretch_stock_area_1.5` uses the aggressive body, original blades, projected overlap and nominal
  skew. Load with `numpy.load`. All thresholds use the unrounded H power values.

## Reproduce the severe-duty endurance comparison

The [results and bench targets](HANDOFF.md#flight-time-campaign-on-the-severe-duty) refer to the heavy five-pack SA88
aircraft. Use the local data from the previous studies and the project environment, including PyYAML. The replay uses
the saved section sweeps, recorded shape, battery tables and controls. Run from this directory.

```text
.venv/Scripts/python endurance_check.py           # read the original comparison and corrected estimates
.venv/Scripts/python endurance_check.py replay    # repeat the corrected mass, power, time and late-fault checks
.venv/Scripts/python endurance_check.py rebuild   # also solve hover momentum at 96 to 24,576 radial stations
.venv/Scripts/python endurance_check.py limits    # invert loiter DC demand at fixed shaft work on development weather
.venv/Scripts/python endurance_check.py endings   # at 0.3125 s intervals check all permitted failure and landing starts
```

These commands leave the saved evidence and the reserved comparison unchanged. Rebuild includes replay.
`endurance.py` contains the development search and the fixed-aircraft load model. `endurance_check.py` contains
the coupled hover solver and a separate continuous late-fault battery integration. The original search used workstation
skill helpers for ranking and the one-time confirmation budget. They are unnecessary for the commands above.
The reserved results and the recalculation with the higher gear rating have different scopes. Compare the originals in
[endurance_verified.json](docs/memory/sim-agent/endurance_verified.json) and the corrected development cases in
[endurance_rated.json](docs/memory/sim-agent/endurance_rated.json). The 102-cell hot-gear sensitivity and required
electrical input are in [endurance_limits.json](docs/memory/sim-agent/endurance_limits.json).
The [0.3125 s check](docs/memory/sim-agent/endurance_endings.json) includes the next five-second mark.
Use the [interactive comparison](docs/memory/sim-agent/flight-time.html) to switch between airflow,
electrical stresses and the per-drive targets for the 102-cell case.

## Files

- `cell.py`: published circuit model (ECM), PyBaMM DFN reference, axial heat network, data loaders.
- `pack.py`: cell layout, cooling mass, operating cases, longest-safe-flight search.
- `firecheck.py`: reject-only heat check of the clamped SA88 stack, ranked against Sandia's tests; its dimensions set the housing weight.
- `mission.py`: component weights, hover and forward-flight power, motor-failure trim, design candidates.
- `ageing.py`: wear measured on 22 cells flown to end of life.
- `electrode.py`: half-cell model, blind loading-transfer test, electrode geometry.
- `run.py`: commands above. Results land in `results/`.
- `LAB_TEST_REQUEST.md`: the tests that must decide what simulation cannot, above all whether a pack stops a cell fire. Written for the Amprius SA88.
- `HANDOFF.md`: results, evidence, decisions and open questions.

## Data (CC BY 4.0, not committed)

- CMU eVTOL battery dataset (Sony VTC6 ageing): https://kilthub.cmu.edu/articles/dataset/eVTOL_Battery_Dataset/14226830
- About:Energy P45B cell data and ECM: https://zenodo.org/records/19052626
- FreeTwinEV P45B 1s4p module: https://zenodo.org/records/18405243
- Calendered NMC622 half-cells at two loadings (CC0): https://cellatlas.warwick.ac.uk/dataset/cathode_calendering_nmc622/
- Amprius SA88: curves traced from the maker's catalog into `results/maker_curves.json` (not CC BY): https://amprius.com/documents/Amprius_Product_Catalog.pdf
- Molicel P45B, P50B, P60B datasheets; curve values from https://lemonergy.com/data/ (CC BY 4.0)
