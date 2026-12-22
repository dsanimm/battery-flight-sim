# Handoff

Status: Phase 1 complete (2026-12-23). Next: Phase 2.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow with takeoff weight (user decision).

## Phase 1 scorecard (results/scorecard.json)
- ECM: passes all gates on the 25/40/60 degC eVTOL missions, driven by current and by power. Fails the 100 mV end-voltage
  gate on full 25 degC 3C and 10C discharges (118, 101 mV), i.e. at the empty knee. Keep the 20% reserve.
- DFN: passes eVTOL at 40 and 60 degC; fails at 25 degC (landing voltage 135-244 mV low, electrolyte depleted) and at 10C.
  Use only warm. SPMe is not used (negative electrolyte concentration in this regime).
- Heat network: per-height RMSE <= 2.1 degC on all 8 held-out runs (gate 3). HOT-SPOT GATE FAILED on held-out runs 17, 18, 20
  (3.3, 8.1, 4.8 degC under). The misses are all on cell 1's top; cells 2-4 are never more than 1.7 degC under. Consistent with a variable
  electrical joint, not proven. Response: surface limit 60 degC, i.e. 10 degC below the 70 degC test stop.
- Measured module connections add about 1.7 mohm, or 6.8 mohm per cell, more than the cell's own R0.

## Decisions
- D1 Published heat = I*(mean of charge/discharge OCV - V); reproduced exactly. Entropic term added on top.
- D2 Pack limits: 2.8 V, 45 A, 60 degC predicted surface, 20% SOC at landing, then 60 s go-around at hover power.
- D3 Winged drag was retuned after the first version missed BlackFly's published range, so BlackFly is calibration there.

## Weak points (Phase 2 inputs)
- Empty mass fractions, cell/pack fraction, wiring resistance and drag are ASSUMED ranges; pessimistic cases barely fly <= 340 kg.
- Best multicopter sits on the 10 m2 disc bound and best winged on the 6 m2 bound: widen with a real rotor mass model.
- Cooling mass is not separated from pack mass. One cell stands for the pack (no spread, no motor-out, no integer s/p).
- Jetson ONE's 20 min is not reproduced (13 min at an assumed 4 m2 disc); rotor area is unpublished.

## Next action
Phase 2: integer series/parallel, cell spread, aged and hot-day cases, motor-out hover power, separate cooling mass, rotor mass
model. Gate: a buildable design inside all limits in every declared scenario; otherwise report the binding shortfall.
Phase 3 (electrode design) only if transport or loading is the binding limit. Loading-transfer test data:
https://data.mendeley.com/datasets/wwhm2frfmy/1
