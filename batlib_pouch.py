"""Explore the corrected battery-energy-density pouches on saved aircraft loads.

This standalone process uses the published project's mission.py, not the
namesake aircraft module. No source model is copied, refitted or overwritten.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter
from pathlib import Path

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["PYBAMM_DISABLE_TELEMETRY"] = "true"

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs/memory/sim-agent"
SRC = Path(os.environ.get("BATTERY_STUDY", ROOT / "data/batlib-published/study")).resolve()
RELEASE = "5e7d6398b18b427d8ecc55a4d4c64565b8c43bfc"
ETA = .99  # BattLab common path, constant loss, no heat returned to cells
COARSE = dict(x_n=3, x_s=8, x_p=24, r_p=8)
FINE = dict(x_n=3, x_s=12, x_p=36, r_p=24)
CASES = ("n107", "n88", "n76", "n60", "l74", "l60", "l50")
COHORTS = ("ordinary", "base", "pulse", "all2")


def load_model(fine=False):
    global cs, hosts, pub, flight, thermal, pybamm, study_io
    sys.path[:0] = [str(SRC), str(SRC / "ideas100/measured/g7_heat_flight")]
    import cellsim as cs, hosts, mission as pub, flight, th as thermal, pybamm, study_io
    if Path(pub.__file__).resolve().parent != SRC:
        raise RuntimeError("Run batlib_pouch.py in its own interpreter")
    thermal.V0 = FINE if fine else COARSE


def spec(code):
    if code.startswith("x"):
        # Exploratory extensions around BattLab's thin geometry. No claims
        # about the ability to manufacture or cycle these combinations.
        um, por = map(int, code[1:].split("-"))
        return spec("n60") | dict(name="NCM92 extension", um=um, eps=por/100)
    if code in CASES:
        name, host, tier, L, eps, v, _, _ = pub.cases()[CASES.index(code)]
        return dict(name=name, host=host, um=L*1e6, eps=eps, V=tier["des"]["V_max"], end=v)
    data = cohort(code)
    um, eps, V, _ = data["geometry"]
    return dict(name=data["title"], host="NCM92", um=um, eps=eps, V=V, end=2.8)


def cohort(code):
    return json.loads((SRC / f"ideas100/combos/runs/{code}.json").read_text())


def geometry(s, a, size, ceiling_mm=12.):
    """Use the publication's full mass ledger including the 4+10 mm seal
    width and 4+20 mm end allowance. The same film thickness is retained.
    'mass' preserves the source's continuous area scaling and has no physical
    string design. Both other screens use whole layers and whole cells.
    """
    hosts.use(s["host"])
    tier = pub.CYCLED if s["host"] == "NCM92" else hosts.LCO
    des = dict(V_max=s["V"])
    ns = min(a["aircraft"]["series"], math.floor(480. / s["V"]))
    n = ns * a["packs"]
    if size != "mass":
        des.update(W=.0603-.014, H=.125-.024, path=.125-.024, t_max=.0052 if size == "slot" else ceiling_mm/1000)
    d = tier["des"] | des | dict(L_p=s["um"]*1e-6, eps=s["eps"])
    m = cs.MAT | tier["mat"]
    xhi = np.interp(-s["V"], -cs.OCP[:, 1], cs.OCP[:, 0])
    q = cs.q_window(d, m) * (1-cs.FAST_DX/(cs.XMAX-xhi))
    if size == "mass":
        L = cs.ledger(d | dict(frac_N=True), m, q)
        area = a["cells_kg"] * L["A"] / L["M"]
        return dict(des=des, area=area, kg=a["cells_kg"], series=ns, cells=None,
                    reference_pouch_g=1000*L["M"], q_Ah_m2=q, kgm2=L["M"]/L["A"],
                    housing_kg=a["housing_kg"], ua=a["ua_W_K"]*a["aircraft"]["cells"],
                    sink=a["heat_sink_J_K"]*a["aircraft"]["cells"], add=0.)
    while True:
        L = cs.ledger(d, m, q)
        # Keep 0.3 mm expansion allowance. Do not claim a credit for a thin stack.
        delta = max(0., L["T"] * 1000 - 5.2)
        house = {k: a[k] + slope * delta for k, slope in a["per_mm"].items()}
        mass = L["M"] + .003  # ASSUMED extra tab sealing, tape and omitted small parts
        if n * mass + house["housing_kg"] + a["extra_switches_kg"] <= a["aircraft"]["battery_kg"]:
            break
        d["t_max"] = L["T"] - 1.e-7  # force the next whole layer down
    des["t_max"] = d["t_max"]
    lf = cs.ledger(d | dict(frac_N=True), m, q)
    return dict(des=des, area=n*L["A"], kg=mass*n, series=ns, cells=n,
                pouch_g=mass*1000, layers=int(L["N"]), thick_mm=L["T"]*1000,
                added_stack_length_mm=delta*math.ceil(ns/3), q_Ah_m2=q, kgm2=mass/L["A"],
                housing_kg=house["housing_kg"], ua=house["ua_W_K"]*n, sink=house["heat_sink_J_K"]*n,
                add=mass/L["A"]-lf["M"]/lf["A"])


def make_cell(s, g, cap, R, thermal_mode, air=35., cooling=1., start=25., diffusion=None,
              floor=2.8, resistance_scale=1., activation=1.):
    """Use the published 25 C DFN or its NCM92 lumped-temperature extension.
    R is extra area-specific resistance in ohm cm2. cap is the fraction of
    active material, not a measured state of health or an age in cycles.
    """
    hosts.use(s["host"])
    cutoff = max(s["end"], max(floor, 280. / g["series"])/ETA)
    mat = {} if diffusion is None else {"D_scale": diffusion}
    if thermal_mode:
        if s["host"] != "NCM92":
            raise ValueError("No validated thermal parameter transfer to LCO")
        c = thermal.TCell(L=s["um"], eps=s["eps"], des=g["des"], R=R, cap=cap, T0=start, mat=mat,
                          cp=1000 + g["sink"]/g["kg"], hA=cooling*g["ua"]/g["kg"],
                          Tamb=air, Tmax=60., add=g["add"], V_end=cutoff, kR=resistance_scale,
                          EA={k: activation*v for k, v in thermal.EA.items()})
    else:
        tier = pub.CYCLED if s["host"] == "NCM92" else hosts.LCO
        c = pub.Cell(tier, s["um"]*1e-6, s["eps"], V_end=cutoff, des=g["des"],
                     R_extra=R*1e-4, active_fraction=cap, npts=thermal.V0, mat=mat)
    if not np.isclose(c.qc, g["q_Ah_m2"]) or (thermal_mode and not np.isclose(c.kgm2, g["kgm2"])):
        raise RuntimeError("DFN and installed pouch ledgers disagree")
    return c


class Mission:
    """Checkpoint one prefix and branch to the independent required endings."""
    def __init__(self, a, g, c, cap, mark=10, stride=300, mild=False, approach=1.):
        self.a, self.g, self.c, self.f = a, g, c, flight.Flight(c)
        self.mark, self.stride = mark, stride
        self.max_q = c.qc * cap
        self.p = a["mild" if mild else "hot"]
        self.den = ETA * g["area"] * c.kgm2
        self.residual = 0.
        self.calls = 0
        self.mild = mild
        self.approach = approach

    def values(self, sol, watts):
        v = sol[flight.VOLTAGE].entries
        temp = self.f.temperatures(sol)
        soc = 1 - sol["Discharge capacity [A.h]"].entries / self.max_q
        current = sol["Current [A]"].entries
        err = np.max(abs(v * current * self.g["area"] * ETA / watts - 1))
        if not all(np.isfinite(x).all() for x in (v, temp, soc, current, sol.t)) or err > .001:
            raise RuntimeError(f"Invalid DFN state or power mismatch {err}")
        self.residual = max(self.residual, float(err))
        return v, temp, soc, current

    def step(self, start, watts, seconds):
        self.calls += 1
        try:
            sol = self.f.leg(watts/self.den, seconds, start, dt=1.)
        except pybamm.SolverError as exc:
            if flight.voltage_at_start(exc):
                return None, "voltage at load change", None
            raise
        expected = 0. if start is None else start.t[-1]
        if abs(sol.t[0] - expected) > 1.e-4:
            raise RuntimeError("Discontinuous mission clock")
        v, T, q, current = self.values(sol, watts)
        why = self.f.assess(sol, seconds)
        if why == "ok" and q[-1] < .05:
            why = "5% reserve"
        first_soc = float(np.interp(105., sol.t-sol.t[0], q)) if seconds == 270 else None
        if why == "ok" and first_soc is not None and first_soc < .20:
            why = "20% reserve"
        log = dict(min_V=float(v.min()), peak_C=float(T.max()), soc=float(q[-1]),
                   peak_A_m2=float(current.max()), elapsed=float(sol.t[-1]-sol.t[0]))
        if first_soc is not None:
            log["first_soc"] = first_soc
        return sol, why, log

    def checkpoint(self, sol, k, watts):
        return pybamm.Solution(sol.t[k:k+1], sol.y[:, k:k+1], self.f.sim.built_model,
                               self.f.setting(watts/self.den))

    def branch(self, start, takeoff=False, collect=None):
        h, d = self.p["hover"], self.p["cruise"]
        land = h * self.approach
        checks = []
        if not self.mild:
            for mode, mult in (("pack", self.a["packs"]/(self.a["packs"]-1)),
                               ("motor", self.a["motor_multiplier"])):
                checks.append((mode, (("detect", 15, h*mult), ("divert", 180, d*mult), ("land", 105, land*mult))))
        if not takeoff:
            normal = (("land + retry", 270, h),) if land == h else (
                ("first", 105, land), ("go-around", 60, h), ("land", 105, land))
            checks.append(("normal", normal))
        logs = {}
        for mode, legs in checks:
            st = start
            for name, sec, power in legs:
                sol, why, r = self.step(st, power, sec)
                if why == "ok" and name == "first" and r["soc"] < .20:
                    why = "20% reserve"
                if why != "ok":
                    return dict(case=mode, leg=name, limit=why, end=r), None
                st = sol.last_state
                logs[mode] = r
                if collect is not None:
                    collect.append(r)
        return None, logs

    def fly(self):
        p = self.p
        head, why, h = self.step(None, p["hover"], 75)
        if why != "ok":
            return dict(planned_s=0, failed=dict(case="departure", leg="takeoff", limit=why, end=h))
        if not self.mild:
            for t in range(0, 75, 5 if self.mark == 5 else 25):
                start = None if not t else self.checkpoint(head, t, p["hover"])
                fail, _ = self.branch(start, True)
                if fail:
                    return dict(planned_s=0, failed=fail, failed_prefix_s=t)
        problem, endings = self.branch(head.last_state)
        if problem:
            return dict(planned_s=0, failed=problem, failed_prefix_s=75)
        # Upper bound from a full electrochemical window at charge ceiling.
        # Align the reported points in time exactly to the duration grid.
        m = self.mark
        span = m * math.ceil(3600 * self.g["area"] * self.max_q * self.c.d["V_max"] / p["loiter"] / m)
        cruise = self.f.leg(p["loiter"]/self.den, span, head.last_state, dt=m)
        self.calls += 1
        if flight.MINIMUM not in cruise.termination and cruise.termination != "final time":
            raise RuntimeError(f"Unknown cruise termination {cruise.termination}")
        v, T, q, _ = self.values(cruise, p["loiter"])
        if abs(cruise.t[0]-75) > 1.e-4:
            raise RuntimeError("Cruise state was reset")
        hits = np.flatnonzero((T > 60.+1.e-6) | (q < .05) | (v < self.c.V_end-1.e-5))
        last = (int(hits[0]) if len(hits) else len(v)-1) - 1
        if last < 0 or not np.allclose(cruise.t[:last+1], 75 + np.arange(last+1)*m, atol=1.e-4, rtol=0):
            raise RuntimeError("No regular cruise checkpoint grid")
        reason = "heat" if T[last+1] > 60. else ("5% reserve" if q[last+1] < .05 else "voltage")
        failed = dict(case="prefix", leg="cruise", limit=reason)
        lo, hi = 0, last+1

        def check(k):
            return self.branch(self.checkpoint(cruise, k, p["loiter"]))

        for k in range(max(1, self.stride//m), last+1, max(1, self.stride//m)):
            fail, passed = check(k)
            if fail:
                hi, failed = k, fail
                break
            lo, endings = k, passed
        while hi-lo > 1:
            k = (hi+lo)//2
            fail, passed = check(k)
            if fail:
                hi, failed = k, fail
            else:
                lo, endings = k, passed
        total = 180 + lo*m
        return dict(planned_s=total, last_cruise_s=lo*m, failed_prefix_s=75+hi*m,
                    failed=failed, last_endings=endings, cruise_end_soc=float(q[lo]),
                    pre_landing_peak_C=max(h["peak_C"], float(T[:lo+1].max())),
                    nominal_kWh=(p["hover"]*(75+105*self.approach)+p["loiter"]*lo*m)/3.6e6)


def simulate(a, tag, code, size, mode, cap, R, *, fine=False, cooling=1., mild=False, diffusion=None,
             joint=False, resistance_scale=1., ceiling_mm=12.):
    s = spec(code)
    g = geometry(s, a, size, ceiling_mm)
    stress = json.loads((OUT / "sa88_batlib.json").read_text()) if joint else {}
    c = make_cell(s, g, cap, R, mode == "thermal", air=25. if mild else 35., cooling=cooling, diffusion=diffusion,
                  floor=stress.get("floor_V", 2.8), resistance_scale=resistance_scale)
    mission = Mission(a, g, c, cap, mark=5 if fine else 10, stride=60 if fine else 300, mild=mild,
                      approach=stress.get("lift", 1.))
    result = mission.fly()
    if joint:
        # Charge the additional same-power hold exactly once. Physical load,
        # cruise time, kWh and all emergency branches still include the hold.
        hold = max(r["hold_s"] for r in stress["results"])
        total = result["planned_s"]
        result.update(including_hold_s=total, hold_s=hold, planned_s=total-hold if total >= 180+hold else 0.)
    return dict(layout=tag, code=code, form=size, mode=mode, active=cap, extra_R=R, geometry=g,
                design=s, floor_V=c.V_end, cooling_multiplier=cooling, mild=mild, fine=fine,
                max_power_error=mission.residual, segments=mission.calls, **result)


def controls():
    """Reproduce the reference duties before extrapolating their results."""
    from flight_matrix import solve
    with (SRC / "results/mission_cases.csv").open(encoding="utf-8-sig", newline="") as f:
        ref = {(r["design"], float(r["each_burst_Wkg_pouch"])): r for r in csv.DictReader(f)}
    records = []
    for code, item in zip(CASES, pub.cases()):
        result = solve(item, [800, 1000, 1427])
        for k, actual in result["details"].items():
            expected = ref[item[0], float(k)]
            wh = float(expected["complete_Whkg_pouch"])
            if actual["status"] != expected["status"] or abs(actual["E"] - wh) > 1.e-5:
                raise ValueError((code, k, actual, expected))
            records.append(dict(code=code, Wkg=int(k), Whkg=actual["E"], source_Whkg=wh,
                                status=actual["status"]))
        print(code, "published duty reproduced", flush=True)
    files = ["results/mission_cases.csv", "results/validation_ncm92.csv", "results/fresh_cells.csv",
             "results/final_table.json", "results/hosts_table.json",
             "data/ncm92_4mAh_ocp_discharge.csv", "data/ncm92_4mAh_diffusivity_discharge.csv"]
    files.append("ideas100/combos/designs.csv")
    with (SRC / files[-1]).open(encoding="utf-8-sig", newline="") as f:
        reported = {r["case"]: dict(mean_Whkg=float(r["direct_mean_Whkg"]), total=int(r["total"]),
                                    successful=int(r["successful"]), supplied_kg=float(r["total_mass_supplied_kg"]))
                    for r in csv.DictReader(f) if r["case"] in COHORTS}
    if any(reported[code]["total"] != len(cohort(code)["states"]["cap"]) for code in COHORTS):
        raise ValueError("Source design and ageing populations disagree")
    files.extend(f"ideas100/combos/runs/{code}.json" for code in COHORTS)
    study_io.write(OUT / "pouch_controls.json", dict(commit=RELEASE, versions=study_io.VERSIONS, duties=records,
                   reported_flight200=reported,
                   sha256={f: hashlib.sha256((SRC / f).read_bytes()).hexdigest() for f in files}))


def grid():
    # Isolate the mass-only calculation, the current slot and a taller stack.
    # A trained 64 um pack geometry is also included, without assuming that
    # its service schedule, inventory, cooler or coatings transfer.
    for code in (*CASES, "base", "pulse"):
        for tag in ("A", "H"):
            for form in ("mass", "slot", "deeper"):
                yield dict(tag=tag, code=code, size=form, mode="iso", cap=1., R=0.)
                if form == "mass":
                    continue
                if code.startswith("l"):
                    yield dict(tag=tag, code=code, size=form, mode="iso", cap=.9, R=20.)
                else:
                    for cap, R in ((1., 0.), (.90, 20.)):
                        yield dict(tag=tag, code=code, size=form, mode="thermal", cap=cap, R=R)


def thin():
    """Small factorial around the thinnest reported NCM92 coating."""
    for tag in ("A", "H"):
        for um in (40, 50, 60):
            for por in (29, 33, 37):
                if (um, por) != (60, 33):  # "n60" is already in grid()
                    yield dict(tag=tag, code=f"x{um}-{por}", size="deeper", mode="thermal", cap=.90, R=20.)


def finalists():
    """Select from the nine specified geometries by the worn hot screen only."""
    for tag in ("A", "H"):
        options = {}
        for part in ("pouch_grid", "pouch_thin"):
            for line in (OUT / (part+".jsonl")).read_text().splitlines():
                r = json.loads(line)
                if (r["layout"] == tag and r["form"] == "deeper" and r["mode"] == "thermal" and
                    r["active"] == .90 and (r["code"] == "n60" or r["code"].startswith("x"))):
                    options[r["code"]] = r["planned_s"]
        if len(options) != 9:
            raise RuntimeError(f"Incomplete thin-coating grid for layout {tag}")
        best = max(options, key=options.get)
        for code in dict.fromkeys(("n60", best)):
            yield dict(tag=tag, code=code, size="deeper", mode="thermal", cap=.90, R=20.)


def depths(a):
    """Check every intervening whole-layer count in the six-pack layout.
    The current and deepest endpoints are in grid, thin and sensitivity.
    """
    for ref in finalists():
        if ref["tag"] != "A":
            continue
        s = spec(ref["code"])
        first = geometry(s, a, "slot")["layers"]
        g = geometry(s, a, "deeper")
        while g["layers"] > first+1:
            ceiling = g["thick_mm"] - .0001
            smaller = geometry(s, a, "deeper", ceiling)
            if smaller["layers"] != g["layers"]-1:
                raise RuntimeError("Layer-count gap")
            yield ref | dict(ceiling_mm=ceiling)
            g = smaller


def sensitivities():
    # The 0.32 diffusion factor is the reported half-cell fit at 2C, a
    # stress test of the fixed 3.0 factor, not a fit to a varied flight.
    for ref in finalists():
        if ref["code"].startswith("x"):
            yield ref | dict(size="slot")
        # Include the 2 mAh/cm2 high-rate fit (12.26) and a deliberately
        # adverse homogeneous pack with less active material and poorer
        # transport. This last case does not model current redistribution.
        for change in (dict(diffusion=.32), dict(diffusion=12.26), dict(cooling=.5),
                       dict(R=0.), dict(R=40.), dict(joint=True),
                       dict(cap=.90*.98, R=22., resistance_scale=1.10),
                       dict(cap=1., R=0.), dict(mild=True), dict(cap=1., R=0., mild=True)):
            if ref["code"] == "n60" and change == dict(cap=1., R=0.):
                continue
            yield ref | change


def joint_depths():
    # Recheck every intermediate thickness that meets the ordinary 25 min
    # goal. The deepest candidates already have joint runs in sensitivities.
    for line in (OUT / "pouch_depth.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["planned_s"] >= 1500:
            yield json.loads(r["key"]) | dict(joint=True)


def batch(name, jobs, aircraft, resume=False):
    path = OUT / (name + ".jsonl")
    done = set()
    if resume and path.exists():
        for line in path.read_text().splitlines():
            done.add(json.loads(line)["key"])
    with path.open("a" if resume else "w", encoding="utf-8") as stream:
        for job in jobs:
            key = json.dumps(job, sort_keys=True, separators=(",", ":"))
            if key in done:
                continue
            t0 = time.monotonic()
            print(name, key, end=" ", flush=True)
            result = simulate(aircraft[job["tag"]], **job)
            stream.write(json.dumps(dict(key=key, **result), default=float, allow_nan=False, separators=(",", ":"))+"\n")
            stream.flush()
            done.add(key)
            print(result["planned_s"], result["failed"]["limit"], f"{time.monotonic()-t0:.1f}s", flush=True)


def flight_200(a, profile, resume=False, sample=96):
    """Replay the same numbered states per cohort, chosen independently of
    the direct flight outcomes. Only the *end-of-cruise* outage is tested
    here. Retain low-capacity states for the separate retirement diagnostic.
    """
    source_pack = profile == "source"
    path = OUT / f"flight200_{profile}.jsonl"
    summary = {}
    table = {}
    if resume and path.exists():
        with path.open() as fp:
            for line in fp:
                record = json.loads(line)
                table[record["code"], record["index"]] = record
    rng = np.random.default_rng(20261230)
    idx = rng.permutation(1280)[:sample].tolist()
    with path.open("a" if resume else "w", encoding="utf-8") as fp:
        for code in COHORTS:
            data = cohort(code)
            if data["case"] != code or data["target"] != 200:
                raise ValueError(f"Unexpected source state for {code}")
            states = data["states"]
            q = np.asarray(states["cap"])
            if len(q) != 1280 or not np.all((q > 0.) & (q <= 1.)):
                raise ValueError("Bad active fraction")
            R = np.asarray(states["R"])
            s = spec(code)
            g = geometry(s, a, "mass" if source_pack else "deeper")
            temp = data["geometry"][3] if source_pack else (None if profile == "held" else 25.)
            if source_pack:
                # Source thermal constants apply per kg of reference pouch,
                # not per kg of installed pack. No additional housing credit.
                g.update(sink=150.*g["kg"], ua=.09*g["kg"])
            cooling = 2. if profile in ("double", "weaker") else 1.
            activation = .5 if profile == "weaker" else 1.
            cell = make_cell(s, g, pybamm.InputParameter("Accessible fraction"),
                             pybamm.InputParameter("Extra ASR"), temp is not None, start=temp,
                             cooling=cooling, activation=activation)
            summary[code] = dict(state_id=data["id"], N=len(q), above_proxy=int(sum(q >= .90)),
                                 active_percentiles=np.percentile(q, (10, 50, 90)).tolist(),
                                 R_percentiles=np.percentile(R, (10, 50, 90)).tolist(),
                                 sampled=len(idx), start_C=temp, design=s, profile=profile, seed=20261230,
                                 held_at_C=25 if temp is None else None,
                                 activation_multiplier=activation if temp is not None else None,
                                 ua_W_K=cooling*g["ua"] if temp is not None and not source_pack else None,
                                 source_ua_W_kgK=.09 if temp is not None and source_pack else None,
                                 installed_geometry=None if source_pack else g)
            seen = {}
            for j, i in enumerate(idx):
                if (code, i) in table:
                    continue
                ratio = states["mass"][i]
                area = ((a["aircraft"]["battery_kg"] - a["extra_switches_kg"]) / (ratio*g["kgm2"])
                        if source_pack else g["area"])
                key = (q[i], R[i], area)
                if key not in seen:
                    m = Mission(a, g | dict(area=area), cell, q[i])
                    m.f.inputs = {"Accessible fraction": q[i], "Extra ASR": R[i]}
                    result = fixed_duration(m, 25*60)
                    seen[key] = result | dict(max_power_error=m.residual)
                row = dict(code=code, index=i, active=q[i], extra_R=R[i], source_mass_ratio=ratio,
                           face_m2=area, **seen[key])
                fp.write(json.dumps(row, separators=(",", ":"), allow_nan=False)+"\n")
                fp.flush()
                table[code, i] = row
                if (j+1) % 16 == 0:
                    print(profile, code, j+1, "of", len(idx), flush=True)
            selected = [table[code, i] for i in idx]
            above = [x for x in selected if x["active"] >= .90]
            summary[code].update(passed=sum(x["result"] == "ok" for x in selected),
                                 sampled_above_proxy=len(above), passed_above_proxy=sum(x["result"] == "ok" for x in above),
                                 outcomes=dict(Counter((x["leg"]+" / "+x["result"]) for x in selected)),
                                 face_m2_percentiles=np.percentile([x["face_m2"] for x in selected], (10, 50, 90)).tolist(),
                                 worst_relative_power_error=max(x["max_power_error"] for x in selected))
    if len(table) != len(idx) * len(COHORTS):
        raise RuntimeError("Unexpected number of replayed states")
    study_io.write(OUT / f"flight200_{profile}.json", summary)


def fixed_duration(m, total_s):
    state, legs = None, []
    for name, watts, duration in (("takeoff", m.p["hover"], 75), ("loiter", m.p["loiter"], total_s-180)):
        sol, why, log = m.step(state, watts, duration)
        if why != "ok":
            return dict(result=why, leg=name, end=log)
        state = sol.last_state
        legs.append(log)
    fail, _ = m.branch(state, collect=legs)
    if fail:
        return dict(result=fail["limit"], leg=fail["case"]+"/"+fail["leg"], end=fail["end"])
    return dict(result="ok", leg="all", min_V=min(x["min_V"] for x in legs),
                peak_C=max(x["peak_C"] for x in legs), min_soc=min(x["soc"] for x in legs))


def cooling_check(a):
    """Select one state per design using only capacity and ASR. Extra heat
    transfer costs no mass or power here, an optimistic sensitivity.
    """
    records = []
    table = [json.loads(x) for x in (OUT / "flight200_stack.jsonl").read_text().splitlines()]
    for code in COHORTS:
        eligible = [x for x in table if x["code"] == code and x["active"] >= .9]
        states = np.array([[x["active"], x["extra_R"]] for x in eligible])
        lo, mid, hi = np.percentile(states, [25, 50, 75], axis=0)
        pick = eligible[np.argmin(np.abs((states-mid)/(hi-lo)).sum(axis=1))]
        s = spec(code)
        g = geometry(s, a, "deeper")
        q, R = pick["active"], pick["extra_R"]
        for multiplier in (1., 1.5, 2., 4.):
            cell = make_cell(s, g, q, R, True, cooling=multiplier)
            m = Mission(a, g, cell, q)
            result = fixed_duration(m, 1500.)
            if multiplier == 1.:
                # Fixed inputs versus PyBaMM's compiled input parameters.
                if (result["result"], result["leg"]) != (pick["result"], pick["leg"]):
                    raise RuntimeError("Inconsistent fixed and parameterized states")
                if result.get("end") and pick.get("end"):
                    np.testing.assert_allclose(result["end"]["peak_C"], pick["end"]["peak_C"], atol=.01)
            records.append(dict(code=code, index=pick["index"], active=q, extra_R=R, multiplier=multiplier,
                                ua_W_K=multiplier*g["ua"], max_power_error=m.residual, **result))
            print(code, pick["index"], multiplier, result["leg"], result["result"], flush=True)
    study_io.write(OUT / "flight200_cooling.json", records)


def check_depth(a):
    """Direct fine-mesh checks either side of the coarse 25-minute crossing.
    The late branches are a necessary condition, not an all-time check.
    """
    rows = [json.loads(line) for line in (OUT / "pouch_depth.jsonl").read_text().splitlines()]
    stressed = [json.loads(line) for line in (OUT / "pouch_joint_depth.jsonl").read_text().splitlines()]
    stress = json.loads((OUT / "sa88_batlib.json").read_text())
    hold = max(r["hold_s"] for r in stress["results"])
    results = []
    for ref in finalists():
        if ref["tag"] != "A":
            continue
        code = ref["code"]
        s = spec(code)
        available = {r["geometry"]["layers"]: r for r in rows if r["code"] == code}
        first = min(n for n, r in available.items() if r["planned_s"] >= 1500)
        full = geometry(s, a, "deeper")
        cases = [(available[n]["geometry"], None, False) for n in (first-1, first)]
        cases.extend([(full, None, False), (full, .32, False)])
        passes = [r["geometry"]["layers"] for r in stressed if r["code"] == code and r["planned_s"] >= 1500]
        if passes:
            cases.extend((available[n]["geometry"], None, True) for n in (min(passes)-1, min(passes)))
        for g, diffusion, joint in cases:
            cell = make_cell(s, g, .90, 20., True, diffusion=diffusion, floor=stress["floor_V"] if joint else 2.8)
            m = Mission(a, g, cell, .9, approach=stress["lift"] if joint else 1.)
            result = fixed_duration(m, 1500. + (hold if joint else 0.))
            results.append(dict(code=code, layers=g["layers"], joint=joint, add_mm=g["added_stack_length_mm"],
                                diffusion=cell.mat["D_scale"], max_power_error=m.residual, **result))
            print(code, g["layers"], cell.mat["D_scale"], result["leg"], result["result"], flush=True)
    study_io.write(OUT / "pouch_25min.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=["controls", "grid", "source", "stack", "held", "cooling", "double", "weaker",
                                          "thin", "sensitivity", "fine", "depth", "decision", "joint_depth"])
    parser.add_argument("--resume", action="store_true", help="Continue an interrupted, unchanged sweep")
    args = parser.parse_args()
    load_model(args.study in ("fine", "decision"))
    aircraft = json.loads((OUT / "aircraft.json").read_text())
    if args.study == "controls":
        controls()
    elif args.study == "cooling":
        cooling_check(aircraft["A"])
    elif args.study == "decision":
        check_depth(aircraft["A"])
    elif args.study in ("source", "stack", "held", "double", "weaker"):
        flight_200(aircraft["A"], args.study, args.resume)
    else:
        cases = {"grid": grid, "thin": thin, "sensitivity": sensitivities, "depth": lambda: depths(aircraft["A"]),
                 "joint_depth": joint_depths, "fine": lambda: (r | dict(fine=True) for r in finalists())}
        batch("pouch_"+args.study, cases[args.study](), aircraft, args.resume)


if __name__ == "__main__":
    main()
