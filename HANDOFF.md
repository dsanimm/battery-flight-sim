# Handoff

Status: 2026-12-30, branch `perf/flight-time`, not merged. User chose the Amprius SA88 cell on 2026-12-30, on condition that it passes a fire test before anyone flies on it. Its clamped, fire-protected
housing is drawn part by part (`pack.PARTS`, concept "stack") and LAB_TEST_REQUEST.md is rewritten for it. Reference requirements unchanged: open multicopter, 95 kg pilot, parachute, landing
place always within 3 minutes, retired at 90%, fire housing. Best calculated design: **30.2 min** nominal, 27.2 (18-34) over random airframes: six packs, four stacked rotor pairs, one pair in front.
With two pairs in front and raised rear rotors 26.7; 23.6 (17-31). Plan for 23 min (heavy stack) until a fire test shows that the cell only runs away at about 219 degC or higher.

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


## Current result (results/: sizing, choices_*, budget, stress_*, protect, options, finalists)
All minutes are TOTAL AIRBORNE time including 3 min of takeoff and landing hover, without the emergency time. Everything before 2026-12-29 (tags up to fire-housing) used a cruise
model without the wakes of the other rotors and is too optimistic: do not compare. Those tables are in git (tag fire-housing).

280 kg, retired at 90%, pack cooled to 25 degC before flight, housing 0.51 kg per kg of cells unless noted (used to compare layouts; the drawn SA88 housing is in the next section and replaces it); random = median (P10-P90) of 96 airframes, none failed to fly:
| design | nominal | random airframes | reach 25 min |
|---|---|---|---|
| P60B, four sleeve packs (step 2) | 15.3 | 14.2 (10-18) | 0 of 96 |
| same, one pair in front | 20.2 | 18.3 (14-22) | 0 |
| SA88, six packs | 25.8 | 24.6 (20-28) | 43 |
| SA88, rear rotors raised 0.6 m | 28.3 | 26.0 (21-31) | 59 |
| **SA88, one pair in front** | **32.2** | 29.7 (24-34) | 83 |
| same with 6:1 gears (no such drive found on sale) | 38.2 | 35.7 (32-40) | 96 |
| SA88, open winged frame, four packs | 32.0 | 29.5 (19-39) | 70 |
| same with gears | 37.0 | 33.1 (22-42) | 81 |
Best design in numbers: 630 cells (105 in series, six packs of one string), battery 96 kg with housing, eight 2.01 m rotors, 44.2 kW hover, 25.2 kW at 18 m/s. Heat during the landing
after losing a pack ends the flight. The helicopter cannot fly in 54% of airframes with SA88, the closed winged design in 100%.

