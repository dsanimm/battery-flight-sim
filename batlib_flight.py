"""Replay BattLab's programmable-pack results on the current multicopter.

Run with the project interpreter. No sizing, solver or acceptance thresholds
are fitted to these comparisons. Results are exploratory and local.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np

import mission
import pack
import run

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs/memory/sim-agent"
BAT = Path(os.environ.get("BATLIB_ROOT", Path.home() / ".t3/tools/agni-simulators/batlib"))
LAYOUTS = run.LAB | {"R": ("heavy stack, rear rotors raised", dict(packs=5, rear_up=0.3, heavy=True))}
STACK = pack.firecheck.STACK.copy()
PARTS = pack.PARTS.copy()


def configure(tag):
    # The project normally sizes each housing in a separate process.
    pack.firecheck.STACK.update(STACK)
    pack.PARTS.update(PARTS)
    run._set(dict(housing="stack", precool=25.) | LAYOUTS[tag][1])
    pack.use("SA88", 90)


def save(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, allow_nan=False, default=float) + "\n", encoding="utf-8")


def power(d, rho):
    p = mission.powers(d, 1, rho)
    return {k: float(p[k]) for k in ("hover", "loiter", "cruise", "v_loiter", "v_cruise")}


def deeper_stack(a):
    """A 1 mm increase in the thickness of *every* pouch, holding stack count
    and cross section fixed. Walls, case, shielding, UA and soak are affine
    in this length. Keep the original expansion allowance, an assumption.
    """
    fc, n = pack.firecheck, a["aircraft"]["cells"]
    old_pitch, old_walls = fc.CELL_PITCH, pack.PARTS["aluminium side walls"]
    try:
        fc.CELL_PITCH += .001
        pack.PARTS["aluminium side walls"] = (tuple(fc.stack_grams()["walls"]), *old_walls[1:])
        kg = sum(pack.housing("stack", a["packs"], n, 1).values())
        amb, soak = pack.housing_heat("stack", a["packs"], n, 1)
        return dict(housing_kg=kg-a["housing_kg"], heat_sink_J_K=soak-a["heat_sink_J_K"],
                    ua_W_K=amb * 3 * pack.fitted_heat().th["G_amb"]-a["ua_W_K"])
    finally:
        fc.CELL_PITCH, pack.PARTS["aluminium side walls"] = old_pitch, old_walls


def airframes():
    """Resolve the same discrete aircraft choices as the lab sheets, including H with raised rotors."""
    reference = {r["design"]: r for r in json.loads((ROOT / "results/loads.json").read_text())}
    aircraft = {}
    for tag, (label, _) in LAYOUTS.items():
        configure(tag)
        d = run._size(("multicopter", 1, (270, 275, 280), "SA88", 90))
        n = d["cells"]
        parts = pack.housing("stack", pack.PACKS, n, 1)
        switches = (pack.PACKS - 4) * (pack.PACK_EXTRA_KG[1] - pack.PARTS["monitoring board, sense wires"][0][1])
        room = d["battery_kg"] - sum(parts.values()) - switches
        if n * pack.CELL["kg"] > room + 1e-9:
            raise ValueError("Battery exceeds the aircraft mass budget")
        amb, soak = pack.housing_heat("stack", pack.PACKS, n, 1)
        a = dict(label=label, aircraft=d, hot=power(d, 1.10), mild=power(d, 1.225),
                 packs=pack.PACKS, motor_multiplier=mission.failure_factor(d, 1),
                 cells_kg=n * pack.CELL["kg"], cells_budget_kg=room, housing_kg=sum(parts.values()),
                 extra_switches_kg=switches, heat_sink_J_K=soak, ua_W_K=amb * 3 * pack.fitted_heat().th["G_amb"],
                 wiring_ohm=pack.R_WIRING[1] * pack.CELL["copper"])
        if tag in reference:
            ref = reference[tag]
            np.testing.assert_allclose([d["minutes"], d["series"], n, a["hot"]["hover"] / n,
                                        a["hot"]["loiter"] / n, a["hot"]["cruise"] / (n - d["series"]),
                                        a["housing_kg"], 1000 * a["wiring_ohm"]],
                                       [ref["minutes"], ref["series"], ref["cells"], ref["hover_w"],
                                        ref["cruise_w"], ref["emergency_cruise_w"],
                                        ref["housing_kg"] + ref["shield_kg"], ref["wiring_mohm"]], rtol=1e-8)
        a["per_mm"] = deeper_stack(a)
        aircraft[tag] = a
        print(tag, label, d["minutes"], d["limit"], round(room, 3), a["hot"], flush=True)
    save("aircraft.json", aircraft)
    return aircraft


def load_airframes():
    return json.loads((OUT / "aircraft.json").read_text())


def battlab():
    """Check stored reference outcomes before transferring either cells or stress levels."""
    sys.path.insert(0, str(BAT / "src"))
    from battlab.flight import mission as bm, model, study
    path = BAT / "docs/flight/study.json"
    ref = json.loads(path.read_text(encoding="utf-8"))
    _, choices, _ = study.restore(path)
    controls = []
    for group, x in choices.items():
        for name in ("design", "joint"):
            env, update = study.scenarios()[name]
            r = bm.Simulator(x.pack, env).run(bm.mission(ref["target_s"], **update), x.plan, dt=1.)
            if study.summarize(r) != ref["results"][group]["cases"][name]:
                raise ValueError(f"BattLab replay drifted in {group} {name}")
            controls.append(dict(group=group, case=name, **study.summarize(r)))
    # Use their original discharge records and held-out protocol unchanged.
    # Import the checks only. Executing their CLIs would rewrite source files.
    sys.path.insert(0, str(path.parent))
    from aged import audit
    import transfer
    aged = [audit("VAH15", 1000), audit("VAH27", 800)]
    independent = {k: transfer.check(k, *p) for k, p in transfer.PROTOCOLS.items()}
    for name, actual in (("aged", aged), ("transfer", independent)):
        if actual != json.loads((path.parent / (name + ".json")).read_text(encoding="utf-8")):
            raise ValueError(f"Unmatched BattLab {name} replay")
    inputs = [path, path.parent / "aged.json", path.parent / "transfer.json", path.parent / "sensitivity.json",
              BAT / "src/battlab/flight/cells.json"]
    inputs.extend(path.parent / "data" / (k+".csv") for k in ("VAH01", "VAH15", "VAH27", *independent))
    save("batlib_controls.json", dict(study=controls, aged=aged, transfer=independent, sha256={
        p.relative_to(BAT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}))
    return bm, model, study, choices, aged


def sa88_stress(aircraft, source, dt=2.5, mark=10):
    """BattLab's five factors relative to our already worn/hot emergency checks.

    The hold has exactly the same power and healthy pack as the end of
    loiter. Subtract it from the time available to plan, once, after finding
    the longest continuous prefix. The 180 s diversion is still separate.
    """
    _, _, study, _, aged = source
    env, change = study.scenarios()["joint"]
    rms = {x["cell"]: x["replay"]["landing_rmse_mv"] / 1000 for x in aged}
    lift = change["landing_w"] / next(x.watts for x in study.mission(0.) if x.name == "landing")
    keys = ("aged", "uncooled", "voltage", "power")
    names = list(pack.CASES)
    worn = np.array([k in pack.WORN for k in names])
    base = np.array([k in ("hot day", "worn hot", "motor out", "pack out") for k in names])
    jobs, arrays = [], []
    for tag, a in aircraft.items():
        configure(tag)
        row = run.rows_for([a["aircraft"]], 1, names)
        factors = [tuple(k for i, k in enumerate(keys) if mask & (1 << i)) for mask in range(16)]
        factors += [(k,) for k in rms] + [(k, "power", "uncooled") for k in rms]
        for factors_on in factors:
            r = {k: v.copy() for k, v in row.items()}
            if "aged" in factors_on:  # intentionally beyond our 90% retirement rule
                r["q"][worn] = pack.CELL["q"] * env.capacity_factor
                r["r"][worn] = pack.CELL["r"] * env.resistance_factor
                # Retain the slightly worse 1.26 takeoff multiplier from this project.
            if "uncooled" in factors_on:
                r["t0"][base] = env.ambient_c
            if "voltage" in factors_on:
                r["v_min"] = np.maximum(r["v_min"], env.voltage_floor_v)
            for k in rms:
                if k in factors_on:
                    r["v_min"][worn] += rms[k]  # size of a hypothetical error, NOT a fitted bias
            r["approach"] = np.full(len(names), lift if "power" in factors_on else 1.)
            jobs.append((tag, factors_on))
            arrays.append(r)
    rows = {k: np.concatenate([r[k] for r in arrays]) for k in arrays[0]}
    t, why, log = pack.longest(rows, dt=dt, mark_s=mark)
    results = []
    for j, (tag, factors_on) in enumerate(jobs):
        start = j * len(names)
        times = t[start:start + len(names)]
        i = int(np.argmin(times))
        if not factors_on and dt == 2.5:
            np.testing.assert_allclose(times, [aircraft[tag]["aircraft"]["cases"][k][0] * 60 for k in names])
        for delay in (0., change["extra_s"]):
            planned = float(times[i] - delay)
            ok = planned >= pack.TAKEOFF_S + pack.LANDING_S
            results.append(dict(layout=tag, factors=[*factors_on] + (["delay"] if delay else []),
                                planned_s=planned if ok else 0., limit=str(why[start+i]), case=names[i],
                                case_total_s=times.tolist(), hold_s=delay,
                                last_pass={k: float(v[start+i]) for k, v in log.items()} if ok else None))
    return dict(cases=names, dt_s=dt, mark_s=mark, lift=lift, aged_q=env.capacity_factor,
                aged_r=env.resistance_factor, floor_V=env.voltage_floor_v, hot_start_C=env.ambient_c,
                extra_margin_V=rms, results=results)


def stress_study(aircraft, source):
    first = sa88_stress(aircraft, source)
    refined = sa88_stress(aircraft, source, dt=1.25, mark=5)
    for x, y in zip(first["results"], refined["results"], strict=True):
        if (x["layout"], x["factors"]) != (y["layout"], y["factors"]):
            raise ValueError("Inconsistent refinement pair")
        x.update(refined_s=y["planned_s"], refined_case=y["case"], refined_limit=y["limit"])
    first.update(refined_dt_s=refined["dt_s"], refined_mark_s=refined["mark_s"])
    first["target_check"] = target_margin(aircraft, first)
    save("sa88_batlib.json", first)
    for row in first["results"]:
        if len(row["factors"]) in (0, 4, 5) or "VAH27" in row["factors"]:
            print(row["layout"], row["factors"], round(row["planned_s"] / 60, 2), row["case"], row["limit"], flush=True)


def target_margin(aircraft, stress):
    """Directly probe the 25-minute decision, independent of the time search.
    Replay the late one-pack loss. Quote headroom only for completed endings.
    """
    records = []
    hold = max(r["hold_s"] for r in stress["results"])
    for tag, a in aircraft.items():
        configure(tag)
        for dt in (1.25, .625):
            for joint in (False, True):
                r = run.rows_for([a["aircraft"]], 1, ["pack out"])
                if joint:
                    r["v_min"] = np.maximum(r["v_min"], stress["floor_V"])
                    r["approach"] = np.array([stress["lift"]])
                cruise = 1500. - pack.TAKEOFF_S - pack.LANDING_S + (hold if joint else 0.)
                b = pack._Batch(r)
                later = r["r"]
                r["r"] = r["r_takeoff"]
                prefix_peak, prefix_min = r["t0"][0], float("inf")
                for seconds, field in ((pack.TAKEOFF_S, "p_hover"), (cruise, "p_cruise")):
                    for _ in range(round(seconds/dt)):
                        w, log = b.step(r[field], dt)
                        if w[0]:
                            raise ValueError(f"Target prefix failed {tag} {field} {w[0]}")
                        prefix_peak = max(prefix_peak, log["hot"][0])
                        prefix_min = min(prefix_min, log["V"][0])
                    r["r"] = later
                w, log = pack._land(b, dt)
                row = dict(layout=tag, joint=joint, dt_s=dt, planned_s=1500., cruise_with_hold_s=cruise,
                           case="pack out", limit=w[0] or "ok", floor_V=r["v_min"][0])
                if not w[0]:
                    v = min(prefix_min, log["vlow"][0])
                    row.update(min_V=v, margin_mV=(v-row["floor_V"])*1000.,
                               peak_C=max(prefix_peak, log["peak"][0]), weak_soc_end=log["soc_land"][0])
                records.append(row)
    return records


def paired_worlds(aircraft, source):
    """Use the same 96 aircraft parameter sets for both clamped housings.
    Fix rotor geometry and gross mass. Resize the string in each world once,
    before evaluating any stress, retaining zeros for infeasible packs.
    """
    path = ROOT / "results/stress_280_SA88_90_stack_six_packs_cooled_corner_first.json"
    worlds = json.loads(path.read_text())["worlds"]
    env, changes = source[2].scenarios()["joint"]
    landing = next(x.watts for x in source[0].mission(0.) if x.name == "landing")
    lift = changes["landing_w"] / landing
    names = list(pack.CASES)
    records = []
    for tag in ("A", "H"):
        configure(tag)
        d = aircraft[tag]["aircraft"]
        mixes, targets = [], []
        for world in worlds:
            s = world["s"]
            limit = mission.masses(d, s)["battery"]
            b = pack.build(limit, s, 0.)
            row = dict(layout=tag, seed=world["seed"], budget_kg=limit, series=b["series"] if b else 0,
                       cells=b["cells"] if b else 0, nominal_s=0., stress_s=0., uncooled_stress_s=0.)
            records.append(row)
            if not b:
                continue
            base = run.rows_for([d | b], s, names)
            for scenario in ("nominal", "stress", "uncooled_stress"):
                r = base | dict(approach=np.ones(len(names)))
                if scenario != "nominal":
                    r.update(v_min=np.maximum(r["v_min"], env.voltage_floor_v), approach=r["approach"]*lift)
                if scenario == "uncooled_stress":
                    r["t0"] = r["t_air"]
                targets.append((row, scenario))
                mixes.append(r)
        for start in range(0, len(mixes), 96):
            part = mixes[start:start+96]
            t, why, _ = pack.longest({k: np.concatenate([r[k] for r in part]) for k in part[0]})
            for i, (record, name) in enumerate(targets[start:start+len(part)]):
                block = t[i*len(names):(i+1)*len(names)]
                j = int(np.argmin(block))
                total = float(block[j] - (0 if name == "nominal" else changes["extra_s"]))
                record[name+"_s"] = total if total >= pack.TAKEOFF_S + pack.LANDING_S else 0.
                record[name+"_limit"] = names[j] + "/" + str(why[i*len(names)+j])
    for tag in ("A", "H"):
        for k in ("nominal_s", "stress_s", "uncooled_stress_s"):
            v = np.array([r[k] for r in records if r["layout"] == tag])
            print(tag, k, "minutes", np.round(np.percentile(v/60, (10,50,90)), 2),
                  "at least 25 min", sum(v >= 1500), "no mission", sum(v == 0), flush=True)
    save("sa88_worlds.json", dict(input=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                   extra_hold_s=changes["extra_s"], floor_V=env.voltage_floor_v,
                                   lift=lift, results=records))


def check_25min(row, names, hold, dt=.625, *, planned_s=1500.):
    """Check endings at every step up to the plan plus hold (25 minutes by default).
    This does not depend on the duration search or its bracketing.
    """
    duration = planned_s - pack.LANDING_S + hold
    times = np.arange(round(duration/dt)+1) * dt
    b = pack._Batch(row.copy())
    states = [b.vector()]
    for t in times[:-1]:
        departing = t < pack.TAKEOFF_S
        b.row["r"] = row["r_takeoff" if departing else "r"]
        why, _ = b.step(row["p_hover" if departing else "p_cruise"], dt)
        if np.any(why != ""):
            raise ValueError(f"Target prefix failed at {t} s")
        states.append(b.vector())
    # A failure can occur right from lift-off. Normal landings start
    # after takeoff. Use the project's early-failure resistance convention.
    case, mark = np.where(row["divert"][:, None] | (times >= pack.TAKEOFF_S))
    branches = b.pick(case).load(np.stack(states, axis=-1)[:, case, mark])
    branches.row["r"] = np.where(times[mark] < pack.TAKEOFF_S, row["r_takeoff"][case], row["r"][case])
    why, log = pack._land(branches, dt)
    result = {}
    for i, name in enumerate(names):
        ix = np.flatnonzero(case == i)
        failed = ix[why[ix] != ""]
        r = dict(endings=len(ix), failed=len(failed))
        if len(failed):
            r.update(first_failure_start_s=times[mark[failed[0]]], limit=str(why[failed[0]]))
        else:
            worst = ix[np.argmin(log["vlow"][ix])]
            r.update(min_landing_path_V=log["vlow"][worst], worst_start_s=times[mark[worst]],
                     max_landing_path_C=log["peak"][ix].max())
        result[name] = r
    return result


def requirements(aircraft):
    """What would close the SA88 shortfall without changing the mission?

    Gross mass stays fixed. A heavier pack would need the stated offset
    elsewhere. Power scales are requirements, not a propulsion design.
    """
    stress = json.loads((OUT / "sa88_batlib.json").read_text())
    hold = max(r["hold_s"] for r in stress["results"])
    names, cases, work = list(pack.CASES), [], []
    for tag in ("A", "H"):
        configure(tag)
        a = aircraft[tag]
        d = a["aircraft"]
        sizes = [d["series"]] + ([104, 108, 112] if tag == "H" else [])
        for ns in sizes:
            n = ns * a["packs"]
            mass = n * pack.CELL["kg"] + sum(pack.housing("stack", a["packs"], n, 1).values()) + a["extra_switches_kg"]
            original = ns == d["series"]
            if original != (mass <= d["battery_kg"]) or ns*4.2 > 480 or d["parallel"] != 1:
                raise ValueError("String sweep inconsistent with aircraft sizing")
            row = run.rows_for([d | dict(cells=n, series=ns)], 1, names)
            row["approach"] = np.full(len(names), stress["lift"])
            row["v_min"] = np.maximum(row["v_min"], stress["floor_V"])
            for mode, span, extra in (("all", range(-3, 31), 0), ("loiter", range(1, 46), 0),
                                      ("all", range(-3, 31), 27)):
                if not original and (mode != "all" or extra):
                    continue
                for pct in span:
                    r = dict(row)
                    for k in (("p_cruise",) if mode == "loiter" else ("p_cruise", "p_divert", "p_hover")):
                        r[k] = row[k] * (1. - pct/100)
                    r["v_min"] = row["v_min"] + extra/1000
                    work.append(r)
                    cases.append(dict(layout=tag, series=ns, mass_kg=mass, offset_kg=max(0., mass-d["battery_kg"]),
                                      reduce=mode, percent=pct, extra_mV=extra))
    t, why, _ = pack.longest({k: np.concatenate([r[k] for r in work]) for k in work[0]}, dt=1.25, mark_s=5)
    for row, seconds, limits in zip(cases, t.reshape(-1, len(names)), why.reshape(-1, len(names)), strict=True):
        i = np.argmin(seconds)
        net = float(seconds[i]-hold)
        row.update(planned_s=net if net >= pack.TAKEOFF_S + pack.LANDING_S else 0.,
                   case=names[i], limit=str(limits[i]))
        if row["offset_kg"] == row["percent"] == row["extra_mV"] == 0:
            control = next(x for x in stress["results"] if x["layout"] == row["layout"]
                           and set(x["factors"]) == {"voltage", "power", "delay"})
            assert row["planned_s"] == control["refined_s"]
    near = [i for i, r in enumerate(cases) if abs(r["planned_s"] - 1500.) <= 45.]
    trial = {k: np.concatenate([work[i][k] for i in near]) for k in work[0]}
    fine, _, _ = pack.longest(trial, dt=.625, mark_s=2.5)
    for i, seconds in zip(near, fine.reshape(-1, len(names)), strict=True):
        cases[i]["refined_s"] = float(seconds.min()-hold)
    for r, row in zip(cases, work, strict=True):
        if r["offset_kg"] or r["extra_mV"]:
            continue
        targets = {("A", "all"): (-1, 0), ("H", "all"): (0, 16, 17), ("H", "loiter"): (28, 29)}
        if r["percent"] in targets.get((r["layout"], r["reduce"]), ()):
            configure(r["layout"])
            r["check_25min"] = check_25min(row, names, hold)
    save("sa88_requirements.json", dict(hold_s=hold, dt_s=1.25, mark_s=5, refined_dt_s=.625,
                                        refined_mark_s=2.5, results=cases))
    print(len(cases), "SA88 power and mass cases", flush=True)


def cylindrical_options(a, source, series=None):
    """Integer strings, one chemistry per removable pack. Max fill per bank.
    Charge the same noncell allowance, plus the original split converter.
    """
    from dataclasses import replace
    bm, m, study, choices, _ = source
    energy, power = study.reference_cells()
    ns, count = series or a["aircraft"]["series"], a["packs"]
    gross, room = a["aircraft"]["battery_kg"], a["cells_budget_kg"]
    hw = m.Hardware(kg=gross, series=ns, packaging=1 - room / gross)
    for cell in (energy, power):
        n = int(room / (ns * count * cell.mass_kg))
        if n:
            yield m.Pack(hw, m.Bank(cell, n * count)), count, 0, "direct", bm.Plan()
    if series is not None:
        return
    for ne in range(1, count - 1):  # at least two main packs to keep the bus alive
        nv = count - ne
        for ke in range(1, 1 + int((room - hw.converter_kg) / (ne * ns * energy.mass_kg))):
            kv = int((room - hw.converter_kg - ke * ne * ns * energy.mass_kg) / (nv * ns * power.mass_kg))
            if kv > 0:
                p = m.Pack(hw, m.Bank(power, kv * nv), m.Bank(energy, ke * ne))
                for label, cmd in [("10% cruise", choices["E"].plan),
                                   ("1.7 kW cap", replace(choices["C"].plan, cap_w=1700.))]:
                    yield p, nv, ne, label, cmd


def cylindrical_limit(a, source, option, cooling, dt=1., mark=10):
    """Run the external simulator. Carry state across all legs and reallocate
    the actual surviving strings when a pack disappears. Stored plans stay fixed.
    Evaluate the worn hot day, including an immediate failure during takeoff.
    """
    from dataclasses import replace
    bm, m, study, _, _ = source
    battery, main, aux, command, plan = option
    p = a["hot"]
    env = replace(study.DESIGN, ambient_c=35., reserve_soc=0.05, max_c=60.,
                  voltage_floor_v=max(2.8, 280. / battery.hardware.series) / battery.hardware.bus_efficiency,
                  cooling_w_kg_k=cooling)
    sim = bm.Simulator(battery, env)
    init = tuple(m.State(1., 25.) for _ in battery.banks)
    state = init
    normal = bm.Simulator(battery, replace(env, reserve_soc=0.20))
    hover = p["hover"]
    main_out = replace(battery, main=replace(battery.main, parallel=battery.main.parallel * (main-1) // main))
    modes = [("pack out (main)", bm.Simulator(main_out, env), 1.),
             ("motor out", sim, a["motor_multiplier"])]
    if aux:
        survivor = replace(battery.aux, parallel=battery.aux.parallel * (aux-1) // aux) if aux > 1 else None
        modes.insert(1, ("pack out (aux)", bm.Simulator(replace(battery, aux=survivor), env), 1.))

    def check(states, in_takeoff):
        """Every emergency starts from the same prefix. Only the last pack of
        an auxiliary bank removes its state and the converter's output.
        """
        for label, plant, mult in modes:
            seq = [bm.Leg("isolate", pack.DETECT_S, hover * mult, "arrival"),
                   bm.Leg("divert", pack.DIVERT_S, p["cruise"] * mult, "cruise"),
                   bm.Leg("land", pack.LANDING_S, hover * mult, "arrival")]
            r = plant.run(seq, plan, initial=states[:len(plant.channels)], dt=dt)
            if not r.passed:
                return label, r
        if in_takeoff:
            return None
        r = normal.run([bm.Leg("first", pack.LANDING_S, hover, "arrival")], plan, initial=states, dt=dt)
        if not r.passed:
            return "worn hot", r
        r = sim.run([bm.Leg("go-around", pack.GOAROUND_S, hover, "arrival"),
                     bm.Leg("land again", pack.LANDING_S, hover, "arrival")], plan, initial=r.states, dt=dt)
        return None if r.passed else ("retry", r)

    total, elapsed = 0, 0
    while True:
        takeoff = elapsed < pack.TAKEOFF_S
        failure = check(state, takeoff)
        if failure:
            mode, failure = failure
            break
        if not takeoff:
            total = elapsed + pack.LANDING_S
        leg = (bm.Leg("takeoff", min(5., pack.TAKEOFF_S - elapsed), hover, "departure") if takeoff else
               bm.Leg("cruise", mark, p["loiter"], "cruise"))
        r = sim.run([leg], plan, dt=dt, initial=state)
        if not r.passed:
            mode, failure = "prefix", r
            break
        state, elapsed = r.states, elapsed + leg.seconds
    return dict(pack=battery.label, series=battery.hardware.series,
                main_packs=main, aux_packs=aux, used_kg=battery.used_kg,
                command=command, cooling_W_kgK=cooling, planned_s=total, failed_after_prefix_s=elapsed,
                failed_case=mode, failed_leg=failure.failed_leg, limit=failure.cause,
                shortfall_W=failure.shortfall_w, failure_soc=[s.soc for s in failure.states],
                peak_C=max(s.temp_c for s in failure.states), dt_s=dt, mark_s=mark)


def cylinder_bound(a, source):
    """Necessary condition for any VTC6/M50 blend at this cell mass.

    Integrate BattLab's piecewise linear OCV from the 5% floor. Freely
    allocate all mass to the better cell, no ohmic, electronics or conversion
    losses and no converter mass. A motor failure retains the entire pack.
    """
    study = source[2]
    ideal = {}
    for c in study.reference_cells():
        knots = np.linspace(0., 1., len(c.ocv_v))
        z = np.r_[pack.RESERVE_LAST, knots[knots > pack.RESERVE_LAST]]
        ideal[c.name] = float(np.trapezoid(c.ocv(z), z) * c.capacity_ah * study.DESIGN.capacity_factor / c.mass_kg)
    p = a["hot"]
    noncruise = (pack.TAKEOFF_S * p["hover"] + a["motor_multiplier"] * (
        (pack.DETECT_S + pack.LANDING_S) * p["hover"] + pack.DIVERT_S * p["cruise"])) / 3600.
    needed = noncruise + p["loiter"] * (1500 - pack.TAKEOFF_S - pack.LANDING_S) / 3600.
    avail = max(ideal.values()) * a["cells_budget_kg"]
    return dict(ideal_Wh_kg=ideal, available_Wh=avail, required_25_min_Wh=needed,
                required_ideal_cells_kg=needed/max(ideal.values()), deficit_Wh=needed-avail,
                upper_planned_s=pack.TAKEOFF_S + pack.LANDING_S + (avail-noncruise)*3600./p["loiter"])


def capacity_experiment(a, source, bound, scenarios):
    """Try Batlib's hypothetical M50 improvement in its VTC6-main topology.
    Also bound every split continuously using independent power and energy
    relaxations. The lower bound on added capacity is necessary only.
    """
    from dataclasses import replace
    bm, model, study, _, _ = source
    hw = model.Hardware()
    mass = a["cells_budget_kg"] - hw.converter_kg
    p, f = a["hot"], a["motor_multiplier"]
    legs = [(75., p["hover"]), (1320., p["loiter"]), (120., p["hover"]*f), (180., p["cruise"]*f)]
    # Peak power at the highest OCV and zero polarisation. Remove all
    # thermal, voltage and converter power constraints in this bound.
    peaks, conductance, usable = [], [], []
    for i, c in enumerate(study.reference_cells()):
        eta = hw.bus_efficiency * (hw.converter_efficiency if i == 0 else 1.)
        u, r = max(c.ocv_v), c.r0_ohm*study.DESIGN.resistance_factor
        I = min(c.limit_a, u/(2*r))
        peaks.append(eta*I*(u-I*r)/c.mass_kg)
        conductance.append(eta*u*u/(r*c.mass_kg))
        usable.append(eta*bound["ideal_Wh_kg"][c.name])
    main_kg = max(0., (max(w for _, w in legs) - mass*peaks[0]) / (peaks[1]-peaks[0]))
    # Cauchy-Schwarz on the sum of efficiency-weighted cell powers gives
    # (load + ohmic loss)^2 <= G * ohmic loss. Overestimate G by using the
    # best chemistry for every kg. Discharge polarisation only adds loss.
    G = mass*max(conductance)
    loss = sum(dt*(2*w/(np.sqrt(G)+np.sqrt(G-4*w)))**2 for dt, w in legs)/3600.
    required = bound["required_25_min_Wh"] + loss
    assert main_kg < mass and usable[0] > usable[1]
    cap_floor = (required - main_kg*usable[1]) / ((mass-main_kg)*usable[0])
    grid = [x for x in scenarios["counterfactuals"] if x["capacity_multiplier"] > 1.]
    first = next(x for x in grid if x["witness"])
    factor, plan = first["capacity_multiplier"], bm.Plan(**first["witness"]["plan"])
    trials = []
    for battery, nv, ne, label, _ in cylindrical_options(a, source):
        if label != "10% cruise":
            continue
        c = battery.aux.cell
        higher = replace(c, capacity_ah=c.capacity_ah*factor)
        candidate = replace(battery, aux=replace(battery.aux, cell=higher))
        trials.append(cylindrical_limit(a, source, (candidate, nv, ne, "source witness", plan),
                                        study.DESIGN.cooling_w_kg_k, dt=.5, mark=5))
    return dict(minimum_VTC6_kg=main_kg, minimum_ohmic_Wh=loss, minimum_capacity_factor=cap_floor,
                factor_tested=factor, plan=first["witness"]["plan"], trials=trials,
                upper_margin_Wh={str(x["capacity_multiplier"]): main_kg*usable[1]
                                 + (mass-main_kg)*usable[0]*x["capacity_multiplier"]-required for x in grid})


def cylindrical_study(aircraft, source):
    rows = []
    sweep = {}
    scenarios = json.loads((BAT / "docs/flight/sensitivity.json").read_text())
    assert scenarios["best_cap_w"] == 1700.
    for tag, a in aircraft.items():
        for option in cylindrical_options(a, source):
            for cooling in (source[2].DESIGN.cooling_w_kg_k, a["ua_W_K"] / pack.CELLS["SA88"]["kg"]):
                r = cylindrical_limit(a, source, option, cooling, dt=.5, mark=5)
                rows.append(dict(layout=tag, **r))
        current = [k for k in rows if k["layout"] == tag]
        print(tag, len(current), "cylindrical cases, passed",
              [(k["pack"], k["planned_s"], k["limit"]) for k in current if k["planned_s"]], flush=True)
        # Change the string length for the direct banks, retaining the
        # noncell mass allowance, with the higher of the two cooling rates.
        cooling = source[2].DESIGN.cooling_w_kg_k
        direct = []
        for ns in range(84, 113):
            for option in cylindrical_options(a, source, ns):
                direct.append(cylindrical_limit(a, source, option, cooling, dt=.5, mark=5))
        bound = cylinder_bound(a, source)
        if max(r["planned_s"] for r in current + direct) > bound["upper_planned_s"]:
            raise RuntimeError("Simulated energy exceeds the lossless OCV integral")
        sweep[tag] = dict(bound=bound, direct=direct,
                          capacity_test=capacity_experiment(a, source, bound, scenarios))
        best = max(direct, key=lambda x: x["planned_s"])
        print(tag, "Wh short, even ideally", round(bound["deficit_Wh"]), "direct best",
              best["pack"] if best["planned_s"] else "none", best["planned_s"], flush=True)
    save("batlib_packs.json", rows)
    save("batlib_series.json", sweep)


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "all"
    if action in ("aircraft", "all"):
        airframes()
    if action in ("stress", "worlds", "cylinders", "all"):
        aircraft, source = load_airframes(), battlab()
        if action in ("stress", "all"):
            stress_study(aircraft, source)
        if action in ("worlds", "all"):
            paired_worlds(aircraft, source)
        if action in ("cylinders", "all"):
            cylindrical_study(aircraft, source)
    if action in ("requirements", "all"):
        requirements(load_airframes())
