# Test request: battery pack for a one-person electric multicopter

Purpose: find out whether a light, clamped pack of pouch cells can stop a cell fire from spreading, and whether the cells deliver the flight we calculate.
Our simulations set the dimensions and weights below. They say nothing about whether a pack is safe. Tests run cheapest first; each has a stop rule.
Nobody flies on this pack before it has passed tests 3 and 4. We found no public fire test of this cell.
Cell fires release toxic, flammable gas. All fire tests belong in a battery abuse laboratory, under its own safety rules.

## Cell
Amprius SA88, silicon-anode pouch, datasheet AMP-TDS-SA88-R3: 10.2 Ah, 35.2 Wh, 3.45 V nominal, 4.20 V full, 2.50 V empty, 96.5 +- 2 g, body 125 x 60.3 x 5.2 mm (thickness at 30% charge),
145 mm long with tabs, 102 A continuous, -20 to 60 degC, clamping 30 PSI (0.21 MPa), 200 cycles to 80%.
Please confirm with the maker before ordering: tab side, where the pouch opens when it vents, growth in thickness with charge and age, allowed clamping range.

## Designs to test
Each pack has its own case, fuse, cut-off switch and vent hose, and holds one string of cells in three clamped stacks side by side.
In a stack, repeated for every cell: cell | aluminium fin with 8 mm flanges against both side walls | mica paper 0.1 mm | aerogel sheet | mica paper 0.1 mm.
Two aluminium side walls hold the clamping force between two end plates. 1 mm of compressible foam lies between the last cell and each plate. Tabs up, 40 mm vent space, shield over the tabs and under
the cells, flame trap, hose overboard, fire liner on the faces towards the pilot and the other packs.

The aircraft flies either with one rotor pair in front (A) or with two in front and raised rear rotors (B). That choice is still open. H is a heavier stack, in case the cell burns hotter than we assume.
| | A | B | H |
|---|---|---|---|
| Stack | nominal | nominal | heavy |
| Fin | 0.3 mm (two outermost at each end 0.5 mm) | same | 0.5 mm |
| Aerogel, thickness when clamped at 0.21 MPa | 2.5 mm (two outermost at each end 3 mm) | same | 4 mm |
| Side wall / weight of each end plate | 1.25 mm / 0.10 kg | same | 2 mm / 0.35 kg |
| Fins, walls, insulation, per cell | 23 g | 23 g | 38 g |
| Packs x cells in series | 6 x 100 | 6 x 101 | 5 x 101 |
| Stacks in a pack | 34 + 33 + 33 | 34 + 34 + 33 | 34 + 34 + 33 |
| Full voltage of a pack | 420 V | 424 V | 424 V |
| Housing, all packs together, at most | 34.4 kg | 34.6 kg | 44.9 kg |
| Shield for pilot and parachute, on the aircraft | 0.9 kg | 0.9 kg | 0.9 kg |
| Calculated flight, cells at 25 degC in 35 degC air | 30.2 min | 26.7 min | 23.0 min |
First step, no testing: a dimensioned drawing of one pack with weights. Our weights for electronics, cables, case, vent and liner are estimates; if every part comes out at our heavy estimate,
A drops to 12.8 min with six packs or 21.8 with five.

## Load profiles per cell (hot day, 1.10 kg/m3 air). Please program the exact values: the designs end close to their voltage limit
A design counts as tested only on its OWN profile, stack and pack. After a switch from A to B or H, tests 1b, 1c, 3 and 4 are repeated with the new one.
| | A | B | H |
|---|---|---|---|
| 1 Take-off hover, 75 s | 77.53 W | 79.46 W | 92.11 W |
| 2 Cruise | 44.03 W, 1630 s | 49.29 W, 1420 s | 52.32 W, 1200 s |
| Normal: 3 landing hover 105 s, 4 climb-out 60 s, 5 second landing 105 s | 77.53 W | 79.46 W | 92.11 W |
| Emergency instead of 3-5, one pack lost: 3 hover, 15 s | 93.03 W | 95.35 W | 115.14 W |
| 4 cruise, 180 s | 64.31 W | 69.95 W | 79.59 W |
| 5 landing, 105 s | 93.03 W | 95.35 W | 115.14 W |
| Our calculation, aged cells, end of the cruise: average charge, weakest cell, surface | 35.4%, 34.1%, 39 degC | 36.8%, 35.5%, 40 degC | 42.4%, 41.2%, 38 degC |
| Emergency: largest current, voltage at touchdown after wiring, hottest point | 33.1 A, 2.81 V, 57 degC | 33.9 A, 2.81 V, 59 degC | 40.9 A, 2.81 V, 58 degC |
Fly the take-off and cruise before every emergency test; do not start from a charge set on the bench. Power is what leaves the pack AFTER its wiring. We assume 1.14 mohm of wiring per cell. On a single cell,
let the tester add this loss: cell power = table power + current squared x 1.14 mohm. Charge left at least: 20% at the first normal landing, 5% at the end of either profile.

