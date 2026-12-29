# Test request: battery pack for a one-person electric multicopter

> **ON HOLD, 2026-12-29. Do not send.** The flight model was corrected against two real aircraft: cruise takes more power than the load tables below assume, and a
> different cell (Amprius SA88 pouch) now flies much longer. Loads, cell counts and flight times below are out of date until the cell is chosen.

Purpose: find out whether a light pack can stop a cell fire from spreading, and whether the cells deliver the flight we calculate.
Our simulations set the weight targets below. They say nothing about whether a pack is safe. Tests run cheapest first; each has a stop rule.
Cell fires release toxic, flammable gas. All fire tests belong in a battery abuse laboratory, under its own safety rules.

## Designs to test
Both designs: one fuse per cell, shields at both cell ends, 40 mm vent space, flame trap, hose overboard, fire liner on two faces, four independent packs.
A = metal block: aluminium 6061, bore about 22.2 mm, 0.75 mm web, mica wrap, soft pad under the base.
B = glass-fibre sleeves: 0.75 mm wall, 72 mm long, 8 g each.
| 21700 cell, Molicel | A, P60B | B, P60B | A, P45B (fallback) | B, P45B (fallback) |
|---|---|---|---|---|
| Cells, each pack (series x parallel) | 105 x 2 | 110 x 2 | 111 x 2 | 110 x 2 |
| Cells, four packs | 840 | 880 | 888 | 880 |
| Full voltage | 441 V | 462 V | 466 V | 462 V |
| Takeoff weight | 280 kg | 275 kg | 280 kg | 270 kg |
| Housing, four packs together, at most | 29.0 kg | 22.5 kg | 30.3 kg | 22.5 kg |
| Shield for pilot and parachute, on the aircraft | 0.9 kg | 0.9 kg | 0.9 kg | 0.9 kg |
| Calculated flight, cells at 25 degC in 35 degC air | 21.0 min | 23.5 min | 18.3 min | 19.2 min |
Switching to the P45B means new drawings and a new schedule for tests 3 and 4.

The sleeves are calculated to fly longer; which design holds a fire better is unknown. Please test both through test 3. Only the better one goes to test 4.
First step, no testing: a dimensioned drawing of each pack with weights. The block's outer edge is uncertain: we count 15 g per cell, a plain
rectangular block may need 17-18 g, which costs about 1 min.

## Load profiles per cell (hot day, 1.10 kg/m3 air). Please program the exact values: the designs end close to their heat limit
| | A, P60B | B, P60B | A, P45B | B, P45B |
|---|---|---|---|---|
| 1 Take-off hover, 75 s | 49.723 W | 46.290 W | 47.036 W | 45.125 W |
| 2 Cruise | 29.138 W, 1080 s | 27.157 W, 1230 s | 27.563 W, 920 s | 26.508 W, 970 s |
| Normal: 3 landing hover 105 s, 4 climb-out 60 s, 5 second landing 105 s | 49.723 W | 46.290 W | 47.036 W | 45.125 W |
| Emergency instead of 3-5: 3 hover on three packs, 15 s | 66.297 W | 61.720 W | 62.715 W | 60.167 W |
| 4 cruise on three packs, 180 s | 47.825 W | 43.477 W | 45.240 W | 42.779 W |
| 5 landing on three packs, 105 s | 66.297 W | 61.720 W | 62.715 W | 60.167 W |
| Our calculation, aged cell: charge and surface at the end of the cruise | 49%, 39 degC | 46%, 40 degC | 47%, 38 degC | 46%, 39 degC |
| Hottest point in the emergency | 59.7 degC | 59.8 degC | 59.6 degC | 59.9 degC |
Power is what leaves the pack AFTER its wiring. We assume 2.0 mohm of wiring per cell. On a single cell, let the tester add this loss: cell power =
table power + current squared x 2.0 mohm. Charge left at least: 20% at the first normal landing, 5% at the end of either profile.

## Test 1. Single cells, electrical. No fire
- 5 fresh P60B and 5 P45B; then the same cells aged on their own flight profile to 90% of their capacity.
- 1a, measuring only, no cell is rejected here: constant-current and pulse tests plus the hover and cruise loads at 25, 35 and 45 degC, fresh and aged.
  Our model counts as confirmed if the root-mean-square voltage error at the terminals, on the flight loads between 100% and 20% charge, is at most
  50 mV. If not, we refit the model and recalculate. (It is known to miss by 100-120 mV at the empty end of constant 3C and 10C discharges.)
- 1b, the flight, with aged cells: cell at 25 degC, air at 35 degC, cell held in a sample of its own block or sleeve; the laboratory proposes and records the
  thermal boundary. Fly each cell's own column, once normal and once with the emergency. Pass: charge left as above, at least 2.5 V at the
  terminals, at least 2.8 V after the 2.0 mohm, surface at most 60 degC. Between 60 and 70 degC the cell is not rejected; we shorten the flight.
  Stop at 70 degC.
- Log voltage, current and surface temperature at top, middle and bottom at 1 Hz or faster.
- Resistance growth at 90% capacity: we assume 1.26 times in the take-off hover and 1.13 times after it. At most 1.26 in take-off passes, but we
  recalculate with whatever is measured: 1.26 throughout costs 1.2-1.3 min.
- Stop rule: a P60B that fails 1b on charge, voltage or the 70 degC stop is dropped in favour of the P45B, and we recalculate.

