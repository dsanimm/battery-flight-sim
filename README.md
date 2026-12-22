<img src="assets/icon.svg" width="64" height="64" alt="">

# battery-flight-sim

Which personal aircraft layout flies longest on a real battery cell, and what stops it: energy, power or heat?

Links a measured cell (Molicel INR21700-P45B) to a pack, a mission and an aircraft mass model.

## Run

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python run.py fetch        # public data, checksums enforced
.venv/Scripts/python run.py validate     # scorecard against measurements; also fits the heat model
.venv/Scripts/python run.py anchors      # aircraft model against published specs
.venv/Scripts/python run.py map          # every layout x weight x geometry x scenario
.venv/Scripts/python run.py crosscheck   # sensitivity and DFN check of headline flights
.venv/Scripts/python run.py chart        # results/flight_map.html
.venv/Scripts/python -m pytest -q
```

## Files

- `cell.py`: published circuit model (ECM), PyBaMM DFN reference, axial heat network, data loaders.
- `pack.py`: aircraft power to cell power, mission flight, limits, longest-flight search.
- `mission.py`: hover and forward-flight power, mass closure, layouts, assumptions.
- `run.py`: commands above. Results land in `results/`.

## Data (CC BY 4.0, not committed)

- About:Energy P45B cell data and ECM: https://zenodo.org/records/19052626
- FreeTwinEV P45B 1s4p module: https://zenodo.org/records/18405243
