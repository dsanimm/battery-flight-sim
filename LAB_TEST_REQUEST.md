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
One pack: 102 cells in series, one string, in three clamped stacks of 34 cells side by side. Six packs per aircraft, each with its own case, fuse, cut-off switch, vent hose.
In a stack, repeated for every cell: cell | aluminium fin with 8 mm flanges against both side walls | mica paper 0.1 mm | aerogel sheet | mica paper 0.1 mm.
Two aluminium side walls hold the clamping force between two end plates. 1 mm of compressible foam lies between the last cell and each plate. Tabs up, 40 mm vent space, shield over the tabs and under
the cells, flame trap, hose overboard, fire liner on the faces towards the pilot and the other packs.
| | N, nominal | H, heavy (fallback) |
|---|---|---|
| Fin | 0.3 mm (two outermost cells at each end 0.5 mm) | 0.5 mm |
| Aerogel, thickness when clamped at 0.21 MPa | 2 mm (outermost two gaps 3 mm) | 4 mm |
| Side wall | 1.25 mm | 2 mm |
| End plate, weight each | 0.10 kg | 0.35 kg |
| Fins, walls, insulation, per cell | 22 g | 37 g |
| Aircraft | 6 packs, 612 cells | 5 packs, 510 cells |
| Housing, all packs together, at most | 33.2 kg | 43.8 kg, to be drawn |
| Shield for pilot and parachute, on the aircraft | 0.9 kg | 0.9 kg |
| Calculated flight, cells at 25 degC in 35 degC air | 31.2 min | 23.5 min |
Full voltage of a pack: 428 V. First step, no testing: a dimensioned drawing of pack N with weights. Our weights for electronics, cables, case, vent and liner are estimates;
if every part comes out at our heavy estimate, the flight drops to 14.7 min with six packs or 23.3 with five.

## Load profiles per cell (hot day, 1.10 kg/m3 air). Please program the exact values: the design ends close to its voltage limit
The aircraft flies either with one rotor pair in front (A) or with two in front and raised rear rotors (B, 100 cells per pack). That choice is still open. If only one can be run, run A; B is 2-10% harder in power, but shorter. Housing H has fewer packs and higher loads per cell; if H is chosen we send its own profile.
| | A | B |
|---|---|---|
| 1 Take-off hover, 75 s | 76.01 W | 77.53 W |
| 2 Cruise | 43.17 W, 1690 s | 47.37 W, 1520 s |
| Normal: 3 landing hover 105 s, 4 climb-out 60 s, 5 second landing 105 s | 76.01 W | 77.53 W |
| Emergency instead of 3-5: 3 hover on five packs, 15 s | 91.21 W | 93.03 W |
| 4 cruise on five packs, 180 s | 63.05 W | 66.54 W |
| 5 landing on five packs, 105 s | 91.21 W | 93.03 W |
| Our calculation, aged cell: charge and surface at the end of the cruise | 33%, 40 degC | 34%, 40 degC |
| Largest current, lowest voltage after wiring, hottest point in the emergency | 32.5 A, 2.81 V, 57 degC | 33.2 A, 2.80 V, 58 degC |
Power is what leaves the pack AFTER its wiring. We assume 1.14 mohm of wiring per cell. On a single cell, let the tester add this loss: cell power =
table power + current squared x 1.14 mohm. Charge left at least: 20% at the first normal landing, 5% at the end of either profile.

## Test 1. Single cells, electrical. No fire
- 10 SA88, clamped at 0.21 MPa between plates; then 5 of them aged on their own flight profile to 90% of their capacity.
- 1a, measuring only, no cell is rejected here: constant-current and pulse tests plus the hover and cruise loads at 25, 35, 45 and 60 degC, fresh and aged. Heat capacity, and heat conduction through the
  thickness. Clamping force and thickness over charge and age.
  Our model counts as confirmed if the root-mean-square voltage error at the terminals, on the flight loads between 100% and 20% charge, is at most 50 mV. If not, we refit and recalculate.
- 1b, the flight, with aged cells: cell at 25 degC, air at 35 degC, cell between its own fin and insulation; the laboratory proposes and records the thermal boundary. Once normal, once with the
  emergency. Pass: charge left as above, at least 2.5 V at the terminals, at least 2.8 V after the 1.14 mohm, surface at most 60 degC. Between 60 and 70 degC, or below 2.8 V, the cell is
  not rejected; we shorten the flight. Stop at 70 degC or 2.5 V.
- This is the weakest number in our calculation: voltage of the aged cell in the emergency ends the flight, and nothing is held back. 0.1 V less than calculated costs 1.8 min, 0.2 V 4.3 min. On two other old
  cells a similar model was off by 0.1 and 0.2 V.
- Resistance growth at 90% capacity: we assume 1.26 times in the take-off hover and 1.13 times after it, measured on a DIFFERENT cell. We recalculate with whatever is measured: 1.5 times more resistance than
  that costs 2.5 min.
- Log voltage, current, surface temperature at both faces and at the tabs at 1 Hz or faster.
- Stop rule: below 20 min after recalculation, or fewer than 50 flights to 90% capacity: stop and talk to us before any fire test.

