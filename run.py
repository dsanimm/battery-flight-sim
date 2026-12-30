"""python run.py fetch | validate | anchors | newcell | size | choices | budget | protect | loads | stress [kg] | finalists     (results go to results/)"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import ageing
import cell
import electrode
import firecheck
import mission
import pack

OUT = Path(__file__).parent / "results"
WORKERS = int(os.environ.get("WORKERS", 6))   # processes per command
WH_PER_KG = 3.6 * cell.CAPACITY_AH / cell.MASS_KG  # P45B, nominal
GATES = dict(rmse_mV=50.0, vmin_err_mV=100.0, energy_err_pct=3.0, temp_rmse_C=3.0, hot_under_C=3.0)
EVTOL = ("025degC_eVTOL", "040degC_eVTOL", "060degC_eVTOL")
REF = ("P60B", 90)  # reference cell and retirement rule for every command unless told otherwise
CC = ("025degC_3C_Dch", "025degC_10C_Dch", "040degC_3C_Dch", "040degC_10C_Dch")


def save(name, obj):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float) + "\n", encoding="utf-8")


def electrical_job(a):
    model, test, drive = a
    d = cell.load_cell_test(test)
    kw = {"I": d["I"]} if drive == "current" else {"P": d["I"] * d["V"]}
    row = dict(model=model, test=test, drive=drive)
    try:
        r = cell.ECM().replay(d["t"], d["T"], **kw) if model == "ECM" else cell.dfn_replay(d["t"], d["T"][0], **kw)
        row |= cell.voltage_metrics(d["t"], r["V"], d["V"], r["I"], d["I"])
        row["frac"], row["ce_min"] = float(r.get("frac", 1.0)), r.get("ce_min")
        row["pass"] = bool(row["frac"] > 0.999 and row["rmse_mV"] <= GATES["rmse_mV"]
                           and abs(row["vmin_err_mV"]) <= GATES["vmin_err_mV"]
                           and abs(row["energy_err_pct"]) <= GATES["energy_err_pct"])
    except Exception as e:  # a solver failure is a failed check, not a physics result
        row |= {"pass": False, "error": repr(e)[:160]}
    return row


def validate():
    th = cell.fit_heat()
    save("heat_fit.json", {"theta": dict(zip(cell.Heat.NAMES, map(float, th))), "train_runs": cell.TRAIN_RUNS})
    h, e, thermal = cell.Heat(th), cell.ECM(), []
    for r in sorted(cell.TRAIN_RUNS + cell.HOLDOUT_RUNS):
        d = cell.load_module_run(r)
        m = h.module(d, ecm=e)
        err = m["cells"] - d["cells"]
        g = np.sqrt((err**2).mean((0, 1)))
        thermal.append(dict(
            run=r, holdout=r in cell.HOLDOUT_RUNS, amps_per_cell=np.median(d["I"]), flow=np.median(d["flow"]),
            rmse_top=g[0], rmse_mid=g[1], rmse_bottom=g[2],
            peak_sim=m["cells"].max(), peak_meas=d["cells"].max(),
            hot_under_all=d["cells"].max() - m["cells"].max(),
            hot_under_cells2to4=d["cells"][:, 1:].max() - m["cells"][:, 1:].max(),
            pass_rmse=bool(g.max() <= GATES["temp_rmse_C"]),
            pass_hot=bool(d["cells"].max() - m["cells"].max() <= GATES["hot_under_C"])))
    jobs = [(m, t, dr) for m in ("ECM", "DFN") for t in EVTOL for dr in ("power", "current")]
    jobs += [(m, t, "current") for m in ("ECM", "DFN") for t in CC]
    with ProcessPoolExecutor(WORKERS) as ex:
        elec = list(ex.map(electrical_job, jobs))
    save("scorecard.json", {"gates": GATES, "electrical": elec, "thermal": thermal})
    print("heat fit", {k: round(float(v), 4) for k, v in zip(cell.Heat.NAMES, th)})
    for r in elec:
        print(r["model"], r["test"], r["drive"], "PASS" if r["pass"] else "FAIL",
              r.get("error") or f"rmse {r['rmse_mV']:.1f} mV, vmin {r['vmin_err_mV']:+.0f} mV, E {r['energy_err_pct']:+.2f}%"
              + (f", ce_min {r['ce_min']:.1f}" if r["ce_min"] is not None else ""))
    for r in thermal:
        print(f"run {r['run']:2d} {'HOLD ' if r['holdout'] else 'train'} {r['amps_per_cell']:.0f} A/cell flow {r['flow']:.1f}"
              f" rmse {r['rmse_top']:.1f}/{r['rmse_mid']:.1f}/{r['rmse_bottom']:.1f}"
              f" peak {r['peak_sim']:.1f} vs {r['peak_meas']:.1f} | cells 2-4 miss {r['hot_under_cells2to4']:+.1f}"
              f" | rmse {'PASS' if r['pass_rmse'] else 'FAIL'} hot {'PASS' if r['pass_hot'] else 'FAIL'}")


def anchors():
    """Weight model against hardware that set none of its values, then the bodies and the spread it implies."""
    rows = []
    # Hobbywing drive units: rotors, maximum and recommended thrust per rotor kg, propeller m, induced factor, published kg, propellers included?
    # Tip speed is 140 m/s at the recommended thrust and grows with the root of thrust, as in the maker's tables and in mission.py.
    for name, n, T, T0, D, kappa, real, prop in (("P50M 400 V unit, 116 kg thrust, 64 in", 1, 116, 50, 1.626, 1.15, 6.2, True),
                                                 ("H15MD stacked pair, 145 kg thrust, 63 in", 2, 72.5, 30, 1.60, 1.15 * mission.COAX[1], 9.8, False)):
        T, vtip = T * mission.G, 140.0 * np.sqrt(T / T0)
        shaft = kappa * T**1.5 / np.sqrt(2 * mission.RHO0 * np.pi * D**2 / 4) + T * vtip * mission.ROTOR_CD0[1] / (8 * 0.09)
        est = [n * (1.1 * (shaft / (2 * vtip / D) / mission.TORQUE_NM_KG[s] + max(shaft / mission.ESC_W_KG[s], mission.ESC_MIN_KG[s]))
                    + prop * mission.PROP_KG[s] * D**2.5) for s in range(3)]
        rows.append(dict(item=name, model=est, published=real))
        print(name, "kg: model", np.round(est, 1), "published", real)
    for lay in mission.LAYOUTS:
        b = [float(mission.body_kg(lay, 280, s)) for s in range(3)]
        rows.append(dict(item=lay + " body at 280 kg", model=b))
        print(lay, "body at 280 kg, no parachute", np.round(b, 1))
    # EHang 184: 260 kg with 14.4 kWh (150-200 Wh/kg), 360 kg takeoff, 1.6 m rotors, closed cabin. It sets CABIN_EXTRA_KG["cabin"].
    old = dict(mission.CHOICE)
    mission.CHOICE.update(cabin="cabin")
    m = mission.masses(dict(layout="multicopter", gross=360, D=1.6, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power"), 1)
    mission.CHOICE.update(old)
    est = m["body"] + sum(v for k, v in m.items() if k not in ("pilot", "battery", "body"))
    rows.append(dict(item="EHang 184 without battery", model=[est] * 3, published=[164, 188]))
    print("EHang 184 without battery (sets the cabin weight): model", round(est), "published 164-188")
    save("anchors.json", rows)


def rows_for(designs, s, cases):
    """Stack design x case into flat arrays for pack.longest."""
    rows, cache = [], {}
    for d in designs:
        for name in cases:
            c = pack.CASES[name] if isinstance(name, str) else name
            key = (id(d), c["rho"])
            p = cache[key] = cache.get(key) or mission.powers(d, s, c["rho"])
            amb, c_extra = pack.housing_heat(pack.HOUSING, pack.PACKS, d["cells"], s) if pack.HOUSING else (mission.at(pack.AMBIENT, s, "ambient"), 0.0)
            motor = mission.failure_factor(d, s)
            rows.append(dict(p_hover=p["hover"] / d["cells"], p_cruise=p[d.get("fly_at", "loiter")] / d["cells"],
                             r_ext=mission.at(pack.R_WIRING, s, "wiring") * pack.CELL["copper"] if "r_ext" not in c else c["r_ext"], coolant_g=d["coolant_g"], amb=amb, c_extra=c_extra,
                             t0=min(c["t0"], pack.PRECOOL_C), t_air=c["t0"], r=c["r"] * pack.CELL["r"], r_takeoff=c.get("r_takeoff", c["r"]) * pack.CELL["r"], q=c["q"] * pack.CELL["q"], land={"motor": motor, "pack": pack.PACKS / (pack.PACKS - 1)}.get(c["land"], c["land"]),
                             divert=isinstance(c["land"], str), p_divert=p["cruise"] / d["cells"], v_min=max(pack.V_PACK_MIN, pack.V_BUS_MIN / d["series"]),
                             goaround=c["goaround"], t_max=c["t_max"], soc_min=c["soc_min"]))
    return {k: np.array([r[k] for r in rows]) for k in rows[0]}


BOUND = ("worn hot", "pack out")  # the two cases that usually bind; searched first


def _size(job):
    """Best design for one layout, airframe scenario and takeoff weight, required to pass every case."""
    layout, s, gross = job[:3]
    if len(job) > 3:
        pack.use(*job[3:])
    D = []
    for d in mission.candidates(gross if isinstance(gross, tuple) else [gross]):
        if d["layout"] != layout:
            continue
        m = mission.masses(d, s)
        for g in pack.COOLANT_G:
            b = pack.build(m["battery"], s, g) if m["battery"] > 5 else None
            if b and np.isfinite(mission.powers(d, s, 1.10)["loiter"]):
                D.append(d | b | dict(coolant_g=g, battery_kg=m["battery"], masses=m))
    n_all, D = len(D), mission.undominated(D, s) if D else D
    base = dict(layout=layout, airframe=mission.SCENARIOS[s] if isinstance(s, int) else "mixed", gross=gross, designs=n_all)
    if not D:
        return base | dict(minutes=0.0, limit="no room for a battery")
    names = list(pack.CASES)
    bound = pack.longest(rows_for(D, s, BOUND))[0].reshape(len(D), -1).min(1)
    order = np.argsort(-bound)
    best, done = None, 0
    while done < len(D):  # a few cases give an upper bound on the all-case time, so stop once it cannot win
        batch = [D[i] for i in order[done:done + 24]]
        t, why = (x.reshape(len(batch), -1) for x in pack.longest(rows_for(batch, s, names))[:2])
        k = int(np.argmax(t.min(1)))
        if best is None or t[k].min() > best["minutes"] * 60:
            j = int(np.argmin(t[k]))
            best = base | batch[k] | dict(minutes=t[k].min() / 60, limit=f"{why[k, j]} ({names[j]})",
                                          cases={n: [t[k, i] / 60, str(why[k, i])] for i, n in enumerate(names)})
        done += 24
        if done < len(D) and bound[order[done]] / 60 <= best["minutes"]:  # also stops when the bound is 0
            break
    p = mission.powers(best, s)
    return best | {k: float(p[k]) for k in ("hover", "loiter", "v_loiter")}


def size(name=REF[0], retire=REF[1]):
    t0 = time.perf_counter()
    jobs = [(lay, s, g, name, retire) for s in (1, 0, 2) for g in (280, 260, 240, 220) for lay in ("winged", "multicopter", "helicopter")]
    with ProcessPoolExecutor(WORKERS) as ex:
        res = list(ex.map(_size, jobs))
    save("sizing.json", res)
    print(f"{time.perf_counter()-t0:.0f} s")
    for r in res:
        extra = "" if "cells" not in r else (
            f" | D{r['D']:.2f} {r['rotors']} trim-{r['trim']} span {r['span']} S {r['wing_area']} batt {r['battery_kg']:.0f} kg"
            f" {pack.PACKS}x{r['series']}s{r['parallel']}p coolant {r['coolant_g']} g | hover {r['hover']/1e3:.0f} kW"
            f" loiter {r['loiter']/1e3:.0f} kW | " + ", ".join(f"{k} {v[0]:.1f} {v[1]}" for k, v in r["cases"].items()))
        print(r["airframe"], r["gross"], r["layout"], f"{r['minutes']:.1f} min, {r['limit']}", extra)


def loading_fit():
    """Fit both half-cell models on thin electrodes only (about 5 min)."""
    with ProcessPoolExecutor(WORKERS) as ex:
        save("loading_fit.json", {m: electrode.fit(m, ex) for m in ("SPM", "DFN")})


def loading_test():
    """Blind prediction of the thick electrodes with the frozen fit, scored against electrode.GATE."""
    with ProcessPoolExecutor(WORKERS) as ex:
        res = electrode.blind_test(json.loads((OUT / "loading_fit.json").read_text()), ex)
    save("loading_test.json", res)
    print(json.dumps({k: res[k] for k in ("mean_abs_contrast", "mae", "pooled", "checks", "passed")}, indent=1))
    for n, v in (("measured", res["measured"]), *res["predicted"].items()):
        print(f"{n:10s}", dict(zip(res["rates"], np.round(np.mean(v, 0), 1).tolist())))


def wear():
    """Capacity against resistance growth in the CMU flight-duty cells (about 35 s; needs `run.py wear_fetch`, 1.5 GB)."""
    H = ageing.all_cells()
    full = [k for k in H if k not in ("07", "23")]  # those two were never fully charged, so the replay would start from the wrong charge
    names = ("m_land", "m_takeoff", "r10", "r_small")
    table = {q: {n: [ageing.at_capacity(H[k], q / 100, n)[0] for k in full] for n in names} for q in (95, 90, 85, 80)}
    summary = {q: {n: dict(cells=int(np.isfinite(x).sum()), **dict(zip(("p10", "p50", "p90"), np.nanpercentile(x, (10, 50, 90))))) for n, x in v.items()}
               for q, v in table.items()}
    life = {k: dict(test=ageing.FILES[k][2], to_90=ageing.at_capacity(H[k], 0.9)[1], to_80=ageing.at_capacity(H[k], 0.8)[1], flown=H[k]["flown"],
                    last_capacity=H[k]["q_ah"][-1] / H[k]["q_ah"][0], last_growth=H[k]["last"][-1, 0], voltage_cutoff=bool(H[k]["last"][-1, 1] < 2.51)) for k in full}
    miss, low = (np.concatenate([H[k][n] for k in full]) for n in ("miss_mV", "soc_end"))
    curves = {k: dict(capacity=(h["q_ah"] / h["q_ah"][0]).round(4).tolist(), missions=h["missions"].tolist(),
                      land=(h["m_land"] / h["m_land"][0]).round(3).tolist(), takeoff=(h["m_takeoff"] / h["m_takeoff"][0]).round(3).tolist()) for k, h in H.items()}
    none = lambda x: None if isinstance(x, float) and np.isnan(x) else x
    save("ageing.json", dict(summary=summary, landing_miss_mV=dict(zip(("p5", "p50", "p95"), np.percentile(miss, (5, 50, 95)))),
                             life={k: {a: none(b) for a, b in v.items()} for k, v in life.items()}, curves=curves))
    for q, v in summary.items():
        print(f"{q}% capacity", {n: f"{x['p50']:.2f} ({x['p10']:.2f}-{x['p90']:.2f}, {x['cells']} cells)" for n, x in v.items()})
    print("landing voltage miss mV p5/p50/p95", np.percentile(miss, (5, 50, 95)).round(), "| landings ending below 30% charge", int((low < 0.3).sum()),
          np.percentile(miss[low < 0.3], (0, 50, 100)).round(), "lowest charge", round(float(low.min()), 2))
    share = [v["to_90"] / (v["to_80"] if v["to_80"] == v["to_80"] else v["flown"]) for v in life.values()]
    print(f"missions to 90% as a share of missions to 80% or failure: {np.median(share):.2f}")
    early = [v for v in life.values() if np.isnan(v["to_80"])]
    cut = [v["last_growth"] for v in early if v["voltage_cutoff"]]
    print(f"never reached 80%: {len(early)} of {len(life)}, of which {len(cut)} by voltage cutoff in flight, with final landing growth {min(cut):.2f}-{max(cut):.2f}")


def _cell_point(job):
    """Best re-optimised design for a hypothetical cell. Returns minutes and what stops it."""
    layout, q, r, kg = job
    pack.use("P45B", 90)
    pack.CELL.update(q=q, r=r, kg=kg)
    try:
        b = _size((layout, 1, 280))
    finally:
        pack.CELL.update(q=1.0, r=1.0, kg=cell.MASS_KG)
    return [layout, q, r, kg, b["minutes"], b["limit"], b.get("cells", 0)]


def cellmap():
    """What must a cell deliver? Robust minutes over capacity x resistance at 70 g, both layouts re-optimised at every point."""
    lays, kg, t0 = ("winged", "multicopter"), cell.MASS_KG, time.perf_counter()
    grid = [(lay, q, r, kg) for lay in lays for q in (0.9, 1.0, 1.1, 1.2, 1.35, 1.5) for r in (0.6, 0.8, 1.0, 1.25, 1.5)]
    ceiling = [(lay, *electrode.geometry(f)[:1], 1.0, electrode.geometry(f)[2]) for lay in lays for f in (*electrode.LOADINGS, 1e6)]
    # specific energy at 70 g and the same voltage: capacity scales up, resistance falls so that R x Ah is unchanged
    future = [(lay, e / WH_PER_KG, WH_PER_KG / e, kg) for lay in lays for e in (WH_PER_KG, 300, 400, 500, 625)]
    with ProcessPoolExecutor(WORKERS) as ex:
        res = list(ex.map(_cell_point, grid + ceiling + future))
    a, b = len(grid), len(grid) + len(ceiling)
    out = dict(grid=res[:a], no_penalty=[[f, *x] for f, x in zip((*electrode.LOADINGS, 1e6) * 2, res[a:b])],
               specific_energy=[[e, *x] for e, x in zip((WH_PER_KG, 300, 400, 500, 625) * 2, res[b:])])
    save("cellmap.json", out)
    print(f"{time.perf_counter()-t0:.0f} s")
    for k, v in out.items():
        print(k)
        for x in v:
            print("  ", *(round(y, 3) if isinstance(y, float) else y for y in x))


def newcell(name="SA88"):
    """Circuit model of a new cell from the maker's curves, scored on the rates it was not fitted to."""
    fit, err = pack.fit_maker(name)
    print(name, {k: np.round(v, 3).tolist() for k, v in fit.items()})
    for r, e in sorted(err.items()):
        print(f"{r:g}C {'fitted' if r in (1, 2, 4) else 'held out'}: rms {1e3 * np.sqrt((e**2).mean()):.0f} mV, worst {1e3 * e[np.abs(e).argmax()]:+.0f} mV")


