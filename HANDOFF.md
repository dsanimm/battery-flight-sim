# Handoff

Status: steps 1 and 2 of the fire-protection plan are complete (2026-12-23). Reference design: open multicopter, 95 kg pilot, parachute, P60B
retired at 90%, a landing place always within 3 minutes. With a housing drawn up part by part against fire and the pack cooled before flight it is
calculated at about 21 min (metal block) or 23 min (glass-fibre sleeves). 25 and 30 min are dropped as targets. LAB_TEST_REQUEST.md is ready to send.

## Question
Aircraft layout is a design variable: find what works best. Battery mass may grow; takeoff weight cap 280 kg (user decisions).

## Agreed requirements (user, and converged with Astra in two rounds, 2026-12-23)
- User: 95 kg pilot, parachute on every layout, landing place within 3 min at all times.
- Fire, level 1: one cell in thermal runaway sets off no other cell. Level 2: a fire of several cells in one pack leaves the pilot, the other
  packs, controls, structure, parachute and escape path protected for 6 min (15 s to notice and isolate, 3 min to divert, 105 s to land, 60 s to
  get clear); tests must show 12 min. The factor 2 is an engineering choice. Vents lead gas away from all of these. Only a burn test can prove it.
- Open frame. No crewed flight on a pack not shown to stop a cell fire. No fire-spread simulator until matching test data exists.
- Emergencies (one motor or one pack lost) happen to the worn battery on the hot day, at any moment from lift-off, with the 60 degC limit kept
  and 5% charge left at touchdown. Normal landings keep 20%, then must allow a climb-out and a second landing down to 5%.

## Current result (sizing, choices_*, budget, stress_*, options, finalists, cellmap in results/)
All minutes are TOTAL AIRBORNE time including 3 min of takeoff and landing hover, without the emergency time. Results before tag emergency-rules
(up to 41 min) used an 80 kg pilot, a light pack and mild emergencies. Do not compare them with these.

Median (P10-P90) over 96 random airframes, 280 kg, retired at 90%:
| case | multicopter | helicopter cannot fly | winged cannot fly | multicopter best in |
|---|---|---|---|---|
| P60B, reference | 14.7 (10-19) | 66% | 100% | 99% |
| P60B, eight packs | 16.0 (12-20) | 70% | 100% | 99% |
| P60B, harsh wear | 12.1 (7-17) | 70% | 100% | 99% |
| P45B | 13.2 (9-16) | 52% | 100% | 99% |
| P60B, open winged frame | 14.7 (10-19) | 66% | 96% | 99% |
Layout question closed for these requirements: the open winged version had to beat the multicopter's median and fail in at most 5% of draws.
It fails in 96%. Its body is an estimate (multicopter body + 10 kg) with no real aircraft behind it.

Nominal, one change at a time (`run.py choices`, multicopter): reference 16.7 | light pack without fire protection 22.7 | closed shell cannot
fly | no parachute 21.3 | 80 kg pilot 21.3 | landing place within 1 min 21.2, at once 21.2 | pack cooled to 25 degC before flight 18.5 |
eight packs 17.5 | both 19.0. Others (`finalists`): body 10 kg heavier 9.8 | retired at 80% 9.5 | no heat loss to air 13.3 | 70 degC limit 22.0.
- Heat after losing a pack is what ends the flight, not energy. With eight packs, losing a motor binds instead.
- Main drivers: housing weight (-0.58), body (-0.43), electrical efficiency (-0.38), stacked-rotor loss (-0.34).

Heaviest housing that still flies the target (`run.py budget`, nominal multicopter, P60B; kg per kg of cells, kg in brackets):
| target | four packs | eight packs | eight packs, full airflow |
|---|---|---|---|
| 20 min | 0.415 (27.4) | 0.434 (26.8) | 0.507 (29.8) |
| 25 min | 0.172 (14.7) | 0.258 (17.3) | 0.367 (23.8) |
| 30 min | 0.123 (10.8) | impossible | impossible |
"Full airflow" keeps all of the test module's heat loss instead of half. Eight-pack figures already allow 1.2 kg of switches per extra pack.
The one real contained pack is 0.51. The lightest tested fire part (sleeve, 8 g per cell) is 0.107 on a P60B; with the lightest ordinary
housing (0.10) that is 0.207 before vents or end protection. So 30 min is out, 25 min is out with four packs, and is open only with eight.
P45B, the only cell with fire data: 20 min needs 0.297 (four packs); 25 min 0.213 (four), impossible with eight.