## Test 1c. Heated module: how much heat does the housing soak up?
- One module of at least 19 cells per design, built as intended, no fire: run test 1b and log cell, block or sleeve, and case temperatures. Measure the real
  wiring loss, and check at least 2.8 V per series cell after the wiring.
- We assume every gram of the block or sleeve warms up with its cell. If none did, the flight would be 19.2 min (A) or 22.2 min (B).

## Test 2. Single cells, fire
- Both cells. At least 10 per condition: full charge and 50% charge; heater in the middle and near the base. Some aged cells.
- Measure trigger temperature, total heat, share left in the cell body, mass and gas thrown out, and where the case opens (top, groove, side, base).
- We assume 48 kJ left in a P60B body and 38 kJ in a P45B (scaled from a NASA value for another 21700 cell). In one NASA sample of P45B cells, 20%
  opened at the base and 13% failed in ways NASA calls unacceptable, mostly at the groove. We found no public fire data for the P60B.
- Result decides the worst charge, trigger and position for test 3. More than 60 kJ in the body: pause and review both designs with us.

## Test 3. Clusters: does one burning cell set off its neighbours? (screening)
- At least 19 cells, unmodified except the trigger, electrically connected as in the pack with fuses, in both designs, in the worst condition from test 2.
- Start at 60 degC (EASA: 55 degC or the highest operating temperature, whichever is higher). Trigger at centre, edge and corner.
- Prove that the trigger cell really went into thermal runaway; otherwise the test does not count. Record every neighbour's temperature and voltage
  for 8 hours.
- Pass: no other cell goes into thermal runaway in any test, shown by temperature and voltage. No visible flame is not enough.
- Extra, our own harder test, not an EASA requirement: two adjacent cells within 30 s of each other.
- Why both designs need the test: if the heat left in the burning body were shared evenly by the ring of neighbours, starting at 60 degC, they would reach

  | burning cells | A, P60B | A, P45B | B, P60B | B, P45B |
  |---|---|---|---|---|
  | 1 | 149 degC | 133 degC | 157 degC | 140 degC |
  | 2 | 192 degC | 168 degC | 205 degC | 180 degC |

  These are averages without losses, not predictions and not a ranking. The hottest neighbour gets hotter: a corner cell shares its heat with only three
  neighbours. Gas and flame are not included. The separator starts to melt at about 130 degC; published runaway of a similar Molicel cell starts at 210-220 degC.
- Number of tests: 10 clean tests in a row still allow a true failure rate of 26% (95% confidence); 29 are needed to show less than 10%.

## Test 4. Full pack, vibrated and aged, installed as in the aircraft
- a) One cell, worst case from test 3, whole installation settled at 60 degC. Pass: no other cell in runaway, no case rupture, no flame outside, gas only
  through the hose, for 8 hours; no cell of the other packs above 70 degC, and those packs still work.
- b) A fire of many cells: burning pack settled at 60 degC, all target cells in proven runaway within about one minute. EASA asks for at least 20% of the
  cells in the battery system:

  | cells to set off | A, P60B | B, P60B | A, P45B | B, P45B |
  |---|---|---|---|---|
  | four packs count as one system | 168 | 176 | 178 | 176 |
  | each pack counts alone | 42 | 44 | 45 | 44 |

  Which one applies depends on how independent the packs are. Agree it with a certification specialist before ordering cells.
- Test b) needs two set-ups of the other three packs, because the worst case for fire and for flight differ:
  - Fire: other packs full, settled at 60 degC, not loaded. Pass: for 12 minutes from the first cell none of their cells goes into runaway.
  - Flight: other packs aged to 90% capacity, at the charge and temperature from the load table for the end of the cruise. At the first cell they fly the
    5-minute emergency profile, then rest for 7 minutes. Pass: full power for the 5 minutes, voltage and charge limits as in test 1, no cell above
    70 degC. Above 60 degC we shorten the flight: the calculation leaves no room for heat from the fire.
- Pass for both, for the full 12 minutes (5 of flight, 1 to get clear; the factor 2 is our choice):
  - The burning pack is cut off, and the warning reaches the pilot within 15 s.
  - Frame, motor controls and their wiring, and the parachute with its release and lines keep working.
  - Heat, flame, fragments and harmful gas at the pilot's position stay within limits the laboratory sets for a person without breathing protection.
  - The way out of the seat stays usable.
- Run b) with airflow as under the rotors, in hover, forward flight and on the ground. Record gas flow, pressure in the case, and heat and gas at the
  pilot's position.

## What the results change
| Result | What we do |
|---|---|
| Only the block passes test 3 | Build the block, about 21 min |
| Only the sleeves pass | Build the sleeves, about 23 min |
| Both pass | Choose by measured weight, flight temperature and temperature margin of the neighbours |
| P60B fails, P45B passes | Flight drops to about 18 min (A) or 19 min (B) |
| Neither passes at this weight | No crewed flight until a heavier design passes; it will fly shorter |
| Test 4b fails | Redesign liner, vent and shield; their weight in our table is a guess |

EASA text: MOC-3 SC-VTOL Issue 2, 21 June 2023, sections 7(a) and 7(b). It is written for the enhanced category of VTOL aircraft; we use it as a
yardstick, not as our certification basis. Prices and dates are not included; ask at least two laboratories.