def _option(job):
    layout, name, retire, r_new, wear = job
    pack.use(name, retire, r_new, wear)
    b = _size((layout, 1, 280))
    return dict(layout=layout, cell=name, retire=retire, wear=wear, r_new=pack.CELL["r"], minutes=float(b["minutes"]), limit=b["limit"], cells=b.get("cells", 0))


def options():
    """Which cell and which retirement rule? Nominal airframes re-optimised for each choice; newer cells also with no resistance credit."""
    jobs = [(lay, n, k, r, w) for w in ("measured", "harsh") for lay in ("winged", "multicopter") for n in pack.CELLS for k in pack.RETIRE
            for r in ((None,) if n == "P45B" else (None, 1.0))]
    with ProcessPoolExecutor(WORKERS) as ex:
        res = list(ex.map(_option, jobs))
    save("options.json", res)
    for x in res:
        print(x["wear"], x["layout"], x["cell"], f"retire {x['retire']}% R x{x['r_new']:.2f}: {x['minutes']:.1f} min, {x['limit']}, {x['cells']} cells")


CHOICES = {  # each differs from the agreed design in one thing: open multicopter, 95 kg pilot, parachute, contained pack, four packs, 3 min to land
    "agreed design": {}, "light pack, no fire protection": dict(pack="light"), "closed shell": dict(cabin="shell"), "no parachute": dict(chute=False),
    "80 kg pilot": dict(pilot=80.0), "land within 1 min": dict(divert=60.0), "land at once": dict(divert=0.0),
    "pack cooled to 25 C before flight": dict(precool=25.0), "eight packs": dict(packs=8), "open winged frame": dict(wing="open"),
    **{f"{n} packs, cooled{t}": dict(packs=p, precool=25.0) | x for n, p in (("five", 5), ("six", 6), ("seven", 7))
       for t, x in (("", {}), (", rear rotors raised", dict(rear_up=0.3)), (", corner first", dict(heading="corner")),
                    (", corner first, geared", dict(heading="corner", gears=(5.0, 6.0))),
                    (", geared", dict(gears=(5.0, 6.0))), (", rear rotors raised, geared", dict(rear_up=0.3, gears=(5.0, 6.0))))},
    "sleeve, four packs, cooled, rear rotors raised": dict(housing="sleeve", packs=4, precool=25.0, rear_up=0.3),
    **{f"stack, six packs, cooled{t}": dict(housing="stack", packs=6, precool=25.0) | x for t, x in
       (("", {}), (", corner first", dict(heading="corner")), (", rear rotors raised", dict(rear_up=0.3)), (", corner first, geared", dict(heading="corner", gears=(5.0, 6.0))))},
    "sleeve, four packs, cooled, corner first": dict(housing="sleeve", packs=4, precool=25.0, heading="corner"),
    # 1.2 instead of 1.05 rotor diameters between hubs, and the ASSUMED gap inside a stacked pair: the gain from wider spacing does not survive other gaps
    **{f"six packs, cooled, corner first, {sp} apart, gap {g}": dict(packs=6, precool=25.0, heading="corner", spacing=sp, gap=g)
       for sp in (1.05, 1.2) for g in (0.15, 0.2, 0.25, 0.3, 0.4)},
    **{f"open winged frame, {n} packs, cooled{t}": dict(wing="open", packs=p, precool=25.0) | x for n, p in (("four", 4), ("five", 5))
       for t, x in (("", {}), (", geared", dict(gears=(5.0, 6.0))))},
    "open winged frame, cooled pack": dict(wing="open", precool=25.0), "eight packs, cooled": dict(packs=8, precool=25.0),
    **{f"{h}, {n} packs{t}": dict(housing=h, packs=p) | x for h in pack.CONCEPTS for n, p in (("four", 4), ("eight", 8))
       for t, x in (("", {}), (", cooled", dict(precool=25.0)), (", cooled, geared", dict(precool=25.0, gears=(5.0, 6.0))))},
}