Checks: the diversion result matches two separate calculations (17.8 min at 0.51 and 21.8 at 0.40, with the old rotor loss 1.25). The random-draw
shortlist matches an exhaustive search in 48 of 48 layout draws.

## Step 2: two protected packs, part by part (`run.py protect`, results/protect.json, stress_*four_packs_cooled.json)
pack.PARTS lists every housing part once: ordinary, against spread from one cell, against a multi-cell fire. P60B, nominal airframe:
| concept | packs | housing kg | min, not cooled | min, cooled to 25 degC | light - heavy parts | random airframes median (P10-P90) | reach 20 min |
|---|---|---|---|---|---|---|---|
| metal block | 4 | 29.9 | 19.7 | 21.0 | 26.2 - 12.5 | 19.5 (14-24) | 44 of 96 |
| sleeves | 4 | 23.4 | 21.7 | 23.5 | 26.5 - 18.0 | 21.5 (19-24) at 280 kg; 21.3 (18-25) at 275 kg | 76; 66 |
| metal block | 8 | 35.0 | 17.8 | 18.5 | 26.2 - 5.3 | | |
| sleeves | 8 | 29.2 | 20.0 | 22.2 | 27.3 - 11.0 | | |
P45B, four packs, cooled: block 18.3, sleeves 19.2.
- Gate (fixed before the run): both concepts miss 25 min with nominal parts, so 25 min is dropped. Eight packs do not pay: every pack needs its own
  case, vent and electronics, and losing a motor binds instead.
- One change at a time, four packs, cooled (block / sleeves): half the heat soak 20.0 / 22.8; none 19.2 / 22.2; no heat loss to air 20.7 / 23.2;
  take-off wear all flight 19.8 / 22.2; block at 18 g per cell instead of 15 g 20.2.
- Sleeves fly longer in every nominal setting. Fire behaviour is NOT ranked: the neighbour heat balance is a ring average, and cannot say which
  design holds a fire better. Both go to cluster tests; the earlier "block first" preference was withdrawn after review.
- Corrected after Astra's review: heat soak was credited to the block only (sleeves 22.2 -> 23.5); monitoring was charged twice for packs 5-8 (block 17.2 ->
  18.5, sleeves 19.3 -> 22.2, including the soak).
- The sleeves' lead is 10-220 s over the eight nominal pairs, so with eight packs or the P45B it can be within the model's 10 s step. Second review (last
  round) accepted the sizing and found five faults in the lab request, all corrected: exact load profiles, 5 min of power within 12 min of protection, P45B
  design listed, wiring loss and 2.8 V check, model error no longer rejects a cell.
- The designs end an emergency at 59.6-59.9 degC against the 60 degC limit. Heat from the burning pack is NOT in the model and would shorten the flight.
- Parts-table check: 25.6 g per cell for NASA's X-57 module, 22.9-24.3 g real. Parts marked ASSUMED in pack.PARTS are guesses; the vent, flame
  trap, liner and shield have no test evidence.

## Weights (mission.py, `run.py anchors`)
- Parts from maker data: motors 13-18 N.m/kg at full throttle (T-Motor U15XXL PRO, U15XL PRO, U15XXL; ligpower.com), 20 optimistic;
  Hobbywing 400 V controllers 1.2 kg for about 27 kW; propellers 0.92 kg (62 in) to 1.72 kg (78 in); Galaxy GRS parachute 8.8-10.2 kg.
  Booms calculated from strength and stiffness. Wings: mean of the Nicolai and Raymer light-aircraft equations (tandem use unvalidated).
- Pack weight added to the cells: light 10/21/34%, fire-contained 40/51/65%. Light is anchored by OpenPPG paramotor packs, contained by
  NASA X-57 (225 to 149 Wh/kg). A light pack is NOT shown to contain a burning cell.
