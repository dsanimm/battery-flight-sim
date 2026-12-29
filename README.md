<img src="assets/icon.svg" width="64" height="64" alt="">

# battery-flight-sim

Which personal aircraft layout flies longest on a real battery cell, and what stops it: energy, power or heat?

Links a battery cell (measured Molicel INR21700-P45B; P50B, P60B and Amprius SA88 from maker data) to a buildable pack, a mission and an aircraft weight model. A design counts
only if it survives a normal day, a worn battery, a hot day and both together, and can lose a motor or a battery pack at any
moment, fly 3 more minutes and land.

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
