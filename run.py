"""python run.py fetch | validate | anchors | map | crosscheck | chart     (results go to results/)"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import cell
import mission
import pack

OUT = Path(__file__).parent / "results"
GATES = dict(rmse_mV=50.0, vmin_err_mV=100.0, energy_err_pct=3.0, temp_rmse_C=3.0, hot_under_C=3.0)
EVTOL = ("025degC_eVTOL", "040degC_eVTOL", "060degC_eVTOL")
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
    with ProcessPoolExecutor(4) as ex:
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
    rows = []
    for s, sn in enumerate(mission.SCENARIOS):
        bf = mission.powers("winged", s, 255, 8 * np.pi * 0.455**2, span=4.14, wing_area=2 * 4.14 * 0.6)
        i = int(np.argmin(abs(bf["v"] - 130 / 3.6)))
        hx = mission.powers("winged", s, 258, 8 * np.pi * 0.455**2, span=4.14, wing_area=2 * 4.14 * 0.6)
        j = int(np.argmin(abs(hx["v"] - 101 / 3.6)))
        vo = mission.powers("helicopter", s, 520, np.pi * 3.5**2)
        rows.append(dict(
            scenario=sn,
            blackfly_kwh=(bf["p"][i] * 64 / 130 + bf["hover"] * 0.05) / 1e3, blackfly_spec_max_kwh=0.8 * 12,
            helix_kwh=(hx["p"][j] * 32 / 101 + hx["hover"] * 0.05) / 1e3, helix_spec_kwh=0.8 * 8,
            jetson_min_if_4m2=0.8 * 60 * 0.75 * 232 / mission.powers("multicopter", s, 210, 4.0)["loiter"] * 60,
            jetson_spec_min=20,
            volta_min=0.8 * 22e3 / vo["loiter"] * 60, volta_spec_min=40, volta_hover_kw=vo["hover"] / 1e3))
    save("anchors.json", rows)
    for r in rows:
        print({k: round(v, 1) if not isinstance(v, str) else v for k, v in r.items()})


def flight_map():
    t0 = time.perf_counter()
    D = mission.designs(range(140, 341, 20))
    col = lambda k: np.array([d[k] for d in D])
    sc = col("scenario")
    frac = np.array([pack.CELL_FRACTION[s] for s in sc])
    rw = np.array([pack.R_WIRING[s] for s in sc])
    ph = pack.cell_power(col("hover"), col("battery_kg"), frac)
    pl = pack.cell_power(col("loiter"), col("battery_kg"), frac)
    pc = pack.cell_power(col("cruise"), col("battery_kg"), frac)
    keep = ph < 165  # above ~2.4 kW/kg cell even takeoff is impossible for this cell
    res = {}
    with ProcessPoolExecutor(4) as ex:
        jobs = {(c, m): ex.submit(pack.longest, ph[keep], p[keep], rw[keep], c)
                for c in pack.COOLING for m, p in (("range", pc), ("airtime", pl), ("hover", ph))}
        for key, job in jobs.items():
            tot, why = np.zeros(len(D)), np.full(len(D), "power", dtype="<U8")
            tot[keep], why[keep] = job.result()
            res[key] = tot, why
    for i, d in enumerate(D):
        d |= dict(w_per_kg_cell_hover=ph[i] / cell.MASS_KG)
        for (c, m), (tot, why) in res.items():
            d[f"{m}_{c}_min"], d[f"{m}_{c}_limit"] = tot[i] / 60, str(why[i])
            if m == "range":
                d[f"range_{c}_km"] = max(0.0, tot[i] - pack.TAKEOFF_S - pack.LANDING_S) * d["v_cruise"] / 1e3
        hov = pack.TAKEOFF_S + pack.LANDING_S
        for T in (15, 20, 30):  # cell Wh/kg needed for T minutes airborne, 20% energy reserve
            for m, p in (("hover", d["hover"]), ("airtime", d["loiter"])):
                e = (d["hover"] * hov + p * (T * 60 - hov)) / 3600
                d[f"need_{m}_{T}"] = e / (1 - pack.LIMITS["soc_reserve"]) / (d["battery_kg"] * frac[i])
    save("map.json", D)
    print(f"{len(D)} designs, {time.perf_counter()-t0:.0f} s")
    summary = []
    for lay in mission.LAYOUTS:
        for s in mission.SCENARIOS:
            for cap in (180, 220, 260, 340):
                S = [d for d in D if d["layout"] == lay and d["scenario"] == s and d["gross"] <= cap]
                if not S:
                    continue
                row = dict(layout=lay, scenario=s, cap=cap)
                for m, key in (("hover", "hover_module_min"), ("airtime", "airtime_module_min"), ("range", "range_module_km")):
                    b = max(S, key=lambda d: d[key])
                    row[m] = dict(value=b[key], nocool=max(d[key.replace("module", "none")] for d in S),
                                  limit=b[f"{m}_module_limit"], gross=b["gross"], area=b["area"], span=b["span"],
                                  battery=b["battery_kg"], hover_w_per_kg=b["w_per_kg_cell_hover"])
                row["need"] = {f"{m}_{T}": min(d[f"need_{m}_{T}"] for d in S) for m in ("hover", "airtime") for T in (15, 20, 30)}
                summary.append(row)
    save("map_summary.json", summary)
    for r in summary:
        f = lambda m: (f"{m} {r[m]['value']:.1f} (nocool {r[m]['nocool']:.1f}, {r[m]['limit']}, {r[m]['gross']} kg,"
                       f" A{r[m]['area']} b{r[m]['span']}, batt {r[m]['battery']:.0f}, {r[m]['hover_w_per_kg']:.0f} W/kg)")
        print(r["layout"], r["scenario"], f"<= {r['cap']} kg |", f("hover"), "|", f("airtime"), "|", f("range"))


def _best(layout, cap, key="airtime_module_min"):
    D = json.loads((OUT / "map.json").read_text())
    return max((d for d in D if d["layout"] == layout and d["scenario"] == "nominal" and d["gross"] <= cap),
               key=lambda d: d[key])


def _check(job):
    name, arg = job
    rw = pack.R_WIRING["nominal"]
    if name == "brief":  # 110 kg + 30 kg pack at 26.8 kW, as in the original brief
        p = np.array([pack.cell_power(26.82e3, 30, 0.75)])
        out = {}
        for tmax in (60.0, 70.0, 999.0):
            for c in pack.COOLING:
                t, why = pack.longest(p, p, rw, c, limits=pack.LIMITS | {"t_max": tmax})
                out[f"limit {tmax:.0f}C cooling {c}"] = [round(float(t[0]) / 60, 1), str(why[0])]
        return name, out
    d = _best(*arg)
    ph, pl = (np.array([pack.cell_power(d[k], d["battery_kg"], 0.75)]) for k in ("hover", "loiter"))
    if name == "settings":
        out = {}
        for tag, kw in {"base": {}, "dt=1s": dict(dt=1.0), "surface limit 70C": dict(limits=pack.LIMITS | {"t_max": 70.0}),
                        "start 35C": dict(t0=35.0), "aged: +50% R, -20% Ah": dict(aged=(1.5, 0.8))}.items():
            t, why = pack.longest(ph, pl, rw, "module", **kw)
            out[tag] = [round(float(t[0]) / 60, 1), str(why[0])]
        return f"{name} {arg}", out
    # same mission in ECM and DFN at a fixed warm temperature
    T, tot = 45.0, d["airtime_module_min"] * 60
    t = np.arange(0, tot + pack.GOAROUND_S, 0.5)
    P = np.where((t > pack.TAKEOFF_S) & (t < tot - pack.LANDING_S), pl[0], ph[0]) * (1 + 0.0)
    a, b = cell.ECM().replay(t, np.full(len(t), T), P=P), cell.dfn_replay(t, T, P=P)
    n = len(b["V"])
    return f"{name} {arg}", dict(w_hover=ph[0], w_loiter=pl[0], minutes=tot / 60, dfn_completed=b["frac"], ce_min=b["ce_min"],
                                rms_mV=1e3 * np.sqrt(np.mean((a["V"][:n] - b["V"]) ** 2)),
                                vmin_ecm=a["V"].min(), vmin_dfn=b["V"].min())


def crosscheck():
    jobs = [("brief", None), ("settings", ("multicopter", 220)), ("settings", ("winged", 260)),
            ("dfn", ("multicopter", 220)), ("dfn", ("winged", 260)), ("dfn", ("winged", 340)), ("dfn", ("multicopter", 340))]
    with ProcessPoolExecutor(4) as ex:
        res = dict(ex.map(_check, jobs))
    save("crosscheck.json", res)
    for k, v in res.items():
        print(k, {a: (round(float(b), 3) if not isinstance(b, list) else b) for a, b in v.items()})


def chart():
    """Best airborne time per layout at each takeoff weight (nominal scenario) -> results/flight_map.html"""
    D = [d for d in json.loads((OUT / "map.json").read_text()) if d["scenario"] == "nominal"]
    series = {}
    for lay in mission.LAYOUTS:
        for g in sorted({d["gross"] for d in D}):
            S = [d for d in D if d["layout"] == lay and d["gross"] == g]
            b = max(S, key=lambda d: d["airtime_module_min"]) if S else None
            ok = b and b["airtime_module_min"] > 0
            series.setdefault(lay, []).append(
                dict(g=g, y=round(b["airtime_module_min"], 1), lim=b["airtime_module_limit"], batt=round(b["battery_kg"]))
                if ok else dict(g=g, y=0, lim="cannot fly", batt=round(b["battery_kg"]) if b else 0))
    html = (Path(__file__).parent / "chart_template.html").read_text(encoding="utf-8")
    (OUT / "flight_map.html").write_text(html.replace("/*DATA*/", json.dumps(series)), encoding="utf-8")


if __name__ == "__main__":
    {"fetch": cell.fetch, "validate": validate, "anchors": anchors, "map": flight_map, "crosscheck": crosscheck, "chart": chart}[sys.argv[1]]()
