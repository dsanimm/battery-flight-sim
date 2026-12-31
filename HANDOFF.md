# Handoff

**2026-12-30 · `perf/flight-time` · unmerged.** The user chose the Amprius SA88 subject to fire testing before anyone flies.
The heavy clamped housing, 95 kg pilot, parachute, 90% retirement and landing place within three minutes remain in force.
The [continued endurance simulation](#continued-flight-time-campaign) gives **26:35** under adverse airflow with 41 g left, and
**25:35** for the build target with hot-rated gears and 0.79 kg left. Both are conditional simulations.
The [original lab request](LAB_TEST_REQUEST.md) uses the stack in `pack.PARTS` and earlier duty. Under that earlier
duty the six-pack design with one rotor pair ahead gave 30.2 min nominal and a 27.2 min median (18–34). Two pairs
ahead with raised rear rotors gave 26.7 and 23.6 min (17–31). The earlier heavy estimate was 23 min. Keep those
estimates separate from the severe duty below.
The [17% power study](#reducing-sa88-aircraft-power-by-17) tests the heavier Batlib duty and records drive and voltage targets for measurement.
The [propulsion comparison](#existing-propulsion-systems-checked-on-2026-12-30) identifies two bench references and a light kit that still needs paired data.
The [MAD AM40 study](#mad-am40-with-61-inch-propellers) gives 16:20–16:40 on the unchanged aircraft and 18:35–19:05 with reduced drag and downwash on the same severe duty.
The [drag and rotor interference study](#airframe-drag-and-rotor-interference) finds a 10.04% minimum saving with original blades at the existing gap.
A centered 22.5° offset and new blade clear the simulated 17% target only under specific flow and body assumptions.

## Continued flight-time campaign

**2026-12-31, resumed at the user's request, simulation search stopped again on evidence.** This supersedes the
continue and stop entries below. No bench or flight evidence exists. Work is on `perf/flight-time`, with an [infographic](docs/infographic/flight-time.png).
The tables come from `rotor_screen.practical()` and [its results](docs/memory/sim-agent/endurance_practical.json). Screens of blade
count, gear ratio, width and rotor count are summarised as R11 to R14 in the ledger.

| Design, all five packs and all rules kept | Nominal | Adverse | Spare mass | Use |
|---|---:|---:|---:|---|
| R5 at 19 m/s, as confirmed before | 27:50 | 26:25 | 0.04 kg | previous benchmark, reproduced |
| **R5 flown at 21 m/s hot, 20 mild** | **28:00** | **26:35** | 0.04 kg | longest flight on paper |
| **R5 blade, 102 cells, 660 g motors, hot-rated gears, 21 m/s** | **26:55** | **25:35** | **0.79 kg** | build target |
| Same with 101 cells | 26:30 | 25:10 | 1.49 kg | fallback if parts come out heavy |

- **The lifting brace is rejected. The 30:05 is withdrawn.** The old screen charged the wing's own induced drag but left out
  the induced power that wing and rotors cause each other in one shared wake, about 2.2 kW at full lift. `supports()` now
  charges it. At 21 m/s and the original height the member gives 26:25 adverse against 26:35 without it. Mounted 0.4 D below
  the lower rotors it gives 27:40, but only with no hover wash on it. At 5% extra download that is 26:55, at 10% 26:05, both
  over the motor torque limit. About 1.5 m2 of fixed panel in the wash takes roughly 10%. Struts are not priced. Reopen if a
  panel 0.4 D under the rotors measures below 3% download, or for a light panel that turns edge-on in hover.
- **Loiter speed.** 19 and 18 m/s were H's best-endurance speeds and had been frozen. Each aircraft in `mission.powers()`
  flies at its own. R5's optimum is flat from 20 to 22 m/s. +10 s in both cases at no mass. Diversion speed is unchanged,
  so the reach in three minutes is kept. This is an operating change below the 2% + 10 s rule, not a design win.
- **Why shape changes have stopped paying.** At 19 m/s induced power is 10.5 to 10.7 kW before the 10% allowance, against
  9.4 kW for a perfect flat wing of 5 m span. Weight, width, drive losses and speed are what is left.
- **What the open assumptions are worth on the build target, adverse:** wash 1% to 5% -135 s (2% -35 s), drag area 0.40 to
  0.60 m2 -120 s, gear loss 3% to 4.5% -85 s, forward induced factor 1.08 to 1.15 -60 s, iron loss +20% -45 s, floor +27 mV -40 s,
  hover power +5%, cell resistance +10% or copper 8.5 -30 s, 750 W accessories -25 s. Drag 0.48, wash 2%, profile 0.010 and forward
  induced 1.15 together give 22:40. The built blade is held fixed. No case breaks the torque limit with the 660 g motor.
- **Review, Claude Sonnet 5.6** (Astra out of quota until 2027-01-06). Shared-wake formula, speed change and ladder stood. It found that a
  cached thrust target hid the wash cases from hover and that the brace had not been tried at 21 m/s or lower down. Both fixed above.
- **Bus floor.** 290.88 V is only H's 101 cells times 2.88 V. The sourced hardware floor is 280 V (`pack.V_BUS_MIN`, P50M input
  minimum). It changes nothing from 101 cells up. Below that the strict floor costs 40 s at 100 cells and 85 s at 99.
  The strict floor stays the rule until the user decides. The P50M asks 315 V for hover thrust, so thrust at 294 V needs a test.
- **Next step, physical.** Measure drag area and rotor wash on a mock-up, then one complete drive at the loiter point. Together
  they decide more time than any design change found since R5. In simulation reopen on a new mechanism or a changed rule.

**Earlier work on 2026-12-30 UTC.** The original batch verdict used the 286.23 kg centered concept. Remove it from eligibility.
Keep H as the original reference, cost a conventional H layout with the same installation rules as new designs, and
independently reproduce the corrected fixed 104-cell candidate and the other finalists. Prefer the strongest eligible
design on the same comparison. Earlier candidate labels are historical inputs. Reset the simulation count after a
reproduced material gain. Bench and field have no eligible measurements and no count. The previous stop is withdrawn.
Keep the severe mission, load budget, 280 kg maximum, 5 m span, error allowance, power test and pricing below.

**Planned action before fresh protocol review.** Check installed mass and all outage timings. Treat each earlier
approximate rotor screen as a lead pending the same blade and battery checks. First evaluate narrower blade and drive
trade-offs at fixed protection, recover a full series increment if feasible and reduce simultaneous overlap and drag.
Initial round of up to 32 fully priced development finalists plus control replays, with cheap screening, no purchases.
Use fresh matched tests beyond the old grids and an independent integration. No use of cell holdouts for fitting.
Review after 2–4 hypotheses and continue locally under the updated objective skill. A batch limit is a reassessment
point. The external time limit is 2026-12-31 18:12:57 UTC.

- **Protocol review, Astra, blind brief only.** Before the new batch the proposed lead was geometry and cell count.
  The strongest alternative was surviving-string voltage, then RPM at diversion and landing. Modify the order.
  Preserve the original reference rating as the primary model. In parallel recompute each gearbox at its own hot
  requirement and cap the aircraft at 280 kg in either comparison. Use a fully costed conventional control as well as
  H. The hot 102-cell baseline needs more than 39.1 s above 1,455 s before price and regression checks.
  Test wiring and cell sensitivity separately. Loss assumptions alone cannot count as an improved design.

- **Repaired record.** [All six batches](docs/memory/sim-agent/endurance_rescored.json) preserve the original files.
  54 rejected rows clear the original H screen. The unpriced fork cannot serve as comparator. Applying the same 1.2 kg
  controllers and 1 kg kit to H puts 101 cells at 284.502 kg, 95 at 280.060, and 94 at 279.364. The last gives
  630/620 s. Retain historical H 1,035/1,025 s separately. [Independent reproduction](docs/memory/sim-agent/endurance_independent.json)
  reconstructed delivered power per mean cell and integrated both electrical branches and three thermal nodes in Rust
  with midpoint steps. All 12 durations for 104, 103 and 102 matched the Python 0.625 s results exactly for each layout.
  Thus R0, the strongest of the simultaneously resolved ordinary-loss designs, is **1,620/1,515 s at 279.965 kg**,
  +585/+490 s over H. The hot-gear sensitivity gives 1,455 s for 102 and excludes 104 and 103 at the original masses.
  These are engineering simulation results. The power, physical and statistical limits below still apply.
- **R0 reset.** Zero consecutive simulation misses. Bench and flight are unstarted. Earlier approximate geometry,
  bare coefficient and optimistic-loss results are development leads, without votes against R0. The next three local
  hypotheses are R1 paid conduction (can the extra copper buy 45 s?), R2 matched fixed-blade drive and string sizing
  (can motor and gear optimization fund a material gain?), R3 wake heading control within the full ±15° uncertainty.
  Require >2% after 10 s and adverse pricing for nominal and adverse cases separately, with no case regressions.
  Use fresh evidence for selected improvements. Preserve duty, isolation, cooling, kit and 17% test separately.

**R1–R3 · CONTINUE.** [Ordered attempts](docs/memory/sim-agent/endurance_ledger.json) on R0. Three local misses,
zero physical attempts. Paid extra copper at 104 cells gained 0 s, relaxed drive optimization at fixed rotor caps
the string at 104 and gave +5 s with extra wire, and a 5.5° heading bias cost 25 s. Escalation starts here.
[The joint retest](docs/memory/sim-agent/endurance_dependency.json) gave 1,520 s with just 0.01 N·m spare at 104 cells.
In the hot gear sensitivity a 103-cell case reaches 1,495 s only with almost zero torque margin and the whole
wiring budget treated as conductive metal. At +8 g per motor it gives 1,490 s. A change of resistance law stays
diagnostic. A 5% pack-loss sharing penalty removes 40 s. A 3% loiter cut gains 50 s vs 15 s in hover or 10 s in divert.
An unpaid 105th cell adds 25 s but a 106th brings a fourth protected stack. Screening is not a monotonicity proof.

**Decision before the next batch.** Reduce the installed work per minute without depending on better batteries,
zero friction or a narrower uncertainty set. Compare ordinary fixed-pitch span loading, a pitch schedule with an
explicit mechanism mass debit, and changing the wake field through geometry. Preserve fixed airspeed, 500 W
auxiliaries and all faults. Test the simultaneous interaction of loiter drag, rough-surface thrust, gear rating,
blade structural mass and lost-pack voltage before optimizing any one. An adverse reduction of 3% in loiter or
2% across all phases could change the result. Next action is a development search over pitch distribution, taper
and tier position with a separate coupled hover and forward trim check. A second candidate must retain hot margin.
Proceed locally after one fresh assessment of this decision. At 18:26 UTC, over 23 h remained. No payment or flight.

- **Strategic review after R3.** Fresh Astra review by brief, with general workspace context only. Test the electrical
  countercase first if removing only the controller bus floor recovers 60 s in each regime. It did, +200/+185 s.
  [Floor ablation](docs/memory/sim-agent/endurance_voltage.json) with relief only after pack loss gives +55/+60 s.
  [Full restoration](docs/memory/sim-agent/endurance_topology.json) shows a sixth 84-cell string already 2.108 kg
  over and 485 s adverse. Under perfect massless partition six domains recover 30 s and seven need ≥588 cells.
  Keep the original H denominators. Continue fixed rotor tests. This overlaps R2 and earns no extra miss.

**First escalation.** Move a pitch change to the long steady leg and charge for the actuator. Represent the rotor by
spanwise circulation through chord and twist at constant area, including curved profiles. Reverse the usual procedure
and infer permissible rotor watts at the pack-loss endpoint before chasing the nominal motor optimum. Remove the
presumed common operating RPM between tiers if the unequal induced flow and yaw torque can be closed. Transfer
load allocation from constrained economic dispatch to equal marginal induced work across rotors, with the same
net thrust, torque and moments. Cheap rejection tests are the ideal pitch power floor, paid motor and gear mass,
simultaneous interference and torque balance. A common fixed blade remains the conventional comparator. No credit
for losing a fraction of a pack, deleting the voltage floor, cheaper housing or better friction constants.

**Development through R4 and R5 · CONTINUE.** [Collective sweep](docs/memory/sim-agent/endurance_schedule.json)
is an inverse requirement. Extra blade pitch on both forward legs yielded +45/+50 s on the original rotor at zero
actuator mass and only +25/+25 s at 250 g installed. A 1 kg active installation was also searched jointly.
[Priced candidates](docs/memory/sim-agent/endurance_candidates.json) give up to +30/+60 s in that family. No
actuator is assumed available. Corrected the coincident surface assumption in hover. One new shape required 4.1 W
more DC power on the surface with lower shaft work. Recalculation of R0 changed bus powers by <4e-11 W.
The first broad screens were approximate and used maximum shaft work. All final tests pair DC demand and speed.
R1–R3 count three, R4 active pitch and R5 fixed span loading still need disposition. No change to bench or field.
The leading fixed option has 22° tier separation and returns 1,670/1,585 s vs R0. No result is yet confirmed.

**Decision before prospective comparison.** Repeat the new fixed-pitch options on resolved sections, inventory
all six-case gains, and lock the maximin candidate in the original loading range before reserving an off-grid
angular and battery stress comparison. Primary standard model and hot sizing sensitivity must stay distinct.
Test H and R0 on the same external cases. Reconsider if the gain is concentrated in unmeasured sections or
lost when actual load and RPM are coupled. Complete the original round after up to eight further full finalists.
The 32-candidate development budget is a review point. Remaining time exceeds 23 hours at 18:40 UTC.

- **Pre-freeze review.** Fresh Astra by blind brief recommended the quadratic and a hot-rated control.
  Keep the original H denominator. The suggested 18.530 kW threshold applies the cut twice. The actual loiter
  target is 22.325 kW. Reversal at 42.4 s nominal, 40.3 s adverse before rounding, or any case regression.
  The [protocol](docs/memory/sim-agent/endurance_pair_1.yaml) and [freeze](docs/memory/sim-agent/FREEZE-endurance_pair_1.json)
  reserved the 22° fixed-pitch design. [Development refinement](docs/memory/sim-agent/endurance_recheck.json)
  retained the 1,670/1,585 s pair, with a 5 s nominal advantage over the leading linear taper.

**R5 reset · 2026-12-30 18:48 UTC · CONTINUE.** The [prospective replay](docs/memory/sim-agent/endurance_pair_1.json)
matches 1,670/1,585 s (27:50/26:25), improving on R0 by 50/70 s and historical H by 635/560 s. Minimum primary
individual gain 35 s. Each of four fresh joint stress comparisons gained 65–75 s at its minimum. Secondary stress
non-limiting cases differed by up to 5 s. All primary candidate and R0 durations agreed between the two electrical
codes. The independent continuous check passed at the reported limiting endpoints and failed 5 s later on all
12 matched candidate and incumbent environments. At adverse 26:25 the terminal bus margin was +0.229 V versus
−0.220 V at 26:30. [Blade check](docs/memory/sim-agent/endurance_independent_blade_1.json) reproduced all installed
hover and forward loads. Reference model spare mass 40.7 g, torque 0.592 N·m. Hot rating adds 0.531 kg.
Original gearbox prices change by −1.338 and +0.001 s adverse. Adverse saving 15.297% minimum and 16.268% duty,
458 W short in loiter. Nominal alone clears both. These are conditional numerical results. No flight clearance.

R5 becomes the eligible comparison point with zero consecutive simulation misses, whether or not a formal WIN is
awarded. The active pitch and other blade options lost to it on the development cases. Previous escalation does
not carry. The next local tests are installed tier height with drag and weight, differential loading subject to trim,
and the joint optimum of actual fixed blade and paid transmission. Resolve a separate hot-rated comparison against
the 102-cell hot control. Allow 32 further complete development layouts at a time before reassessing the search,
without limiting cheap diagnostic calculations. About 23 h 24 min remain. Bench and field are still unstarted.

**R6–R8 · CONTINUE.** [Installed height](docs/memory/sim-agent/endurance_height.json) screened 409 placements.
Extra structure and frontal area reduce the best changed case to 1,640/1,560 s. The mast pattern is fixed under
all heading perturbations. No safety credit for reducing the 0.25D minimum. [Induced work](docs/memory/sim-agent/endurance_allocation.json)
was minimized per inflow as a positive-definite quadratic with fixed sum and separately with all linear moment
constraints. Both relaxations give 1,720/1,610 s, only 25 s adverse, before unequal shaft-work and feedback costs.
[Matched drive and conductor](docs/memory/sim-agent/endurance_rematch.json) reach 1,670/1,590 s even with motor
torque headroom of 0.01 N·m and every spare gram in the conductor. [Hot comparison](docs/memory/sim-agent/endurance_hot_pair.json)
puts the R5 104-cell implementation 490 g over under peak heat pricing. With 103 it reaches 1,635/1,550 s, spare
206 g, vs 1,560/1,455 s for hot 102. A separate 105-cell straight design reaches 1,635/1,565 s with only 45 g left.
R5 simulation count three local. Primary and secondary are separate sizing assumptions. Physical tests unstarted.

**Planned action before new architecture decision.** The installed designs struggle to keep simultaneous hot margin,
gain 45 s and close 458 W of extra loiter draw. Challenge the eight-rotor assumption by closing circle packing,
full single-loss trim and structural mass together. Also evaluate coordinated wake and drive changes, the potential
from lift sharing at structural cost and the price of a real drag-area improvement. Preserve the original controls,
airframe limits and battery policy. New comparisons require similar treatment of rotor data, cost and fault cases.
Use 32 complete development slots as a checkpoint. Over 23 h remain at 18:53 UTC.

- **Architecture review after R6–R8.** Fresh Astra by brief put a transverse lifting member ahead of the six-rotor
  check. Test both and price the wing, lost booms, inflow, trim, interference and drag. Use the actual hot air
  density of 1.10 kg/m³ in the code. [Combining R7 and R8](docs/memory/sim-agent/endurance_transfer.json) gave
  1,615 s adverse before charging any load-transfer losses, still below 1,630. No additional count.

**Decision after an unexpected lifting benefit.** Initial R9 used a single transverse replacement of two opposite
booms. A 2.988 m span, 2.232 m² lifting member replacing half of boom mass came to +2.161 kg using half the
project tandem-wing proxy. Ideal freedom from rotor interference, scheduled lift coefficient ≤0.9 and profile
drag 0.014 gave 1,810 s adverse in a preliminary pack-loss screen, 1,665 s if only half the lift survives.
These are questions for the full model. Before scoring, price hover download and motor torque, missing central
area, interference, drag, trim, extra mass, pitch control and one-out contingency. The current plan is to
investigate washed and unwashed member area as a function of location with both loaded and emergency margins,
and to compare other rotor counts independently. No physical conclusion. No simulation reset on that screen.

## Flight time campaign on the severe duty

**2026-12-30 · Conditional simulation.** I would test the drive for the **102-cell string** first. The 104-cell design goes
longest at standard drive losses, but leaves 35 g on a 280 kg aircraft. Increasing the gearbox mass estimate by just 0.29%
uses that up. Sizing all eight gears for hot peak power with no RPM credit adds 0.524 kg. The 104 and 103 versions then
exceed 280 kg by 0.489 and 0.057 kg. The 102 version has 0.772 kg left. This weight check is a sensitivity to the sizing rule.
No assembled drive has demonstrated the assumed weight, loss, thrust and cooling together.

### What changed

[Repriced results](docs/memory/sim-agent/endurance_rated.json) after resolving hover with a second method and using
320 radial by 640 azimuthal samples in forward flight. Times are minutes and seconds of planned flight including takeoff and
landing. The extra hold and emergency time are excluded. The change from H includes airframe, rotor, drive and battery changes.

| Five heavy SA88 strings | Nominal | Adverse | Spare kg | Spare peak N·m | Worst hot power saving | Fixed duty energy saving |
|---|---:|---:|---:|---:|---:|---:|
| H, original 101 cells each | 17:15 | 17:05 | 0.018 | 0.00 | Reference | Reference |
| 102 cells, 650 g motors | 26:10 | 24:25 | 1.296 | 4.06 | 12.41% | 13.55% |
| 103 cells, 650 g motors | 26:35 | 24:50 | 0.466 | 4.06 | 12.41% | 13.55% |
| 104 cells, 620 g motors | **27:00** | **25:15** | **0.035** | 1.10 | 12.58% | 13.69% |
| Same 104, favorable loss assumptions | 29:10 | 27:20 | 0.035 | 1.66 | 17.008% | 17.94% |

The primary 104-cell result gains **8:10 (47.8%)** on H in adverse airflow. It trails the earlier centered, mass-neutral
25:35 concept by 20 s. Charging that earlier concept for the fork, controller and installation brings it to 286.23 kg.
The older 30.2 min result uses a lighter enclosure and easier duty. None of these estimates demonstrates flight safety.
The 104-cell case covers 436.8 V full to 299.52 V minimum after wiring. The late pack-loss leg ends at 299.73 V, 2.877 V
on the weakest cell, 34.74 A, 51.44 °C and 14.67% weak-cell charge. Voltage under load sets the duration. Planned limits
by case are 32:45 new, 28:10 worn, 30:40 hot, 26:15 worn hot, 26:20 motor loss and 25:15 pack loss.

**The 17% goal remains open.** Each of five hot bus powers and the 25-minute duty energy including the hold must fall by
17% from the original H reference at 500 W accessories. The denominator stays fixed when airflow worsens. At adverse
19 m/s the primary design needs 23.515 kW against a 22.325 kW cap. The favorable drive needs 22.323 kW, only **2.04 W**
inside the cap across eight drives. This margin cannot support a physical claim. Its copper, speed and gearbox coefficients
are 5, 0.40, 0.02 vs 6.5, 0.50, 0.03. The gearbox coefficient applies to rated power at reference speed.
Changing assumptions does not improve a real motor.

### Decision for a bench comparison

[Demand limits](docs/memory/sim-agent/endurance_limits.json) on the 102-cell, 279.228 kg version with hot peak sizing.
The model assigns 3.625 kg per drive including gear, motor, controller and wiring, excluding blade. The mass ceiling is
3.721 kg each with everything else fixed. Eight equal loads are a diagnostic average. Test the actual load distribution.
The relevant voltage window is 293.76–428.4 V with transients and thrust at low voltage still unverified.

| Per rotor at hot density | RPM | Shaft N·m | Shaft W | Ordinary DC W | 17% DC ceiling W |
|---|---:|---:|---:|---:|---:|
| Hover | 1,310 | 28.46 | 3,903 | 4,691 | 4,779 |
| Loiter at 19 m/s | 1,092 | 20.08 | 2,296 | 2,894 | 2,728 |
| Divert at 30 m/s | 1,073 | 21.94 | 2,465 | 3,071 | 3,302 |

At the loiter point the motor turns at about 8,736 RPM through an 8:1 gear. Hold output work fixed and include controller,
motor and transmission losses in the DC measurement. The hot rating case charges 7.17 kW peak shaft rating and retains
3.96 N·m peak torque allowance per rotor. First measure the installed drive weight and the temperature-dependent DC input.
Then measure the paired rotor at these operating points, heading offsets and surface conditions. Recompute if required
shaft work changes. A shaft-only test cannot prove thrust, interference, sustained motor temperature or fault recovery.

| Loiter DC W per drive | DC to shaft | Time | Voltage margin at a 25 min plan | Interpretation |
|---|---:|---:|---:|---|
| 2,893.94 | 79.34% | 24:15 | −4.275 V | Ordinary loss model |
| 2,817 | 81.51% | 24:55 | −0.109 V | Misses 25 min |
| 2,812 | 81.65% | 25:00 | +0.104 V | Just reaches 25 min |
| 2,728 | 84.17% | 25:45 | +3.151 V | Conditional 17.005% minimum across phases and 17.28% duty saving |

The continuous late-fault model crosses the 25-minute floor near 2,814 W. The rounded test points bracket it. This inverse
calculation changes only loiter drive loss by one fraction at both air densities. Takeoff, landing, divert, motor-loss demand,
payload and reserve remain fixed. At 2,728 W the aircraft has **1.34 W total** to the power cap. Require a measured upper
error bound below the cap before crediting the target. The stronger target corresponds to about 432 W of combined loss
per drive, down from 598 W. The project coefficients predict 2,822 W from gearbox improvement alone, 2,812 W from motor
and controller improvement alone, and 2,740 W using both favorable assumptions at the same loiter shaft load. These last
three numbers are operating points only. The 25:45 result is a requirement on hardware, with no new selection or confirmation.

The [finer check](docs/memory/sim-agent/endurance_endings.json) covered another 178,788 possible endings at 0.3125 s
intervals. It reproduced both corrected 104-cell times and all four hot-rated 102-cell times above. In every case the
continuous calculation passed at the reported time and fell below the voltage floor five seconds later. At 2,728 W per
drive the late pack-loss landing has +0.271 V at 25:45 and −0.110 V at 25:50. The +3.151 V in the table is at 25:00.
These checks resolve time-grid uncertainty within the model. They give no bound on errors in the airframe or cell model.

### Locked comparison and numerical challenges

The [protocol](docs/memory/sim-agent/endurance_pack.yaml) and [frozen inputs](docs/memory/sim-agent/FREEZE-endurance.json)
reserved one 104-cell installation, two controls and an alternative loss assumption. The [paired calculation](docs/memory/sim-agent/endurance_paired.json)
used the original 96-station hover and 80-station forward calculation. The [electrical audit](docs/memory/sim-agent/endurance_verified.json)
checked 268,824 ending branches through the next five-second mark, with 0.625 s steps and a separate continuous RC and heat
integration on the late pack-out leg. That check cut five seconds from the favorable nominal case. All 120 mission rows
returned. The two electrical solvers share calibration. There are zero independent physical observations.

| Condition | H | Earlier centered concept | 104 ordinary | 104 favorable |
|---|---:|---:|---:|---:|
| Original nominal | 17:15 | 26:10 | 27:05 | 29:10 |
| Original adverse | 17:05 | 25:35 | 25:15 | 27:20 |
| Interleaved headings and wake skew | 17:05 | 25:40 | 25:15 | 27:20 |
| Interleaved, +10% resistance, +27 mV/cell floor, 550 W accessories | 16:10 | 24:15 | 24:00 | 26:10 |
| Interleaved, separate 315 V floor | 11:45 | 18:35 | 21:40 | 23:35 |

Under the joint stress the favorable drive misses the 17% power target. Its actual 550 W accessory load gives a
16.86% minimum power saving and 17.81% duty energy saving. Loiter exceeds the cap by 37.35 W. Use
`endurance_verified.json → actual_power_gate` for stressed comparisons. The original paired file preserves
`pass_17` at a common 500 W. Its `actual_bus_W` and `actual_duty_kWh` fields use the case load. Mission timing
already used that load.

Low voltage after losing a pack limited all 20 aircraft and condition combinations. An [additional steady DC sweep](docs/memory/sim-agent/endurance_headroom.json)
kept 25 min at +175 W and lost it at +200 W for the original 104 ordinary case. This load affects every leg.
The reserved results predate the gearbox correction. Their purpose is sensitivity to stated stresses. No withheld case
was reused to choose hardware or confirm the correction.

- [Resolution study](docs/memory/sim-agent/endurance_resolution.json). Forward grids of 80, 160, 240 and 320 radial
  samples kept the sign of the 17% loiter comparison. A hover section near r/R = 0.252 failed the original Reynolds
  iteration at 192 stations. [Increasing iterations](docs/memory/sim-agent/endurance_root.json) reproduced a cycle.
  A [coupled solution](docs/memory/sim-agent/endurance_coupled.json) for axial and tangential momentum at current local
  Reynolds number avoided division by lift. All tested annuli from 96 through 24,576 resolved inside the measured hover
  curves at the same pitch. The largest rough-surface requirement was 3,902.98 W per rotor, exceeding the 96-station
  rating basis by 4.40 W after peak and density conversion. The upper observed requirement adds 6.18 g total gear mass
  plus friction and cuts the primary nominal duration by 5 s. This post-audit correction was applied on development weather.
- For adverse forward flight, 5.4–11.4% of the sampled hot sections are outside the measured domain, including local flow
  reversal on the retreating side during divert. They carry under 0.2% of the cubic speed weighting. Their force, drag
  and unsteady behavior remain uncertain. The two sensitivity pairs for normal coefficient and drag were (0, 0.04)
  and (−0.25, 0.08). Use the latter for the reported runs. Neither is an error bound. Hover coverage cannot validate
  forward thrust, drag or controls.

### Fixed contract and search record

- Keep an open frame within 5 m and 280 kg, a 95 kg pilot and 9.5 kg parachute, the heavy clamped housing and the
  90% retirement rule. Use full 280 kg loads even below the mass limit. Start the pack at 25 °C, with hot air at 35 °C.
  Use 75 s takeoff, loiter, 105 s landing at 110% propulsion, 500 W accessories, and one additional 180 s hold.
  Normal touchdown needs 20% and a 60 s climb-out and second landing to 5%. A single pack or motor loss requires
  15 s detection, 180 s divert and 105 s landing to 5%. Retain 2.5 V weakest cell, 102 A, 60 °C, at least 290.88 V
  and 2.88 V per series cell after wiring, and the study's 450 V full-charge ceiling. Cell limits and compression
  come from the [SA88 data sheet](https://amprius.com/documents/Amprius_Product_Catalog.pdf#page=10).
  The voltage screen uses the [P50M manual](https://www.hobbywing.com/en/uploads/file/20260206/5f1e5bbd207fc0425f83011d245e567b.pdf#page=1)
  as a comparison. No P50M is installed.
- The updated layout uses four offset pairs of 2.012 m rotors, 26.25° tier offset, centered heading, gap 0.25 diameters, 123 m/s
  reference tip speed, 0.11 loading, three blades, FX 63-137 (C) profile 46, 56.36 mm mean chord, taper coefficient
  0.60, 14° twist per radius and 4.26° at three-quarter radius. Use the [measured section data](docs/memory/sim-agent/aero_polars.json).
  Hot loiter and divert speeds are 19 and 30 m/s, mild 18 and 28. The adverse case takes phase-specific maxima over
  ±15°, skew factors 1.35–1.65, two overlap models and clean and rough sections for new blades. H and the old centered
  comparison retain the earlier power law. Drag area 0.40 m², download 1%, induced factor 1.08 and profile floor 0.008
  remain assumptions, compared with H at 0.60 m², 5%, 1.15 and 0.010. Gearing alone cannot be credited with these gains.
- Require >2% after a 10 s timing allowance in each comparison with no case regression. Development uses 1.25 s time
  steps and 5 s reporting. Repeated H controls matched. Price exposure to gearbox loss coefficient 0.045 on the hot duty.
  Linear work and incremental quadratic copper loss are valued at H loiter power. The raw adverse gain on H of 490 s
  becomes 436.7 s after 53.26 + 0.08 s exposure and 383.3 s at double that price. Against the earlier centered model
  the favorable raw gain of 105 s falls to 17.9 s and then −69.3 s. These are ranking sensitivities only.
- Blind protocol advice changed the test order. [First twelve](docs/memory/sim-agent/endurance_first.json) and
  [three retests](docs/memory/sim-agent/endurance_retest.json) included six 84-cell strings (9:00 adverse, 1.14 N·m
  short), priced direct drive (6.23 kg over), gearing on H (16:55), and a 30° fork initially short 0.48 N·m.
  An extra 10 g per motor restored torque but left 90 g. Downsizing alone reached 25:30 on the earlier blade law.
- A second blind challenge required matched drive comparisons. [248,832 arithmetic rows](docs/memory/sim-agent/endurance_grid.npz),
  including duplicates and infeasible cases, left 73,414 feasible rows and 57,096 distinct feasible parameter sets.
  [32 replays](docs/memory/sim-agent/endurance_retained.json) covered direct, moderate and high ratios. A 95-cell
  design cut power 21.03% yet managed only 19:55. The apparent 28:15 adverse leader required a blade check.
- [Independent challenges](docs/memory/sim-agent/endurance_challenges.json) prioritized installed lift and electrical
  margins. [Constant chord](docs/memory/sim-agent/endurance_blades_full.json) missed torque by 1.65 N·m on one
  rough blade. [Taper](docs/memory/sim-agent/endurance_taper.json) improved coverage. A ranking-blind challenge added a
  104-cell straight comparator and forced gear sizing at each rotor's own watts and RPM with no high-speed mass discount.
- Withdraw the [13 intermediate estimates](docs/memory/sim-agent/endurance_local.json) as recommendations.
  [Crossflow](docs/memory/sim-agent/endurance_crossflow.json) found 263 of 347 N from supported sections at the E387
  loiter point and 27 W per rotor excess profile work. Recomputing speed for thrust reduced that 26:25 adverse result to
  20:00. The straight 104 reached 17:55. [17 fixed layouts](docs/memory/sim-agent/endurance_trimmed.json) and
  [seven further layouts](docs/memory/sim-agent/endurance_finalists.json) each used two missing-section assumptions.
  A [52-shape screen](docs/memory/sim-agent/endurance_shapes.json) gave 27 in-range shapes and 22 within the sizing limits.
  These deterministic computations include repeated controls and assumptions. They supply no statistical sample size.

**Stop and reopen.** The search used its 12 + 48 development slots, the 24 follow-up installations and one reserved
comparison. The six mission batches took about 327 s, the reserved replay 91 s and the original dense audit 448 s,
excluding additional blade work. The corrected replay, drive limits and finer audit took another 142, 120 and 453 s.
Local CPU only, no spend. More than eight distinct
alternatives across battery layout, installation mass, drive loss, torque and rotor force failed or remained unconfirmed.
Keep H as the reference. No new record is established against both comparators. Reopen with installed mass and a measured
hot drive map, paired rotor forces, verified low-voltage thrust, or new protected SA88 data. New choices require fresh
independent evidence. The [lab request](LAB_TEST_REQUEST.md) still describes the earlier packs. Any changed pack needs
its own load, clamping, isolation and fire tests. No crewed flight on the basis of these results.
The [replay commands](README.md#reproduce-the-severe-duty-endurance-comparison) use the working changes on
`perf/flight-time` at base `f615c09`. Earlier results remain in place.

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

## Batlib flight study

**2026-12-30. Keep the SA88 as the test candidate.** For the heavy housing, the current planning calculation is 23 min.
Allowing for Batlib's longer hold and more demanding landing reduces that to 17 min 40 s. No design here has demonstrated
fire containment, flight safety or service life. Keep the aged-cell and clamped-stack tests in [the lab request](LAB_TEST_REQUEST.md).
[Amprius data](https://amprius.com/documents/Amprius_Product_Catalog.pdf#page=10) supply the fresh SA88 curves.
[EASA's propulsion battery guidance](https://www.easa.europa.eu/sites/default/files/dfu/MOC-3_SC-VTOL_-_Issue_2_-_21_Jun_2023_-_FINAL.pdf#page=7)
discusses physical runaway tests. The pilot mass, reserves, retirement rule and existing test criteria are unchanged.

### Which results transfer

- On WIN-NGH3090U80V, Batlib had uncommitted flight work on top of `b0ae8f7`. Its study, older-cell scores, cell data and five flight modules
  matched the local snapshot byte for byte. The flight model reproduced all five plans on both original duties and the scores of six
  [older VTC6 cells](https://pmc.ncbi.nlm.nih.gov/articles/PMC10238407/). No fitting to those records. The separate
  [lithium-metal study](https://github.com/dsanimm/battery-energy-density/tree/5e7d6398b18b427d8ecc55a4d4c64565b8c43bfc/study)
  supplied the corrected continuous-flight calculation in place of the older sibling checkout. All 21 selected takeoff–cruise–landing
  control results matched, including zero credit for failed flights. These are reproduction checks. There were no independent physical pack tests.
- Batlib's **39 min 50 s** for 2,700 VTC6 cells was cruise on its own 160 kg pack and a different mission. Here the aircraft is 280 kg
  including the 95 kg pilot and parachute. The front-pair layout has 96.12 kg for the complete battery. At hot-day air density it needs
  46.52 kW in hover, 26.42 kW at best endurance and 32.15 kW at best range. Power is at the load bus.
- Times below include 75 s takeoff and 105 s planned landing. They exclude the retry and emergency time. Each SA88 sizing case checks the
  six project conditions, including a worn pack at 35 °C ambient, 25 °C initial, and loss of a motor or pack. **Added stress** here means
  a 2.88 V per-series-cell bus floor, 10% higher power during landing only, and another 180 s hold at loiter power. The hold comes out of
  the plan once. The 180 s emergency diversion, 15 s isolation, 20% normal and 5% final reserves remain separate.

| SA88 layout | Project rules | Added stress | Stress with 35 °C start | Full Batlib stress including 85% capacity |
|---|---:|---:|---:|---:|
| A · six packs, one pair ahead | 30:10 | **25:10** | 25:10 | 22:50 |
| B · six packs, rear raised | 26:40 | 21:30 | 21:50 | 19:40 |
| H · five heavy packs, one pair ahead | 23:00 | **17:40** | 17:50 | 16:00 |
| R · five heavy packs, rear raised | 19:40 | 14:40 | 14:50 | 12:50 |

The last column starts at 35 °C and goes beyond the project's 90% retirement rule. Resistance multipliers are 1.25 in flight and
1.26 at takeoff there. Across 160 cases the first constraint always arose after a pack loss. Halving the step and time grid changed
the result by at most 5 s. A warmer start can help voltage while making the temperature limit more restrictive.

**The 25-minute margin is small.** At exactly 25 min plus the extra hold, A under added stress reaches 2.8872 V per series cell after wiring
on the late pack-out path. It has 7.2 mV to spare, a peak of 53.5 °C and 15.7% charge in the weakest cell. The minimum voltage changed
by 0.074 mV from 1.25 to 0.625 s steps. This only measures numerical precision. The fresh SA88 fit missed held-out 6C and 8C curves
by 23 and 27 mV RMS. Batlib's VAH15 and VAH27 landing errors were 97 and 197 mV RMS and the first warnings were at least 12 and 22 s late.
Those are different cells and duties. Adding those voltage amounts separately as hypothetical allowances gives A 28:30 and 26:00
without the other extra stresses. The 25-minute decision needs an aged SA88 replay under load.

With the same 96 project airframe draws and fixed front-pair rotor geometry, resizing the strings once per draw, A reached 25 min
in 55 draws under project rules and 35 with added stress. H reached it in 7 and 0. Medians were 26.75 and 22.0 min for A, 19.42 and
15.17 for H. Eight A draws and one H draw could not fit even the smallest pack and count as zero. The older 58/96 result above allowed
geometry selection within each draw. These frequencies describe an assumed ensemble.

### What it would take to reach 25 minutes with SA88

In A, keeping the 180 s hold alone gives 27:10. Adding the higher voltage floor gives 25:50, then the extra landing
load gives **25:10**. A 1% increase in electrical demand across that mission cuts the time to **24:45**. Raising the floor
by a further 27 mV as a separate sensitivity gives 24:25 at unchanged demand. The 27 mV is the scale of one fresh-cell RMS
error. It has no known sign or statistical coverage on this flight.

For the heavy front-pair housing, the first passing reductions on a 1% grid were **17% across the mission** (16% gave
24:45, 17% gave 25:20) or **29% in loiter and hold alone** (28% gave 24:50, 29% gave 25:15). At the hot-day bus
this takes loiter from 26.42 kW to 21.93 or 18.76 kW respectively. The first case also reduces hover, landing and diversion
power by 17%. These are targets assuming fixed speeds and 280 kg gross, with no evidence of a drive that can deliver them.

| Heavy housing, five strings | Installed kg | Extra kg needed within 280 kg | Time with added stress | First reduction across all phases for 25 min |
|---|---:|---:|---:|---:|
| 101 series cells | 96.11 | 0 | 17:40 | 17% |
| 104 series cells | 98.33 | 2.20 | 18:45 | 14% |
| 108 series cells | 104.80 | 8.68 | 20:10 | 11% |
| 112 series cells | 107.75 | 11.62 | 21:40 | 8% |

The longer strings are hypothetical. They need equivalent mass removed elsewhere. Beyond 105 cells per pack a fourth
clamped stack adds hardware. All [328 cases](docs/memory/sim-agent/sa88_requirements.json) used the same six operating
conditions and 90% retirement. The 29 cases within 45 s of 25 min changed by at most 2.5 s at 0.625 s steps and 2.5 s
checkpoints. None changed sides of the target.

At seven power settings we also started each applicable landing or emergency at **every 0.625 s** up to the
25-minute plan plus the hold. This checked 102,522 endings without a search over duration. A passed all 14,646 at
unchanged demand. The latest loss was worst, with 7.2 mV per cell left after losing one pack and 15.9 mV after losing
one motor. At 1% higher power, 24 pack failures in the final 14.4 s and the last motor failure breached the voltage floor.
For H the dense check confirmed the 16–17% and 28–29% crossings.

The extra question for the lab is how an aged, clamped SA88 behaves on **this** landing. The simulated A case spends
1,500 s at loiter power including the hold. After isolation and diversion, landing demands 102.34 W at the bus per
surviving cell, versus 93.03 W in the existing profile. The original request tests a different duty and voltage floor. Its acceptance
criteria are unchanged. A result on the original profile alone cannot substantiate this additional margin.

### Cylindrical alternatives

Even a lossless blend of LG M50 and VTC6 cells falls short with the same noncell mass allowance. Integrating Batlib's fitted
open-circuit curves from 5% to full at 90% capacity gives at most 233.31 Wh/kg for M50 and 210.43 for VTC6. The most favourable mix
in A has 59.61 kg of cells and at most 13.907 kWh before any losses or converter mass. On the 25-minute plan a late motor loss plus
diversion needs 14.385 kWh, a deficit of 479 Wh. Changing the power-sharing schedule cannot close this gap inside these assumptions.

We ran 136 configurations at the aircraft string lengths, including the 10% cruise and 1.7 kW cap hybrid commands, a 4 kg converter,
and the loss of one pack from either bank. We also ran 232 direct-bank cases across 84–112 series cells with 1.4 W/(kg K) cooling.
The best was 106s12p VTC6 at 6:35 in A, versus 3:50 for 100s12p. The next attempt hit the heat limit on the pack-out landing with
49% charge still present. The common noncell allowance is a comparison assumption. A cylindrical enclosure would need its own design.

The M50 capacity increase in Batlib's sensitivity study is hypothetical. Its +30% plan failed the pack-loss check in all 30
comparable splits here. Even with fractional string counts, the motor-out power of 54.93 kW forces at least 32.42 kg of VTC6
in A with Batlib's 4 kg converter on the M50 bank. At 90% capacity and 1.15× resistance the energy balance requires **at least
62.1% more M50 capacity** with unchanged mass, voltage, resistance and current limit. This is necessary only. For the bound,
let L be bus-equivalent ohmic loss and P bus demand. Cauchy–Schwarz gives (P+L)² ≤ G L with G bounded above by total cell
mass times the larger cell value of η Umax²/(R₀ m). Integrating the smaller root over the motor-out duty gives at least
705 Wh of loss. Even +60% leaves a 110 Wh deficit. Both bounds depend on this load, mass budget and cell model.

### Lithium-metal pouch screen

Used the published PyBaMM DFN, a 99% electrical path and either 25 °C fixed or the study's NCM92 lumped heat model with the
aircraft's estimated case heat transfer and metal heat capacity. All cells in a bank are alike. This omits the SA88 model's
weak-cell spread and axial temperature gradients. The **wear proxy** reduces accessible cathode fraction to 0.90 and adds
20 Ω·cm² of resistance. Charge reserve uses discharged Ah relative to the accessible window. None of these is a measured
retirement condition for a lithium-metal pouch.

For the aircraft stacks we retained the 60.3 × 125 mm outline, counted whole layers, allowed 3 g for small parts per cell
and recalculated housing mass and heat transfer as the stacks grew. Remaining mass stayed aboard. No NCM92 design checked
with self-heating cleared the emergency screen in the 5.2 mm slot. Growing the stack is an assumption about available space,
clamping and swelling. The housing calculation cannot establish fire protection for a different cell.
LCO at 4.8 V was only tested at fixed temperature. At 100 cells in series it also uses all 480 V of the assumed drive ceiling.

| Cathode in a deeper stack | Six packs fresh | Six packs, wear proxy | Five heavy, wear proxy |
|---|---:|---:|---:|
| NCM92 106.77 µm, 27.52% void | 9:40 | 4:00 | No mission |
| 88 µm, 28.5% | 15:00 | 8:20 | No mission |
| 76 µm, 29% | 21:00 | 13:00 | No mission |
| 60 µm, 33% | 45:50 | 30:40 | 10:50 |
| New screen, 40 µm, 29% | 43:50 | **38:10** | 19:50 |
| New screen, 40 µm, 37% | — | 33:40 | **23:30** |

Times are minutes and seconds on the hot duty, including the normal retry requirement and separate failure checks. Zero means
no complete mission met all sampled checks. A dash means untested. These are model comparisons, with **no evidence that the
extensions can be made, cycled or safely installed**. Among the nine 40/50/60 µm by 29/33/37% combinations, the best wear-proxy
result used 29% porosity in A and 37% in H. For these two choices the added landing stresses give **34:00 and 17:40**.
For the six-pack 40 µm choice, half the assumed heat transfer gives 32:30 and doubling the extra resistance gives 35:10.

**The high-rate model can change the decision.** At 4 mAh/cm² and 2C, [the published check](https://github.com/dsanimm/battery-energy-density/blob/5e7d6398b18b427d8ecc55a4d4c64565b8c43bfc/study/results/validation_ncm92.csv)
gives 17.15 mWh with the usual diffusion factor of 3 versus 6.86 mWh in the reference fit. The fit itself missed the experiment
by 174 mV RMS. The [underlying half-cell work](https://pure-oai.bham.ac.uk/ws/portalfiles/portal/306805240/JackowskaR2026Transport.pdf#page=9)
reports particularly poor high-rate performance for the thicker loading. Trying the two 2C rate-specific factors (0.32 and 12.26
for different loadings) gives **11:10 and 40:50** for the six-pack 40 µm choice and 9:00 and 37:50 for 60 µm. These are stress
cases, without a probability interpretation. A measured high-power discharge and heat trace would be more informative than a finer
search over porosity.

**Space needed for 25 minutes.** In A, the 40 µm, 29% design used 41 layers at maximum mass. That leaves 29 g across
the aircraft and adds 133 mm to the longest stack. Checking every layer count from 22 to 41 gave these crossings.
The 60 µm reference used 18 to 31 layers. The added-stress search retested every thickness that met the ordinary target.

| Design and duty | Last miss → first pass | Peak °C at 25 min, miss → pass | Pouch thickness at pass | Added stack length | Mass left |
|---|---:|---:|---:|---:|---:|
| 60 µm, 33% | 29 → 30 layers | 60.75 → 59.58 | 8.48 mm | 112 mm | 2.61 kg |
| 40 µm, 29% | 35 → 36 layers | 60.06 → 59.09 | 8.03 mm | 96 mm | 7.36 kg |
| 40 µm, 29%, added stress | 37 → 38 layers | 60.26 → 59.30 | 8.46 mm | 111 mm | 4.43 kg |

The 60 µm option reached just 23:30 under added stress at 31 layers. The temperatures in the table come from
[ten finer checks at the decision time](docs/memory/sim-agent/pouch_25min.json). All three misses exceeded 60 °C
on landing after a late pack loss. The small differences locate the model boundary. They give no real temperature margin.
At the lower diffusion factor, even 41 layers of the 40 µm design exceeded 60 °C during diversion.

For the [four finalist replays](docs/memory/sim-agent/pouch_fine.jsonl), increasing cathode mesh points from 24 to 36 and
radial points from 8 to 24, testing failures every 5 s during takeoff and 60 s in loiter instead of 25 and 300 s, and
refining the boundary to 5 s instead of 10 s left all four reported times unchanged. The maximum relative discrepancy
between commanded and reconstructed bus power in the design sweeps was 0.0026%. Outages between checkpoints and
uncertainty in the cell model remain.

### Replaying the four aged designs

The [published flight-200 table](https://github.com/dsanimm/battery-energy-density/blob/5e7d6398b18b427d8ecc55a4d4c64565b8c43bfc/study/ideas100/combos/designs.csv)
uses a different mission, with 250 kg of battery, two 60 s bursts at 105 kW and 33 kW cruise. The last two designs assume
two services and lithium replenishment. The source means include zero credit for failed simulations. We transferred the calculated
accessible fraction and extra resistance only. We did not simulate 200 cycles of our aircraft or establish a service life.

Of 5,120 source states, 2,341 had at least 90% accessible fraction. We took the same 96 indices per design, independently
of flight outcomes (NumPy permutation, seed 20261230). This gives 384 paired rows, including four duplicate states.
The counts below apply to **25 minutes under ordinary project loads in A**, with a retry and separate motor and pack losses at
the end of loiter. An earlier outage could also fail. The rows are dependent model scenarios, so the counts cannot estimate reliability.

| Design | Reported mean Wh/kg on source duty | Source sizing | Installed, held at 25 °C | Installed, passive | Twice heat transfer | Twice, weaker temperature response |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary, 64 µm, 4.5 V | 284 | 85 | 23 | 0 | 66 | 0 |
| Base, 64 µm, 4.4 V | 317 | 94 | 37 | 0 | 79 | 0 |
| Pulse charging, 76 µm, 25% void | 337 | 96 | 0 | 0 | 0 | 0 |
| All measures, 76 µm, 29% void | 352 | 95 | 37 | 0 | 76 | 0 |
| **Passes out of 384** | | **370** | **97** | **0** | **221** | **0** |
| Of the 193 at ≥90% accessible fraction | | 186 | 79 | 0 | 113 | 0 |

- **Source sizing** uses 94.92 kg after switches, each state's pack mass multiplier and continuous electrode area.
  The first three designs stay at 25 °C. The fourth starts at 15 °C in 35 °C air with the source thermal assumptions.
- **Installed** uses the same 600-cell housing calculation as the thickness screen. It fits 69–80% of the median electrode
  area available under source sizing. At fixed 25 °C, every failure is a voltage failure. Starting at 25 °C in 35 °C air
  with the passive case, all 384 exceed 60 °C, one during loiter, 146 in the emergency diversion and 237 during landing.
- **Twice heat transfer** doubles conductance from about 34 to 68 W/K at zero extra mass and power. Only 0.75–1.73 kg
  remains in the mass budget. Warming also improves transport in the model. All 97 fixed-temperature passes still pass
  and another 124 cross the voltage threshold. Of those 221 passes, 70 come within 1 °C of the heat limit.
  Halving all five assumed activation energies at the same doubled conductance leaves **zero passes**. All 384 exceed
  60 °C, including 295 during the pack-loss diversion. Measure the voltage and heat response over temperature before
  relying on the predicted benefit of stronger cooling.

The [reproduction commands](README.md#reproduce-the-batlib-comparison) write the [raw results](docs/memory/sim-agent).
The comparison uses the project's pack model and the published PyBaMM solver. No independent physical audits were available.

## Reducing SA88 aircraft power by 17%

**2026-12-30 · Five rounds of design exploration.** A lighter 8:1 drive is a useful **test case**. With the two extra
physics checks below it cuts the weakest phase by **17.57%**, normal energy by **17.70%** and gives **26 min 10 s**
of planned flight plus the hold. Add the same hypothetical 500 W of accessories to both aircraft and those become
**17.24%, 17.40% and 25 min 20 s**. A 1 kW load takes it below both targets. Actual accessory demand is unknown.
No design has demonstrated the required power, mass, thrust and safety together. The SA88 and the physical tests
in [the lab request](LAB_TEST_REQUEST.md) remain unchanged.

### What was held fixed

H is the open aircraft with four stacked pairs, one pair forward, 2.012 m rotors, 5 m across, the 95 kg pilot,
parachute and five heavy 101s stacks. The battery weighs 96.106 kg. The gross limit stays 280 kg.
Except for the explicitly lighter-frame diagnostic, calculate loads at 280 kg even when there is mass left over.
Keep the 90% retirement rule, the six battery conditions, 60 °C limit, 25 °C initial pack and up to 35 °C air,
20% normal reserve, 5% final reserve, and 2.88 V per cell after wiring. A 25-minute plan is 75 s takeoff,
1,320 s loiter and 105 s landing at 110% hover power. Add 180 s at loiter **once**. Also require a 60 s
retry and second landing, or 15 s isolation, 180 s diversion and landing after either one motor or one pack fails.

- **Strict saving** is the smallest relative decrease at hot hover, 19 m/s loiter, 30 m/s diversion and the two
  fault-loaded hover and diversion comparisons. Landing power factors cancel in like-for-like ratios. Loss of a
  pack increases the load per surviving cell. It does not decrease total demand. Mild speeds remain 18 and 28 m/s.
- **Normal energy** is bus energy for the 1,680 s normal duty including the hold. Extra emergency legs are feasibility
  tests. **Planned time** excludes the hold. None of these metrics can substitute for the others.
- In the original model, H uses **46.517 / 26.419 / 32.153 kW**, **13.470 kWh** and reaches **17 min 40 s**.
  A 17% cut requires at most **38.609 / 21.928 / 26.687 kW** and **11.180 kWh**. The earlier uniform 17% control gives
  25 min 20 s. A loiter-only 29% cut also gives 25 min 15 s but leaves hover and diversion unchanged.
- A second calculation lets fixed-pitch hover RPM grow by √(1.225/1.10) at constant thrust coefficient in hot air.
  It also passes gearbox friction torque through the motor when calculating winding loss. It applies these changes
  to **both** sides. This shifts H to **46.161 / 26.398 / 31.925 kW**, **13.442 kWh**, **17 min 50 s**.
  The corresponding caps are **38.313 / 21.910 / 26.498 kW**. These are sensitivity checks on shared equations.

### Five rounds and what changed the decision

Three isolated searches looked at airflow, losses at each shaft, and where the structure carries lift. Each round
tried five changes in timing, representation, measurement, an assumed restriction and a method borrowed from another
field. The [idea record](docs/memory/sim-agent/power_ideas.json) gives the 25 moves, conventional comparisons,
assumptions and quick checks. The two blind assessments covered 14 proposals. Seven missed hard criteria and
seven need measurements. The verified hardware set is empty.

| Round | Idea tested | Decisive result |
|---|---|---|
| 1. Reallocate thrust | Vary the upper and lower rotor speeds. Allow 5% less hover power in intact operation only. | Loiter and hold use 81.7% of normal energy. The split saves 0.91% of trip energy and adds 35 s. It gives no loiter or diversion saving. |
| 2. Clear the wakes | Offset rotor tiers, redistribute thrust or move supports out of the wash. | Even setting the model's three interaction factors to one saves 17.92% energy but only 12.00% in diversion. Eliminating download alone saves 5.11% in the weakest phase. |
| 3. Give the frame lift | Use a lifting brace at 19 and 30 m/s, or turn a fairing into a small lifting surface. | A 20% lift share needs 3.07 m² at lift coefficient 0.9. It saves 20.32% energy and no hover power. A rough structural proxy puts it 8.88 kg over, even crediting all booms. The small fairing drops from 17.25% to 15.84% under the second calculation. |
| 4. Slow the rotor | Buy more torque with gearing and a wider blade. Account for motors, controllers, cable allowance and gears. | The tempting 92 m/s case gives 17.32% only with rotor mass frozen. Charging 9.24 kg for blade area still leaves it 7.35 kg over and 3.14 Nm short after resizing motors. |
| 5. Require simultaneous margins | Compare complete channel losses, loaded blades, mass, accessory demand and voltage on the same mission. | In the 6:1 case each pair of small misses in blade drag, frame download and gear friction retains 17.10% or better. All three together leave 16.89%. Each miss used 40% of the single-parameter tolerance. |

The hover allowance comes from [fixed-pitch X8 experiments](https://pure.psu.edu/en/publications/analytical-and-experimental-power-minimization-for-fixed-pitch-co/).
The wake result is a thought experiment. [DLR tests](https://elib.dlr.de/223961/1/ELIB-Eintrag-2025-KostekA-223961-PaperPublished.pdf)
on single rotors do not establish this installation's flow. The incremental blade mass uses the relative radius, chord
and tip-speed exponents in [NASA NDARC](https://ntrs.nasa.gov/api/citations/20220000355/downloads/Johnson%20TP-20220000355%20v1.pdf#page=274)
at fixed count and flap frequency ratio. The base rotor mass still follows diameter to the power 2.5. No weight credit
is taken below that value. The helicopter regression is an extrapolation here. Half and full incremental charges
are both in the [search results](docs/memory/sim-agent/power_sweep.json).

### The drive and the airframe have to change together

The [grid](docs/memory/sim-agent/power_grid.npz) contains 193,752 evaluations across 11 assumption sets.
Diameter is 85–100% of H, speed ratios run from direct to 8:1, nominal hover tip speeds from 88 to 160 m/s
and blade loading from 0.08 to 0.11. Up to five motor masses span the torque minimum to the mass cap.
A total of 117,182 evaluations pass the original sizing and extra hot-torque screen. Some evaluations share
hardware or parameters. Counts are neither independent trials nor a global optimum.

The common aerodynamic hypothesis is a blade drag coefficient at reference loading of 0.008 instead of 0.010,
2% instead of 5% of weight added to thrust for frame download, and drag area 0.48 instead of 0.60 m².
Allow 1 kg for changes in addition to priced blade mass, eight controllers of 1.2 kg each and the original 10% wiring
allowance on motors and controllers. Keep the 10% forward-power allowance. The favorable motor and controller map
uses both low coefficients from the project range, 5.0 instead of 6.5 on the torque-squared term and 0.40 instead of
0.50 on the speed term. The gearbox term is 2% of **peak rated shaft watts at reference hover RPM**, scaling
with speed. This does not mean 98% efficiency. All of these simultaneous improvements are assumed.

At the **same** 8:1, 108 m/s, 280 kg point, the second calculation gives a useful four-way comparison.

| Minimum saving | Ordinary motor losses | Low motor losses |
|---|---:|---:|
| 3% gearbox term | 14.37% | 16.85% |
| 2% gearbox term | 16.41% | **18.84%** |

With H's original aerodynamic and motor coefficients, even the best geared grid point gives 7.83% in the original
model and 6.15% under the additional checks. At direct drive the grid reaches only 9.69% nominal even granting
the lower drag and lower motor losses with 1.2 kg controllers. A measured direct drive outside this model could do better.

| Proposed drive, nominal hover tip speed | Installed kg | Original minimum cut | Second minimum cut | Second energy cut | Second planned time | With 315 V floor |
|---|---:|---:|---:|---:|---:|---:|
| 6:1, 120 m/s, 0.900 kg motor | 279.58 | 18.88% | 17.54% | 17.62% | 26:10 | 18:55 |
| 8:1, 120 m/s, 0.720 kg motor | 278.36 | 18.94% | 17.57% | 17.70% | 26:10 | 19:00 |
| 8:1, 108 m/s, 0.737 kg motor | 280.00 | 20.04% | 18.84% | 18.94% | 26:50 | 19:30 |
| 8:1, 125.7 m/s, 0.685 kg motor | 279.49 | 18.54% | 17.08% | 17.15% | 25:55 | 18:40 |

These figures exclude unmetered accessory loads. The 108 m/s rotor reaches an implied peak blade loading of
0.171 compared with H's 0.127 in the original calculation and has 0.83 Nm nominal hot torque margin. Both 120 m/s
cases reach 0.149. With loading capped at H's level in each model, the coarse grid for the low motor and 2% gear
case achieves just 16.61%. Continuous constrained tuning from three starting ratios finds 17.20% at zero spare mass
and torque, or **17.10%** with 0.50 kg and 2 Nm held back. Rounding to the last row retains 17.08%, with only 38 W
of hover margin. Even 250 W shared accessories cut this to 16.99%. That small gap was a grid effect.

### How fragile are the results?

The lighter 8:1 case needs **37.715 / 21.760 / 24.689 kW** under the second calculation, with no accessories.
That saves 18.30% in hover, 17.57% in loiter and 22.67% in diversion. Its 2.379 kWh normal saving consists of
1.687 kWh lower winding loss, 0.858 lower blade profile work, 0.323 lower induced work and 0.207 lower airframe
drag work, offset by 0.212 more speed-dependent motor loss and 0.484 in gear loss. Net energy is 11.062 kWh.

| Same fixed accessory load on both aircraft | Minimum cut | Normal energy cut | Planned time with lighter 8:1 |
|---|---:|---:|---:|
| 0 W | 17.57% | 17.70% | 26:10 |
| 250 W | 17.40% | 17.55% | 25:45 |
| 500 W | 17.24% | 17.40% | 25:20 |
| 1,000 W | 16.93% | 17.11% | 24:30 |

The 500 W case uses **11.296 vs 13.675 kWh**. A constant load uses power during all legs and is shared over the
surviving packs. It receives no increase from the approach or motor-out multipliers. A load exclusive to
the new hardware spends power margin watt for watt. With no common auxiliary load there are 150 W available.
With the 500 W shared illustration only **65 W** remain. These loads are sensitivities, not measured consumption.

**Measure the baseline at the same time.** At 19 m/s, 22.260 kW with accessories must be compared with at least
26.820 kW to claim 17%. The simulated H value is 26.898 kW. A reference just 79 W better than predicted could
erase the claim even if the proposed aircraft performs exactly as modeled. Measurement uncertainty must be
small enough to resolve this gap. The battery duration test still uses the absolute loads.

Without accessories, holding all other hardware and inputs fixed, the 120 m/s, 8:1 case loses its 17% margin
at **0.00831** blade drag coefficient, **2.54%** download, **0.518 m²** drag area or **2.28%** gearbox term.
These are separate breakpoints. They cannot all be consumed simultaneously. Full values and combined
perturbations are in the `limits.balanced` entry of [the component ledger](docs/memory/sim-agent/power_cases.json).

In [96 paired variations](docs/memory/sim-agent/power_worlds.json) the whole configuration stays fixed, including
all 505 cells, speeds and drive sizes. Reuse the same input draws as the Batlib comparison. Propeller, body,
gear, housing and wiring uncertainty apply to the installed parts. The candidate keeps its relative improvements
in each draw, which may be optimistic. Test 280 kg power even on overweight draws for diagnosis only.
The table uses the second calculation without accessory demand. The counts are not chances of success.

| Drive | At least 17% vs paired H | Battery gives 25 min | Fits mass and drive limits | All three | Also under original fixed caps |
|---|---:|---:|---:|---:|---:|
| 6:1, 120 m/s | 63 | 45 | 38 | 3 | 1 |
| 8:1, 120 m/s | 63 | 50 | 41 | 8 | 3 |
| 8:1, 108 m/s | 81 | 61 | 19 | 10 | 8 |
| 8:1, 125.7 m/s | 54 | 41 | 30 | 2 | 0 |

The comparison airframe itself can miss its hot torque or mass allowance. Requiring it to fit as well leaves
2, 4, 5 and 1 joint cases respectively. Its modeled torque was originally sized at 1.225 kg/m³. Holding the
same RPM at 1.10 kg/m³ leaves H short by 2.15 Nm at peak in the extra diagnostic. There is no measured baseline
at full scale. A high relative saving can reflect an unusually inefficient reference.

With the same **500 W** on each side, all 96 inputs per design were rerun, including recalculation of the
percentage cuts and every battery leg. The counts in the same order become **0, 4, 5 and 0** for simultaneous
power, time and installation limits after dense timing checks. For the lighter 8:1 case 63 meet the power goal,
32 allow the flight and 41 fit the installation. Only draws 10, 38, 79 and 83 satisfy all three. Draws 38 and 79
have just 0.10 V at the bus above the floor. The 108 m/s option succeeds on different draws, 2, 30, 40, 77 and 81.
That comparison does not identify a reliable winner. See `accessory_stress` and `auxiliary_W` in
[the component ledger](docs/memory/sim-agent/power_cases.json). The added load is hypothetical and constant.

### Measurements that can rule out the idea

1. **Check existing drive records first.** For the 120 m/s, 8:1 hypothesis each channel including controller,
   gearbox and wiring is estimated at 3.729 kg and can weigh at most **3.934 kg** with everything else fixed.
   The motor alone is 0.720 kg and the gearbox is 1.617 kg. The blade estimate is 19% wider in mean chord and
   0.97 kg heavier across eight rotors. The extra 1 kg allowance must cover other changes. Any additional
   cooling, mounts, guards and supports still have to fit. Ask for a complete weighed assembly.
2. **Measure losses at load.** At 19 m/s the estimate is 2.281 kW of output at about 1,000 rotor RPM and
   8,004 motor RPM. With 500 W of shared accessories, each motor, controller and gear together can lose at most
   **447 W** on average. The estimate is **439 W**, or about **658 kJ per channel** over loiter and hold.
   Pair-average loads are insufficient to prove thermal or fault limits. Log DC power, shaft torque and RPM,
   installed forces and temperatures together. A measured excess rejects this particular point unless a
   measured shaft saving pays for it. No motor heat model establishes that it can run continuously.
3. **Check low-voltage thrust before accepting a time prediction.** With 500 W, the last pack-loss landing
   at the 25-minute boundary reaches **292.42 V** at the bus in the lighter 8:1 case. That is 1.54 V, about
   15 mV per series cell, over the 290.88 V model floor. Adding the separate 27 mV sensitivity exceeds that margin.
   The [Hobbywing P50M manual](https://www.hobbywing.com/en/uploads/file/20260206/5f1e5bbd207fc0425f83011d245e567b.pdf)
   lists 315 V minimum for hover thrust and 336 V for maximum thrust. This is a different unmanned drive.
   The 315 V column is a sensitivity throughout the duty, not a requirement assigned to a new drive.
   At that floor the uniform 29% control still fails 55 endings, while 30% clears them on this grid.
4. **Check installed thrust and flight control separately.** The 120 m/s alternative requires 71.4 kgf per
   stacked pair at 1.10 kg/m³ with the assumed 2% download, at no more than **9.58 kW** per pair before
   accessories. In the [H15MD 69 V static table](https://www.hobbywing.com/uploads/file/20260306/b7d1110af3ded647084fcefbdda6e17b.pdf#page=4),
   a different 64-inch pair at equal projected disc loading interpolates to 46.60 kgf at 5.57 kW.
   At an assumed test density of 1.184 kg/m³, ideal induced power divided by DC input is about 0.79 versus
   0.73 needed here. Different voltage, diameter, speed, loading limits and installation prevent direct transfer.
   This earns no modeled saving. Forward flow, post-fault authority, structure, drive heat and the aged SA88
   and clamped-stack fire tests remain open. A landing power pulse is not a measured thrust curve.

[Power and component ledger](docs/memory/sim-agent/power_cases.json) ·
[Six-case duration searches](docs/memory/sim-agent/power_missions.json) ·
[Failure-time replay](docs/memory/sim-agent/power_endings.json) ·
[Reproduction](README.md#reproduce-the-17-power-study).
The search uses 1.25 s integration with a final 5 s time grid. Independent timing replays use 0.625 s and
14,646 applicable endings per 25-minute check. The four rows above, the three close accessory cases, and the
joint survivors in those four paired groups passed the dense timing replay. This verifies sampled times only.
The calculations share a battery model and aircraft assumptions. No physical qualification or false-discovery
guarantee follows.

### Existing propulsion systems checked on 2026-12-30

**No complete match demonstrated.** Two commercial coaxial systems clear the static power screen in the
manufacturer's conditions. Neither fits the aircraft. The closest light high-voltage kit has only single-rotor
data. Retain the 8:1 case as a hypothesis. No flight time, airworthiness or safety credit from this check.

**Compare the same load.** Use the [component ledger](docs/memory/sim-agent/power_cases.json), corrected H,
280 kg, 2% download and the same 500 W accessory load on both aircraft. Propulsion DC limit per phase in
watts = `0.83 × (reference_both propulsion W + 500) − 500`. This gives **38.228 / 21.825 / 26.413 kW**
for hover / 19 m/s / 30 m/s and **45.155 / 31.203 kW** for the two motor-out comparisons. Each pair needs
71.4 kgf at 1.10 kg/m³ within **9.557 kW**. The masses below include propellers unless specified. The budget
is **11.442 kg per pair** = 2 × [3.9344 kg drive + (13.324 + 0.969) kg blades / 8]. All other mass stays fixed.
The 101s bus reaches [424.2 V at full charge](https://amprius.com/documents/Amprius_Product_Catalog.pdf#page=10)
before transients and falls to 292.42 V in the modeled late pack-loss landing. The landing calculation specifies a power pulse.
Thrust at that voltage remains unmeasured.

**Coaxial bench evidence.** Linearly interpolate electrical input at 71.4 kgf between the two neighboring
thrust rows in each manufacturer's table. Values below use sea level and 25 °C. For a density sensitivity
only, multiply by `√(1.184 / 1.10)` at fixed thrust and unchanged ideal-to-DC power ratio. Neither column
includes airframe interference. The 72-inch P115M is the 2025 version.

| Measured pair and test voltage | Interpolation inputs (kgf, W) | Bench kW | Density sensitivity kW | Integration constraint |
|---|---|---:|---:|---|
| [H15MD Plus 73×21, 92 V](https://www.hobbywing.com/en/uploads/file/20260304/dbc4f7730bd7b4ba69ec992a1390e4f8.pdf#page=4) | (71.028, 9002.2) to (76.687, 10073.2) | 9.073 | 9.413 | [36–130 V, 14.55 kg before two 1.30 kg props](https://www.hobbywing.com/en/uploads/file/20260302/47e230d1835ba8ee5b822f7f24e62df6.pdf) |
| [P115M 72×25, 720 V](https://www.hobbywing.com/uploads/file/20251015/1a92ae8198d5a9ebbf5c4a02cd70735f.pdf#page=4) | (65.722, 8272.8) to (72.482, 9540.0) | 9.337 | 9.687 | [500–810 V, 16.50 kg](https://www.hobbywing.com/uploads/file/20250925/b7461e8dee6a82318d3352b542209d30.pdf) |
| [H15MD 64×23, 92 V](https://www.hobbywing.com/uploads/file/20260306/b7d1110af3ded647084fcefbdda6e17b.pdf#page=10) | (70.987, 10236.1) to (76.544, 11476.1) | 10.328 | 10.715 | [36–130 V, 60 kg recommended per pair](https://www.hobbywing.com/en/uploads/file/20260204/3e09b4d810f83109f72ccc6940944960.pdf) |

At 108 V the same H15MD Plus propellers interpolate to 9.157 kW (page 7). At 92 V the density
sensitivity leaves **144 W per pair**. Four sets exceed the mass budget
by 22.83 kg using the [English manual](https://www.hobbywing.com/en/uploads/file/20260320/cf2c469923c777e1d878e3930855b885.pdf),
which specifies unmanned aircraft. Even the [earlier 12.69 kg listing](https://www.hobbywing.com/uploads/file/20260204/600f95216500203dacf525d4a4cfa450.pdf)
exceeds the budget before propellers. At the adjacent 56% throttle row, the upper and lower rotors produce
**42.045 and 28.983 kgf** (pages 2–4). A 35.7 kgf average cannot establish either rotor's rating.

**First kit to investigate.** [MAD AM40 10 KV, 61×17](https://www.madmotor.cn/?page_id=69208&post_type=product)
weighs 5.06 ± 0.10 kg with propeller, recommends 40 kgf and lists a 200–435 V SineSic 50A Pro controller.
MAD specifies 96s. Require explicit approval for 101s, voltage excursions and the landing load. Its motor
and controller alone total 4.238 kg, above the 3.934 kg allocation if retaining the modeled 79.2-inch rotor.
With the supplied 61-inch propeller, the [single-rotor tests](https://www.madmotor.cn/qfy-content/uploads/2025/10/ff156190fca0c041a973f863a27ee665.png)
bracket 35.7 kgf at (32.2, 3720.0) to (38.5, 4826.7) near 355 V and (32.0, 3796.2) to (38.5, 4869.2)
near 400 V. Doubling the interpolants gives **8.670 / 8.814 kW for two isolated rotors**. Only **10.2% / 8.4%**
additional input fits for stacking, atmosphere and installation combined. As a cross-check, ideal induced
power over one projected 61-inch disc at the hot condition is 9.102 kW, already 95.2% of the DC ceiling.
This single-disc comparison cannot establish the performance of a coaxial pair. The 55×22 option already needs
9.741 / 9.796 kW in isolation. Eight separate 61-inch rotors on the project's regular ring span 5.80 m.

**Other stock options.** [AM30](https://www.madmotor.cn/?page_id=69233&post_type=product) recommends 30 kgf
and its [55×22 test at 399 V](https://www.madmotor.cn/qfy-content/uploads/2025/10/740354d64790a766feea013075aa013f.png)
draws 4.956 kW at 35.7 kgf alone. The [P50M](https://www.hobbywing.com/en/products/p50m) needs 315 V for
hover and 336 V for maximum thrust, even though normal operation starts at 280 V. Its lighter published
mass of 6.2 kg exceeds 5.721 kg. [H3X HPDM-30](https://www.h3x.tech/products/hpdm-30) weighs 4.1 kg before
gearing and offers 15.8 Nm continuous against 21.78 Nm at the rotor in loiter. [MGM REX 30](https://mgm-compro.com/electric-motor/rex-30-25-kw/)
weighs 5.25 kg before its controller. The [NeuMotors P62](https://neumotors.com/gearboxes/) is a 425 g,
6.7:1 reducer. Its power rating alone gives no torque, thrust-bearing or loss data for the proposed rotor.
The [4415/3Y/60](https://neumotors.com/wp-content/uploads/2023/10/2023-10-Oct-11-neumotors-44xx-datasheet.pdf#page=2)
lists 167 V calculated from speed and KV. A compatible 101s motor, inverter and reducer remain unverified.

**Changing the rotor count.** These are separate arithmetic checks at the same gross weight, download and
propulsion limits. Use `mission._geometry` at 1.05 diameters between neighboring hubs and `motor_out("flat", n, "peak")`
for static balance. Reusing the total 45.77 kg allowance ignores changes to arms and wiring. No mission rerun.

- Six [MAD AM50 65×18](https://www.madmotor.cn/?product=mad-aeromax-am50-kit-%E5%A5%97%E4%BB%B6-400v) kits weigh 41.28 kg.
  Their [355 / 400 V tables](https://www.madmotor.cn/qfy-content/uploads/2025/10/b755eafc10a229837b6fc03436dbabc4.png)
  give **38.145 / 38.318 kW** at 6 × 47.6 kgf before installation. Width is **5.118 m**. With one motor out,
  balanced lift and yaw leave four loaded rotors at 71.4 kgf each. The tables give **45.878 / 47.044 kW**
  against 45.155 kW. The 61×17 fits at 4.803 m but needs 39.812 / 40.857 kW in normal hover.
- Four [P85M 73×25](https://www.hobbywing.com/uploads/file/20260319/4289b9cb5082bbe80550301a1f6aaec6.pdf)
  units need 41.853 / 41.943 kW at 355 / 400 V. The [minimum input is 315 V](https://www.hobbywing.com/products/p85m).
  With one failed motor, the project's flat quad cannot balance lift, roll, pitch and yaw simultaneously.

**Decision test.** Request existing data from MAD for two counter-rotating 61×17 units. Ask for rotor
spacing, air density, thrust, DC input, RPM and temperature for each motor and controller. Reject this pairing
if it exceeds 9.557 kW at 71.4 kgf in the installed hot condition. Then check force and power in forward flow.
The four pairs can average **5.456 kW each at 19 m/s** over the 1,500 s loiter and hold, and **6.603 kW at
30 m/s** in diversion. Verify low-voltage thrust through the 105 s landing, motor-out authority and the
full battery replay. The 447 W loss allowance applies only at the original rotor's shaft load.
The battery fire and crewed-flight requirements still apply.

## MAD AM40 with 61-inch propellers

**Recommendation on 2026-12-30. Keep the original propulsion as the baseline.** The AM40 swap alone
shortens the modeled flight by 35–55 seconds. Reducing drag and downwash helps both drives. At the same
19 m/s the original drive on that improved airframe lasts 40–70 seconds longer than the AM40. At the best
modeled loiter speeds they are within 25 seconds of one another. No proposed AM40 layout meets the 17%
electrical saving or 25-minute plan under the central assumptions.

[Study code](am40_study.py) · [MAD inputs](docs/memory/sim-agent/am40_input.json) · [Numerical results](docs/memory/sim-agent/am40_results.json)

### What changed

Use eight [AM40 10 KV kits](https://www.madmotor.cn/?page_id=69208&post_type=product) with the SineSic 50A Pro
and FLUXER PRO 61×17. Each assembly is 5.06 ± 0.10 kg with its supplied leads. The four coaxial pairs
keep the H hubs, 0.503 m vertical separation (0.325 diameters), one pair forward. Span falls to 4.537 m.
The kits total 40.48 kg. The mass estimate includes the protected battery, unchanged booms and 1 kg for changes.
It gives 274.71 kg, leaving 5.29 kg, or 4.49 kg at maximum kit mass. Long leads, fittings, cooling and structure
still need actual weights. Loads stay at 280 kg. The separate 274.71 kg calculation gives 19:40–20:15 on the
improved airframe if all of that margin is unused.

Keep the 95 kg pilot, parachute, five 101s SA88 packs at 90% retirement, 500 W accessory load and
[the same severe duty and six battery cases](#reducing-sa88-aircraft-power-by-17).
Times include takeoff and landing. Each plan must also cover a 180 s hold and the relevant retry or failure sequence.
Power is total electrical demand after wiring at 1.10 kg/m³. Energy is demand for the fixed 25-minute plan plus
hold, even if the battery cannot complete it. The ranges span two propulsion tables, without a statistical interpretation.

| Aircraft | Hover kW | Loiter kW | Divert kW | Required kWh | Planned min:sec |
|---|---:|---:|---:|---:|---:|
| Original H, original drive | 46.66 | 26.90 | 32.42 | 13.675 | 17:15 |
| Original H, AM40 | 47.43–48.09 | 28.01–28.30 | 30.86–31.05 | 14.179–14.333 | 16:20–16:40 |
| Improved airframe, original drive | 44.56 | 25.18 | 29.00 | 12.849 | 19:45 |
| Improved airframe, AM40 | 45.50–46.27 | 25.91–26.23 | 27.98–28.20 | 13.200–13.378 | 18:35–19:05 |
| Improved airframe, original drive at 20.4 m/s | 44.56 | 25.10 | 29.00 | 12.816 | 19:50 |
| Improved airframe, AM40 at 20.4 m/s | 45.50–46.27 | 24.51–24.80 | 27.98–28.20 | 12.618–12.780 | 19:45–20:15 |
| Staggered AM40, 5 m span | 39.39–40.05 | 27.00–27.35 | 29.30–29.52 | 13.335–13.512 | 19:10–19:35 |
| Goal | ≤38.73 | ≤22.33 | ≤26.91 | ≤11.350 | ≥25:00 |

“Improved” assumes that the airframe reduces drag area from 0.60 to 0.48 m² and downward force
from rotor wash from 5% to 2% of aircraft weight. The loiter search checks 6–44 m/s in steps of 0.1 m/s.
On the improved frame the best mild-day loiter shifts from 18 to 19.4 m/s with AM40 and 19.3 m/s with
the original propulsion. Diversion stays at 30 m/s hot and 28 m/s mild.
The original-frame AM40 peaks in endurance near 21.2 m/s hot, giving 17:30–17:50 with mild speed also retuned.

### Evidence and limits of the calculation

- Read all 30 rows of MAD's [two 61-inch static sweeps](https://www.madmotor.cn/qfy-content/uploads/2025/10/ff156190fca0c041a973f863a27ee665.png).
  At 35.7 kgf one isolated rotor interpolates to 4.335 / 4.407 kW at nominal 355 / 400 V. Both loaded
  voltage and battery temperature evolve during each simulation. The two runs use different fixed propulsion maps.
- Infer approximate weighted solidity from the [blade outline](https://www.madmotor.cn/qfy-content/uploads/2025/10/ddfe2690ec1acd4b1e1b9a83d5bf4cec.jpg).
  Subtract assumed blade profile power from measured shaft power, calibrate the remaining induced component
  at each load and use the project inflow, drag and forward-wake equations. Estimate off-stand electrical loss
  by scaling each measured loss with a constant plus torque squared. On the same motor's separate 55-inch rows,
  the electrical calculation given shaft load has 1.46% / 1.64% RMS relative input error. That check cannot
  validate the assumed rotor aerodynamics. Only the 61-inch propeller is flown in the model.
- Assume 1.184 kg/m³ on MAD's stand, vary it from 1.10 to 1.225, and retain the project's 10% forward
  allowance centrally. Use a hover induced-power multiplier of 1.28 with both discs counted
  ([momentum theory, Table 1](https://www.sciepublish.com/article/pii/396)). Across 1.22–1.41 alone the improved
  AM40 gives 17:20–19:45. Combining favorable density, blade drag, interference, speed, drive efficiency and
  zero forward allowance gives 23:50–24:30. It still misses hover. A diagnostic removing all interactions and
  the forward allowance passes both objectives on one map only. Those assumptions have no support for stacked pairs.
- At 71.4 kgf per pair the improved aircraft needs **11.25–11.44 kW** against **9.557 kW** allowed before
  accessories. The model adds 25.5–25.6% over two hot isolated rotors, with room for only 4.9–6.7%.
  Scaling the [three measured Hobbywing pairs](#existing-propulsion-systems-checked-on-2026-12-30) to 61 inches
  at unchanged ideal-to-electrical efficiency gives 11.24–11.43 kW. This is a scale check across different products.
  With the original 280 kg power ceiling held fixed, the improved AM40 would have to weigh 245.8–250.9 kg
  to meet the hover goal by weight reduction alone. That leaves another 24–29 kg to remove after using all
  the estimated spare mass. Loiter, payload and reserves would still need checking.
- Staggering eight rotors on alternating heights puts adjacent centers 0.852 diameters apart with 0.25 diameters
  of vertical separation. The assumed 1.094 multiplier doubles the approximate excess for a single neighbor
  from [16-inch rotor tests, Fig. 21](https://www.mdpi.com/2226-4310/3/4/32). Sensitivities use 1.047–1.15.
  Extra supports add 3.27 kg and 0.077 m² assumed drag area. Overlap, deflection, dynamic control, clearance and
  structural loads remain unverified. Hover improves while 19 m/s loiter consumes 0.4–1.7% more than original H.

### What limits the plan

In the improved AM40 case, a new battery on a mild day alone gives 25:25–26:00. The worn hot battery
with a normal retry limits the plan to 19:25–19:55. Motor loss gives 20:05–20:30. **Losing a pack late
and landing on four packs sets the shorter 18:35–19:05 limit.** At that touchdown the weak cell has
18–19% charge remaining, the hottest cell is 54.0–54.2 °C and peak string current is 42.9–43.7 A.
Loaded bus voltage is 291.06–291.11 V against a 290.88 V model limit. Fractions of a volt here measure numerical
proximity to the limit. They provide no engineering margin.

- A continuous interpolation of electrical demand between maps, held flat beyond them, gives 18:55 on the pack-loss
  branch. It spends 205 s before the fault and the entire 300 s emergency below the lowest measured 353.44 V.
  Adding 5% or 10% to propulsion power at 290.88 V, tapered to zero at 355 V, gives 18:25 or 18:00.
  Requiring 315 V gives 12:55–13:20 in the fixed-map runs. A hypothetical 355 V floor leaves no complete
  mission with the required contingencies. Neither threshold is a measured AM40 cutoff.
- At 20.4 m/s on the improved airframe, the voltage-dependent pack-loss calculation gives
  **20:05** with constant demand below 355 V, **19:35** with the 5% penalty and
  **19:05** with the 10% penalty. Compare with 19:50 for the original drive. An advantage that
  small cannot justify choosing a kit without a measured low-voltage curve.
- MAD lists 96s and a 200–435 V controller. Five 96s packs give 16:10–16:40 on the improved frame and
  14:05–14:25 on the original frame. Five 101s packs reach 424.2 V before transients. Compatibility, phase current,
  undervoltage behavior and actual thrust under sag need confirmation. Replacing the five packs with six 84s
  packs leaves 504 cells but the 280 V bus floor binds early.
- With the improved coaxial hover and divert loads held fixed, the 25-minute plan needs **19.8–20.1 kW total
  in loiter** on a 0.1 kW grid. The modeled 19 m/s demand is 25.91–26.23 kW. The required further reduction is
  22–25%. Both thresholds pass the independent 0.625 s ending check. An extra 100 W in loiter on the
  corresponding map takes the plan below 25 minutes. Reducing loiter alone leaves the hover goal unmet.
- The motor-out model checks all eight failures using the project's static force and moment balance. It unloads
  one opposite rotor and asks six active rotors for 47.6 kgf each in hover. The improved configuration requires
  49.88–50.35 kW in motor-out hover and 33.95–34.16 kW in motor-out diversion, above the 45.65 / 31.70 kW
  goals. The most loaded motor needs about 8 kW shaft in fault hover, versus [5.651 kW rated on the separate
  motor page](https://www.madmotor.cn/?product=mad-aeromax-am40). That page recommends 55×22 for 10 KV.
  The kit page and test tables include 61×17. A 60/40 normal pair split would put 42.84 kgf on one rotor,
  above the kit's 40 kgf recommendation. A [5% hover-only saving](https://pure.psu.edu/en/publications/analytical-and-experimental-power-minimization-for-fixed-pitch-co/)
  adds only 35 s. The model omits stopped-blade drag, motor and controller temperature and transient control authority.

### Verification and decision

The 1.25 s battery sweep uses 5 s checkpoints. A separate check evaluated 64,788 possible endings at
0.625 s spacing across both maps and all three AM40 layouts at 19 m/s, plus 35,346 endings for the three
improved-frame comparisons at 20.4 m/s. Each check includes the next checkpoint beyond the quoted duration.
All nine durations passed. A later pack loss failed within five seconds in each case. A second replay used 0.3125 s steps.
Plausible changes to the physical assumptions matter much more than this discretization error.

The 96 project variations hold hub positions, equipment, 505 cells and 280 kg load fixed. They vary the airframe,
wake, drag, wiring and housing. They retain the AM40 measurements in place of generic motor loss draws. Where blade
drag alone leaves less than ideal induced power at the measured point, the inputs are incompatible and excluded.
Of 384 map and frame combinations, 375 were compatible. **None reached either 25 minutes or the 17% cut across
all phases**. With the airframe held equal, the AM40 extended flight time in 30/91 and 28/95 original-frame
comparisons and 33/93 and 26/96 improved-frame comparisons (355 and 400 V maps respectively). Both maps
use the same 96 draws. The counts include overweight cases and give no probability of success.

The next decision requires measured input below 9.557 kW for an installed pair producing 71.4 kgf in 1.10 kg/m³ air,
followed by forward-flow and low-voltage measurements. Seek the supplier's paired data and voltage limits before
committing to hardware. Battery containment, flight controls and crewed-aircraft approval remain separate open issues.

## Airframe drag and rotor interference

**Decision on 2026-12-30. Keep H as the reference. Test a 22.5° offset between the upper and lower rotors.**
At the existing 0.503 m gap the best original-blade offset in the grid saves **10.04%** in its weakest phase
after aggressive body cleanup. That is short of the required 17%. Changing the blade as well produces
a conditional **18.45%** in nominal flow and **17.50%** under the specified disturbances. An independent
blind assessment found no fully verified design. An unmeasured change to the rotor, frame or controls gets
no credit for flight planning. The existing SA88 fire-test requirement remains in force.

[Reproduce the study](aero_study.py) · [Numerical results](docs/memory/sim-agent/aero_results.json) ·
[Five rounds and blind assessment](docs/memory/sim-agent/aero_ideas.json) · [Airfoil measurements](docs/memory/sim-agent/aero_polars.json)

### What has to improve together

Use the same open 280 kg H aircraft, 95 kg pilot, parachute, five protected 101s SA88 packs, eight rotors
and 500 W accessories. Hold 19 m/s loiter and 30 m/s diversion at 1.10 kg/m³. Each power column must fall
17% against the original bus load, and the 25-minute duty with hold has a separate 11.350 kWh ceiling.
The last column is the planned duration after reserving the hold and contingencies. A duration longer than
25 minutes cannot excuse a missed power cap. All rows are simulations. Numbers are rounded for display.

| Airframe and propulsion | Hover kW | Loiter kW | Divert kW | Motor out hover kW | Motor out divert kW | Min cut | Duty kWh | Plan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H reference | 46.66 | 26.90 | 32.42 | 55.01 | 38.20 | 0% | 13.675 | 17:15 |
| Required maximum | 38.73 | 22.33 | 26.91 | 45.65 | 31.70 | ≥17% | 11.350 | ≥25:00 |
| Moderate cleanup, aligned | 44.56 | 25.18 | 29.02 | 52.47 | 34.14 | 4.50% | 12.849 | 19:45 |
| Moderate, 45° offset | 41.28 | 26.05 | 28.86 | 48.52 | 33.89 | 3.16% | 13.037 | 19:55 |
| Moderate, 17.5° offset | 42.44 | 24.98 | 28.38 | 49.91 | 33.34 | 7.13% | 12.653 | 20:40 |
| Aggressive, aligned | 43.88 | 24.43 | 26.69 | 51.64 | 31.37 | 5.97% | 12.498 | 21:05 |
| Aggressive, 17.5° offset | 41.80 | 24.20 | 26.20 | 49.13 | 30.76 | 10.04% | 12.293 | 22:00 |
| Aggressive, 22.5° centered | 41.42 | 24.29 | 26.44 | 48.67 | 31.04 | 9.70% | 12.311 | 22:00 |
| New blade, aligned, aggressive | 39.83 | 22.06 | 24.38 | 46.76 | 28.59 | 14.63% | 11.299 | 25:15 |
| New blade, 22.5° centered | 37.58 | 21.94 | 24.16 | 44.05 | 28.28 | 18.45% | 11.127 | 26:10 |
| Same, adverse powers by phase | 38.26 | 22.19 | 24.25 | 44.87 | 28.41 | 17.50% | 11.270 | 25:35 |
| Same, wider wake uncertainty | 38.26 | 22.47 | 24.37 | 44.87 | 28.55 | 16.46% | 11.387 | 25:15 |

Moderate means frontal drag area (CdA) of 0.48 m² and a downward force from rotor wash of 2% of weight.
Aggressive means 0.40 m² and 1%, versus 0.60 m² and 5% on H. These are simultaneous requirements to test.
The new blade assumes a reference profile drag coefficient of 0.008 instead of 0.010 and an isolated induced
power factor of 1.08 instead of 1.15. Motors, controllers, diameter and nominal hover tip speed stay fixed.
The clean blade calculation below checks one part of that hypothesis. The hot power estimates above use
the common H equations so that every comparison has the same electrical conventions.

### Five rounds and the tests that distinguish the ideas

Each round used shared-constraints, move-37-adaptation and multi-perspective-reasoning. Three independent
searches considered local flow, the worst mission shortfall, and physical placement. A separate assessor
scored eleven anonymous proposals. Ten missed a hard condition. The one remaining hypothesis requires
measurements. The structured record contains the five moves, ordinary and upstream alternatives, failure cases
and one-day checks for each round. There is no approved aircraft on the resulting frontier.

1. **Hide exposed parts in two directions.** Recess leads and mounts into existing supports. Use the space
   behind the pilot in the forward view only if it stays out of high-speed rotor flow from above. Compare a
   rounded and a narrow, tapered or faceted arm section at equal mass. Keep cooling, gas vents, escape and
   parachute paths clear. Measure drag and vertical reaction separately on the powered mock-up. A 0.20 m²
   reduction removes 0.75 kW of drag work at 19 m/s and 2.97 kW at 30 m/s. It does nothing in still-air hover.
   Reducing download from 5% to 1% means recovering **110 N** of lift. In a uniform far-slipstream estimate
   that takes 0.480 m² of effective obstruction out of the wash. Four 60 mm arms across one rotor radius each
   offer only 0.241 m² at unit drag coefficient. Arm reshaping alone is a weak basis for the 1% assumption.
   [A small quadcopter experiment](https://journals.sagepub.com/doi/full/10.1177/17568293251357277)
   found a 3.68% lift-to-power improvement from changing the arm section. No percentage was transferred.

2. **Count both wakes.** At a 45° stagger the projected disc union grows from 12.72 to 17.36 m², but two
   upper discs each overlap 31.76% of a lower disc. At moderate cleanup a constant-merit union estimate just
   clears hover at 38.69 kW. The overlap-weighted model gives 41.28 kW. Both miss loiter at about 26 kW.
   Use two donors and one receiver to expose this effect before testing the whole array. An independent
   [coaxial thrust-allocation test](https://pure.psu.edu/en/publications/analytical-and-experimental-power-minimization-for-fixed-pitch-co/)
   achieved about 5% lower hover power. Giving that benefit only to intact hover on the aligned moderate case
   leaves 52.47 kW in motor-out hover. Counting the same flow recovery again in the stagger would overstate it.

3. **Center the gap on the airflow.** Keep four arms per tier 90° apart. With the lower and upper forward
   hubs at −11.25° and +11.25° relative to the oncoming flow, the nearest hubs are 0.583 m apart horizontally.
   Each hub stays at radius 1.494 m, rotor diameter 2.012 m, nominal same-tier tip gap 101 mm and total span
   5.000 m. The empty central radius of 0.488 m excludes all pilot and equipment allowances. The gap between
   tiers is vertical. At 19 m/s a wake can move from the first receiver to a neighboring one. Indexing the
   entire array and offsetting one tier are separate changes. Adding 1.006 m of height at the supports yields
   only 9.74% minimum intact savings after an estimated drag penalty and costs 3.3 kg over budget.
   [DLR's four-rotor tests](https://elib.dlr.de/223961/1/ELIB-Eintrag-2025-KostekA-223961-PaperPublished.pdf)
   also show that raising rear rotors helps some arrangements while hurting others.

4. **Choose rotation directions with the failure cases.** Compare all 35 balanced spin patterns up to global
   reversal. Read signs in increasing azimuth, starting at the lower forward hub and alternating tiers.
   `+-+--+-+` preserves opposite rotation in nearest pairs and two rotors of each sense per tier.
   At 22.5° the minimum worst survivor thrust is 1.333 times normal against 1.395 for `+-+-+-+-`.
   At 45° these are 1.333 and 1.414. The preferred static pattern keeps the lower ceiling with opposite ±10%
   tier torque-slope changes. Its total induced-power factor at 45° rises from 1.111 to 1.155 in the
   peak-constrained allocation. Less peak thrust can cost total power. Test actual hot torque curves and
   motor-out transitions before trusting yaw authority. Four live packs sharing 83% power would still each
   carry 3.75% more than a five-pack reference at equal voltage.

5. **Test the body and offset together.** Start with an equal-mass, two-by-two comparison of original versus
   cleaned body and aligned versus offset rotors. Hold the lower tier at −11.25°. With original blades the
   offset saves 155 W at 19 m/s on the original body but **costs 31 W** on the cleaned body. It still saves
   2.46 kW in hover on the latter. The sign reversal is why independently adding savings would be misleading.
   Repeat the four measurements for the new blade only after an equal-thrust isolated test. Keep the earlier
   [8:1 drive case](#reducing-sa88-aircraft-power-by-17) separate as an alternative propulsion experiment.

### What could falsify the electrical result

**Angular limit with the original blades.** In the projected-overlap hypothesis the hover induced multiplier
is `1 + 0.28 C`, where C is total cross-tier intersection divided by four disc areas. For equal hubs on the
existing circle, the overlap fraction of two discs is a convex decreasing function of separation up to one
diameter and zero beyond. Chord distance is concave in the angular gap. The eight adjacent gaps average
45°, so Jensen's inequality bounds the sum of their lens areas below by eight equal lenses. Nonadjacent
overlaps can only increase that sum and same-tier intersections are excluded. The evenly interleaved
octagon attains the bound. Its C is 0.6351, giving a minimum multiplier of 1.1778. Even with zero download,
hover then needs **40.04 kW**, a 14.20% saving. With 1% download the multiplier would need to be ≤1.1156
and the corresponding projected coverage ≤0.4129. Varying only radius at fixed rotor diameter would require
a 5.59 m envelope just for hover. This is an exclusion inside one model. A different measured wake law,
rotor diameter, loading distribution or radius arrangement is outside the argument.

The [overlapping octocopter study](https://www.mdpi.com/2226-4310/11/9/737) tests 45° rotation, at least
1.2 diameters between same-tier neighbors and 0.75 diameter vertically. H uses 1.05 and 0.25. At 1800 RPM
the closest tested arrangement has figure of merit 0.7425 versus 0.6916 aligned in Table 2. Holding these
figures constant when adjusting speed to equal lift would mean about 6.9% less shaft power. This does not
measure total electrical savings at our spacing. [Partial-overlap experiments](https://www.mdpi.com/2226-4310/3/4/32)
also depend on vertical separation and load sharing. No imported result calibrates the eight H rotors.

**Wake and power checks.** The grid has 19 relative angles, 36 lower-tier headings, four body scenarios,
four blade scenarios, two hover proxies and three wake slopes, for 65,664 comparisons. Each includes motor
loss and energy. The second hover proxy reduces the source wake radius by a factor of √2 and normalizes its
overlap by the smaller source area. Both recover 1.28 when aligned. In motion the project blends this near
field with its elliptical far wake. The 10% forward allowance is retained. We split the influence integral
at projected tip crossings, clustering integration nodes at both ends. On a grazing 37.5° case a 100-point
midpoint grid gave 24.20 kW loiter and the refined result is 24.70 kW. The 64- and 128-point answers differ
by less than 0.001 W on all four numerical checks. Small integration error says nothing about wake accuracy.

The centered layout avoids selecting a narrow optimum. At nominal skew the −20° lower hub with a 22.5°
offset costs 34 W less at loiter than centering the pair. But over ±10° inflow variation and skew 1.35–1.65,
the former falls to 16.49% minimum savings. With the pair centered, the tested ±15° band gives 17.50%.
Here skew multiplies induced velocity divided by airspeed in the wake slope, with tilt added separately.
The local sweep uses 0.25° and 0.025 steps. The adverse power row takes the highest demand separately
for each phase and temperature, across both wake proxies. At 15° the two-sided band contains 121 headings,
13 slopes and two proxies. It leaves **134 W** of loiter headroom. Extending the slope factors to 1.20–1.80
loses that headroom. The full 90° heading interval has a minimum saving of only 3.82%.
A 0.20-diameter tier gap looks attractive at nominal heading but yields about 16.3% over the ±15° check.

At the same centered geometry and over the ±15° band, each of these changes separately breaks a healthy
power cap. Download of 1.5% gives 16.88% minimum saving. A yaw-dependent increase in CdA reaching 0.04 m²
at the band edges gives 16.72%. A profile coefficient of 0.00825 gives 16.86%. An induced factor of 1.09
gives 16.97%. An 11% forward allowance gives 16.72%. These are sensitivity tests, not probabilities.
If both H and the new aircraft incur a larger allowance, the relative comparison can still look good while
the fixed duty ceiling fails. The data retain both comparisons.

**Mass and control.** The installation budget gives 279.982 kg before new fittings. With the same 9.85 kg
radial beam allowance, eight direct radial load paths are a weight target only. A four-trunk right-angle fork
would reach 0.291 m sideways per branch at 22.5°. Applying the original linear beam rule to the projected
trunk plus branches adds about 1.73 kg before joints or vertical reinforcement. Weigh the replacement layout,
including cooling and cable protection, before crediting any aerodynamic benefit. Check blade deflection, fork
torsion, oscillatory loads and pilot and parachute clearance. Static trim uses all eight individual failures
and the H convention for power after a loss. There is no dynamic failure model, measured hot motor map or
separate wake solution for a failed H station.

**AM40 control.** The [MAD AM40 10 KV and 61×17](https://www.madmotor.cn/?page_id=69208&post_type=product)
uses the same two isolated test tables as the [AM40 study](#mad-am40-with-61-inch-propellers).
The new calculation applies the aggressive body assumptions and checks two hub radii, 37 offsets and
72 headings per table. With arms extended to use the full 5 m the centered arrangement gives 24.59–24.92 kW
loiter, 7.35–8.59% minimum savings against H and a 21:40–22:10 battery plan. For a same-kit comparison,
the improvement against the AM40 on the original body is 11.93–12.22% in its weakest phase and
12.54–12.83% in duty energy. Both fall short of 17%. Holding H's arm length instead gives
25.67–26.03 kW at the same orientation. Even setting interaction to unity gives 23.60–23.91 kW. That is a
diagnostic, not a universal lower bound on every possible aerodynamic interaction. These templates model
the three test speeds from static data. They do not establish a safe voltage or thrust rating.

### One blade check using measured airfoil data

The redesign asks one isolated rotor for 346.8 N at 1.10 kg/m³ with about **3.21 kW shaft**, 3.92 kW
electrical excluding common accessories and a hover figure of merit of 0.762. Look for both low profile drag
and near-uniform loading on the same rotor. A gain on one component can be consumed by the other.

A separate annular blade-element momentum calculation used six sets of measurements from
[Selig and McGranahan, Appendix B](https://m-selig.ae.illinois.edu/pubs/SeligMcGranahan-2004-NREL-SR-500-34515-SixNRLAirfoils.pdf#page=135).
These are **stationary two-dimensional airfoil measurements**, not a test of aircraft blades. The
[annular momentum relation](https://kumar-sumeet.github.io/HeliAeroNotes/Lectures/2_BET/2_BEMT.html)
and [finite-blade loss and swirl treatment](https://nagodede.github.io/propeller/documents/ning2021.pdf)
provide the basis for the calculation. It balances local normal force and axial momentum, includes tangential
induction and Prandtl root and tip losses, and checks shaft power against axial, swirl and profile work.

Use a three-blade, 53.2 mm constant-chord test family, 25% radial cutout and the design solidity of 0.05047.
These choices give Reynolds numbers near 112,000–451,000 for the clean leading case. Screen 13 linear twist
gradients per section, 0–24° per unit radius in 2° steps, interpolating lift and drag at the local angle and
Reynolds number. Exclude partial spot checks and reject unmeasured or post-peak ranges. Set pitch at the
reference speed to match clean thrust. For forced transition on the same geometry, adjust RPM to match
the thrust again. Do not change the pitch to rescue a degraded blade.

- **SD2030 (B)** was the only one of the six sections in this family whose best clean result beat the
  isolated shaft target. The best sampled pitch slope was 14° per unit radius, or 10.5° over the active
  blade. Refinement to 768 annuli gives 3.167 kW clean and 3.716 kW with the report's boundary-layer trip.
  The next best clean section, E387, took 3.266 kW on the 96-annulus screen. The change from 384 to 768
  annuli on the selected clean case is 0.11 W. This cannot quantify the aerodynamic model error.
- For an independent hover sensitivity, impose a uniform upstream velocity of `(k − 1/k) times the ideal
  isolated induced velocity`. This gives the selected interaction multiplier k on an ideal actuator disc.
  Re-solve RPM and bus losses with that inflow and leave out any further overlap multiplier.
  With the contracted-source proxy, clean operation gives 37.67 kW at about 1,482 RPM and forced
  transition gives 44.37 kW at about 1,527 RPM. Real wake velocity is nonuniform and different on each tier.
  The trip is a deliberate test condition, not an estimate of a particular surface contaminant.
- The forward check resolves radius and azimuth under prescribed mean inflow. At 19 m/s the static data
  cover about 92.8% of the samples. At the common model's 1,178 RPM the covered samples provide 322.6 N
  against 346.9 N required using array inflow, versus 344.8 N with isolated inflow. To close the former gap
  with missing samples alone would need a mean normal force coefficient of 8.1. Around 1,213 RPM the
  covered contribution rises to 345.3 N. The 30 m/s check has only 89.1% coverage. No drag or lift is
  extrapolated for the uncovered stations, and no forward trim or duration is inferred from these partial
  data. Radial flow, flapping, compressibility, rotation effects and stall require better evidence.

### Battery verification and decision

For the 25-minute plan, hover propulsion carries 75 s of takeoff plus 105 s at 110% for approach. Loiter
carries 1,320 s plus a 180 s hold. Accessories run for 1,680 s. A fault requires 15 s detection, 180 s
diversion and 105 s landing. Six battery cases retain the source model's hot and worn conditions, weak-cell
and 290.88 V bus limits, 60 °C surface limit, 20% normal reserve, retries and 5% final reserve.

The centered and adverse cases each passed 14,646 modeled endings at 0.625 s spacing for that plan.
Each duration was also refined on the same spacing through the next 5-second checkpoint. The first failing
plans were at 1,571.25 and 1,539.375 s respectively, both limited by voltage after a pack loss. An independent
0.3125 s integration of the late pack-loss path for the 25-minute plan gives 295.32 and **293.41 V** at the
worst landing point. The adverse path reaches 50.41 °C and ends at 16.6% weak-cell state of charge.
The 2.53 V remaining margin could readily be consumed by a real drive or wiring loss. Results are
exploratory, with no independent hardware audits or statistical guarantee.

**Next decision.** First weigh the replacement supports and check the occupied space in CAD. Then obtain
the equal-thrust clean and disturbed-surface rotor data. On a qualified uncrewed fixture, measure the whole
assembly at equal net lift and moment, including 19 m/s crossflow across the angle band. Recheck 38.728 kW
hover and 22.325 kW loiter including the common 500 W. A steady-state miss disqualifies that configuration.
Repeat the failure cases with measured torque, current and thermal limits. No change to the accepted flight
basis, lab request or fire-test condition follows from these estimates.

The 2026-12-30 output SHA-256 values are `e1c442f1af96f9f25f645f6ae3225ee56bb6c29a2e8ecd82817d84f0c11e7e05`
for `aero_results.json` and `e5d78426b316c35e1c6fe4eb1d92605f0505a26fda2462c3dd64017a62414191` for
`aero_ideas.json`. The results include input and grid hashes.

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
