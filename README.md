<img src="assets/icon.svg" width="64" height="64" alt="">

# battery-flight-sim

Which personal aircraft layout flies longest on a real battery cell, and what stops it: energy, power or heat?

Links a measured cell (Molicel INR21700-P45B) to a buildable pack, a mission and an aircraft weight model. A design counts
only if it survives a normal day, a worn battery, a hot day, both together, a motor failure and the loss of one of four packs, and can land
safely at any moment of the cruise.

## Run

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python run.py fetch        # public data, checksums enforced
.venv/Scripts/python run.py validate     # scorecard against measurements; also fits the heat model
.venv/Scripts/python run.py anchors      # weight model against published drive units and aircraft
.venv/Scripts/python run.py size         # best design per layout, weight and airframe scenario
.venv/Scripts/python run.py choices      # minutes lost to a shell, cabin, parachute, fire-contained pack or heavier pilot
.venv/Scripts/python run.py stress 280   # 96 random airframes: how often does each layout win?
.venv/Scripts/python run.py stress 280 96 P60B 90  # same with another cell and retirement rule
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
- `mission.py`: component weights, hover and forward-flight power, motor-failure trim, design candidates.
- `ageing.py`: wear measured on 22 cells flown to end of life.
- `electrode.py`: half-cell model, blind loading-transfer test, electrode geometry.
- `run.py`: commands above. Results land in `results/`.

## Data (CC BY 4.0, not committed)

- CMU eVTOL battery dataset (Sony VTC6 ageing): https://kilthub.cmu.edu/articles/dataset/eVTOL_Battery_Dataset/14226830
- About:Energy P45B cell data and ECM: https://zenodo.org/records/19052626
- FreeTwinEV P45B 1s4p module: https://zenodo.org/records/18405243
- Calendered NMC622 half-cells at two loadings (CC0): https://cellatlas.warwick.ac.uk/dataset/cathode_calendering_nmc622/
- Molicel P45B, P50B, P60B datasheets; curve values from https://lemonergy.com/data/ (CC BY 4.0)
