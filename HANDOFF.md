# Handoff

Status: Phases 1-3, the rescue round, the wear study and the airframe weight study are complete (2026-12-23). The electrode model FAILED its
blind test. Best route: open multicopter, newer commercial cell, retired at 90% capacity. Weights now come from published hardware.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow; takeoff weight cap 280 kg (user decisions).

## Current result (sizing, choices_*, stress_*, options, finalists, cellmap in results/)
All minutes are TOTAL AIRBORNE time including 3 min of takeoff and landing hover; subtract 3 for cruise. 80 kg pilot.
"worn hot" (worn battery on a hot day) is the binding case for almost every design.

Median (P10-P90) over 96 random airframes at 280 kg, all six cases:
| cell, retire at | winged | multicopter | helicopter | best layout W/M/H | winged cannot fly |
|---|---|---|---|---|---|
| P45B, 80% | 18.3 (0-37) | 30.2 (28-33) | 28.2 (24-32) | 22 / 64 / 15% | 39% |
| P45B, 90% | 33.4 (20-48) | 34.4 (32-38) | 32.0 (28-36) | 46 / 43 / 11% | 3% |
| P50B, 80% | 23.0 (0-40) | 32.7 (30-36) | 30.2 (26-34) | 20 / 62 / 18% | 28% |
| P50B, 90% | 35.6 (23-52) | 37.3 (34-40) | 34.4 (30-39) | 45 / 44 / 11% | 1% |
| P60B, 80% | 22.0 (0-40) | 35.5 (33-39) | 32.9 (28-37) | 17 / 68 / 16% | 36% |
| P60B, 90% | 36.7 (22-55) | 40.5 (37-44) | 37.4 (33-42) | 39 / 49 / 12% | 4% |
| P45B, 80%, harsh wear | 0 (0-28) | 30.0 (27-33) | 27.9 (23-32) | 4 / 79 / 17% | 69% |
| P60B, 90%, harsh wear | 33.5 (4-52) | 40.3 (37-44) | 37.4 (32-42) | 29 / 59 / 11% | 10% |
Nominal minutes multicopter / helicopter / winged: P60B at 90% 41.2 / 37.8 / 39.5; P45B at 80% 30.7 / 28.7 / 23.0. At 260 kg (P45B, 80%) the
multicopter wins 89%. Before the weight study (tag wear-measured) P60B at 90% was 33.8 multicopter, 34.7 winged, and winged won 51%.
- The multicopter is the default: it always flies, and its spread is small. Winged is the gamble (P60B at 90%): more than 10 min ahead in 15 of
  96 worlds (best +20), more than 10 min behind in 25 (worst -41). Extra body weight of 2 / 5 / 10 kg cuts it from 39.5 to 35 / 31 / 13 min.
- Nominal weights, kg, P45B at 80% (body / wing / booms / rotors / drive / parachute / battery): multicopter 21 / 0 / 10 / 13 / 33 / 9.5 / 108;
  winged 52 / 32 / 5 / 5 / 29 / 9.5 / 62; helicopter 46 / 0 / 0 / 35 / 24 / 0 / 91. All add 5 kg systems and an 80 kg pilot.
- What drives the multicopter now: pack housing weight (rank correlation -0.81), then drag and body (about -0.33 each). Winged: body weight.
- Liquid cooling still never earns its mass.

### What our own choices cost (`run.py choices`, nominal, P60B at 90%, minutes)
| choice | multicopter | helicopter | winged |
|---|---|---|---|
| open frame, light pack, parachute, 80 kg pilot | 41.2 | 37.8 | 39.5 |
| no parachute | 45.3 | none carried | 59.3 |
| closed shell | 30.2 | not modelled | already closed |
| enclosed cabin | cannot fly | not modelled | not modelled |
| fire-contained pack | 30.2 | 30.3 | cannot fly |
| 95 kg pilot | 35.0 | 31.7 | cannot fly |
| 110 kg pilot | 28.5 | 22.3 | cannot fly |
| fire-contained pack and 95 kg pilot | 26.2 | 21.7 | cannot fly |
| closed shell and fire-contained pack | 20.3 | not modelled | cannot fly |