def _set(c):
    """Apply design choices to this process. Only for workers that do one job."""
    c = dict(c)
    pack.OVERHEAD, pack.PACKS, pack.DIVERT_S = pack.OVERHEADS[c.pop("pack", "contained")], c.pop("packs", 4), c.pop("divert", pack.DIVERT_S)
    pack.PRECOOL_C, pack.HOUSING = c.pop("precool", 99.0), c.pop("housing", None)
    if c.pop("heavy", False):
        pack.heavy_stack()
    mission.GEARS = c.pop("gears", (1.0,))
    mission.HEADING, mission.REAR_UP, mission.SPACING = c.pop("heading", "edge"), c.pop("rear_up", 0.0), c.pop("spacing", 1.05)
    mission.COAX_GAP = c.pop("gap", 0.25)
    mission.PILOT_KG = (c.pop("pilot", mission.PILOT_KG[1]),) * 3
    mission.CHOICE.update(c)


def _choice(job):
    lay, tag, name, retire = job
    _set(CHOICES[tag])
    b = _size((lay, 1, 280, name, retire))
    return dict(layout=lay, choice=tag, cell=name, retire=retire, minutes=float(b["minutes"]), limit=b["limit"], battery_kg=b.get("battery_kg", 0.0),
                cells=b.get("cells", 0), series=b.get("series", 0), parallel=b.get("parallel", 0))