## Test 1. Single cells and materials. No fire
- 10 SA88, clamped at 0.21 MPa between plates; then 5 of them aged on their own flight profile to 90% of their capacity.
- 1a, measuring only, no cell is rejected here: constant-current and pulse tests plus the hover and cruise loads at 25, 35, 45 and 60 degC, fresh and aged. Heat capacity, and heat conduction through the
  thickness. Clamping force and thickness over charge and age. Aerogel sheet with mica: thickness and heat conduction at 0.21 MPa, up to 600 degC. We assume 0.045 W/m/K; at 0.07 stack A fails our heat check.
  Our model counts as confirmed if the root-mean-square voltage error at the terminals, on the flight loads between 100% and 20% charge, is at most 50 mV. If not, we refit and recalculate.
- 1b, the flight, with aged cells: cell at 25 degC, air at 35 degC, cell between its own fin and insulation; the laboratory proposes and records the thermal boundary. Once normal, once with the
  emergency. Pass: charge left as above, at least 2.5 V at the terminals, at least 2.8 V after the 1.14 mohm until touchdown, surface at most 60 degC. Between 60 and 70 degC, or below 2.8 V, the cell is
  not rejected: we shorten the cruise, and 1b is repeated until it passes. Stop at 70 degC or 2.5 V.
- This is the weakest number in the flight calculation: the voltage of the aged cell at touchdown ends the flight, and nothing is held back. 0.1 V less than
  calculated costs 1.8 min, 0.2 V 4.2 min. On two other old cells a similar model was off by 0.1 and 0.2 V.
- Resistance growth at 90% capacity: we assume 1.26 times in the take-off hover and 1.13 times after it, measured on a DIFFERENT cell. We recalculate with whatever is measured:
  1.5 times more resistance than that costs 2.3 min.
- Log voltage, current, surface temperature at both faces and at the tabs at 1 Hz or faster.
- Stop rule: below 20 min after recalculation, or fewer than 50 flights to 90% capacity: stop and talk to us before any fire test.

## Test 1c. Heated stack, no fire
- One full stack of 34 cells with end plates, built as intended: run test 1b and log cells, fins, walls and case. Then 20 flights and vibration, and run it again.
- Pass, before and after: at least 2.8 V per cell after the real wiring, no cell above 60 degC, clamping pressure everywhere inside the range the maker allows, no movement or damage of insulation and tabs.
- Insulation between the string and fins, walls and case, on this stack and later on every complete pack of test 4: at least 500 ohm per volt of full pack voltage (0.21 Mohm), and no breakdown at 1000 V plus twice the full pack
  voltage for one minute. These are common values for vehicle batteries; the laboratory may set stricter ones.
- We assume the fins and walls warm up with their cell. If they did not, flight A would be 30.0 min instead of 30.2.

## Test 2. Single cells, fire. Decides which stack is worth building
- At least 10 per condition, clamped at 0.21 MPa: full charge and 50% charge; flat heater on one face and near the tabs; some aged cells. Slow oven or calorimeter runs for the start temperature, on new and aged full cells.
- **Body heat**, in kJ: heat the clamped cell gives to its two clamping blocks and side fixtures within 10 minutes of the start of runaway, plus what is still in the body, counted from 60 degC, minus only the heater energy
  delivered in those 10 minutes. Gas and ejected material count separately. Use the highest value measured.
- **Start temperature**: only from the slow oven or calorimeter runs, where the whole cell has one temperature: the temperature at which it first heats itself faster than 1 degC per minute. At least 3 new and 3 aged cells; use the
  lowest. Runs heated on one face do not count for this: their hot spot can be tens of degrees above both faces' average.
- Also: peak temperature, total heat, mass and gas thrown out, where the pouch opens, damage by melting to a 0.3 mm aluminium fin on its face.
- We assume 81 kJ of body heat; the cell stores 127 kJ of charge, and more can come from its chemistry. 81 is a guess from the peak temperature of a similar Amprius cell that NASA overcharged while clamped, not a measurement.
- Our heat balance, worst place in the stack for the fire to start, start at 60 degC. "Hottest layer" is the hottest fifth of the neighbour's thickness, where runaway would begin; the average is only for comparison:

  | body heat | stack A or B, hottest layer (average) | stack H, hottest layer (average) |
  |---|---|---|
  | 60 kJ | 163 degC (148) | 131 degC (117) |
  | 81 kJ | 199 degC (178) | 156 degC (137) |
  | 100 kJ | 231 degC (206) | 179 degC (155) |
  | 127 kJ | 278 degC (245) | 211 degC (181) |

  Gas, flame and the neighbour's own reactions are not included, so these numbers can rule a stack out but not in. The same method puts ten published Sandia stacks of another pouch cell in the right groups (by average: no spread up to 189 degC, spread
  from 204 degC), but that limit does not carry over: NASA's overcharged Amprius cells started at 52 and 86 degC. Only the start temperature measured here counts.