## Weights (mission.py, `run.py anchors`)
- Parts from maker data: motors 13-18 N.m/kg at full throttle (T-Motor U15XXL PRO, U15XL PRO, U15XXL; ligpower.com), 20 optimistic;
  Hobbywing 400 V controllers 1.2 kg for about 27 kW; propellers 0.92 kg (62 in) to 1.72 kg (78 in); Galaxy GRS parachute 8.8-10.2 kg.
  Booms calculated from strength and stiffness. Wings: mean of the Nicolai and Raymer light-aircraft equations (tandem use unvalidated).
- Pack weight added to the cells: light 10/21/34%, fire-contained 40/51/65%. Light is anchored by OpenPPG paramotor packs, contained by
  NASA X-57 (225 to 149 Wh/kg). A light pack is NOT shown to contain a burning cell.
- Body = published weight without batteries of a real aircraft minus our modelled parts, redone for every random draw, scaled by weight^0.7:
  Jetson ONE (55 kg), Pivotal Helix (158 kg with 8 kWh), Mosquito Air (115 kg). So part errors cancel at the size of the real aircraft, and
  lighter parts imply a heavier body. Do not go back to independent body and part errors: Astra found 42 of 96 impossible Helix weights.
- Check on drive units that set none of the values: H15MD stacked pair 9.9 kg modelled, 9.8 published. P50M 8.9 modelled, 6.2 published: partly
  because the model asks for 94 N.m where the maker measured 77. A heavy part is not automatically a cautious one: it also makes the body
  lighter (pessimistic controllers alone give the multicopter +0.5 min). Both numbers were seen before the check's tip speed and the
  optimistic motor value were corrected, so this is a sanity check, not a blind test. The test only fails if the model is too LIGHT.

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
Still valid (circuit model and geometry only; airframe re-optimised at every point, nominal airframe, P45B at 80%, 280 kg, six cases):
- Ceiling with NO resistance penalty, winged / multicopter: 1.15x 24.0 / 31.7; 1.3x 24.8 / 32.3; 1.5x 25.8 / 33.5 (stock 23.0 / 30.7).
- Specific energy at 70 g with R x Ah constant: 300 Wh/kg cell 45 / 41 min; 400: 72 / 55; 500: 95 / 70; 625: 124 / 88.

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
- One real aircraft per layout sets the body. Jetson ONE has a parachute but its 55 kg may or may not include it; ASSUMED not. If it does, the
  multicopter gains 5 min (46.2 at P60B, 90%).
- The optimistic / nominal / pessimistic scenarios are illustrations, not limits. The optimistic 20 N.m/kg motor goes beyond the 18.0 on sale;
  using 18 leaves nominal unchanged and moves win shares by about 1 point (Astra's rerun).
- ASSUMED: Jetson ONE rotor size, Helix float weight, Mosquito gears and belts, the 0.85-1.25
  transfer factor, the smallest 400 V controller, avionics weight, helicopter rotor and drive weights, stacked-rotor loss 1.25.
- Best designs use larger rotors or longer wings than the aircraft and parts behind the weights.
- Heat loss from cells to air inside a pack is ASSUMED at half the module's value (range 0-1); none gives winged 7.0 min, others unchanged.
- Cell spread is ASSUMED; pack weight rests on two real packs; wear is measured on a different cell. Only one winged family (tandem, 8 fixed rotors) was searched.
- Cold day not covered: the cell model is weak below 25 degC, so assume the pack is preheated.

## Next action
User decisions first: open frame or shell, fire-contained pack or not, parachute, pilot weight. Together they move the result more than any
remaining uncertainty. In simulation the next unknown is pack housing: design the lightest housing that stops a cell fire spreading.
Bench test, which simulation cannot replace: P60B (or P50B) single cells on the multicopter mission at 25-45 degC, fresh and aged to 90%
capacity, logging voltage and temperature at hover current. Pass if hover resistance growth at 90% is at most 1.26 and the fresh voltage
matches the datasheet-based model within 50 mV.
