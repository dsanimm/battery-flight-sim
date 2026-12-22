# Handoff

Status: Phase 3, its rescue round and the wear study are complete (2026-12-23). The electrode model FAILED its blind test. Best route:
a newer commercial cell, retired at 90% capacity. Wear now comes from measured flight-duty cells, not guesses.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow; takeoff weight cap 280 kg (user decisions).

## Current result (sizing, stress_*, options, finalists, cellmap in results/)
All minutes are TOTAL AIRBORNE time including 3 min of takeoff and landing hover; subtract 3 for cruise.
Correction 2026-12-23: Phase 2 flew the worn battery and the hot day only separately. Flown together ("worn hot" case) they bind
for every layout and reverse the ranking at 280 kg, nominal airframe, P45B retired at 80%: multicopter 26.5, winged 24.8, helicopter 24.3. The winged design needs low resistance at end of life.
The multicopter stays the default because it always flies; at 90% retirement the winged design wins slightly more often but has far worse bad cases.

Median (P10-P90) over 96 random airframes at 280 kg, all six cases:
| cell, retire at | winged | multicopter | best layout W/M/H | winged cannot fly |
|---|---|---|---|---|
| P45B, 80% | 18.5 (0-34) | 25.7 (21-29) | 27 / 54 / 19% | 33% |
| P45B, 90% | 31.8 (18-44) | 29.4 (25-33) | 57 / 35 / 7% | 2% |
| P50B, 80% | 21.8 (0-37) | 27.6 (22-31) | 30 / 51 / 19% | 24% |
| P50B, 90% | 33.6 (21-48) | 31.7 (27-35) | 59 / 33 / 7% | 2% |
| P60B, 80% | 20.8 (0-37) | 29.1 (23-34) | 25 / 51 / 24% | 34% |
| P60B, 90% | 34.7 (20-51) | 33.8 (28-39) | 51 / 35 / 14% | 2% |
| P45B, 80%, harsh wear | 0 (0-26) | 24.3 (18-29) | 9 / 68 / 23% | 63% |
| P60B, 90%, harsh wear | 31.6 (12-48) | 33.2 (27-39) | 42 / 40 / 19% | 6% |
Nominal minutes multicopter / winged: P45B 26.5 / 24.8 at 80%, 30.3 / 37.3 at 90%; P50B 28.8 / 27.2, 32.8 / 39.2; P60B 31.3 / 27.3,
35.8 / 39.3. Harsh wear: P45B 26.3 / 0 (on the edge: 0 to 10 min depending on rounding), 30.3 / 34.8; P60B 29.8 / 11.3, 35.8 / 35.7.
P60B at 90% with no credit for its lower resistance: 35.7 / 34.5. At 260 kg (P45B, 80%) the multicopter wins 78%.
- Resistance growth each layout tolerates (fixed nominal design, worn hot, same multiple all flight): multicopter loses under 1 min up to
  1.74 (P45B), 2-3 min by then with the P60B, and still flies at 3.0. Winged loses 8-9 min at 1.41 on the P45B at 90% and is grounded by
  1.74-2.0.
- Winged: 95 kg pilot or 10 kg extra body cannot fly. Multicopter 19.7 and 23.7. Pessimistic airframe: nothing flies.
- Liquid cooling still never earns its mass.

## Wear (ageing.py, results/ageing.json, `run.py wear`)
Source: CMU eVTOL dataset, 22 Sony VTC6 18650 cells flown through takeoff, cruise and landing to end of life; 20 used (07 and 23 were never
fully charged). Median (P10-P90) resistance growth, found by replaying each worn cell's flights in the circuit model as pack.py uses it:
| capacity left | landing hover | takeoff hover | cells |
|---|---|---|---|
| 95% | 1.03 | 1.07 | 20 |
| 90% | 1.13 (1.09-1.14) | 1.26 (1.24-1.31) | 20 |
| 85% | 1.27 (1.21-1.35) | 1.49 (1.44-1.55) | 19 |
| 80% | 1.41 (1.38-1.48) | 1.74 (1.62-1.87) | 9 |
- pack.RETIRE uses the takeoff value in the takeoff hover and the landing value after it. "harsh" uses the takeoff value throughout.
- 80% is a survivor's number: 11 of 20 never got there, 8 of them by hitting the 2.5 V cutoff in flight (3 records just stop). Their last
  landings needed 1.56-1.75, so harsh wear, not the median, describes a cell about to fail. At 90% no cell of the 20 had failed.
- Landing voltage miss of the one-multiplier model: 5-95% range -37 to +26 mV. On 69 landings ending below 30% charge (lowest 18%): -57 to +13.
  This is a fit residual, not a blind test. Astra's leave-one-cell-out check at 18-25% charge gave -40 to +58 mV.
- The dataset's own small-current "impedance" shows only 1.03 at 90%: it misses the growth that matters. Measure at hover current.
- Price of retiring at 90%: about 36% of the missions the same cell flies to 80% or failure (VTC6 on its own duty; not a life claim for our pack).
- NOT known: whether the P45B, P50B or P60B wear like a VTC6. The multiplier also absorbs changes in the voltage curve, so its heat is approximate.
Old guesses were 1.25 at 90% and 1.5 at 80%, whole flight.

## Newer cells: what is and is not known
Capacity, mass and voltage curves come from Molicel datasheets (P50B v1.1, P60B v0.1; curve numbers via lemonergy.com, CC BY 4.0).
Newer cells sag earlier: at 20% charge the open-circuit voltage is about 0.15 V (P50B) and 0.24 V (P60B) below the P45B's, so scaling
the P45B by capacity alone overstates them. P50B resistance (0.91x) comes from its rate curves; P60B's (0.85x) is only a quoted number.
The P60B's 6.0 Ah is quoted to 1.8 V; 5.8 Ah to 2.5 V is used. The 1C rate of its 45 degC curve is ASSUMED. Heat capacity,
temperature dependence are ASSUMED equal to the P45B, and wear equal to the VTC6. Gate before promotion: measured P60B voltage and temperature on the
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
- Ceiling with NO resistance penalty, winged / multicopter: 1.15x 25.8 / 27.3; 1.3x 26.7 / 28.0; 1.5x 27.5 / 28.7 (stock 24.8 / 26.5).
- Specific energy at 70 g with R x Ah constant: 300 Wh/kg cell 45 / 35 min; 400: 66 / 48; 500: 86 / 61; 625: 110 / 77.
- +25% resistance: winged cannot fly, multicopter 26.3.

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
- Heat loss from cells to air inside a pack is ASSUMED at half the module's value (range 0-1); none gives winged 14.3 min.
- Cell spread and pack overhead are ASSUMED; wear is measured on a different cell. Only one winged family (tandem, 8 fixed rotors) was searched.
- Cold day not covered: the cell model is weak below 25 degC, so assume the pack is preheated.

## Next action
Bench test, which simulation cannot replace: P60B (or P50B) single cells on the multicopter mission at 25-45 degC, fresh and aged to 90%
capacity, logging voltage and temperature at hover current. Pass if hover resistance growth at 90% is at most 1.26 and the fresh voltage
matches the datasheet-based model within 50 mV. If only simulation is wanted: narrow airframe mass, now the largest unknown.
