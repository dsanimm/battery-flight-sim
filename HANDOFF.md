# Handoff

Status: Phase 2 complete (2026-12-23). Next: Phase 3, pending the user's choice of design direction.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow; takeoff weight cap 280 kg (user decisions).

## Phase 2 result (results/sizing.json, stress_280.json, stress_260.json, finalists.json)
Gate met with nominal and optimistic airframes: buildable designs pass all five cases. Not met with every estimate
pessimistic at once (nothing flies). Minutes that pass all cases at 280 kg, nominal: winged 33.0, multicopter 27.5,
helicopter 24.8. Over 96 random airframes: winged best in 54%, multicopter 38%, helicopter 8%; medians 26.4, 26.6, 23.8;
P10-P90 winged 15-39, multicopter 22-30. So winged vs multicopter is undecided at 280 kg; the multicopter is the safer bet
and wins clearly at 260 kg and below.
- Winged is a cliff: 10 kg extra body mass 33.0 -> 16.7; a 95 kg pilot cannot fly. Multicopter 24.5 and 21.3.
- Binding case is always the worn battery (80% Ah, +50% R, ASSUMED).
- Liquid cooling never earned its mass (options: none, 15 g, 40 g coolant per cell on the measured plate).
- Better cell, minutes winged / multicopter: +15% Ah 39.8 / 32.0; -25% R 35.2 / 27.7; +15% Ah with +25% R 27.7 / 31.7.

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
- Heat loss from cells to air inside a pack is ASSUMED at half the module's value (range 0-1); none gives winged 26.2 min.
- Wear, cell spread and pack overhead are ASSUMED. Only one winged family (tandem, 8 fixed rotors) was searched.
- Cold day not covered: the cell model is weak below 25 degC, so assume the pack is preheated.

## Next action
Phase 3: does a different electrode loading lengthen the flight? First run the loading-transfer falsification test
(https://data.mendeley.com/datasets/wwhm2frfmy/1). A thicker, higher-energy electrode favours the multicopter; the winged
design needs low resistance as well. Kill Phase 3 if the transfer test fails or the paired gain stays below 3%.