def choices(name=REF[0], retire=REF[1]):
    """What each decision costs or gains in minutes. Every design is re-optimised for the choice."""
    jobs = [(lay, tag, name, retire) for tag, c in CHOICES.items() for lay in mission.LAYOUTS
            if not (("housing" in c and pack.CELLS[name].get("pouch", False) != (c["housing"] == "stack")) or ("cabin" in c and lay != "multicopter") or ("wing" in c and lay != "winged"))]
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as ex:
        res = list(ex.map(_choice, jobs))
    save(f"choices_{name}_{retire}.json", res)
    for x in res:
        print(f"{x['choice']:36s}{x['layout']:12s} {x['minutes']:5.1f} min, battery {x['battery_kg']:.0f} kg, {x['cells']} cells {x['series']}s{x['parallel']}p, {x['limit']}")


def _budget(job):
    """Heaviest housing that still flies the target, over every airframe and every buildable cell count."""
    name, packs, amb, target = job
    _set(dict(packs=packs))
    pack.use(name, REF[1])
    pack.AMBIENT = (amb,) * 3
    out = dict(cell=name, packs=packs, heat_loss=amb, target=target, housing=None)
    air = [d | dict(coolant_g=0, battery_kg=mission.masses(d, 1)["battery"]) for d in mission.candidates([280]) if d["layout"] == "multicopter"]
    D = []
    for d in air:
        for ns in range(84, 113):
            for np_ in range(1, 5):
                n = packs * ns * np_
                spare = d["battery_kg"] - n * pack.CELL["kg"] - (packs - 4) * pack.PACK_EXTRA_KG[1]  # not cells, not switches of extra packs
                if spare / (n * pack.CELL["kg"]) > 0.05:
                    D.append(d | dict(cells=n, series=ns, parallel=np_, spare_kg=spare, housing=spare / (n * pack.CELL["kg"])))
    D.sort(key=lambda d: -d["housing"])
    for i in range(0, len(D), 200):  # heaviest housing first, so the first batch with a pass holds the answer
        B = D[i:i + 200]
        t = pack.longest(rows_for(B, 1, BOUND))[0].reshape(len(B), -1).min(1) / 60
        for k in np.where(t >= target)[0]:
            if _all_cases(B[k]) >= target:
                return out | {q: B[k][q] for q in ("housing", "spare_kg", "battery_kg", "cells", "series", "parallel", "D")}
    return out