Best design, one change at a time (nominal): housing 0.36 instead of 0.51 kg per kg 36.5, 0.65 26.8, 0.80 (five packs) 23.3 | cruise power +0%
instead of +10% 36.5, +30% 25.5 | worn resistance growth 1.5 times larger 28.2 | not cooled before flight 31.0 | pilot 105 kg 24.5 | gap inside the stacked pairs 0.15-0.4 instead of 0.25 rotor diameters 32.0-32.8.
Price of our own rules (nothing was changed): no parachute 36.5 | retired at 95% 34.7 | 60 s instead of 120 s of landing hover 33.4 | 6 m wide instead of 5 m 33.0.
P60B reference without cooling or raised rotors: 8.5 | light pack without fire protection 20.3 | no parachute 12.0 | 80 kg pilot 14.7 | landing within 1 min 13.3.
P60B housing budget (`run.py budget`): four packs, 20 min needs a housing of at most 0.217 at nominal heat loss to air (0.146 with none, 0.243 with the module's full loss); 25 min 0.114 (impossible, 0.157); 30 min impossible.

## SA88 housing: clamped stacks (`run.py protect stack`, `run.py loads`, firecheck.py; results/protect.json, loads.json)
One pack = 100 cells in series, three clamped stacks of 33-34. Every cell: 0.3 mm aluminium fin, 2.5 mm aerogel, 0.2 mm mica paper; the two outermost at each end 0.5 and 3 mm. Two 1.25 mm side walls carry the
clamping force (1580 N) and spread the heat; two 100 g end plates. Nominal housing 35.3 kg for 59.1 kg of cells = 0.60 (light 0.36, heavy 0.97). Independent check: X-57 ratio 0.51 + 0.06 for the clamp.
Largest parts: fins 5.0 kg, aerogel and mica 4.6, side walls 4.5, end plates 3.8, monitoring 3.6, case 3.3, cables 3.3, vents 2.4.
| SA88, cooled, one pair in front | light parts | nominal | heavy parts |
|---|---|---|---|
| five packs | 31.5 | 28.8 | 21.8 |
| **six packs** | 36.7 | **30.2** | 12.8 |
| seven packs | 37.5 | 21.5 | no room |
- Random airframes (96), six packs: 27.2 (18-34), 58 reach 25 min, 81 reach 20. Raised rear rotors: 23.6 (17-31), 44 and 76. Housing weight is now the main driver. If the drawing comes out heavy, go to five packs.
- One change at a time: not cooled 30.2 | no heat soak 30.0 | no heat loss to air 30.3 | two pairs in front, not raised 25.8 | 0.1 V more voltage margin 28.3, 0.2 V 26.0 | worn resistance 1.5 times larger 27.8, with 0.2 V 23.8 |
  pilot 105 kg 21.8 | 6:1 gears 36.3. The voltage of the worn cell at touchdown after losing a pack now ends the flight (2.81 V, 57 degC), not heat.
- Heat check (firecheck.py), REJECT-ONLY: one cell burns, the others only warm up. It is not a fire-spread simulator and proves nothing about safety. It puts all ten Sandia stacks (3 Ah LCO pouches with and without metal
  plates) in the groups seen: no spread up to 189 degC, spread from 204. Limit used: 184, fixed with an earlier version; NOT raised when the corrected version gave 189. The limit does not carry over to another chemistry.
- SA88 neighbours, worst of all places for the fire to start, nominal parts: 178 degC average (end cell). Insulation 2 mm gave 186 with the fire in the third cell: the earlier check looked only at the middle and the ends. At 0.07 W/m/K
  instead of 0.045 in the hot aerogel 194: fails. Insulation without fins fails by far. Metal plates alone, scaled by Sandia's energy per heat capacity, would weigh about twice the cell.
- NOT known, decisive: (1) heat left in the body, ASSUMED 81 kJ of 127. If all of it stays (245 degC) the nominal stack fails; the heavy one (`firecheck.HEAVY`: 0.5 mm fins, 4 mm aerogel, 2 mm walls, 350 g plates; 181 degC then)
  flies 23.0 min with five packs. (2) The start temperature: NASA's overcharged cells began at 52 and 86 degC. Test 2 measures both.
- Astra, review round 1 of this step: six findings, all confirmed and fixed: third-cell trigger; lab request could pass a pack above 60 degC or on another design's loads; voltage at touchdown checked one step early (all tables
  rerun, at most -0.2 min); heavy parts used nominal sizes; Sandia inputs (45 kJ, larger plates); overlapping lab decisions.
