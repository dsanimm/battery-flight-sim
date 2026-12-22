# Handoff

Status: Phase 3 and one rescue round complete (2026-12-23). The electrode model FAILED its blind test. Better route found: a newer
commercial cell plus earlier retirement. The multicopter is now the default layout.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow; takeoff weight cap 280 kg (user decisions).

## Current result (sizing, stress_*, options, finalists, cellmap in results/)
All minutes are TOTAL AIRBORNE time including 3 min of takeoff and landing hover; subtract 3 for cruise.
Correction 2026-12-23: Phase 2 flew the worn battery and the hot day only separately. Flown together ("worn hot" case) they bind
for every layout and reverse the ranking at 280 kg, nominal airframe: multicopter 26.5, helicopter 24.3, winged 23.3
(without that case: 27.5, 24.8, 33.0). The multicopter is the default. The winged design needs low resistance at end of life.

Median (P10-P90) over 96 random airframes at 280 kg, all six cases:
| cell, retire at | winged | multicopter | best layout W/M/H | winged cannot fly |
|---|---|---|---|---|
| P45B, 80% | 16.7 (0-32) | 25.4 (20-29) | 24 / 57 / 19% | 33% |
| P45B, 90% | 28.4 (11-43) | 29.2 (24-33) | 48 / 40 / 12% | 6% |
| P50B, 80% | 20.1 (0-35) | 27.4 (22-31) | 24 / 56 / 20% | 22% |
| P50B, 90% | 30.8 (16-47) | 31.6 (26-35) | 48 / 41 / 11% | 4% |
| P60B, 80% | 18.5 (0-35) | 28.8 (22-34) | 21 / 53 / 26% | 34% |
| P60B, 90% | 31.8 (12-48) | 33.2 (27-39) | 43 / 39 / 19% | 6% |
Nominal minutes multicopter / winged: P45B 26.5 / 23.3; P45B retired at 90% 30.3 / 35.0; P50B 28.8 / 25.8; P60B 31.3 / 25.0;
P50B at 90% 32.8 / 35.8; P60B at 90% 35.8 / 36.0. With no resistance credit P60B is 29.7 (80%) and 35.7 (90%) multicopter, 6.0 and
31.3 winged. So the multicopter gain does not hang on the resistance claim; the winged gain does.
- Retirement needs BOTH limits: capacity >= 90% and resistance <= 1.25x. With 90% and 1.5x: 30.2 / 27.5.
- Winged: 95 kg pilot or 10 kg extra body cannot fly. Multicopter 19.0 and 23.7. Pessimistic airframe: nothing flies.
- Liquid cooling still never earns its mass.

## Newer cells: what is and is not known
Capacity, mass and voltage curves come from Molicel datasheets (P50B v1.1, P60B v0.1; curve numbers via lemonergy.com, CC BY 4.0).
Newer cells sag earlier: at 20% charge the open-circuit voltage is about 0.15 V (P50B) and 0.24 V (P60B) below the P45B's, so scaling
the P45B by capacity alone overstates them. P50B resistance (0.91x) comes from its rate curves; P60B's (0.85x) is only a quoted number.
The P60B's 6.0 Ah is quoted to 1.8 V; 5.8 Ah to 2.5 V is used. The 1C rate of its 45 degC curve is ASSUMED. Heat capacity,
temperature dependence and wear are ASSUMED equal to the P45B. Gate before promotion: measured P60B voltage and temperature on the
multicopter mission at 25-45 degC, fresh and at 90% capacity.

## Rescue round 2026-12-23 (two isolated Astra tracks, one of ours, one blind judge)
- FAILED: "a thicker electrode equals the stock one at higher current". It predicted 5C capacity well in 7 of 9 pairs but raw voltage
  curves break it as a bound in 4 of 9 (worst 363 mV). Do not use it as a limit.
- PASSED as a requirement only: for +1 min, a 1.3x electrode may add at most about 20 mV (multicopter) or 2 mV (winged) with the hot worn
  case. Winged is below model error, so stop there.
- NOT GROUNDED: replacing the four packs in turn (gain comes from carrying healthier packs; equal-average uniform packs do better);
  a landing-only fan (needs six times the assumed air conductance for 0.75 kg).

## Phase 3 result (results/loading_fit.json, loading_test.json, cellmap.json)
Question: does a thicker or thinner electrode in the same can lengthen the flight? Plan converged with Astra in two rounds.
- Blind test (NMC622 half-cells; fit on 38-46 um, predict 56-69 um; gate and code committed in dc38682 before unblinding):
  FAILED. Loss from 1.5x loading at 5C: measured 45 points of capacity, predicted 0.1. At 2C: 5.8 against 0.1.
- Cause: thin electrodes cannot reveal the electrolyte limit (Bruggeman 1 to 2.5 fit equally well). AFTER the fact, 3.0
  reproduces the thick collapse and slightly underpredicts thin 5C: the physics is plausible, the parameter was unidentifiable.
  This is hindsight, not validation. The P45B parameter set also comes from one electrode thickness, so the same trap applies.
- Contacts do not explain it: groups 11, 12, 14, 15, 17, 18 have about the same pulse resistance as their thin pairs and lose
  29-49 points. Groups 10, 13, 16 (porous) do have worse contacts. A lithium counter-electrode limit cannot be excluded.
- Agreed rule applied: no loading ranking, no DFN-derived electrode design. Do not tune to 3.0 and call the gate passed.
Still valid (circuit model and geometry only; airframe re-optimised at every point, nominal airframe, 280 kg, six cases):
- Ceiling with NO resistance penalty, winged / multicopter: 1.15x 24.3 / 27.3; 1.3x 25.0 / 27.8; 1.5x 25.8 / 28.5 (stock 23.3 / 26.5).
- Specific energy at 70 g with R x Ah constant: 300 Wh/kg cell 44 / 35 min; 400: 66 / 48; 500: 86 / 61; 625: 110 / 77.
- +25% resistance: winged cannot fly, multicopter 26.2.

## Phase 2 corrections (do not reintroduce)
- Phase 1's map (tag phase-1) used mass fractions and a new battery only; superseded.
- Wing chord must be realistic: cap each wing at aspect ratio 10.
- Motor-out trim: least emergency power makes motors heavy; offer minimum-peak trim too.
- Always include the largest rotor that fits each span.
- Joint heat belongs in the flight model. The weakest group carries the string current, not 5% extra.
- A flight must be landable at every moment; feasibility is not monotone in flight time.
Independent review (Astra) found the trim, rotor, heat, spread and helicopter drive issues; all were fixed and rerun.

## Cell and heat scorecard (results/scorecard.json)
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
- D2 Limits and cases live in pack.py and were fixed before results. 60 degC predicted surface = 70 degC test stop - 10 margin.
- D3 Winged drag was tuned to BlackFly's published range, so BlackFly is calibration, not an independent check.

## Weak points
- Airframe mass is the main driver and is ASSUMED, bracketed by Jetson ONE, HEXA and Helix. Body mass matters most.
- Heat loss from cells to air inside a pack is ASSUMED at half the module's value (range 0-1); none gives winged 13.7 min.
- Wear, cell spread and pack overhead are ASSUMED. Only one winged family (tandem, 8 fixed rotors) was searched.
- Cold day not covered: the cell model is weak below 25 degC, so assume the pack is preheated.

## Next action
Ground the wear assumption: it now decides the result. Find open P45B/P50B/P60B or similar 21700 ageing data with BOTH capacity and
resistance against cycles, and replace the ASSUMED pairs in pack.RETIRE. Then P60B measurements (gate above).