def _protect(job):
    """One protection concept: best airframe with all housing parts optimistic, nominal or pessimistic. The airframe stays nominal."""
    concept, packs, name, part_s, precool, change = job
    _set(dict(housing=concept, packs=packs, precool=precool, heading="corner" if concept == "stack" and change != "two pairs in front" else "edge", heavy=change == "heavy stack"))
    pack.SOAK_SHARE = {"half heat soak": 0.5, "no heat soak": 0.0}.get(change, 1.0)
    if change == "no heat loss to air":
        pack.H_OUT = (1e-6,) * 3
    if change == "18 g block":
        pack.PARTS["aluminium block"] = ((18.0,) * 3, "cell", "block")
    wear = "harsh" if change == "takeoff wear all flight" else "measured"
    s = {"overhead": float(part_s), "ambient": float(part_s), "packs": float(part_s)}
    b = _size(("multicopter", s, (270, 275, 280), name, REF[1], None, wear))  # 280 is a cap: with whole numbers of cells a lighter aircraft can win
    out = dict(concept=concept, packs=packs, cell=name, parts=mission.SCENARIOS[part_s], precool=precool < 90, change=change, minutes=float(b["minutes"]), limit=b["limit"], gross=b["gross"])
    if "cells" in b:
        parts = pack.housing(concept, packs, b["cells"], s)
        amb, c_extra = pack.housing_heat(concept, packs, b["cells"], s)
        out |= dict(cells=b["cells"], series=b["series"], parallel=b["parallel"], battery_kg=b["battery_kg"], housing_kg=sum(parts.values()),
                    ratio=sum(parts.values()) / (b["cells"] * pack.CELL["kg"]), heat_loss=float(amb), c_extra=float(c_extra), parts_kg=parts)
    return out


def neighbour_heat(concept, name, burning=1, start_c=60.0):
    """Reject-only check: heat that one burning cell, or two adjacent ones, leave in their bodies, shared by the ring of 6 or 8 neighbours (and
    the block or sleeves around them) with no other loss. A ring average: the hottest neighbour, or a corner with 3 neighbours, gets hotter.
    41.8 kJ is NASA's 3-sigma body heat of a 5 Ah 21700; scaling it by capacity to our cells is ASSUMED. Ejected gas and flame are NOT included."""
    q = 41.8e3 * pack.CELLS[name]["q"] * cell.CAPACITY_AH / 5.0
    n = 4 + 2 * burning
    parts, c_g = pack.SOAK[concept]
    wall = (n + burning) * c_g * sum(pack.PARTS[p][0][1] for p in parts)
    return start_c + burning * q / (n * 1e3 * pack.CELLS[name]["kg"] * 1.0 + wall)