- Decision, first line that fits. "Neighbour" is the HOTTEST LAYER in the table for the measured body heat; we recalculate it with the measured heat capacity and conduction. 20 degC is our own margin:

  | measured | then |
  |---|---|
  | body heat above 127 kJ | stop and recalculate with us |
  | start temperature at least 20 degC above the neighbour in stack A or B | test 3 with that stack |
  | start temperature at least 20 degC above the neighbour in stack H | test 3 with H, after 1b and 1c on its profile |
  | neither | stop. Redesign, or fall back to round cells (Molicel P60B in glass-fibre sleeves, calculated 20 min) |

## Test 3. Stacks: does one burning cell set off its neighbours? (screening)
- First stacks of 11 cells with both end plates and full side walls, then one full stack of 34. Cells unmodified except the trigger, electrically connected as in the pack, clamped, in the worst condition from test 2.
- Start at 60 degC (EASA: 55 degC or the highest operating temperature, whichever is higher). Trigger, each in its own test: the last cell at an end; the second and the third from the end, where thick insulation changes to thin; one in the
  middle. Our calculation puts the third cell worst if its fin melts (hottest layer 199 degC, the others 180 to 195), and gas is not in it.
- Prove that the trigger cell really went into thermal runaway; otherwise the test does not count. Record temperature on both faces of the nearest three cells on each side, fins, walls and every voltage for 8 hours.
- Pass: no other cell goes into thermal runaway in any test, shown by temperature and voltage. No visible flame is not enough.
- Watch for three things our calculation leaves out: hot gas from the vent reaching the tabs next door, melting of the burning cell's fin, and arcing between tabs (up to 143 V within one stack, 424 V across the pack).
- Number of tests: 10 clean tests in a row still allow a true failure rate of 26% (95% confidence); 29 are needed to show less than 10%.

## Test 4. Full packs, vibrated and aged, installed as in the aircraft
- First settle with a certification specialist whether the packs count as one battery system or as separate ones. EASA asks for at least 20% of the cells of the SYSTEM in test b):

  | | A | B | H |
  |---|---|---|---|
  | each pack is its own system | 20 cells | 21 | 21 |
  | all packs are one system | 120 cells, more than a pack (100) | 122, more than a pack (101) | 101, a whole pack |

  If A or B counts as one system, burning one whole pack does NOT reach the 20%: cells of a second pack must be set off too, and the pass rules below then apply to the four packs that are left. They carry more, and only a shorter
  flight survives that. The flight set-up of test b) then uses these loads; H burns one pack and keeps its own table:

  | two packs lost | A | B |
  |---|---|---|
  | Cruise before the fire, at most | 1440 s | 1190 s |
  | Hover 15 s, cruise 180 s, landing 105 s | 116.29 W, 80.38 W, 116.29 W | 119.19 W, 87.44 W, 119.19 W |
  | Calculated flight | 27.0 min instead of 30.2 | 22.8 min instead of 26.7 |

  We want one whole pack burned in any case.
- a) One cell, worst case from test 3, whole installation settled at 60 degC. Pass: no other cell in runaway, no case rupture, no fragments or flame outside, gas only through the hose, for 8 hours; the pack is cut off and the
  warning reaches the pilot within 15 s; the other packs keep working and their cells warm by at most 5 degC (our choice).
- b) A fire of many cells: burning pack settled at 60 degC, all target cells in proven runaway within about one minute. Two set-ups of the other packs, because the worst case for fire and for flight differ:
  - Fire: other packs full, settled at 60 degC, not loaded. Pass: for 12 minutes from the first cell none of their cells goes into runaway, and all still deliver power afterwards.
  - Flight: other packs aged to 90% capacity and flown through the take-off and cruise of their own load table. At the first cell they fly the 5-minute emergency profile, then rest for 7 minutes. Pass: full power for the 5 minutes, voltage and
    charge limits as in test 1, no cell above 60 degC during the 5 minutes of flight. If a cell gets hotter, the test is failed for this flight time: we shorten the cruise and it is repeated. Stop at 70 degC.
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
| 1b, 1c, 3 and 4 ALL passed by the same design, on its own profile and flight time | This battery may go into a prototype. It does not clear the aircraft for a crewed flight |
| Stack A or B fails test 3 or 4a | Go to H and repeat 1b, 1c, 3 and 4: about 23 min |
| H fails too | No crewed flight on the SA88. Test round cells in sleeves (P60B), about 20 min |
| Aged cell gives less voltage or runs hotter than calculated | Shorten the flight, repeat that test |
| Test 4b fails | Redesign liner, vent and shield; their weight in our table is a guess |

EASA text: MOC-3 SC-VTOL Issue 2, 21 June 2023, sections 7(a) and 7(b). It is written for the enhanced category of VTOL aircraft; we use it as a
yardstick, not as our certification basis. Prices and dates are not included; ask at least two laboratories.
Sources: Sandia stacks https://iopscience.iop.org/article/10.1149/1945-7111/ab84fa ; NASA on a clamped Amprius cell
https://ntrs.nasa.gov/api/citations/20230001656/downloads/NASA%20Glenn_IAPG%20Safety%20Panel_Feb2023_final.pdf .