- Review round 2 (last; Sonnet 5.6, because Astra's quota ran out until 2027-01-05): three findings on the lab request, all reproduced and fixed. (a) The hottest layer inside the neighbour is 199 degC where its average is 178
  (heavy stack 156 and 137), so test 2 now compares the start temperature with the hottest layer. (b) Start temperature only from slow, uniform heating. (c) If the six packs count as ONE system, EASA's 20% takes cells of two packs:
  with two packs lost the flight drops to 27.0 min (raised rear rotors 22.8). Our own requirement is a fire in one pack.
- Consequence of (a): with 81 kJ and the 20 degC margin, the nominal stack goes to test 3 only if the SA88 starts at 219 degC or higher; the heavy one from 176. Many lithium cells start lower than 219, so plan for the heavy stack
  (23.0 min) until test 2 is done.

## Step 2: two protected packs, part by part (`run.py protect`, results/protect.json)
pack.PARTS lists every housing part once: ordinary, against spread from one cell, against a multi-cell fire. P60B, nominal airframe, corrected model:
| concept | packs | housing kg | min, not cooled | min, cooled to 25 degC | light - heavy parts |
|---|---|---|---|---|---|
| metal block | 4 | 31.4 | 11.8 | 14.3 | 17.0 - 9.2 |
| sleeves | 4 | 23.6 | 13.7 | 15.3 | 20.2 - 12.0 |
| metal block | 8 | 37.7 | 12.8 | 14.8 | 18.3 - 5.3 |
| sleeves | 8 | 30.5 | 12.8 | 15.5 | 18.3 - 9.2 |
P45B, four packs, cooled: block 11.7, sleeves 15.3.
- These housings are for round cells; the SA88 has its own, above.
- Minutes in the bullets below come from the old cruise model unless marked; the ranking of the two concepts still holds.
- Gate (fixed before the run): both concepts miss 25 min with nominal parts, so 25 min is dropped. Eight packs do not pay: every pack needs its own
  case, vent and electronics, and losing a motor binds instead.
- One change at a time, four packs, cooled (block / sleeves), corrected model: half the heat soak 13.2 / 14.7; none 11.7 / 14.0; no heat loss to air 13.8 / 15.0;
  take-off wear all flight 12.7 / 13.7; block at 18 g per cell instead of 15 g 14.0.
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

## Relay: perf flight-time
Status: COMPLETE (2026-12-30)
Goal: most minutes in the air under the requirements above. "Correct" = no requirement, limit or own rule loosened, no rosier input without evidence. Win = 2% more nominal minutes.
Model: claude-opus-5-6, one thread (R1), T3 thread of this project. Oracle: `pytest` (40 tests) plus `run.py stress`. The model is deterministic with a 10 s time step, so there is no timing noise.

| step | class | multicopter, nominal min | note |
|---|---|---|---|
| start (step 2) | | 23.5 | P60B, four sleeve packs, cooled, old model |
| drive losses fitted to maker tables; motor weight and tip speed free | correction + design | 28.2 | blind check on a stacked pair 7-22% cautious |
| rotors slow down in forward flight; rotor wash on the arms | correction | 25.3 | NASA wind tunnel; +17-22% lift against 21% measured |
| wakes of the other rotors; cruise allowance; review fixes | correction | 15.3 | Munk far-wake theory; Jetson ONE then flies 19 min, maker says about 20 |
| **Amprius SA88 cells, six packs** | design | 25.8 | +69% |
| rear rotors raised | design | 28.3 | +10%; fallback if one pair in front is refused |
| **one pair in front** | design | **32.2** | +25% on 25.8, +14% on raised rotors. For gaps of 0.15-0.4 D inside the pairs: 32.0-32.8 against 25.8-28.3 and 26.8-28.7 |

Outside evidence for one pair in front, not used to build the model: DLR wind tunnel, four SINGLE rotors (https://elib.dlr.de/207785/1/s9.pdf ,
https://elib.dlr.de/223961/1/ELIB-Eintrag-2025-KostekA-223961-PaperPublished.pdf ). One rotor in front makes up to 5% more thrust than isolated rotors, best at 1.2 D; two in front lose at every
spacing; raising the rear rotors helps two in front (up to +5%); raising the last rotor hurts one in front. In DLR's conditions our theory agrees at 1.2 D (gain 1%) but NOT at 0.96-1.05 D, where
it favours two in front. So DLR supports the direction of the choice; the SIZE of the gain is theory for stacked pairs (our loiter condition differs from DLR's). Astra integrated the stacked-pair
wakes separately and got the same factor. If one pair in front cost 21% cruise power allowance instead of 10%, the gain over raised rotors would be gone. NOT tested by anyone we found: STACKED pairs, our size.
DLR also cites 30% less pitch and roll authority with one arm in front. The motor-out trim is the hover trim and does not depend on heading; forward-flight control after a motor loss is NOT modelled.
One pair in front means rotors straight ahead of the pilot; hub distance and clearance to the pilot are the same as with two in front. No aircraft on sale is flown that way.

SA88 facts (results/maker_curves.json, traced from the maker's catalog p.11, https://amprius.com/documents/Amprius_Product_Catalog.pdf ): 10.2 Ah, 98.5 g maximum, 365 Wh/kg, 10C, 30 PSI clamping,
200 cycles to 80%. Fitted on 1C, 2C, 4C; held-out 6C, 8C, 10C missed by 20-48 mV; the best design's worst emergency peaks at 31 A per cell (3.1C; 3.4C on worn capacity). NOT known: any independent test, any fire test, wear, temperature dependence
(ASSUMED like the P45B/VTC6). A similar 410 Wh/kg Amprius cell peaked at 535-734 degC after overcharge
(https://ntrs.nasa.gov/api/citations/20230001656/downloads/NASA%20Glenn_IAPG%20Safety%20Panel_Feb2023_final.pdf). A pouch has two large neighbours, so a burning cell heats them more.

Ledger (all R1; tokens UNRECORDED):
- KILLED: tip speed alone; 12 rotors (28.5); flat rotors; other pack counts (5: 28.5, 7: 26.2); hubs 1.4 / 1.55 D apart (30.5 / 25.8); in-between headings (theory table: at most 0.4%
  better, 45 deg is the worst); one pair in front with raised rear rotors (33.0 at 0.15 D, but DLR measured a loss; 31.2 at 0.3 D); taller stacks (0.4 D: 32.5); streamlining (even 20% less drag for free gives only 33.5); wiring; cooling below 25 degC; P50B; SA08;
  water or phase-change cooling; heavier steps in takeoff weight; helicopter; wing plus stacked rotors; overlapping rotors; dropping a burning pack; trapezoid layouts; 400 Wh/kg SA03 (1C only).
- Astra, oracle A: rotors slow down in forward flight, ACCEPTED; "full 3 min diversion just before touchdown" REJECTED (the landing place is below). Fable, oracle B: wakes of the other rotors, ACCEPTED;
  400 Wh/kg cell REJECTED (datasheet: 1C). Third oracle skipped (Neon only through a paid provider).
- Astra, review round 1 (given no ranking, so also the ranking-blind audit): seven findings, all fixed.
- Astra, review round 2 (last): six findings, all fixed and everything rerun: wake table too coarse (-20 s on the best design); DLR agreement overstated; wider spacing changed the body weight inferred from
  the Jetson ONE; helicopters charged for raised rotors; crash on a pouch cell in a cylinder housing; three statements here. It confirmed wake factor, width, emergencies, and that one pair in front wins.
Near-misses, each blocked by missing evidence, not by the model:
- Hubs 1.2 D apart instead of 1.05: 34.0 min, but over gaps of 0.15-0.4 D inside the pairs 31.5-34.0 against 32.0-32.8 (mean +1.6%, below the 2% bar). NOT counted. A test of stacked pairs decides it.
- Gears 6:1 (38.3): no geared drive with published weight and power found. Dead if it loses 8% of peak power.
- Open winged frame (32.0; 37.0 geared): passes the old promotion gate, but 10 kg more frame gives 20.3 and 1.4 times heavier wings 18.5. No real aircraft behind its frame weight; up to 8 m wide.
- Lighter pouch housing (0.36: 36.5): drawn since; light parts give 36.7, but fail the heat check. Tenpower 60XG: no data.
Stop checklist: P1 ladder used up, no new testable idea; P2 near-misses above retested on the final model; E2 non-wins since the last win: 10 (hubs 1.2, 1.4 and 1.55 D apart, 12 rotors, five and seven packs, raised
rear rotors, taller stack, in-between headings, less drag). What limits the flight: heat of the worn, hot pack in the landing after a pack is lost
and 3 min flown (48 degC after the 3 min, 59.9 at touchdown, limit 60).
Reopen when: a fire or load test of the SA88 exists; a geared drive with data appears; a wind-tunnel test of stacked pairs contradicts the wake factor; the user changes a rule.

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
Circuit model and geometry only, OLD flight model (reference design with the P45B at 90%, re-optimised at every point):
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
- Rotor wakes: idealised thin sheets, checked on single rotors only. Stacked pairs and forward-flight control after a motor loss are untested. The random airframes keep the gap inside the pairs fixed.
- SA88: maker's curves only; fire, wear and temperature behaviour ASSUMED. The housing exists on paper only.
- Worn-cell voltage: the BattLab flight study (other machine; local copy ~/.t3/tools/agni-simulators/batlib/docs/flight/README.md) replayed VTC6 cells its model had not seen. Landing voltage was off by 97 and
  197 mV rms on two old cells, and the limit came later in the model than in the test. Our own miss (-57 to +26 mV) is a fit residual at 90% capacity, so it does not refute this. Effect on the
  design: see the SA88 housing section.
- Clamping: now in pack.PARTS, 6% of cell weight, inside the 2.8-11% that two designs give for stacks of 20 at 0.36 MPa (github.com/dsanimm/battery-energy-density, study/ideas100/measured/g6_pressure_mass/out.txt).
- One real aircraft per layout sets the body. Jetson ONE has a parachute but its 55 kg may or may not include it; ASSUMED not. If it does, the multicopter flies longer.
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
User to decide: accept a rotor pair straight ahead of the pilot, or fall back to raised rear rotors (26.7 min). Both load profiles are in the lab request.
Then: a dimensioned drawing of one pack with weights; ask Amprius the four questions in the lab request; send it to two laboratories. Cheapest decisive tests: test 2 (heat left in the body and start temperature of single
clamped cells) and 1b (one aged SA88 on the emergency load); a small bench test of four stacked rotor pairs with one and two pairs in front.