def protect(only=""):
    """Can a pack that is built to stop a cell fire still fly 20 or 25 minutes? `protect stack` redoes one housing and keeps the stored rest."""
    jobs = [(c, p, n, s, t, "") for c in pack.CONCEPTS for p in (4, 8) for n in ("P60B", "P45B")
            for s, t in ((1, 99.0), (1, 25.0), (0, 25.0), (2, 25.0))]
    jobs += [(c, 4, "P60B", 1, 25.0, x) for c in pack.CONCEPTS for x in ("half heat soak", "no heat soak", "no heat loss to air", "18 g block",
             "takeoff wear all flight") if (c, x) != ("sleeve", "18 g block")]
    jobs += [("stack", p, "SA88", s, 25.0, "") for p in (5, 6, 7) for s in (1, 0, 2)] + [("stack", 6, "SA88", 1, 99.0, "")]
    jobs += [("stack", p, "SA88", 1, 25.0, "heavy stack") for p in (5, 6)]
    jobs += [("stack", 6, "SA88", 1, 25.0, x) for x in ("two pairs in front", "half heat soak", "no heat soak", "no heat loss to air", "takeoff wear all flight")]
    jobs = [j for j in jobs if only in ("", j[0])]
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as ex:
        res = list(ex.map(_protect, jobs))
    if only:
        kept = [x for x in json.loads((OUT / "protect.json").read_text())["designs"] if x["concept"] != only]
        res = sorted(kept + res, key=lambda x: ("block", "sleeve", "stack").index(x["concept"]))
    heat = {f"{c} {n}, {k} burning": neighbour_heat(c, n, k) for c in pack.CONCEPTS for n in ("P60B", "P45B") for k in (1, 2)}
    with ProcessPoolExecutor(WORKERS) as ex:
        keys = [(p, h) for p in range(3) for h in range(3)]
        stack = {f"{mission.SCENARIOS[p]} parts, {mission.SCENARIOS[h]} heat": x for (p, h), x in zip(keys, ex.map(firecheck.worst, *zip(*keys)))}  # degC, burning cell from 0, its fin melted
    save("protect.json", dict(designs=res, neighbour_c=heat, stack_c=stack, stack_limit_c=firecheck.LIMIT_C, sandia_c=firecheck.sandia()))
    for x in res:
        print(f"{x['concept']:7s}{x['packs']} packs {x['cell']} {x['parts']:12s}{'cooled ' if x['precool'] else '       '}{x['change']:24s}{x['minutes']:5.1f} min, " + (
              f"{x['gross']} kg, housing {x['ratio']:.3f} = {x['housing_kg']:.1f} kg, {x['cells']} cells {x['series']}s{x['parallel']}p, heat loss {x['heat_loss']:.2f}, {x['limit']}"
              if "cells" in x else x["limit"]))
    for x in res:
        if x["parts"] == "nominal" and x["cell"] != "P45B" and not x["precool"] and "cells" in x:
            print(x["concept"], x["packs"], {k: round(v, 2) for k, v in x["parts_kg"].items()})
    print("neighbour temperature, no losses, from 60 C:", {k: round(v) for k, v in heat.items()})
    print(f"stack, hottest neighbour, limit {firecheck.LIMIT_C:.0f}:", {k: (round(v[0]), *v[1:]) for k, v in stack.items()})


LAB = {"A": ("one pair in front", dict(packs=6, heading="corner")), "B": ("two pairs in front, rear rotors raised", dict(packs=6, rear_up=0.3)),
       "H": ("heavy stack, one pair in front", dict(packs=5, heading="corner", heavy=True))}


def _loads(tag):
    """Load per cell for the laboratory, and what the model expects an aged cell to do under it."""
    _set(dict(housing="stack", precool=25.0) | LAB[tag][1])
    b, k = _size(("multicopter", 1, (270, 275, 280), "SA88", REF[1])), list(pack.CASES)
    row = rows_for([b], 1, k)
    hot, out = k.index("worn hot"), k.index("pack out")
    cruise, dt = b["minutes"] * 60 - pack.TAKEOFF_S - pack.LANDING_S, 2.5
    r = dict(v_min=np.full(1, max(pack.V_PACK_MIN, pack.V_BUS_MIN / b["series"]))) | {q: v[[out]] for q, v in row.items()}
    two = {q: v[[out]] for q, v in row.items()} | dict(land=np.full(1, pack.PACKS / (pack.PACKS - 2)))  # a fire that takes two packs
    f, r_later = pack._Batch(r), r["r"]
    r["r"] = r["r_takeoff"]
    for _ in range(int(pack.TAKEOFF_S / dt)):
        f.step(r["p_hover"], dt)
    r["r"] = r_later
    for _ in range(int(round(cruise / dt))):
        f.step(r["p_cruise"], dt)
    soc, soc_weak, temp = f.xa["soc"][0], f.xw["soc"][0], f.T[:3].max()
    why, end = pack._land(f, dt)
    parts = pack.housing("stack", pack.PACKS, b["cells"], 1)
    shield = parts.pop("shield for pilot and parachute")
    return dict(design=tag, what=LAB[tag][0], minutes=b["minutes"], gross=b["gross"], packs=pack.PACKS, series=b["series"], cells=b["cells"], housing_kg=sum(parts.values()), shield_kg=shield,
                hover_w=row["p_hover"][hot], cruise_w=row["p_cruise"][hot], cruise_s=cruise, wiring_mohm=1e3 * row["r_ext"][hot],
                emergency_hover_w=row["p_hover"][out] * row["land"][out], emergency_cruise_w=row["p_divert"][out] * row["land"][out],
                two_lost_hover_w=row["p_hover"][out] * two["land"][0], two_lost_cruise_w=row["p_divert"][out] * two["land"][0], two_lost_minutes=pack.longest(two)[0][0] / 60,
                soc_average=soc, soc_weakest=soc_weak, temp_c=temp, ends=str(why[0]), v_touchdown=end["vlow"][0], i_max=end["i_max"][0], peak_c=end["peak"][0], soc_end=end["soc_land"][0])


