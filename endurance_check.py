"""Independent checks and reserved deterministic replays of a fixed SA88 endurance design.

The voltage calculation integrates continuous RC and heat equations from the cell table.
It does not use pack._Batch, cell.ECM.step or the duration search. It shares their
calibration data, which cannot validate the underlying chemistry or hardware.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import subprocess
import yaml
from dataclasses import replace
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import RegularGridInterpolator

import cell
import mission as m
import endurance as e
from endurance import a, am, ps, pack, Layout, OUT

FILES = {"first": "endurance_first.json", "retest": "endurance_retest.json",
         "retained": "endurance_retained.json", "local": "endurance_local.json"}


def record(source, key):
    return json.loads((OUT / FILES[source]).read_text())["trials"][key]


def independent_fork(x, loads, row, plan, *, name="pack out", extra_w=0., rtol=1e-7):
    """Reconstruct direct load powers and integrate one fault fork for continuous discharge."""
    i = ps.NAMES.index(name)
    assert name in ("pack out", "motor out")
    n = x.packs*x.series
    live = n - (x.series if name == "pack out" else 0)
    h, lo, div = loads["hot_W"]
    fh, fd = (h, div) if name == "pack out" else loads["fault_W"]
    aux = 500. + extra_w
    segments = [
        ("takeoff", 75., (h+aux)/n), ("loiter_hold", plan-180.+180., (lo+aux)/n),
        ("detect", 15., (fh+aux)/live), ("divert", 180., (fd+aux)/live),
        ("landing", 105., (1.1*fh+aux)/live),
    ]
    # Independent interpolation of the source table. Hysteresis is fixed on
    # the discharge branch because all loads are strictly positive.
    table = cell.ECM()
    base = pack.CELLS["SA88"]
    fields = table.tab.copy()
    fields[:, :, :2] += np.interp(table.soc, pack.SOC_DV, base["dv"])[None, :, None]
    lookup = RegularGridInterpolator((table.T, table.soc), fields, method="linear")
    th = cell.fitted_heat().th
    cap = (th["C_cell"] * base["heat"] + row["c_extra"][i])/3
    ua = row["amb"][i] * th["G_amb"]
    wire = row["r_ext"][i]
    q = cell.CAPACITY_AH*row["q"][i]*3600
    levels = np.array([1., pack.SPREAD["q"]])*q
    state = np.array([1., 1., 0., 0., 0., 0., 25., 25., 25.])
    totals = {}
    for label, seconds, watts in segments:
        scale = row["r_takeoff" if label=="takeoff" else "r"][i] * np.array([1.,pack.SPREAD["r"]])

        def rhs(t, y, obs=False):
            temp = y[6:]
            mid = temp.mean()
            coords = np.column_stack([np.full(2, np.clip(mid, table.T[0], table.T[-1])),
                                      np.clip(y[:2], table.soc[0], table.soc[-1])])
            ch, dis, r0, r1, c1, r2, c2, _, dudt = lookup(coords).T
            open_v = dis - y[2:4] - y[4:6]
            resistance = r0[0]*scale[0] + wire
            disc = open_v[0]**2 - 4*resistance*watts
            if disc < 0:
                raise ArithmeticError("Electrical demand exceeds instantaneous source power")
            # Stable form of the physical high-voltage root.
            after_wire = .5*(open_v[0]+np.sqrt(disc))
            amps = watts/after_wire
            weak = open_v[1] - amps*r0[1]*scale[1]
            if obs:
                return [after_wire*x.series, weak, amps, temp.max(), y[1]]
            heat = amps*(.5*(ch[1]+dis[1])-weak-(mid+cell.KELVIN)*dudt[1])
            loss = np.array([temp[1]-temp[0], temp[0]+temp[2]-2*temp[1], temp[1]-temp[2]]) * th["G_ax"]
            loss[0] += amps**2*th["R_joint"]*base["copper"]
            dtemp = (heat/3 + loss + ua*(35.-temp))/cap
            return np.concatenate([-amps/levels, (amps*r1*scale-y[2:4])/(r1*c1),
                                   (amps*r2*scale-y[4:6])/(r2*c2), dtemp])

        integ = solve_ivp(rhs, (0.,seconds), state, rtol=rtol, atol=rtol*.01, max_step=5.)
        if not integ.success or abs(integ.t[-1]-seconds) > 1.e-6:
            raise ArithmeticError(integ.message)
        state = integ.y[:, -1]
        values = np.asarray([rhs(t,v,True) for t,v in zip(integ.t,integ.y.T)])
        if not np.isfinite(values).all():
            raise ArithmeticError("Invalid numerical trajectory")
        bus, weak, amps, temp, soc = values.T
        np.testing.assert_allclose(bus*amps/x.series, watts, rtol=1e-13)
        totals[label] = dict(seconds=seconds, cell_W=watts, bus_min_V=min(bus), end_V=bus[-1],
                             weak_min_V=min(weak), max_A=max(amps), peak_C=max(temp),
                             weak_soc=soc[-1], steps=len(values)-1)
    margin = dict(after_wire_V=min(s["bus_min_V"] for s in totals.values())-row["v_min"][i]*x.series,
                  weak_V=min(s["weak_min_V"] for s in totals.values())-2.5,
                  amps=102.-max(s["max_A"] for s in totals.values()),
                  temp_C=60.-max(s["peak_C"] for s in totals.values()),
                  soc=state[1]-.05)
    return dict(plan_s=plan, legs=totals, margins=margin, passed=bool(min(margin.values())>=0))


def sanity():
    proto = e.configure()
    for name in ("H", "centered", "optimized_high"):
        d = record("retained", name)
        x = Layout(**d["layout"])
        q = d["conditions"]["envelope"]
        q = {k: np.array(q[k]) for k in ("hot_W","mild_W","fault_W")}
        row = e.row_for(x, q, proto)
        t = d["conditions"]["envelope"]["time"]["planned_s"]
        r = independent_fork(x, q, row, t)
        print(name, t, r["margins"], flush=True)
        orig = ps.late_trace(row,t,.625)["land"]
        print("difference to 0.625 s grid",
              r["legs"]["landing"]["bus_min_V"]-orig["bus_V"]*x.series/ps.NS,
              r["legs"]["landing"]["peak_C"]-orig["hottest_C"])


def crossflow(x, hw, loads, *, n=96):
    """Force and drag budgets only. Do not extrapolate a polar to unmeasured blade stations."""
    evidence = e.tested_blade(x)
    _, _, foil = x.blade.split("/")
    foil = foil.split("|")[0]
    cd, download, profile, _ = e.ASSUMPTIONS[x.body]
    rho = ps.HOT
    wt = (1+download)*280*m.G
    nu = 1.9e-5
    radius = a.D/2
    y = .25 + .75*(np.arange(n)+.5)/n
    psi = np.sin((np.arange(2*n)+.5)*np.pi/n)[:, None]
    chord = evidence["points"]["isolated"]["chord_m"]*(1+evidence.get("taper",0.)*(.625-y))
    nominal = .5*rho*3*chord*radius*.75/n/(2*n)
    out = []
    for j, v in enumerate([19.,30.],1):
        D = .5*rho*v**2*cd
        T = np.hypot(wt,D)
        inplane = v*wt/T
        slope = v*D/T
        omega = loads["rpm"][0][j]*np.pi/30/x.ratio
        two = omega*radius*y + inplane*psi
        wa = am.inflow(T*loads["wake"][0][j]/(2*rho*a.AREA),v) + slope
        phi = np.arctan2(wa,two)
        W = np.hypot(wa,two)
        alpha = evidence["pitch75"]+evidence["twist"]*(.75-y)-np.degrees(phi)
        re = rho*W*chord/nu
        force = nominal*W**2
        power = force*W
        u = omega*radius
        f = u/(x.tip*np.sqrt(ps.COOL/rho))
        eq_loading = x.loading/f**2
        profile_budget = T/e.N*u*profile*m._drag(eq_loading)/m._drag(.09)/(8*eq_loading)*(1+4.65*(v/u)**2)
        for state in ("clean", "tripped"):
            cl, section, good = a.polar_at(a.sections(foil,state), re, alpha)
            good &= two>0.
            thrust = np.sum((force*(cl*np.cos(phi)-section*np.sin(phi)))[good])
            work = np.sum((power*section)[good])
            out.append(dict(state=state, speed_m_s=v, rpm=omega*30/np.pi, fraction=good.mean(),
                            cubic_fraction=power[good].sum()/power.sum(), covered_N=thrust, required_N=T/e.N,
                            mean_missing_normal=(T/e.N-thrust)/force[~good].sum() if not good.all() else None,
                            covered_profile_W=work, budget_profile_W=profile_budget,
                            profile_margin_W=profile_budget-work, reverse_area_fraction=float(np.mean(two<=0)),
                            missing_mean_drag_allowance=(profile_budget-work)/power[~good].sum() if not good.all() else None))
    return out


def dense_check(row, x, planned_s, dt=.625):
    """Test every permitted takeoff/cruise branch on this grid, beyond the reported 5 s plan."""
    cases = ps.bat.check_25min(row,ps.NAMES,ps.HOLD,dt=dt,planned_s=planned_s+5)
    fail = [r["first_failure_start_s"]+pack.LANDING_S-ps.HOLD for r in cases.values() if r["failed"]]
    limit = min(fail) if fail else None
    verified = min(planned_s, 5*np.floor((limit-dt)/5)) if fail else planned_s
    return dict(by_case=cases, step_s=dt, first_rejected_s=limit, verified_s=verified,
                through_s=planned_s+5, endings=sum(c["endings"] for c in cases.values()))


def compare_corners(evaluated, tag):
    base = evaluated[tag]
    fields = list(base["conditions"])
    return {key: {w: e.compare(base,d,(w,)) for w in fields} |
                {"joint_all":e.compare(base,d,fields)} for key,d in evaluated.items() if key!=tag}


def referee(lock, *, consume=False):
    """Use the native referee for quota, completeness and identity only. No Rust physics is counted."""
    sys.path.insert(0,str(Path.home()/".t3/projects/simulators/crates/sim-py/python"))
    import sim_py
    policy = dict(policy_id="SA88-fixed-gear", comparison_observables=[
        dict(name="seconds", window=None, aggregation="final",failure_exclusion="never_exclude_failures")],
        invariants=[dict(kind="finite_state"),dict(kind="bounds_check",observable="seconds",min=180.,max=10800.)],
        refinement=dict(enabled=True, method="tolerance_tighten",target_observable="seconds",
                        rel_tolerance=.02,abs_tolerance=10.),
        reproducibility=dict(check_pinned_bitwise=False,check_thread_invariant=False,thread_counts=[1,2]),
        confirmation_seed_namespace="SA88-interleaved-1",
        budgets=dict(max_ram_mb=2048,max_steps=1000000,max_wall_ms=7200000))
    result = dict(fingerprint=sim_py.verifier_fingerprint(policy), policy=policy)
    if consume:
        item = sim_py.referee_consume_confirmation_budget(
            str(OUT/"referee_budget.db"), lock["campaign"],lock["finalist"],"SA88-interleaved-1",
            query_cost=1,max_confirmation_queries=1)
        result["receipt"] = item
        if item["exhausted"] or item["confirmation_budget_used"] != 1:
            raise RuntimeError("The reserved comparison has already been opened")
    return result


def completion_check(records):
    import sim_py
    cases = []
    for name, obj in records.items():
        items = obj["conditions"].values()
        total = len(items)*6
        durations = [t for q in items for t in q["time"]["cases_s"].values()]
        assert len(durations)==total and np.isfinite(durations).all()
        cases.append(dict(candidate_id=name, total_trials=total, completed_trials=total,
                          failed_trials=0, timeout_or_budget_trials=0, mean_objective=float(np.mean(durations))))
    # The ID here denotes the pre-selected subject of the numerical completeness check.
    result = sim_py.referee_selective_failure(cases, ["candidate"])
    assert result["passed"]
    return dict(records=cases, result=result)


MANIFEST = OUT/"FREEZE-endurance.json"
DOMAIN = OUT/"endurance_pack.yaml"
FIRST = OUT/"endurance_paired.json"
FINAL = OUT/"endurance_verified.json"
LOCKED_ARTIFACTS = [OUT/name for name in ("endurance_retained.json", "endurance_finalists.json",
                     "endurance_shapes.json","aero_polars.json","aircraft.json","sa88_batlib.json")] + [cell.DATA/"p45b_ecm.csv"]


def hashes():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in LOCKED_ARTIFACTS}


def read_inputs():
    fz = json.loads(MANIFEST.read_text())
    if fz["inputs"] != hashes() or hashlib.sha256(DOMAIN.read_bytes()).hexdigest()!=fz["pack_sha256"]:
        raise ValueError("Numerical data or study protocol differ from the frozen inputs")
    return yaml.safe_load(DOMAIN.read_text())["paired_protocol"]


def validate():
    helper = Path.home()/".agents/skills/sim-agent/scripts/sim_agent_skill.py"
    # The project interpreter supplies the flight solver, the workstation interpreter supplies sim-agent.
    check = subprocess.run(["python",str(helper),"validate","--pack",str(DOMAIN),"--freeze",str(MANIFEST)],
                           capture_output=True, text=True)
    if check.returncode or not json.loads(check.stdout)["valid"]:
        raise ValueError(check.stdout+check.stderr)
    return read_inputs()


def freeze():
    if MANIFEST.exists():
        raise FileExistsError("The paired comparison is already frozen")
    cli = Path.home()/".agents/skills/sim-agent/scripts/sim_agent_skill.py"
    subprocess.run(["python",str(cli),"freeze","--pack",str(DOMAIN),"--adapter","endurance_check:build_experiment",
                    "--engine","simple","--seeds","104","--alpha","0.10","--budget-hours","2.0",
                    "--pass-criterion","Hard conditions, all matched, improvement greater than .02 times reference after 10 s, no regressions under fixed stresses. No physical promotion.",
                    "--falsify-criterion","Missing hard case, adverse or nominal time miss, regression or unreliable result blocks promotion. Test 17 percent separately.",
                    "--out",str(MANIFEST)],check=True)
    fz = json.loads(MANIFEST.read_text())
    fz.update(inputs=hashes(), evaluator="Deterministic external paired replay with SciPy and NumPy. No binomial sampler or post-closure population inference.",
              **e.EVIDENCE)
    ps.save(MANIFEST,fz)
    print("Validated",validate()["campaign"])


def study_layouts(lock):
    trial = json.loads((OUT/lock["source"]).read_text())["trials"]
    profiles = {"H":"H","centered":"centered","candidate":lock["finalist"],"low_loss":lock["alternative_map_only"]}
    chosen = {k:Layout(**trial[v]["layout"]) for k,v in profiles.items()}
    standard = chosen["candidate"]
    assert replace(standard, cu=5., fe=.40, friction=.02) == chosen["low_loss"]
    assert standard == replace(e.final_options()["extra"],cross="debit")
    assert chosen["H"]==e.ORIGINAL and chosen["centered"]==e.PRIOR
    return chosen


def stress_row(x, q, proto, w):
    args = {"joint":dict(resistance=1.10,extra_V=.027,aux=550.), "bus315":dict(bus=315.)}
    return e.row_for(x, q, proto, **args.get(w,{}))


def build_experiment(pack_spec, seed):
    """External deterministic adapter for a fixed, enumerated paired comparison.

    No replicate probabilities are inferred from re-evaluating these same points.
    """
    if seed != 104:
        raise ValueError("One reserved comparison only")
    proto = e.configure()
    designs = study_layouts(pack_spec)
    experiments, runs = {}, []
    for name, x in designs.items():
        t = e.trial(x, legacy=name in e.PREVIOUS, levels=("nominal","envelope","interleaved"))
        for w in pack_spec["regimes"]:
            q = t["conditions"].setdefault(w,dict(t["conditions"]["interleaved"]))
            row = stress_row(x,q,proto,w)
            q["actual_floor_V"] = row["v_min"][0]*x.series
            q["aux_W"] = 550. if w=="joint" else 500.
            q["actual_bus_W"] = q["bus_W"]+q["aux_W"]-500.
            # Matched H caps are held fixed at the original, published 500 W duty.
            q["actual_duty_kWh"] = q["normal_kWh"]+(q["aux_W"]-500.)*1680/3.6e6
            runs.append((name,w,row))
        experiments[name] = t
        print("hardware prepared", name, flush=True)
    return experiments, runs, designs


def paired():
    if FIRST.exists():
        raise FileExistsError(FIRST)
    start=time.perf_counter()
    lock=validate()
    ref=referee(lock,consume=True)
    evaluated, runs, designs=build_experiment(lock,104)
    measured=ps.score_rows(runs,dt=.625,mark=5.)
    for name, w, row in runs:
        q=evaluated[name]["conditions"][w]
        q["time"]=measured[name][w]
        q["time"]["floor_after_wire_V"]=q["actual_floor_V"]
        q["time"]["case_min_s"]=min(q["time"]["cases_s"].values())
        assert q["time"]["case_min_s"]==q["time"]["planned_s"]>0
    comparisons={name:compare_corners(evaluated,name) for name in e.PREVIOUS}
    close=completion_check(evaluated)
    result=dict(**e.EVIDENCE,designs=1,reference_designs=2,additional_loss_assumptions=1,dt_s=.625,mark_s=5.,
                note="Uncounted native physics. The native helper records the quota and checks completeness only.",
                referee=ref,completeness=close,conditions=lock["regimes"],comparisons=comparisons,
                trials=evaluated,seconds=time.perf_counter()-start)
    ps.save(FIRST,result)
    print("Paired batch seconds",round(result["seconds"],1))
    for key, d in evaluated.items():
        print(key, [q["time"]["planned_s"] for q in d["conditions"].values()],
              [q["defects"] for q in d["conditions"].values()], flush=True)


def fixed_hover(x, hw, n):
    """Refine the chosen pitch without optimizing it again."""
    b=e.tested_blade(x)
    name=x.blade.split("/")[-1].split("|")[0]
    limit = []
    for state in ("clean","tripped"):
        u,v=.90,1.25
        for _ in range(22):
            mid=(u+v)/2
            p=a.blade_station(name,state,b["twist"],b["pitch75"],mid,n=n,external=b["axial_m_s"],
                              tip=x.tip,loading=x.loading,download=e.ASSUMPTIONS[x.body][1],taper=b["taper"])
            if p["thrust_N"][0]<b["target_N"]:
                u=mid
            else:
                v=mid
        valid=bool(p["valid"][0] and abs(p["thrust_N"][0]-b["target_N"])<=.02)
        np.testing.assert_allclose(p["shaft_W"],p["axial_W"]+p["swirl_W"]+p["profile_W"],atol=.006)
        obs={k:float(p[k][0]) for k in ("rpm","thrust_N","shaft_W","profile_W","Re_min","Re_max")}
        detail={j:float(p[j][0]) for j in ("first_invalid_r","last_invalid_r","invalid_force_N",
                "invalid_work_W","unmodeled_fraction","outside_polar_fraction","max_residual","alpha_min","alpha_max")}
        limit.append(dict(state=state,valid=valid,**obs,**detail,
                          installed=e.translate_hover(x,hw,obs) if valid else None))
        print("hover",n,state,valid,detail["unmodeled_fraction"], detail["first_invalid_r"],
              detail["last_invalid_r"],detail["max_residual"],flush=True)
    return limit


def refine_design():
    """Numerical challenges on the locked geometry. Keep all their results, including misses."""
    start=time.perf_counter()
    lock=validate()
    e.configure()
    layouts=study_layouts(lock)
    original=layouts["candidate"]
    report=dict(**e.EVIDENCE,hover={},forward={})
    for n in [96,192,384]:
        report["hover"][str(n)]=fixed_hover(original,e.cost(original),n)
    for w in e.MEASURES:
        report["forward"][w]={}
        for n in [80,160,240,320]:
            points=e.cross_trim(original,w,n=n)
            row={"min_residual_N":points["min_residual_N"],"points":points["points"],
                 "feasible":points["valid"],"estimates":{}}
            for tag in ["candidate","low_loss"]:
                x=layouts[tag]
                r=e.loads(x,e.cost(x),w,sections=n)
                row["estimates"][tag]={k:r[k] for k in ("hot_W","mild_W","fault_W","bus_W","normal_kWh",
                                                         "strict_pct","energy_cut_pct","pass_17")}
                row["estimates"][tag]["headroom_W"]=a.CAP-r["bus_W"]
            report["forward"][w][str(n)]=row
            print(w,n,row["feasible"],*[round(q["headroom_W"][1],3) for q in row["estimates"].values()],flush=True)
    report["wall_s"]=time.perf_counter()-start
    ps.save(OUT/"endurance_resolution.json",report)


def actual_gates(paired):
    """Apply the fixed 500 W reference to the actual accessory loads, including 550 W.

    Keep paired inputs unmodified. Its bus_W, normal_kWh and pass_17 are
    common-500-W comparisons. The actual_* channels carry the case loads.
    """
    out={}
    for key,d in paired["trials"].items():
        out[key]={}
        for w,q in d["conditions"].items():
            actual=np.asarray(q["actual_bus_W"])
            np.testing.assert_allclose(actual,np.r_[q["hot_W"],q["fault_W"]]+q["aux_W"])
            energy=(np.dot(q["hot_W"],ps.LOADS)+q["aux_W"]*(1500.+ps.HOLD))/3.6e6
            np.testing.assert_allclose(energy,q["actual_duty_kWh"])
            phase=100.*(1.-actual/a.BASE["bus_W"])
            energy_cut=100.*(1.-energy/a.BASE["normal_kWh"])
            passed=bool(min(phase)>=17. and energy_cut>=17.)
            if q["aux_W"]==500.:
                assert q["pass_17"]==passed
            out[key][w]=dict(aux_W=q["aux_W"], bus_W=actual, duty_kWh=energy,
                             strict_pct=min(phase), energy_cut_pct=energy_cut,
                             margin_W=a.CAP-actual, pass_17=passed)
    return out


def audit_paths():
    """Check the entire start grid and independently integrate the binding late branch."""
    start=time.perf_counter()
    lock=validate()
    paired_output=json.loads(FIRST.read_text())
    proto=e.configure()
    proof={}
    for key in ("candidate","H","centered","low_loss"):
        trial=paired_output["trials"][key]
        x=Layout(**trial["layout"])
        proof[key]={}
        for w, data in trial["conditions"].items():
            q={k:np.array(data[k]) for k in ("hot_W","mild_W","fault_W")}
            row=stress_row(x,q,proto,w)
            planned=data["time"]["planned_s"]
            if data["time"]["limiting_case"]!="pack out":
                raise ArithmeticError("Recheck the newly binding condition independently")
            dense=dense_check(row,x,planned)
            proved=dense["verified_s"]
            independent=independent_fork(x,q,row,proved,extra_w=data["aux_W"]-500.)
            # An independent integration can move the last clean five-second mark.
            # Preserve the rejected endpoint and flag it instead of hiding the miss.
            fallback=None
            if not independent["passed"]:
                fallback=independent_fork(x,q,row,proved-5,extra_w=data["aux_W"]-500.)
            accepted = proved if independent["passed"] else (proved-5 if fallback and fallback["passed"] else 0.)
            proof[key][w]=dict(dense=dense, late=independent, lower_mark=fallback, checked_s=accepted)
            print(key,w,planned,accepted,"next",dense["first_rejected_s"],
                  "margin %.3f V" % independent["margins"]["after_wire_V"],flush=True)
    base=proof["H"]
    summary={}
    for key in ("candidate","low_loss"):
        summary[key]={}
        for w in lock["regimes"]:
            q=proof[key][w]
            b=base[w]
            gain=q["checked_s"]-b["checked_s"]
            summary[key][w]=dict(gain_s=gain, margin_after_grid_and_threshold_s=gain-10.-.02*b["checked_s"],
                                all_cases_noninferior=min(paired_output["comparisons"]["H"][key][w]["case_gains"].values())>=10.,
                                bracketed=q["dense"]["first_rejected_s"] is not None)
    ps.save(FINAL,dict(**e.EVIDENCE, paths=proof,vs_H=summary,seconds=time.perf_counter()-start,
                       actual_power_gate=actual_gates(paired_output)))


def demand_sweep():
    proto=e.configure()
    runs=[]
    table=json.loads(FIRST.read_text())["trials"]
    offsets=[0,5,10,20,25,40,50,75,100,125,150,175,200,225,250,300,350,400,500,600,700,800,1000,1200,1500,1800,2000]
    for k in ("candidate","low_loss"):
        x=Layout(**table[k]["layout"])
        q={j:np.asarray(table[k]["conditions"]["envelope"][j]) for j in ("hot_W","mild_W","fault_W")}
        for v in offsets:
            runs.append((k,str(v),e.row_for(x,q,proto,aux=500.+v)))
    before=time.perf_counter()
    out=ps.score_rows(runs,dt=1.25,mark=5.)
    for key, cells in out.items():
        for row in cells.values():
            row["floor_after_wire_V"]=table[key]["conditions"]["envelope"]["actual_floor_V"]
    ps.save(OUT/"endurance_headroom.json",dict(**e.EVIDENCE,sweep=out,seconds=time.perf_counter()-before))
    for k,v in out.items():
        print(k,[(w,v[str(w)]["planned_s"]) for w in offsets])


def root_diagnostic():
    """Separate angular coverage, Reynolds iteration and force failures at fixed RPM.

    Use each saved speed unchanged. For additional radii use the closest grid
    (384 annuli). This is a numerical diagnosis, with no new fitted coefficients.
    """
    resolution = json.loads((OUT/"endurance_resolution.json").read_text())
    e.configure()
    x = study_layouts(validate())["candidate"]
    b = e.tested_blade(x)
    cases = []
    for n in (96, 192, 384, 768, 1152, 1536):
        for ref in resolution["hover"][str(min(n, 384))]:
            rate = ref["rpm"] * np.pi / 30 * a.D / (2 * x.tip * np.sqrt(ps.COOL / ps.HOT))
            for iters in (6, 24):
                p = a.blade_station(x.blade.split("/")[-1].split("|")[0], ref["state"],
                                    b["twist"], b["pitch75"], rate, n=n, external=b["axial_m_s"],
                                    tip=x.tip, loading=x.loading, download=e.ASSUMPTIONS[x.body][1],
                                    taper=b["taper"], re_iterations=iters)
                np.testing.assert_allclose(p["shaft_W"],p["axial_W"]+p["swirl_W"]+p["profile_W"],atol=.006)
                row = {k: float(p[k][0]) for k in ("rpm","thrust_N","shaft_W","first_invalid_r",
                    "last_invalid_r","invalid_force_N","invalid_work_W","unmodeled_fraction",
                    "outside_polar_fraction","max_re_delta","unconverged_re_fraction","min_normal",
                    "max_residual","alpha_min","alpha_max","Re_min","Re_max")}
                if n <= 384 and iters == 6:
                    np.testing.assert_allclose([row["shaft_W"], row["thrust_N"]],
                                               [ref["shaft_W"], ref["thrust_N"]], atol=1.e-5)
                    assert bool(p["valid"][0]) == ref["valid"]
                cases.append(dict(n=n,state=ref["state"],iterations=iters,valid=bool(p["valid"][0]),
                                  dW=row["shaft_W"]-ref["shaft_W"],dN=row["thrust_N"]-b["target_N"],**row))
                print(n, ref["state"], iters, cases[-1]["valid"], "polar, delta, normal, W",
                      *["%.7g"%row[k] for k in ("outside_polar_fraction","max_re_delta","min_normal","shaft_W")])
    ps.save(OUT/"endurance_root.json", dict(**e.EVIDENCE, cases=cases))


def coupled_station(x, state, n, rpm):
    """Simultaneously balance axial and tangential momentum, without dividing by lift.

    Recompute Re at each station from its current two velocities. Return the
    validity mask on the actual solution, irrespective of the initial guess.
    This test uses the measured section table and the prescribed upstream flow.
    """
    b = e.tested_blade(x)
    curves = a.sections(x.blade.split("/")[-1].split("|")[0],state)
    r, dr = .25+.75*(np.arange(n)+.5)/n, .75/n
    radius = a.D/2
    u = rpm*np.pi/30 * r*radius
    chord = b["points"]["isolated"]["chord_m"] * (1 + b["taper"]*(.625-r) + b.get("curve",0.)*((.625-r)**2-.046875))
    theta = b["pitch75"] + b["twist"]*(.75-r) + b.get("bend",0.)*(.75-r)**2
    vin = b["axial_m_s"]
    loading = 3*chord/(8*np.pi*r*radius)

    def residual(va, vt, final=False):
        w = np.hypot(va, u-vt)
        sine, cosine = va/w, (u-vt)/w
        angle = theta-np.degrees(np.arctan2(va,u-vt))
        re = ps.HOT*chord*w/1.90e-5
        cl, cd, ok = a.polar_at(curves, re, angle)
        cn, ct = cl*cosine-cd*sine, cl*sine+cd*cosine
        f = np.prod([2/np.pi*np.arccos(np.exp(-1.5*distance/sine))
                     for distance in ((1-r)/r, (r-.25)/.25)],axis=0)
        axial = loading*w*w*cn - f*va*(va-vin)
        swirl = loading*w*w*ct - f*va*vt
        if not final:
            return axial, swirl
        scale = 1.5*ps.HOT*chord*radius*dr*w*w
        thrust, torque_force = scale*cn, scale*ct
        shaft = np.dot(u,torque_force)
        drag = np.dot(w,scale*cd)
        induced = np.dot(va,thrust) + np.dot(vt,torque_force)
        np.testing.assert_allclose(shaft,drag+induced,rtol=1.e-10)
        error = np.hypot(axial,swirl)
        valid = ok & (va>vin) & (vt>0) & (vt<u) & (cn>0) & (error < 1.e-7)
        return dict(state=state, n=n, rpm=rpm, valid=bool(valid.all()), invalid=int((~valid).sum()),
                    first_bad_r=float(r[~valid].min()) if not valid.all() else None, outside=int((~ok).sum()),
                    max_error_m2_s2=error.max(), min_normal=cn.min(), min_Re=re.min(), max_Re=re.max(),
                    min_alpha=angle.min(), max_alpha=angle.max(), thrust_N=sum(thrust),
                    shaft_W=shaft, profile_W=drag, axial_plus_swirl_W=induced)
    # Start in the loaded part of the measured polar. Damped Newton updates
    # solve independent two-variable equations at all radii simultaneously.
    va = np.minimum(.5*(vin+np.sqrt(vin**2+2*b["target_N"]/(ps.HOT*a.DISC))),
                    u*np.tan(np.radians(theta+4.)))
    vt = .02*u
    h = 1.e-5
    for _ in range(36):
        p, q = residual(va, vt)
        error = np.hypot(p,q)
        if error.max() < 1.e-9:
            break
        j11,j21 = [(v-k)/h for v,k in zip(residual(va+h,vt),(p,q))]
        j12,j22 = [(v-k)/h for v,k in zip(residual(va,vt+h),(p,q))]
        det = j11*j22-j12*j21
        dva, dvt = (j12*q-j22*p)/det, (j21*p-j11*q)/det
        fraction = np.where(error > 1.e-9, 1., 0.)
        for _ in range(15):
            av, tv = va+fraction*dva, vt+fraction*dvt
            permitted = (av>vin) & (tv>0) & (tv<u)
            smaller = np.hypot(*residual(np.maximum(av,vin),tv)) < error
            take = permitted & smaller
            if (take | (fraction==0.)).all():
                break
            fraction[~take] *= .5
        va, vt = np.where(take,av,va), np.where(take,tv,vt)
    return residual(va,vt,True)


def coupled_hover(*, save=True):
    """Numerical follow-up of the same installed blade, pitch, loss law and thrust."""
    from scipy.optimize import brentq
    e.configure()
    x = study_layouts(read_inputs())["candidate"]
    hw = e.cost(x)
    b = e.tested_blade(x)
    data = []
    for n in (96,192,384,768,1152,1536,3072,6144,12288,24576):
        for state in ("clean","tripped"):
            seed = b["points"][state]["rpm"]
            rpm = brentq(lambda w:coupled_station(x,state,n,w)["thrust_N"]-b["target_N"],
                         seed*.995,seed*1.005,xtol=1.e-7)
            row = coupled_station(x,state,n,rpm)
            row["installed"] = e.translate_hover(x,hw,row)
            delta = row["installed"]["rated_shaft_margin_W"]
            row["d_gear_kg_for_reference_rating"] = hw["components_kg"]["gears"] * (
                (1+max(-delta,0.)/hw["shaft_rating_W"])**.78137-1.)
            data.append(row)
            print(n,state,row["invalid"],row["outside"],"max err %.3g"%row["max_error_m2_s2"],
                  "W %.4f, rating margin %.3f, g %.2f"%(row["shaft_W"],delta,1.e3*row["d_gear_kg_for_reference_rating"]))
    if save:
        ps.save(OUT/"endurance_coupled.json", dict(**e.EVIDENCE, cases=data))
    return data


def replay(*, save=False, observations=None):
    """Paired, post-audit check on development weather only. No new reserved cases.

    Use the same physical dimensions and RPM policy and price the change to the
    project's gearbox rating with the most demanding converged hover on each
    surface. Preserve the original comparator loads. This is a sizing correction,
    never an extra confirmation attempt.
    """
    start=time.perf_counter()
    proto=e.configure()
    lock=read_inputs()
    layouts=study_layouts(lock)
    options=json.loads((OUT/lock["source"]).read_text())["trials"]
    for key in ("balanced_debit","light_debit"):
        layouts[key]=Layout(**options[key]["layout"])
    if observations is None:
        observations=json.loads((OUT/"endurance_coupled.json").read_text())["cases"]
    if not all(r["valid"] and abs(r["thrust_N"]-e.tested_blade(layouts["candidate"])["target_N"]) < .01
               for r in observations):
        raise ValueError("An invalid coupled hover cannot be used to size the drive")
    points={s:max((r for r in observations if r["state"]==s),key=lambda r:r["shaft_W"])
            for s in ("clean","tripped")}
    trials, runs = {}, []
    for key,x in layouts.items():
        legacy = key in e.PREVIOUS
        hw = e.cost(x,legacy=legacy,hover_points=points)
        old = e.cost(x,legacy=legacy)
        details = {}
        if not legacy:
            assert (x.blade, x.phase, x.tip, x.loading, x.body, x.ratio)==(
                layouts["candidate"].blade,26.25,123.,.11,"stretch",8.)
            for state,p in points.items():
                r=e.translate_hover(x,hw,p)
                if min(r["rated_shaft_margin_W"],r["torque_margin_Nm"]) < -1.e-7:
                    raise ArithmeticError((key, state, r))
            # Mass sensitivity only, with unchanged design RPM. The primary
            # case charges the project's reference-density peak power.
            gears = hw["components_kg"]["gears"]
            hot_change = gears*((ps.COOL/ps.HOT)**(.5*.78137)-1.)
            details = dict(added_kg=hw["kg"]-old["kg"], gear_kg=gears,
                           reference_delta_W=hw["shaft_rating_W"]-old["shaft_rating_W"],
                           hot_rating_extra_kg=hot_change, hot_rating_margin_kg=hw["margin_kg"]-hot_change,
                           allowed_gear_growth_pct=100*hw["margin_kg"]/gears)
        t = dict(layout=e.asdict(x),hardware=hw,adjustment=details,conditions={})
        for w in e.MEASURES:
            q=e.loads(x,hw,w,sections=320,hover_points=points)
            q["regime"]=w
            q["defects"]=e.defects(x,hw,q,legacy=legacy,sections=320)
            q["margin_W"]=a.CAP-q["bus_W"]
            if not legacy:
                shaft=q["parts_W"]["shaft"][0]
                q["bench"]=dict(rotor_rpm=q["rpm"][0]/x.ratio, shaft_W_each=shaft/e.N,
                                output_Nm_each=shaft/e.N*30/np.pi/(q["rpm"][0]/x.ratio),
                                dc_limit_W_each=(a.CAP[:3]-am.AUX)/e.N,
                                modeled_loss_W_each=(q["hot_W"]-shaft)/e.N,
                                max_loss_W_each=(a.CAP[:3]-am.AUX-shaft)/e.N,
                                efficiency_required=shaft/(a.CAP[:3]-am.AUX))
            t["conditions"][w]=q
            runs.append((key,w,e.row_for(x,q,proto)))
        trials[key]=t
    measured=ps.score_rows(runs,dt=.625,mark=5.)
    reference=json.loads(FIRST.read_text())["trials"]
    for key,w,row in runs:
        x=layouts[key]
        q=trials[key]["conditions"][w]
        t=q["time"]=measured[key][w]
        t["floor_after_wire_V"]=float(row["v_min"][0]*x.series)
        if key in e.PREVIOUS:
            assert t["cases_s"]==reference[key]["conditions"][w]["time"]["cases_s"]
            continue
        assert t["limiting_case"]=="pack out"
        plan=t["planned_s"]
        late=independent_fork(x,q,row,plan)
        checked=plan
        if not late["passed"]:
            checked=plan-5
            q["late_rejected"]=late
            late=independent_fork(x,q,row,checked)
            assert late["passed"]
        q["late"]=late
        q["checked_s"]=checked
        print(key, w, int(checked), "loiter margin %.2f W"%q["margin_W"][1],
              "spare %.4f kg"%trials[key]["hardware"]["margin_kg"], q["defects"],flush=True)
    report=dict(**e.EVIDENCE, note="Post-audit sensitivity, no fresh confirmation. Old references unchanged.",
                air_density_kg_m3=[ps.HOT,ps.COOL], hover_used=points,
                forward_sections=320, dt_s=.625, mark_s=5., trials=trials,seconds=time.perf_counter()-start)
    if save:
        ps.save(OUT/"endurance_rated.json", report)
    return report


def drive_limits(*, save=False):
    """Invert hot loiter demand at unchanged shaft work on development weather.

    A bench requirement only. Use one proportional change to loiter losses at
    both densities. All other powers stay at their loaded, ordinary-loss values.
    A separate 102s sensitivity pays for the hot rating with no RPM credit.
    """
    from scipy.optimize import brentq
    import math
    start=time.perf_counter()
    proto=e.configure()
    read_inputs()
    rated=json.loads((OUT/"endurance_rated.json").read_text())
    points=rated["hover_used"]
    cases, runs = {}, []
    for name in ("104s","102s","102s_hot"):
        trial=rated["trials"]["candidate" if name=="104s" else "light_debit"]
        x=Layout(**trial["layout"])
        hw=e.cost(x,hover_points=points)
        if name=="102s_hot":
            inc=trial["adjustment"]["hot_rating_extra_kg"]
            hw["shaft_rating_W"] *= np.sqrt(ps.COOL/ps.HOT)
            hw["components_kg"]["gears"] += inc
            hw["kg"] += inc
            hw["margin_kg"] -= inc
        assert np.isclose(hw["kg"],sum(hw["components_kg"].values()))
        base=e.loads(x,hw,"envelope",sections=320,hover_points=points)
        base["regime"]="envelope"
        assert not e.defects(x,hw,base,sections=320)
        hot,mild = base["parts_W"]["shaft"][:,1]
        current=base["hot_W"][1]/e.N
        output=hot/e.N

        def adjusted(dc):
            r={k:base[k].copy() for k in ("hot_W","mild_W","fault_W")}
            fraction=(dc-output)/(current-output)
            assert fraction>0.
            r["hot_W"][1]=dc*e.N
            r["mild_W"][1]=mild+(r["mild_W"][1]-mild)*fraction
            return dict(**r,**am.metrics(r,a.REFERENCE),dc_W=dc,loss_W=dc-output,
                        loss_fraction=fraction,efficiency=output/dc)

        def margin(dc):
            q=adjusted(dc)
            return independent_fork(x,q,e.row_for(x,q,proto),1500.)["margins"]["after_wire_V"]

        threshold=brentq(margin,current-200.,current+100.,xtol=.1)
        cap=(a.CAP[1]-am.AUX)/e.N
        # Propagate through the full electrical model on either side of the
        # continuous branch estimate. Round the power target down to full W.
        tests={"ordinary":current,"below_25min_limit":math.floor(threshold)-2.,
               "above_25min_limit":math.ceil(threshold)+2.,"power_target":math.floor(cap)}
        case=cases[name]=dict(kg=hw["kg"],margin_kg=hw["margin_kg"],torque_margin_Nm=base["torque_margin_Nm"],
             gear_rating_W=hw["shaft_rating_W"],rotor_rpm=base["rpm"][0,1]/x.ratio,
             shaft_W=output,continuous_25min_input_W=threshold,continuous_25min_efficiency=output/threshold,
             cap_input_W=cap,cap_loss_W=cap-output,tests={})
        for tag,dc in tests.items():
            q=adjusted(dc)
            row=e.row_for(x,q,proto)
            q["pack_out_1500s"]=independent_fork(x,q,row,1500.)
            case["tests"][tag]=q
            runs.append((name,tag,row))
        print(name,"continuous DC W per rotor",round(threshold,2), "nominal map",round(current,2),flush=True)
    measured=ps.score_rows(runs,dt=.625,mark=5.)
    for name,tag,row in runs:
        p=cases[name]
        series=104 if name=="104s" else 102
        q=p["tests"][tag]
        t=q["time"]=measured[name][tag]
        t["floor_after_wire_V"]=series*row["v_min"][0]
        if tag in ("below_25min_limit","above_25min_limit"):
            assert (t["planned_s"]>=1500.)==q["pack_out_1500s"]["passed"]==(tag=="below_25min_limit")
        if tag=="power_target":
            x=Layout(**rated["trials"]["candidate" if name=="104s" else "light_debit"]["layout"])
            assert t["limiting_case"]=="pack out"
            duration=t["planned_s"]
            branch=independent_fork(x,q,row,duration)
            if not branch["passed"]:
                q["rejected_mark"]=branch
                duration-=5.
                branch=independent_fork(x,q,row,duration)
            assert branch["passed"]
            q["late"]=branch
            q["checked_s"]=duration
        print(name,tag,"s",t["planned_s"],"%, Wh %",round(q["strict_pct"],3),
              round(q["energy_cut_pct"],3),"gate",q["pass_17"],flush=True)
    result=dict(**e.EVIDENCE, claim_scope="Inverted DC requirements at fixed shaft work, no new configuration selected.",
                dt_s=.625, mark_s=5., cases=cases,seconds=time.perf_counter()-start)
    if save:
        ps.save(OUT/"endurance_limits.json",result)
    return result


def verify_limits(*, save=False, dt=.3125):
    """Check the reported corrected 104s endpoints and the 102s hot-price demand brackets.

    Only development airflow is used here. Every ending through the reported mark
    and the next five seconds is evaluated on a finer grid, including earlier faults.
    """
    read_inputs()
    proto=e.configure()
    start=time.perf_counter()
    designs=json.loads((OUT/"endurance_rated.json").read_text())["trials"]
    light=json.loads((OUT/"endurance_limits.json").read_text())["cases"]["102s_hot"]
    runs=[("104s_"+w,"candidate",designs["candidate"]["conditions"][w]) for w in e.MEASURES]
    runs += [("102s_hot_"+tag,"light_debit",q) for tag,q in light["tests"].items()]
    paths={}
    for name,k,q in runs:
        x=Layout(**designs[k]["layout"])
        duration=q.get("checked_s",q["time"]["planned_s"])
        inputs={field:np.asarray(q[field]) for field in ("hot_W","mild_W","fault_W")}
        row=e.row_for(x,inputs,proto)
        dense=dense_check(row,x,duration,dt=dt)
        checked=dense["verified_s"]
        step=[]
        for t in (checked,checked+5.):
            step.append(independent_fork(x,inputs,row,t,rtol=1.e-8))
        if not step[0]["passed"]:
            checked-=5.
            step.insert(0, independent_fork(x,inputs,row,checked,rtol=1.e-8))
        if not step[0]["passed"]:
            raise ArithmeticError("Independent integration disagrees by more than one mark")
        paths[name]=dict(reported_s=duration,checked_s=checked,dense=dense,late_checks=step)
        print(name,"reported",duration,"checked",checked,"first rejection",dense["first_rejected_s"],
              "headroom V",*[round(t["margins"]["after_wire_V"],4) for t in step],flush=True)
    out=dict(**e.EVIDENCE,claim_scope="Development cases and conditional demand limits only.",
             dt_s=dt, paths=paths,seconds=time.perf_counter()-start)
    if save:
        ps.save(OUT/"endurance_endings.json",out)
    return out


def clock(seconds):
    whole, part = divmod(int(seconds),60)
    return f"{whole}:{part:02d}"


def loss_budget(hot):
    """Loiter drive loss attribution only. Do not substitute these for full missions."""
    omega=hot["rotor_rpm"]*np.pi/30*8
    shaft=hot["shaft_W"]
    motor=.65
    out={}
    for cu,fe in ((6.5,.50),(5.,.40)):
        for friction in (.03,.02):
            gear=friction*hot["gear_rating_W"]*(omega/8)*(a.D/2)/123.
            winding=cu*motor**(-5/3)*((shaft+gear)/omega)**2
            iron=fe*motor*omega
            out[cu,fe,friction]=dict(gear_W=gear,copper_W=winding,iron_W=iron,dc_W=shaft+gear+winding+iron)
    np.testing.assert_allclose(out[6.5,.50,.03]["dc_W"],hot["tests"]["ordinary"]["dc_W"],atol=.001)
    return out


def summary():
    """Read the checked endpoints, including any five-second reductions."""
    paired=json.loads(FIRST.read_text())
    proof=json.loads(FINAL.read_text())["paths"]
    print("Saved comparison of simulated mission duration (min:sec), excluding extra hold")
    print("case           H       centered  ordinary  favorable")
    for w in paired["conditions"]:
        values = [proof[name][w] for name in ("H","centered","candidate","low_loss")]
        for r in values:
            keep = r["late"] if r["late"]["passed"] else r["lower_mark"]
            assert keep["passed"] and keep["plan_s"] == r["checked_s"] <= r["dense"]["verified_s"]
        print(f"{w:15s}"+"".join(f"{clock(r['checked_s']):10s}" for r in values))
    joint=actual_gates(paired)["low_loss"]["joint"]
    print("Favorable drive with 550 W accessories, fixed reference. Minimum power cut %.3f%%, margin %+.1f W" %
          (joint["strict_pct"],min(joint["margin_W"])))
    rows=json.loads((OUT/"endurance_rated.json").read_text())["trials"]
    print("Repriced at refined resolution on development cases only. No hardware verification.")
    for key in ("candidate","balanced_debit","light_debit","low_loss"):
        row=rows[key]
        nominal, adverse = (row["conditions"][w] for w in e.MEASURES)
        print(f"{key:16s} {clock(nominal['checked_s'])} / {clock(adverse['checked_s'])}   "
              f"{row['hardware']['margin_kg']:.3f} kg left   {adverse['strict_pct']:.3f}% minimum cut   "
              f"loiter {adverse['margin_W'][1]:+.1f} W to cap")
    hot=json.loads((OUT/"endurance_limits.json").read_text())["cases"]["102s_hot"]
    print("102s with hot power used for gear sizing. Conditional DC limits per drive, W")
    for key,q in hot["tests"].items():
        print(f"{key:23s} {q['dc_W']:7.1f} W  {clock(q.get('checked_s',q['time']['planned_s']))}   "
              f"{q['efficiency']*100:.2f}% drive efficiency   "
              f"{q['pack_out_1500s']['margins']['after_wire_V']:+.3f} V at 25 min")
    print("Fixed shaft loiter input only, W (copper, iron, gear loss)")
    for coefficients,budget in loss_budget(hot).items():
        print(coefficients, round(budget["dc_W"],2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",nargs="?",choices=("summary","replay","rebuild","limits","endings"),default="summary",
                        help="Read results or repeat a development calculation in memory, without overwriting results.")
    action = parser.parse_args().action
    if action == "summary":
        summary()
    elif action == "limits":
        drive_limits()
    elif action == "endings":
        verify_limits()
    else:
        check = replay(observations=coupled_hover(save=False) if action=="rebuild" else None)
        saved = json.loads((OUT/"endurance_rated.json").read_text())["trials"]
        for name, trial in check["trials"].items():
            np.testing.assert_allclose(trial["hardware"]["kg"], saved[name]["hardware"]["kg"], rtol=0, atol=1.e-6)
            for weather, row in trial["conditions"].items():
                prior = saved[name]["conditions"][weather]
                assert row["defects"] == prior["defects"] == {}
                assert row["time"]["cases_s"] == prior["time"]["cases_s"]
                np.testing.assert_allclose(row["bus_W"], prior["bus_W"], atol=.1,rtol=0.)
                if name not in e.PREVIOUS:
                    assert row["checked_s"] == prior["checked_s"]
        print("Matched saved controls, mass and power checks, all case durations and late-fault times.")
