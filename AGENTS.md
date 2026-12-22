# battery-flight-sim

Read `HANDOFF.md` first: status, decisions, failed gates, next action.

- Discharge current and power are positive everywhere in this project (loaders flip the published sign).
- Validation runs in `cell.HOLDOUT_RUNS` are never used for fitting. Do not move gates in `run.GATES` after seeing results.
- Values marked ASSUMED in `mission.py` and `pack.py` are estimates, not data. Say so when quoting results built on them.
- Do not claim cycle life, fire propagation or new-material properties from this model.
- PyBaMM is the cell reference. Do not port the DFN.