def loads():
    """The load tables of LAB_TEST_REQUEST.md (about 40 s)."""
    with ProcessPoolExecutor(min(WORKERS, 3), max_tasks_per_child=1) as ex:
        res = list(ex.map(_loads, LAB))
    save("loads.json", res)
    for k in res[0]:
        print(f"{k:20s}", *(f"{x[k]:>12.3f}" if isinstance(x[k], float) else f"{x[k]!s:>12.40s}" for x in res))


def _all_cases(d):
    return pack.longest(rows_for([d], 1, list(pack.CASES)))[0].min() / 60


def budget():
    """Phase 1 gate: how heavy may the battery housing be for 20, 25 and 30 minutes, and how much heat must it still lose to the air?"""
    jobs = [(c, p, a, t) for c in ("P60B", "P45B") for p in (4, 8) for a in (0.0, 0.5, 1.0) for t in (20, 25, 30)]
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as ex:
        res = list(ex.map(_budget, jobs))
    save("budget.json", res)
    for x in res:
        print(x["cell"], f"{x['packs']} packs, heat loss {x['heat_loss']:.1f}, {x['target']} min:", "impossible" if x["housing"] is None else
              f"housing {x['housing']:.3f} = {x['spare_kg']:.1f} kg besides cells, {x['cells']} cells {x['series']}s{x['parallel']}p, D {x['D']:.2f}")


def fits(d, s, coolant_g=0):
    """Rebuild the largest pack a fixed airframe can carry in scenario s."""
    b = pack.build(mission.masses(d, s)["battery"], s, coolant_g)
    return None if b is None else d | b | dict(coolant_g=coolant_g)


AIR = ("layout", "gross", "D", "rotors", "n", "span", "wing_area", "trim", "vtip", "motor", "gear")


def _robust(designs, s, cases=None):
    """Minutes that pass every case, per design (0 where no pack fits)."""
    cases = cases or list(pack.CASES)
    out, built = np.zeros(len(designs)), [fits(d, s) for d in designs]
    k = [i for i, b in enumerate(built) if b]
    if k:
        t, _, _ = pack.longest(rows_for([built[i] for i in k], s, cases))
        out[k] = t.reshape(len(k), -1).min(1) / 60
    return out


def _fly_mixed(items, cases):
    """items: (built design, scenario) pairs from different worlds, flown as one batch. Minutes, all cases passed."""
    parts = [rows_for([b], s, cases) for b, s in items]
    t, _, _ = pack.longest({k: np.concatenate([q[k] for q in parts]) for k in parts[0]})
    return t.reshape(len(items), -1).min(1) / 60


def _uncertain(job):
    """Random airframe worlds: in each, every layout gets its best geometry, then must pass every case."""
    seeds, gross, name, retire, wear, choice = job
    _set(choice)
    pack.use(name, retire, wear=wear)
    if pack.HOUSING and pack.CELL["pouch"] != (pack.HOUSING == "stack"):
        raise ValueError(f"the {pack.HOUSING} housing is not drawn for the {name}")
    keys = ["eta", "torque", "esc", "boom", "wing", "rotor", "drive", "overhead", "wiring", "ambient"]
    keys += [f"{k}:{lay}" for k in ("body", "drag") for lay in mission.LAYOUTS]
    keys += ["prop", "systems"] + [f"{k}:{lay}" for k in ("empty", "remove") for lay in mission.LAYOUTS] + ["coax", "open_wing", "packs", "rotor_cd0", "copper", "iron", "gear_kg", "gear_loss", "download", "oswald", "cl_flight", "cruise_extra"]  # appended so that earlier parameters keep the values of earlier runs
    items, tag, worlds = [], [], []
    for n, seed in enumerate(seeds):
        rng = np.random.default_rng(seed)
        s = {k: float(rng.triangular(0, 1, 2)) for k in keys}
        worlds.append(dict(seed=seed, s=s, minutes={lay: 0.0 for lay in mission.LAYOUTS}))
        for lay in mission.LAYOUTS:
            built = [b for b in (fits(d, s) for d in mission.candidates([gross]) if d["layout"] == lay) if b]
            # shortlist by mission energy per cell and by hover load per cell (heat)
            if not built:
                continue
            built = mission.undominated(built, s)
            p = [mission.powers(b, s) for b in built]
            e = [(q["hover"] * 180 + q["loiter"] * 1200) / b["cells"] for q, b in zip(p, built)]
            h = [q["hover"] / b["cells"] for q, b in zip(p, built)]
            for k in {*np.argsort(e)[:12].tolist(), *np.argsort(h)[:12].tolist()}:
                items.append((built[k], s))
                tag.append((n, lay))
    worn = _fly_mixed(items, BOUND)  # an upper bound on the all-case time; keep each layout's best four
    keep = [i for key in dict.fromkeys(tag) for i in sorted((i for i, t in enumerate(tag) if t == key), key=lambda i: -worn[i])[:4]
            if worn[i] > 0]
    if keep:
        for i, t in zip(keep, _fly_mixed([items[i] for i in keep], list(pack.CASES))):
            n, lay = tag[i]
            worlds[n]["minutes"][lay] = max(worlds[n]["minutes"][lay], float(t))
    return worlds