- Body = published weight without batteries of a real aircraft minus our modelled parts, redone for every random draw, scaled by weight^0.7:
  Jetson ONE (55 kg), Pivotal Helix (158 kg with 8 kWh), Mosquito Air (115 kg). So part errors cancel at the size of the real aircraft, and
  lighter parts imply a heavier body. Do not go back to independent body and part errors: Astra found 42 of 96 impossible Helix weights.
- Check on drive units that set none of the values: H15MD stacked pair 10.0 kg modelled, 9.8 published. P50M 8.9 modelled, 6.2 published: partly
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
Circuit model and geometry only (reference design with the P45B at 90%, re-optimised at every point):
- Ceiling with NO resistance penalty: 1.15x 15.2, 1.3x 15.5, 1.5x 16.0 min (stock 14.7).
- Specific energy at 70 g with R x Ah constant: 300 Wh/kg cell 24 min; 400: 37; 500: 49; 625: 64. The winged design only flies from 625.

## Fire evidence
- Allen et al. 2025, https://wrap.warwick.ac.uk/id/eprint/193824/1/2025_JPS_JohnAllen.pdf : glass-fibre sleeves, 8 g per Molicel P45B cell. No neighbour
  failed in 4 of 4 sleeved seven-cell clusters, all failed in 2 of 2 bare ones. New cells, full charge, not connected, no cooling. 0 of 4 still
  allows about a 50% failure rate. A lead, not a design basis.
- NASA X-57 pack, 0.51 housing: https://ntrs.nasa.gov/api/citations/20210009584/downloads/AIAA_BatteryScaling.pdf . Single-cell containment only.
- X-57 module weight, 50-51 lb for 320 cells of 48 g; neighbours 93-113 degC in the test:
  https://ntrs.nasa.gov/api/citations/20180005737/downloads/20180005737.pdf .
- NASA 21700 scaling study, 19-cell block about 20 g per cell, body heat 41.8 kJ, interface layers matter a lot:
  https://www.nasa.gov/wp-content/uploads/2024/01/thermanl-analysis-projections-for-scale-up-from-18650-to-21700.pdf .
- NASA P45B ruptures, one sample: base 20%, unacceptable 13.3% (11.7% at the groove):
  https://ntrs.nasa.gov/api/citations/20250008706/downloads/Sidewall%20Rupture%20Characterization-%20Thicker%20Can%20F.pdf .
- No public abuse data found for the P60B.
- EASA MOC-3 SC-VTOL Issue 2 (21 June 2023), read by the reviewer, not by us (the site blocks our reader): ONE trigger cell for the spread test, 55 degC or
  hotter, 8 h watch; at least 20% of the cells of the battery system for the multi-cell test. The 2022 draft's cell pair is not in the final test.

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
  transfer factor, the smallest 400 V controller, avionics weight, helicopter rotor and drive weights, switches per extra pack, the whole open
  winged body. Stacked-rotor loss 1.22/1.28/1.41 is hover theory, used in forward flight too.
- Best designs use larger rotors or longer wings than the aircraft and parts behind the weights.
- Heat loss from cells to air inside a pack is ASSUMED at half the module's value (range 0-1): 13.3 / 16.7 / about 20 min. A sealed fire housing
  could lose it.
- Step 2 heat soak assumes the block or sleeve follows its cell; a loose fit gives less. Test 1c measures it.
- The hover climb-out is a stand-in for real climb power; motors are not checked for overheating during the diversion.
- Cell spread is ASSUMED; pack weight rests on two real packs; wear is measured on a different cell. Only one winged family (tandem, 8 fixed rotors) was searched.
- Cold day not covered: the cell model is weak below 25 degC, so assume the pack is preheated.

## Next action
The simulation work agreed for fire protection stops here. Only a burn test can show that a pack is safe. User to decide: send LAB_TEST_REQUEST.md to at least
two laboratories (test 1, 1c and 2 first). When data arrives: replace the ASSUMED values in pack.PARTS, pack.SOAK_SHARE and pack.RETIRE, rerun `protect`.