## Test 2. Single cells, fire. Decides whether housing N is worth building
- At least 10 per condition, clamped at 0.21 MPa: full charge and 50% charge; flat heater on one face and near the tabs; some aged cells. One slow oven or calorimeter run for the start temperature.
- Measure the temperature at which runaway starts (slow and fast heating), peak temperature, total heat, share left in the cell body, mass and gas thrown out, and where the pouch opens.
- We assume 81 kJ left in the body (63 to 127 kJ possible; the cell stores 127 kJ) and a peak near 735 degC, taken from a similar Amprius cell that NASA overcharged while clamped.
- Our heat balance: hottest neighbour of one burning cell, average over its thickness, start at 60 degC:

  | heat left in the body | N, cell in the middle | N, cell at the end | H, middle | H, end |
  |---|---|---|---|---|
  | 63 kJ | 130 degC | 149 degC | 112 degC | 115 degC |
  | 81 kJ | 150 degC | 174 degC | 127 degC | 130 degC |
  | 127 kJ | 201 degC | 239 degC | 165 degC | 170 degC |

  With the burning cell's own fin melted: up to 29 degC (N) or 13 degC (H) more. Gas, flame and the neighbour's own reactions are not included. The same calculation puts ten published Sandia stacks of
  another pouch cell in the right order: no spread up to 184 degC, spread from 200 degC. The SA88 may need less: NASA's overcharged cells started at 52 and 86 degC, and overcharging lowers the start.
- Decision:

  | measured | then |
  |---|---|
  | Heat in the body at most 81 kJ AND slow-heating start above 185 degC | test 3 with N |
  | Heat in the body at most 127 kJ AND start above 180 degC, or at most 81 kJ AND start above 145 degC | skip N, test 3 with H |
  | anything worse | stop. Redesign or fall back to round cells (Molicel P60B in glass-fibre sleeves, calculated 20 min) |

## Test 1c. Heated stack, no fire
- One full stack of 34 cells with end plates, built as intended: run test 1b and log cells, fins, walls and case. Check at least 2.8 V per cell after the real wiring, the clamping force before and after, and the insulation
  resistance between cells and fins at 1000 V before and after 20 flights and vibration.
- We assume the fins and walls warm up with their cell. If they did not, the flight would be 30.8 min instead of 31.2.

## Test 3. Stacks: does one burning cell set off its neighbours? (screening)
- First stacks of 11 cells with both end plates and full side walls, then one full stack of 34. Cells unmodified except the trigger, electrically connected as in the pack, clamped, in the worst condition from test 2.
- Start at 60 degC (EASA: 55 degC or the highest operating temperature, whichever is higher). Trigger a cell in the middle and the last cell at one end. The end cell is the harder case: it has one neighbour, not two.
- Prove that the trigger cell really went into thermal runaway; otherwise the test does not count. Record temperature on both faces of the nearest three cells on each side, fins, walls and every voltage for 8 hours.
- Pass: no other cell goes into thermal runaway in any test, shown by temperature and voltage. No visible flame is not enough.
- Watch for three things our calculation leaves out: hot gas from the vent reaching the tabs next door, melting of the burning cell's fin, and arcing between tabs (up to 143 V within one stack, 428 V across the pack).
- Number of tests: 10 clean tests in a row still allow a true failure rate of 26% (95% confidence); 29 are needed to show less than 10%.

## Test 4. Full pack, vibrated and aged, installed as in the aircraft
- a) One cell, worst case from test 3, whole installation settled at 60 degC. Pass: no other cell in runaway, no case rupture, no flame outside, gas only
  through the hose, for 8 hours; no cell of the other packs above 70 degC, and those packs still work.
- b) A fire of many cells: burning pack settled at 60 degC, all target cells in proven runaway within about one minute. EASA asks for at least 20% of the cells in the battery system. If six packs count as one
  system, that is 123 cells (H: 102), more than one pack of N holds: set off all 102. If each pack counts alone: 21 cells. Agree this with a certification specialist before ordering cells.
- Test b) needs two set-ups of the other packs, because the worst case for fire and for flight differ:
  - Fire: other packs full, settled at 60 degC, not loaded. Pass: for 12 minutes from the first cell none of their cells goes into runaway.
  - Flight: other packs aged to 90% capacity, at the charge and temperature from the load table for the end of the cruise. At the first cell they fly the
    5-minute emergency profile, then rest for 7 minutes. Pass: full power for the 5 minutes, voltage and charge limits as in test 1, no cell above
    70 degC. Above 60 degC we shorten the flight.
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
| N passes tests 3 and 4 | Build N, about 31 min (25 to 28 with rotor layout B or a weaker aged cell) |
| N fails, H passes | Build H with five packs, about 23 min |
| Neither passes at this weight | No crewed flight on SA88. Test round cells in sleeves (P60B), about 20 min |
| Aged cell gives less voltage than calculated | Recalculate; the flight gets shorter, the design stays |
| Test 4b fails | Redesign liner, vent and shield; their weight in our table is a guess |

EASA text: MOC-3 SC-VTOL Issue 2, 21 June 2023, sections 7(a) and 7(b). It is written for the enhanced category of VTOL aircraft; we use it as a
yardstick, not as our certification basis. Prices and dates are not included; ask at least two laboratories.
Sources: Sandia stacks https://iopscience.iop.org/article/10.1149/1945-7111/ab84fa ; NASA on a clamped Amprius cell
https://ntrs.nasa.gov/api/citations/20230001656/downloads/NASA%20Glenn_IAPG%20Safety%20Panel_Feb2023_final.pdf .