def _sensitivity(job):
    lay, tag = job
    r = next(r for r in json.loads((OUT / "sizing.json").read_text())
             if r["layout"] == lay and r["gross"] == 280 and r["airframe"] == "nominal")
    pack.use(*REF)
    D, s, pilot = [{k: r[k] for k in AIR if k in r}], 1, mission.PILOT_KG
    cases = {k: dict(v) for k, v in pack.CASES.items()}
    hover = (pack.TAKEOFF_S, pack.LANDING_S)
    if tag == "pilot 80 kg":
        mission.PILOT_KG = (80.0,) * 3
    elif tag.startswith("retire at"):
        [cases[k].update(pack.worn(int(tag[10:12]), "harsh" if "harsh" in tag else "measured")) for k in pack.WORN]
    elif tag == "no heat loss to air":
        s = {"ambient": 2.0}
    elif tag == "half the hover time":
        hover = (37.5, 52.5)
    elif tag == "hot-spot fault fixed (70 C limit)":
        for c in cases.values():
            c["t_max"] = max(c["t_max"], 70.0)
    elif tag == "module-grade wiring (6.8 mohm)":
        s = {"wiring": 2.0}
    elif tag == "best-case wiring (0.5 mohm)":
        s = {"wiring": 0.0}
    elif tag == "body 10 kg heavier":
        mission.BODY_EXTRA_KG = 10.0
    old = pack.TAKEOFF_S, pack.LANDING_S
    pack.TAKEOFF_S, pack.LANDING_S = hover
    v = float(_robust(D, s, list(cases.values()))[0])
    pack.TAKEOFF_S, pack.LANDING_S = old
    mission.BODY_EXTRA_KG, mission.PILOT_KG = 0.0, pilot
    return lay, tag, v


TAGS = ("base", "pilot 80 kg", "body 10 kg heavier", "retire at 90%, harsh wear", "retire at 80%",
        "retire at 80%, harsh wear", "half the hover time",
        "no heat loss to air",
        "hot-spot fault fixed (70 C limit)", "module-grade wiring (6.8 mohm)", "best-case wiring (0.5 mohm)")


def _dfn(lay):
    """Fly the winner's new-battery mission in the DFN at 45 degC and compare with the circuit model."""
    r = next(r for r in json.loads((OUT / "sizing.json").read_text())
             if r["layout"] == lay and r["gross"] == 280 and r["airframe"] == "nominal")
    if "cells" not in r or not r["cases"]["new"][0]:
        return lay, {}
    tot = r["cases"]["new"][0] * 60 / pack.CELLS[REF[0]]["q"]  # the DFN exists only for the P45B: same W per cell, flight shortened to its capacity
    t = np.arange(0, tot + pack.GOAROUND_S, 0.5)
    P = np.where((t > pack.TAKEOFF_S) & (t < tot - pack.LANDING_S), r["loiter"], r["hover"]) / r["cells"]
    a, b = cell.ECM().replay(t, np.full(len(t), 45.0), P=P), cell.dfn_replay(t, 45.0, P=P)
    n = len(b["V"])
    return lay, dict(completed=float(b["frac"]), rms_mV=float(1e3 * np.sqrt(np.mean((a["V"][:n] - b["V"]) ** 2))),
                     vmin_ecm=float(np.nanmin(a["V"])), vmin_dfn=float(b["V"].min()), ce_min=b["ce_min"])


def stress(gross=280, worlds=96, name=REF[0], retire=REF[1], wear="measured", choice="agreed design"):
    t0 = time.perf_counter()
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as ex:
        w = [ex.submit(_uncertain, (range(i, min(i + 8, worlds)), gross, name, retire, wear, CHOICES[choice])) for i in range(0, worlds, 8)]
        w = [x for j in w for x in j.result()]
    M = np.array([[x["minutes"][lay] for lay in mission.LAYOUTS] for x in w])
    names = list(mission.LAYOUTS)
    summary = dict(worlds=worlds, gross=gross, cell=name, retire=retire, wear=wear, choice=choice,
                   win_share={n: float((M.argmax(1) == i)[M.max(1) > 0].sum() / worlds) for i, n in enumerate(names)},
                   minutes={n: dict(zip(("p10", "p50", "p90"), np.percentile(M[:, i], (10, 50, 90)))) for i, n in enumerate(names)},
                   cannot_fly={n: float((M[:, i] == 0).mean()) for i, n in enumerate(names)})
    # what drives the outcome: rank correlation of each uncertain parameter with minutes
    rank = lambda x: np.argsort(np.argsort(x)).astype(float)
    drivers = {n: sorted(((k, float(np.corrcoef(rank([x["s"][k] for x in w]), rank(M[:, i]))[0, 1])) for k in w[0]["s"]),
                         key=lambda z: -abs(z[1]))[:4] for i, n in enumerate(names)}
    tag = f"_{name}_{retire}" + ("_harsh" if wear == "harsh" else "") + ("" if choice == "agreed design" else "_" + choice.replace(",", "").replace(" ", "_"))
    save(f"stress_{gross}{tag}.json", dict(summary=summary, drivers=drivers, worlds=w))
    print(f"{time.perf_counter()-t0:.0f} s", json.dumps(summary, default=float))
    for n in names:
        print(n, "drivers", [(k, round(c, 2)) for k, c in drivers[n]])


def finalists():
    """One-at-a-time sensitivities and a DFN cross-check of the nominal 280 kg winners."""
    with ProcessPoolExecutor(WORKERS) as ex:
        dfn = [ex.submit(_dfn, lay) for lay in mission.LAYOUTS]
        sens = list(ex.map(_sensitivity, [(lay, tag) for lay in mission.LAYOUTS for tag in TAGS]))
        dfn = dict(j.result() for j in dfn)
    save("finalists.json", dict(sensitivity=sens, dfn=dfn))
    for tag in TAGS:
        print(f"{tag:42s}", {lay: round(v, 1) for lay, t, v in sens if t == tag})
    for k, v in dfn.items():
        print("DFN", k, {a: round(float(b), 3) for a, b in v.items()})


if __name__ == "__main__":
    {"fetch": cell.fetch, "validate": validate, "anchors": anchors, "size": size, "stress": stress, "finalists": finalists,
     "cellmap": cellmap, "newcell": newcell, "options": options, "choices": choices, "budget": budget, "protect": protect, "loads": loads, "wear": wear, "wear_fetch": ageing.fetch,
     "loading_fit": loading_fit, "loading_test": loading_test}[sys.argv[1]](*(int(a) if a.isdigit() else a for a in sys.argv[2:]))
