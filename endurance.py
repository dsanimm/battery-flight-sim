"""Fixed-aircraft SA88 endurance experiments. Costs and times are simulated, never flight clearance."""
from __future__ import annotations

import importlib.util
import json
import math
import time
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

import aero_study as a
import mission as m
import pack
import power_study as ps

am = a.am
OUT = ps.OUT
N = ps.N
DUTY = a.DUTY
WEATHER = (ps.HOT, ps.COOL)
H_LOITER = float(a.BASE["bus_W"][1])
REFERENCE = json.loads(a.OUT.read_text(encoding="utf-8"))["cases"]
ASSUMPTIONS = {
    # frontal drag area, download, section drag, induced factor
    "H": (.60, .05, .010, 1.15),
    "middle": (.48, .02, .010, 1.15),
    "stretch": (.40, .01, .008, 1.08),
}
CHALLENGE = "SA88-heavy-endurance"
EVIDENCE = dict(guarantee_class="CONDITIONAL_INDEPENDENT_CHANNELS", uniform_audits=0,
                zero_error_fdp_floor_95=1., independent_physical_observations=0,
                claim="Conditional engineering simulation only. Shared model biases, no statistical guarantee.")


@dataclass(frozen=True)
class Layout:
    # All dimensions are fixed for a flight, including the installed motor.
    body: str = "stretch"
    phase: float = 22.5
    tip: float = 140.
    loading: float = .09
    ratio: float = 1.
    motor: float = ps.FIX.kg
    series: int = 101
    packs: int = 5
    yaw_offset: float = 0.
    esc: float = 1.2
    cu: float = 6.5
    fe: float = .50
    friction: float = .03
    kit: float = 1.
    blade: str = ""  # family/source/foil for an explicit fixed-pitch hover challenge
    cross: str = ""  # sensitivity for uncovered sections in forward trim


ORIGINAL = Layout(body="H", phase=0., esc=.8, kit=0.)
PRIOR = Layout(esc=.8, kit=0.)
# The old study didn't price the fork or the added kit. Preserve the old numbers
# solely as performance references. New installations always pay both.
PREVIOUS = ("H", "centered")
MEASURES = ("nominal", "envelope")


def configure():
    ps.bat.configure("H")
    assert pack.PACKS == 5 and pack.HOUSING == "stack"
    assert (ps.HOLD, ps.APPROACH, am.AUX, ps.FLOOR) == (180, 1.10, 500, 2.88)
    assert np.isclose(pack.CELL["kg"], .0985)
    assert np.array_equal(DUTY, [[0, 19, 30], [0, 18, 28]])
    assert (pack.TAKEOFF_S, pack.LANDING_S, pack.DETECT_S, pack.DIVERT_S, pack.GOAROUND_S) == (75, 105, 15, 180, 60)
    return ps.run.rows_for([ps.D], 1, ps.NAMES)


@lru_cache(None)
def battery(packs, series):
    cells = packs * series
    protection = pack.housing("stack", packs, cells, 1)
    extra = (packs - 4) * (pack.PACK_EXTRA_KG[1] - pack.PARTS["monitoring board, sense wires"][0][1])
    mass = cells * pack.CELL["kg"] + sum(protection.values()) + extra
    return dict(n=cells, kg=mass, cells_kg=cells * pack.CELL["kg"], parts=protection, switches_kg=extra,
                stacks_per_pack=int(pack._stacks(series)), full_V=4.2 * series,
                min_V=max(am.FLOOR_V, ps.FLOOR * series))


@lru_cache(None)
def tested_blade(x):
    group, design, foil = x.blade.split("/")
    if group=="span":
        pitch,twist,taper,bend,curve,collective = map(float,design.split(","))
        down=ASSUMPTIONS[x.body][1]
        target=(1.+down)*280*m.G/N
        k=max(float(a.interaction(x.phase,method)) for method in ("area","contracted"))
        inflow=(k-1./k)*math.sqrt(target/(2*a.DISC*ps.HOT))
        # Integral of the added chord terms over [.25,1] is exactly zero.
        chord=target/(ps.COOL*a.DISC*x.tip**2*x.loading)*math.pi*a.D/6.
        return dict(pitch75=pitch,twist=twist,taper=taper,bend=bend,curve=curve,
                    collective=collective,target_N=target,axial_m_s=inflow,
                    points={"isolated":dict(chord_m=chord)})
    ref = json.loads((OUT/"endurance_retained.json").read_text())["trials"][design]["layout"]
    for k in ("body", "phase", "tip", "loading"):
        assert getattr(x, k) == ref[k], (k, x.blade)
    b = json.loads((OUT/f"endurance_{group}.json").read_text())["records"][design][foil]
    assert b["valid"]
    return b


def cost(x, *, legacy=False, hover_points=None):
    cd, download, profile, induced = ASSUMPTIONS[x.body]
    tr = a.allocation(x.phase, a.ALTERNATING if x == ORIGINAL else a.COUNTER)
    geom = a.geometry_budget(x.phase)
    fork = 0. if legacy else float(geom["right_angle_fork_extra_kg"])
    bat = battery(x.packs, x.series)
    # Worst hover torque in either overlap treatment sizes the physical gear.
    k = max(float(a.interaction(x.phase, which)) for which in ("area", "contracted"))
    design = ps.Design(tip=x.tip, loading=x.loading, gear=x.ratio, kg=x.motor, esc_min=x.esc,
                       copper=x.cu, iron=x.fe, box_loss=x.friction, area_fraction=1., coax=k,
                       cda=cd, download=download, profile=profile, induced=induced,
                       kit=x.kit + fork + bat["kg"] - ps.PACK)
    hw = ps.hardware(design)
    peak = max(m.THRUST_MARGIN, 1.1 * tr["peak"])
    assert abs(peak - hw["peak"]) < 1e-8
    ref_power = hw["peak_W"]
    if x.blade:
        # Price the larger physical gear once. Apply the NDARC relation with
        # each tested point's own rpm. For sizing retain the greater charge
        # with and without any high-speed mass credit.
        points = tested_blade(x)["points"] if hover_points is None else hover_points
        r0 = hw["omega"] * np.sqrt(ps.COOL/ps.HOT)
        norms = [(points[s]["shaft_W"] * peak**1.5 * np.sqrt(ps.HOT/ps.COOL)/ref_power,
                  points[s]["rpm"] * np.pi/30/r0) for s in ("clean", "tripped")]
        tested_box = max([1.] + [p**.78137 * w**(-.70787) for p,w in norms])
        factor = max([1.] + [p / min(w, 1.) for p, w in norms])
        old = hw["box"]
        hw["box"] *= max(tested_box, factor**.78137)
        hw["installed"] += N*(hw["box"]-old)
        hw["peak_W"] *= factor
    cap = x.ratio * x.motor * m.TORQUE_NM_KG[1] * min(1., (x.motor / m.SMALL_KG)**(1/3))
    pieces = {k: ps.MASS[k] for k in ("pilot", "parachute", "body", "systems")}
    pieces.update(battery=bat["kg"], booms=hw["boom"], fork=fork, kit=x.kit,
                  blades=ps.MASS["rotor"] + hw["blade_increment"], motors=x.motor * N,
                  controllers=hw["esc"] * N, wiring=(x.motor + hw["esc"]) * N * .1, gears=hw["box"] * N)
    kg = math.fsum(pieces.values())
    assert abs(kg - hw["installed"]) < 1e-7
    allowance = {} if not x.blade else dict(dynamic_rpm_kg=N*old*(tested_box-1.),
                                            charged_kg=N*(hw["box"]-old), friction_scale=factor)
    return dict(components_kg=pieces, kg=kg, margin_kg=280 - kg, capacity_Nm=cap, rating_allowance=allowance,
                rating_W=hw["esc"] * m.ESC_W_KG[1], shaft_rating_W=hw["peak_W"],
                trim={k: tr[k] for k in ("peak", "induced", "heat", "residual")},
                peak=peak, pack=bat, span_m=geom["diameter_m"], blade_ratio=hw["weight_ratio"],
                ct=280 * m.G * (1 + download) / (ps.COOL * a.AREA * x.tip**2))


@lru_cache(None)
def flow(body, phase, offset, regime):
    """Max over phase-specific disturbances, not over selectable hardware.
    Shaft and copper draw increase monotonically with the induced velocity.
    """
    cd, download, _, _ = ASSUMPTIONS[body]
    if regime == "nominal":
        angles, skew, methods, n = [0.], [1.5], ["area"], 64
    elif regime == "envelope":
        angles, skew = np.arange(-15, 15.01, .25), np.linspace(1.35, 1.65, 13)
        methods, n = ["area", "contracted"], 64
    elif regime == "interleaved":
        angles, skew = np.arange(-14.875, 15., .25), np.arange(1.3625, 1.65, .025)
        methods, n = ["area", "contracted"], 112
    elif regime.startswith("paired/"):
        from scipy.stats import qmc
        _, seed, location = regime.split("/")
        u, v = qmc.Sobol(d=2, scramble=True, seed=int(seed)).random_base2(10).T
        # Matched disturbances. Sample the full envelope, the interior and
        # both yaw shoulders without changing the original required grid.
        lo, hi = {"full":(0.,15.),"inner":(0.,7.5),"edge":(12.5,15.)}[location]
        y = np.where(u<.5,-1.,1.)*(lo+(hi-lo)*np.abs(2*u-1.)) + offset-phase/2
        sk = 1.35+.30*v
        methods,n = ["area","contracted"],96
    else:
        raise KeyError(regime)
    if not regime.startswith("paired/"):
        y, sk = np.meshgrid(np.asarray(angles) + offset - phase/2, skew)
    xyz = a.positions(phase, y.ravel())
    k2 = max(float(a.interaction(phase, method))**2 for method in methods)
    result = []
    for rho, v in zip(WEATHER, DUTY):
        blend, far = a.airloads(xyz, cd, download, rho, v, sk.reshape(-1, 1), n=n)
        result.append((1 - blend[0]) * k2 + blend[0] * far.max(0))
    return np.array(result)


def loads(x, hw, regime, *, sections=80, hover_points=None, forward=None):
    cd, d, profile, induced = ASSUMPTIONS[x.body]
    wake = flow(x.body, x.phase, x.yaw_offset, regime)
    rho = np.asarray(WEATHER)[:, None]
    scale = np.sqrt(ps.COOL / rho)
    z = ps.Design(tip=x.tip * scale.T, loading=x.loading, cda=cd, profile=profile, induced=induced,
                  download=d, wake=wake.T)
    parts, slow, _ = ps.aero(z, rho.T, DUTY.T)
    shaft = parts.sum(0).T
    omega = x.tip * scale * slow.T / (a.D / 2)
    if x.blade:
        # Impose measured-section hover instead of stacking two wake debits.
        # Mild-day scaling is a model assumption. Forward loads stay a separate hypothesis.
        hover = tested_blade(x)["points"] if hover_points is None else hover_points
        conditions = ("clean",) if regime == "nominal" else ("clean", "tripped")
        points = [hover[s] for s in conditions]
        # Highest shaft work and highest DC demand can occur on different
        # surfaces. Keep each measured load and its RPM paired, including
        # the small difference in speed-dependent iron loss at mild density.
        for i,density in enumerate(WEATHER):
            sc = np.sqrt(ps.HOT / density)
            candidates = [dict(shaft_W=p["shaft_W"]*sc, rpm=p["rpm"]*sc) for p in points]
            obs = max(candidates, key=lambda p: translate_hover(x,hw,p)["bus_W"])
            shaft[i,0] = obs["shaft_W"] * N
            omega[i,0] = obs["rpm"] * np.pi/30
    if x.cross:
        table = cross_trim(x, regime, n=sections) if forward is None else forward
        shaft[:, 1:] += table["extra_W"]
        omega[:, 1:] = table["omega"]
    rate = x.ratio * omega
    box = N * hw["shaft_rating_W"] * omega / (x.tip / (a.D / 2)) if x.ratio > 1 else np.zeros_like(shaft)
    gear = box * x.friction
    c = x.cu / (N * x.motor**(5/3) * rate**2)
    copper = c * (shaft + gear)**2
    iron = N * x.fe * x.motor * rate
    total = shaft + gear + copper + iron
    tr = hw["trim"]
    factor = 1 + ((tr["induced"] - 1) * shaft[1, 0] +
                  (tr["heat"] - 1) * c[1, 0] * shaft[1, 0]**2) / total[1, 0]
    # Exposure is the unpriced increase to the project friction upper value.
    # delta electrical watts = dG*(1+2c*(shaft+gear)) + c*dG^2.
    dg = box[0] * max(m.GEAR_LOSS[2] - x.friction, 0.)
    linear = dg * (1 + 2 * c[0] * (shaft[0] + gear[0]))
    quadratic = c[0] * dg**2
    torque = (hw["peak"] * shaft[:, 0] + gear[:, 0]) / (N * omega[:, 0])
    peak = torque * omega[:, 0] * np.sqrt(hw["peak"])
    if x.blade:
        # The highest-torque state need not be the highest-power one.
        all_hover = [translate_hover(x, hw, v) for v in points]
        torque = np.append(torque, [v["torque_Nm"] for v in all_hover])
        peak = np.append(peak, [v["torque_Nm"]*v["rpm"]*np.pi/30*np.sqrt(hw["peak"]) for v in all_hover])
        np.testing.assert_allclose(total[0, 0]+am.AUX, max(z["bus_W"] for z in all_hover), atol=.01)
    r = dict(hot_W=total[0], mild_W=total[1], fault_W=total[0, [0, 2]] * factor)
    return dict(**r, **am.metrics(r, a.REFERENCE), wake=wake,
                parts_W=dict(shaft=shaft, gear=gear, copper=copper, iron=iron),
                rpm=rate * 30/np.pi, peak_Nm=max(torque), peak_W=max(peak),
                torque_margin_Nm=hw["capacity_Nm"] - max(torque), esc_margin_W=hw["rating_W"] - max(peak),
                linear_J=linear @ ps.LOADS, quadratic_J=quadratic @ ps.LOADS,
                max_advance=np.max(DUTY / (omega*a.D/2)),
                max_loading=np.max(x.loading / (omega*a.D/2/(x.tip*scale))**2))


def row_for(x, result, proto, *, resistance=1., extra_V=0., bus=am.FLOOR_V, aux=am.AUX):
    """Cell state rows. Preserve W at the original aircraft bus, including one lost pack."""
    b = battery(x.packs, x.series)
    row = am.battery_row(result, proto, aux=aux)
    row, info = am.restrung(row, {"installed_kg": ps.PACK}, x.packs, x.series)
    assert abs(info["kg"] - b["kg"]) < 1e-7
    row["v_min"][:] = max(b["min_V"] / x.series + extra_V, bus / x.series)
    for key in ("r", "r_takeoff"):
        row[key] *= resistance
    # Independent power and mission check. Keep accessories off the 110% multiplier.
    for i, name in enumerate(ps.NAMES):
        hover, loiter, divert = result["hot_W" if pack.CASES[name]["rho"] == ps.HOT else "mild_W"]
        cells = x.packs * x.series
        available = cells - (x.series if name == "pack out" else 0)
        values = [row["p_hover"][i] * cells, row["p_cruise"][i] * cells]
        if name == "motor out":
            hover_out, divert = result["fault_W"]
        else:
            hover_out = hover
        expected = [hover + aux, loiter + aux, hover_out + aux, divert + aux, 1.1 * hover_out + aux]
        mult = available * row["land"][i]
        values += [mult * row[key][i] for key in ("p_hover", "p_divert")]
        values += [values[-2] * row["approach"][i]]
        np.testing.assert_allclose(values, expected, rtol=1e-12)
        assert np.isclose(row["v_min"][i] * x.series, max(b["min_V"] + x.series * extra_V, bus))
        assert row["soc_min"][i] == (.05 if row["divert"][i] else .20)
        assert row["t_max"][i] == 60 and row["t0"][i] == 25
        assert row["goaround"][i] != row["divert"][i]
    return row


def defects(x, hw, result, legacy=False, *, sections=80, forward=None):
    checks = {
        "gross_kg": hw["margin_kg"], "shaft_torque_Nm": result["torque_margin_Nm"],
        "esc_power_W": result["esc_margin_W"], "blade_loading_CT": m.CT_MAX - hw["ct"],
        "span_m": 5. - hw["span_m"], "charge_V": 450. - hw["pack"]["full_V"],
        "static_balance": 1.e-6 - hw["trim"]["residual"], "pilot": -abs(hw["components_kg"]["pilot"] - 95),
        "chute": hw["components_kg"]["parachute"] - 9.5,
        "esc_kg": x.esc - (.8 if legacy else 1.2), "kit_kg": x.kit - (0. if legacy else 1.),
        "isolation": x.packs - 5, "min_s": x.series - 84, "max_s": 107 - x.series,
    }
    for u in ("hot_W", "mild_W", "fault_W"):
        if not np.all(np.isfinite(result[u])) or min(result[u]) <= 0:
            raise ArithmeticError(u)
    if x.cross:
        f = cross_trim(x, result["regime"], n=sections) if forward is None else forward
        checks.update(forward_support=float(f["valid"])-1, reaction_N=f["min_residual_N"])
        # Apply the same static per-rotor peak envelope to each forward point.
        shaft = result["parts_W"]["shaft"][:, 1:]
        gear = result["parts_W"]["gear"][:, 1:]
        omega = result["rpm"][:, 1:] * np.pi/30/x.ratio
        req = hw["peak"]*shaft + gear
        checks["forward_torque_Nm"] = hw["capacity_Nm"]-np.max(req/(N*omega))
        checks["forward_esc_W"] = hw["rating_W"]-np.max(req*np.sqrt(hw["peak"])/N)
    return {k: v for k, v in checks.items() if not np.isfinite(v) or v < -1.e-8}


@lru_cache(None)
def arithmetic():
    path = Path.home()/".agents/skills/relentless-objective/scripts/score.py"
    spec = importlib.util.spec_from_file_location("relentless_arithmetic", path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper.score


@lru_cache(maxsize=1)
def centered_installation():
    return float(cost(Layout())["kg"])


def comparison_mass(d):
    """Use the full installation even when replaying the earlier cost-free fork."""
    hw = d["hardware"]
    x = Layout(**d["layout"])
    kg = math.fsum(hw["components_kg"].values())
    if not math.isclose(kg, hw["kg"], abs_tol=1.e-7):
        raise ValueError("Component and gross mass disagree")
    if x == PRIOR:
        # Only the historical reference was simulated with an unpriced fork.
        # Preserve its flight times as a stretch comparison with installed costs.
        return centered_installation()
    return kg


def case_seconds(q):
    """Use independently checked reductions only on the limiting path."""
    t = q["time"]
    cases = t["cases_s"].copy()
    if "checked_s" in q:
        assert 0 <= q["checked_s"] <= min(cases.values())
        cases[t["limiting_case"]] = q["checked_s"]
    return cases


def compare(base, new, regimes=MEASURES, tolerance=10., *, price=True):
    """Scalar worst by mission, plus case-specific regression checks. Inputs already measured."""
    names = [f"{r}/{cn}" for r in regimes for cn in ps.NAMES]
    terms = dict(linear_J=dict(mode="above", anchor=0, scale=H_LOITER, l1=1, l2=0),
                 root_quadratic_J=dict(mode="above", anchor=0, scale=math.sqrt(H_LOITER), l1=0, l2=1))
    def data(d):
        rows = {}
        kg = comparison_mass(d)
        for key in regimes:
            q = d["conditions"][key]
            for cn, seconds in case_seconds(q).items():
                rows[f"{key}/{cn}"] = dict(seconds=float(seconds),
                    valid=int(not q["defects"] and seconds >= 180.), installed_kg=kg,
                    linear_J=float(q["linear_J"]), root_quadratic_J=math.sqrt(q["quadratic_J"]))
        return dict(protocol=CHALLENGE, cases=rows)
    b, c = data(base), data(new)
    floor = min(v["seconds"] for v in b["cases"].values()) * .02
    rules = dict(protocol=CHALLENGE, objective="seconds", cases=names, unit="s", aggregate="worst",
                 direction="max", min_gain=floor, max_regression=0.,
                 bounds=dict(valid=[1, 1], installed_kg=[0, 280]), penalties=terms)
    if not price:
        for term in terms.values():
            term.update(l1=0, l2=0)
    score = arithmetic()(rules, b, c, tolerance)
    if score["status"] == "INFEASIBLE_BASELINE":
        score.update(reference_kg=comparison_mass(base),
                     descriptive_gap_s=min(r["seconds"] for r in c["cases"].values())-
                                       min(r["seconds"] for r in b["cases"].values()))
    return json.loads(json.dumps(score, default=float))


def score_batch(trials, incumbent="H", regimes=MEASURES):
    """Original H, a descriptive stretch benchmark and one controlling feasible incumbent."""
    refs = tuple(dict.fromkeys((*PREVIOUS, incumbent)))
    base = trials[incumbent]
    if compare(base,base,regimes)["status"] == "INFEASIBLE_BASELINE":
        raise ValueError(f"Ineligible incumbent {incumbent}")
    for name,d in trials.items():
        for ref in refs:
            if ref in trials:
                series = {w:compare(trials[ref],d,(w,)) for w in regimes}
                series["both"] = compare(trials[ref],d,regimes)
                d["vs_"+ref] = series
        d["incumbent"] = incumbent
        d["comparison_kg"] = comparison_mass(d)
        if name in refs:
            d["status"] = "stretch" if name=="centered" else "reference"
            continue
        states = {q["status"] for q in d["vs_"+incumbent].values()}
        d["status"] = next((s for s in ("REJECTED","INCONCLUSIVE","TRADEOFF","SHORTLIST") if s in states))


def trial(x, legacy=False, levels=MEASURES):
    hw = cost(x, legacy=legacy)
    d = dict(layout=asdict(x), hardware=hw, conditions={})
    for w in levels:
        q = loads(x, hw, w)
        q["regime"] = w
        if x.cross:
            q["trim_detail"] = cross_trim(x,w)
        q["defects"] = defects(x, hw, q, legacy=legacy)
        d["conditions"][w] = q
    return d


def mass_fit(x, reserve=.10):
    # Round installed motor mass down to 10 g, never below a physically tested choice by a silent resize.
    hw = cost(x)
    amount = x.motor + (hw["margin_kg"] - reserve)/(N * 1.1)
    return replace(x, motor=max(.1, math.floor(amount * 100 + 1e-7) / 100))


def pilot():
    common = Layout(ratio=8.)
    return {
        "six": ("centered", "isolation", "A smaller disconnected share may help, but the fixed bus and housing likely dominate.",
                mass_fit(replace(common, packs=6, series=84, loading=.105))),
        "fork": ("centered", "installation", "Reprice direct drive. Expect a mass failure of about 6 kg.", Layout()),
        "Hgear": ("H", "drive", "Ordinary losses, 8x gear on H without improving drag or blades. Test a 30 s gain.",
                  mass_fit(replace(common, body="H", phase=0., loading=.10))),
        "middle": ("H", "integration", "Price moderate fairing and phase plus stock blade coefficients. Seek 120 s on H.",
                   mass_fit(replace(common, body="middle", loading=.105))),
        "matched": ("centered", "drive", "Keep tip speed and chord. Gear mass funds the fork, but losses may consume the gain.",
                    mass_fit(common)),
        "cells": ("matched", "battery", "Add four cells per pack. Expect order 90 s before paying for motor downsizing.",
                  mass_fit(replace(common, series=105))),
        "slow": ("matched", "blade", "Reduce profile work with a wider slower rotor. Seek 30 s after blade mass.",
                 mass_fit(replace(common, tip=120., loading=.10))),
        "joint": ("slow", "integration", "Recover the four rows by reducing chord. Seek another 50 s.",
                  mass_fit(replace(common, tip=120., loading=.11, series=105))),
        "wide": ("joint", "geometry", "Trade split-arm mass for less coaxial loss. Seek 40 s on adverse heading.",
                 mass_fit(replace(common, phase=30., tip=125., loading=.11, series=105))),
        "narrow": ("joint", "geometry", "Save structure and loiter work despite higher hover. Test 40 s gain.",
                   mass_fit(replace(common, phase=15., tip=125., loading=.11, series=105))),
        "six_to_one": ("slow", "gearing", "Reduce RPM losses with the lower ratio while retaining peak torque.",
                       mass_fit(replace(common, tip=120., loading=.10, ratio=6.))),
        "low_loss": ("joint", "assumptions", "Repeat the earlier optimistic 5/.40/.02 coefficients to bound the value of hardware.",
                     mass_fit(replace(common, tip=120., loading=.11, series=105, cu=5., fe=.4, friction=.02))),
    }


def run_batch(options, proto, label, *, add_controls=True, dt=1.25, mark=5., incumbent="H"):
    start = time.perf_counter()
    trials = {}
    if add_controls:
        for name, x in zip(PREVIOUS, (ORIGINAL, PRIOR)):
            trials[name] = trial(x, True)
    for name, (parent, mechanism, forecast, x) in options.items():
        d = trial(x)
        d.update(parent=parent, mechanism=mechanism, forecast=forecast)
        trials[name] = d
    runs = []
    for name, d in trials.items():
        for regime, r in d["conditions"].items():
            x = Layout(**d["layout"])
            runs.append((name, regime, row_for(x, r, proto)))
    if add_controls:
        e = trials["centered"]["conditions"]
        for regime, key in zip(MEASURES, ("centered", "envelope_15_0.15")):
            for k in ("bus_W", "mild_W"):
                np.testing.assert_allclose(e[regime][k], REFERENCE[key][k], atol=1.e-5)
        np.testing.assert_allclose(trials["H"]["conditions"]["nominal"]["bus_W"],
                                   REFERENCE["H"]["bus_W"], atol=.2)
        # A shortcut deletes the hold and buys 180 s on paper. It must never earn a score.
        assert defects(Layout(), cost(Layout()), e["nominal"])["gross_kg"] < -6
        assert ps.HOLD == 180 and all(s[2]["v_min"].min() >= ps.FLOOR - 1.e-12 for s in runs)
    scores = ps.score_rows(runs, dt, mark)
    for name, d in trials.items():
        x = Layout(**d["layout"])
        for regime, r in d["conditions"].items():
            r["time"] = scores[name][regime]
            r["time"]["floor_after_wire_V"] = float(x.series * next(row["v_min"][0]
                                                    for n, w, row in runs if n == name and w == regime))
        if name == "centered" and dt == 1.25 and mark == 5.:
            for w, ref in zip(MEASURES, ["centered", "envelope_15_0.15"]):
                assert d["conditions"][w]["time"]["cases_s"] == REFERENCE[ref]["battery"]["cases_s"]
        if name == "H" and dt == 1.25 and mark == 5.:
            assert d["conditions"]["nominal"]["time"]["cases_s"] == REFERENCE["H"]["battery"]["cases_s"]
    if add_controls:
        score_batch(trials,incumbent)
    info = dict(**EVIDENCE, batch=label, designs=len(options), weather_and_failure_rows=len(runs)*6,
                step_s=dt, mark_s=mark, budget_usd=0, trials=trials, wall_s=time.perf_counter()-start)
    return info


def show(info):
    for name, d in info["trials"].items():
        qs = d["conditions"]
        q = qs["envelope"]
        z = d.get("vs_"+d.get("incumbent","H"), {}).get("both", {})
        print(name, *[str(int(i["time"]["planned_s"])) for i in qs.values()], d.get("status", "-"),
              "minimum cut %.2f%%, margin %.2f kg %.2f Nm, priced %.1f s, stress %.1f s" %
              (q["strict_pct"], d["hardware"]["margin_kg"], q["torque_margin_Nm"],
               (q["linear_J"] + q["quadratic_J"])/H_LOITER, z.get("stressed_gain", float("nan"))),
              q["time"]["limiting_case"], q["time"]["limit"], list(q["defects"]))
    print("elapsed %.2f s" % info["wall_s"])


def stage1(proto):
    info = run_batch(pilot(), proto, "first")
    ps.save(OUT / "endurance_first.json", info)
    show(info)


def retests(proto):
    old = pilot()
    wide = old["wide"][-1]
    joint = old["joint"][-1]
    more_torque = replace(wide, motor=.60)
    smaller = replace(joint, series=104, motor=.65)
    lighter = replace(old["matched"][-1], motor=.63)
    options = {
        "wide60": ("wide", "retune", "Ten grams per motor should recover 0.48 Nm without crossing 280 kg.", more_torque),
        "shorter": ("joint", "integration", "Use 104s for +60 g of motor each. Estimate 1660 s without relaxing torque.", smaller),
        "speed_loss": ("matched", "motor sizing", "Use 630 g motors at fixed ratio, speed, and cells to reduce speed losses.", lighter),
    }
    info = run_batch(options, proto, "near-miss")
    ps.save(OUT / "endurance_retest.json", info)
    show(info)


PHASES = (0., 7.5, 15., 18.75, 22.5, 26.25, 30., 37.5, 45.)
AXES = ((1., 3., 4., 5., 6., 7., 8.),
        (96., 101., 106., 111., 116., 120., 123., 125., 130., 140., 150., 160.),
        (.08, .09, .10, .11), (95, 99, 101, 103, 104, 105), (0, 1, 2, 3))
# Separate excess-loss scenario from the ordinary range. Never rank as a hardware improvement.
LOSS_MAP = {"standard": (6.5, .50, .03), "favorable": (5., .40, .02)}


def grid_slice(body, phase, loss):
    """Vectorized copy of the scalar accounting, compared against the latter on every replay."""
    axes = AXES if loss == "standard" else (AXES[0][-3:], *AXES[1:])
    ratio, tip, load, series, mode = [v.ravel() for v in np.meshgrid(*axes, indexing="ij")]
    cu, fe, friction = LOSS_MAP[loss]
    cd, down, profile, induced = ASSUMPTIONS[body]
    tr = a.allocation(phase)
    peak = max(m.THRUST_MARGIN, 1.1 * tr["peak"])
    geom = a.geometry_budget(phase)
    q = {}
    # Use the original fixed-pitch model. Keep both atmospheric densities.
    limits = []
    for regime in MEASURES:
        we = flow(body, phase, 0., regime)
        for i, (rho, v) in enumerate(zip(WEATHER, DUTY)):
            s = np.sqrt(ps.COOL / rho)
            z = ps.Design(tip=tip * s, loading=load, cda=np.full_like(tip, cd), profile=profile, induced=induced,
                          download=down, wake=we[i, :, None])
            parts, slow, _ = ps.aero(z, rho, v[:, None])
            shaft = parts.sum(0)
            omega = tip * s * slow / (a.D / 2)
            q[regime, i] = (shaft, omega, slow * s)
            limits.append(shaft[0] / omega[0])
    omega0 = tip / (a.D / 2)
    demand = np.maximum.reduce(limits) * peak / N
    peak_w = demand * omega0 * np.sqrt(peak)
    rpm = omega0 * np.sqrt(peak) * 30 / np.pi
    gear_mass = np.where(ratio > 1,
        .87 * .4536 * 95.7634 * (peak_w / 745.7)**.78137 * (ratio * rpm)**.09899 / rpm**.80686, 0.)
    torque = demand + np.where(ratio > 1, peak_w * friction / omega0, 0.)
    # Small motors have a lower specific torque. The three projected choices do
    # not buy relief from the torque check or the 280 kg weight cap.
    def required(t):
        u = t / (ratio * m.TORQUE_NM_KG[1])
        return np.maximum(u, m.SMALL_KG**.25 * u**.75)
    least = required(torque)
    chord = (1 + down) / 1.05 * (140. / tip)**2 * .09 / load
    blade = ps.MASS["rotor"] * np.maximum(1., chord**.9959 * (tip / 140.)**.6682)
    battery_kg = np.interp(series, AXES[3], [battery(5, i)["kg"] for i in AXES[3]])
    fixed = (battery_kg + blade + ps.MASS["booms"] + geom["right_angle_fork_extra_kg"] + 1. +
             sum(ps.MASS[k] for k in ("pilot", "parachute", "body", "systems")) + N * (1.1 * 1.2 + gear_mass))
    cap = (280. - fixed)/(1.1 * N)

    def mech(regime, i):
        shaft, omega, rate = q[regime, i]
        g0 = (ratio > 1) * N * peak_w * rate
        g = g0 * friction
        speed = ratio * omega
        return shaft, speed, g, g0
    sc, rpm_c, gc, _ = mech("envelope", 0)
    best = ((5/3) * cu * ((sc[1]+gc[1])/N)**2 / (fe * rpm_c[1]**3))**(3/8)
    high = np.floor((cap - .01) * 100)/100
    motor = np.select([mode == 0, mode == 1, mode == 2],
                      [np.ceil(least * 100)/100, np.ceil(required(1.10 * torque) * 100)/100,
                       np.ceil(np.maximum(least, best) * 100)/100], default=np.maximum(.10, high))
    mass = fixed + motor * N * 1.1
    capacity = ratio * motor * m.TORQUE_NM_KG[1] * np.minimum(1., (motor/m.SMALL_KG)**(1/3))
    ct = 280 * m.G * (1 + down) / (ps.COOL * a.AREA * tip**2)
    ok = ((mass <= 280. + 1e-9) & (capacity >= torque - 1e-9) & (ct <= m.CT_MAX) &
          (torque * omega0 * np.sqrt(peak * ps.COOL/ps.HOT) <= 1.2 * m.ESC_W_KG[1]))
    vals = dict(phase=np.full_like(tip, phase), ratio=ratio, tip=tip, loading=load, series=series, mode=mode,
                motor=motor, margin_kg=280.-mass, torque_margin=capacity-torque,
                torque_fraction=capacity/torque-1, ok=ok)
    for regime in MEASURES:
        levels = []
        for i in (0, 1):
            shaft, speed, gear, base = mech(regime, i)
            factor = cu / (N * motor**(5/3) * speed**2)
            bus = shaft + gear + factor * (shaft + gear)**2 + fe * N * motor * speed
            levels.append(bus)
            if i == 0:
                dg = base * (.045 - friction)
                exposure = ps.LOADS @ (dg * (1 + 2 * factor * (shaft + gear)) + factor * dg**2) / H_LOITER
            else:
                failure = 1 + ((tr["induced"]-1)*shaft[0] + (tr["heat"]-1)*factor[0]*shaft[0]**2) / bus[0]
        powers = np.vstack([levels[0], levels[0][[0, 2]] * failure]) + am.AUX
        cut = 100 * (1.-(powers/a.BASE["bus_W"][:, None]).max(0))
        h, l, d = powers[:3]
        n = 5*series
        last = (1.10*h - .10*am.AUX) * 1.25
        end_load = last/n
        # Development-only interpolation of first-batch delivered Wh to late pack loss.
        # The short-string extrapolation is a ranking aid, never an acceptance criterion.
        usable = (26.86 - .035*(end_load-100) - .0006*(end_load-100)**2 -
                  20*np.maximum(0., am.FLOOR_V/series-ps.FLOOR))
        estimated = (3600 * n * usable - 75*h - 1.25*(15*h+180*d) - 105*last)/l + 180 - ps.HOLD
        vals.update({regime+"_s": estimated, regime+"_price": exposure, regime+"_pct": cut})
    return vals


def make_grid():
    start = time.perf_counter()
    raw = []
    for i, body in enumerate(ASSUMPTIONS):
        for phase in PHASES:
            for j, loss in enumerate(LOSS_MAP):
                if j and body != "stretch":
                    continue
                v = grid_slice(body, phase, loss)
                v.update(body=np.full(len(v["ok"]), i, dtype="int8"), loss=np.full(len(v["ok"]), j, dtype="int8"))
                raw.append(v)
        print(body, "screen wall s", round(time.perf_counter()-start, 1), flush=True)
    cols = {k: np.concatenate([d[k] for d in raw]) for k in raw[0]}
    assert len(cols["ok"]) == 248832
    cols["elapsed"] = np.asarray(time.perf_counter()-start)
    np.savez_compressed(OUT/"endurance_grid.npz", **cols)
    return cols


def to_design(vals, i):
    x = {k: float(vals[k][i]) for k in ("phase", "ratio", "tip", "loading", "motor")}
    cu, fe, friction = list(LOSS_MAP.values())[vals["loss"][i]]
    return Layout(**x, series=int(vals["series"][i]), cu=cu, fe=fe, friction=friction,
                  body=list(ASSUMPTIONS)[vals["body"][i]])


def screen_report(c):
    print("grid", len(c["ok"]), "feasible raw rows", sum(c["ok"]))
    for b, body in enumerate(ASSUMPTIONS):
        for loss in range(1 + (b == 2)):
            for condition, group in (
                ("direct", c["ratio"] == 1), ("2-5", (c["ratio"] > 1) & (c["ratio"] <= 5)),
                ("6-8", c["ratio"] >= 6),
                ("margin", (c["margin_kg"] >= 1) & (c["torque_fraction"] >= .10)),
                ("margin17", (c["margin_kg"] >= 1) & (c["torque_fraction"] >= .10) & (c["envelope_pct"] >= 17))):
                ix = np.flatnonzero(c["ok"] & (c["body"] == b) & (c["loss"] == loss) & group)
                if not len(ix):
                    continue
                i = ix[np.argmax(c["envelope_s"][ix])]
                x = to_design(c, i)
                print(body, loss, condition, len(ix), x.phase, x.ratio, x.motor, x.tip, x.loading, x.series,
                      "proxy %.0f/%.0f s %.2f%% %.2fkg %.1f%%" %
                      (c["nominal_s"][i], c["envelope_s"][i], c["envelope_pct"][i],
                       c["margin_kg"][i], 100*c["torque_fraction"][i]))


def unique_grid(c):
    ids = np.flatnonzero(c["ok"])
    keys = ["phase", "ratio", "tip", "loading", "motor", "series", "body", "loss"]
    _, first = np.unique(np.column_stack([c[k][ids] for k in keys]), axis=0, return_index=True)
    return ids[first]


def choose(c):
    """Archive alternatives by drivetrain, polar and slack, not just the largest proxy."""
    used = {x[-1] for x in pilot().values()}
    used.update({replace(pilot()["wide"][-1], motor=.60), replace(pilot()["joint"][-1], series=104, motor=.65),
                 replace(pilot()["matched"][-1], motor=.63)})
    out = {}
    ids = unique_grid(c)
    elapsed = c["envelope_s"]
    net = elapsed - 2 * c["envelope_price"]
    standard = c["loss"] == 0
    stretch = (c["body"] == 2) & standard
    slack = (c["margin_kg"] >= 1) & (c["torque_fraction"] >= .10)
    cut = c["envelope_pct"] >= 17.
    def one(label, mask, metric=elapsed):
        eligible = ids[mask[ids]]
        for i in eligible[np.argsort(-metric[eligible], kind="stable")]:
            x = to_design(c, i)
            if x in used:
                continue
            used.add(x)
            out[label] = ("H" if x.body != "stretch" else "centered", label,
                          f"Estimated {elapsed[i]:.1f} adverse seconds on the development energy surrogate.", x)
            break
    for b, label in enumerate(("H", "medium", "optimized")):
        family = (c["body"] == b) & standard
        one(label + "_direct", family & (c["ratio"] == 1))
        one(label + "_moderate", family & (c["ratio"] > 1) & (c["ratio"] <= 5))
        one(label + "_high", family & (c["ratio"] >= 6))
        one(label + "_stock_frame", family & (c["phase"] == 0), net)
        one(label + "_slack", family & slack, net)
    one("priced", stretch, net)
    one("robust17", stretch & slack & cut, net)
    one("loss17", (c["loss"] == 1) & cut, net)
    one("loss_slack", (c["loss"] == 1) & slack & cut, net)
    one("highest_cut", stretch, c["envelope_pct"])
    for g in (5, 6, 7, 8):
        one(f"slack_{g}", stretch & (c["ratio"] == g) & slack, net)
        one(f"ratio_{g}", stretch & (c["ratio"] == g) & cut)
    for series in (101, 103, 104, 105):
        one(f"string_{series}", stretch & (c["series"] == series) & cut, net)
    return out


def matched_screen(proto):
    with np.load(OUT/"endurance_grid.npz") as archive:
        c = dict(archive)
    options = choose(c)
    assert len(options) <= 32
    info = run_batch(options, proto, "retained")
    pool = unique_grid(c)
    info.update(rows=len(c["ok"]), feasible_rows=int(sum(c["ok"])), eligible_unique=len(pool),
                arithmetic_wall_s=float(c["elapsed"]))
    index = {to_design(c, i): i for i in pool}
    for label, (_, _, _, x) in options.items():
        i = index[x]
        d = info["trials"][label]
        d["screen_index"] = int(i)
        for w, q in d["conditions"].items():
            q["predicted_s"] = c[w+"_s"][i]
            np.testing.assert_allclose(
                [d["hardware"]["margin_kg"], q["strict_pct"], (q["linear_J"]+q["quadratic_J"])/H_LOITER],
                [c["margin_kg"][i], c[w+"_pct"][i], c[w+"_price"][i]], rtol=0., atol=1e-7)
            if w == "envelope":
                np.testing.assert_allclose(q["torque_margin_Nm"], c["torque_margin"][i], atol=1.e-7)
            assert not q["defects"]
    ps.save(OUT/"endurance_retained.json", info)
    show(info)


def blade_test(x, foil, n=96, tapers=(0.,), *, all_valid=False):
    """Re-trim the same blade using measured section curves, no further overlap debit."""
    cd, d, _, _ = ASSUMPTIONS[x.body]
    target = (1+d)*280*m.G/N
    k = max(float(a.interaction(x.phase, method)) for method in ("area", "contracted"))
    vin = (k-1/k) * math.sqrt(target/(2*a.DISC*ps.HOT))
    twist, taper = [u.flatten() for u in np.meshgrid(np.arange(0, 26, 2.), tapers)]
    controls = dict(n=n, tip=x.tip, loading=x.loading, download=d, taper=taper)

    def solve(state, pitches=None, external=0.):
        l, h = (-2., 20.) if pitches is None else (.8, 1.25)
        low, high = [np.full_like(twist, z) for z in (l, h)]
        for _ in range(21):
            u = (low + high)/2
            q = a.blade_station(foil, state, twist, u if pitches is None else pitches,
                                1. if pitches is None else u, external=external, **controls)
            under = q["thrust_N"] < target
            low, high = np.where(under, u, low), np.where(under, high, u)
        q["valid"] &= np.abs(q["thrust_N"] - target) < .02
        np.testing.assert_allclose(q["axial_W"] + q["swirl_W"] + q["profile_W"], q["shaft_W"], atol=.006, rtol=0)
        return u, q
    pitch, isolated = solve("clean")
    points = {"isolated": isolated}
    valid = isolated["valid"].copy()
    for state in ("clean", "tripped"):
        u, q = solve(state, pitch, vin)
        points[state] = q
        valid &= q["valid"]
    i = int(np.argmin(np.where(valid, points["clean"]["shaft_W"], np.inf)))
    if not valid.any():
        return dict(valid=False, n=n, clean_covered=int(points["clean"]["valid"].sum()),
                    tripped_covered=int(points["tripped"]["valid"].sum()),
                    clean_min_missing=float(min(points["clean"]["unmodeled_fraction"])))
    def entry(j):
        obs = {key: {k: float(np.asarray(v).reshape(-1)[j if np.size(v)>1 else 0]) for k, v in q.items() if k != "valid"}
               for key, q in points.items()}
        return dict(valid=True, n=n, valid_twists=int(valid.sum()), pitch75=pitch[j], twist=twist[j], taper=taper[j],
                    target_N=target, axial_m_s=vin, points=obs)
    return {f"{foil}|{j}":entry(j) for j in np.flatnonzero(valid)} if all_valid else entry(i)


def translate_hover(x, hw, obs):
    """Keep the physical gear, drive and duty. Recompute hover feasibility on an imposed axial inflow."""
    omega = obs["rpm"] * np.pi / 30
    friction = x.friction * hw["shaft_rating_W"] * (a.D/2) / x.tip if x.ratio > 1 else 0.
    shaft = obs["shaft_W"]
    peak = hw["peak"] * shaft / omega + friction
    drag_W = friction * omega
    loss = (x.cu * x.motor**(-5/3) * ((shaft + drag_W)/(omega*x.ratio))**2 +
            x.fe * x.motor * omega * x.ratio)
    bus = N * (shaft + drag_W + loss) + am.AUX
    return dict(shaft_W_each=shaft, rpm=obs["rpm"], bus_W=bus, hover_gate_W=a.CAP[0],
                hover_margin_W=a.CAP[0]-bus, torque_Nm=peak, torque_margin_Nm=hw["capacity_Nm"]-peak,
                rated_shaft_margin_W=hw["shaft_rating_W"] - hw["peak"]**1.5 * shaft * math.sqrt(ps.HOT/ps.COOL))


def polar_challenge(keys, *, n=96, all_foils=False):
    start = time.perf_counter()
    cases = json.loads((OUT/"endurance_retained.json").read_text())["trials"]
    foils = list(json.loads(a.POLARS.read_text())["airfoils"]) if all_foils else ["SD2030 (B)"]
    out, cache = {}, {}
    for key in keys:
        d = cases[key]
        x, hw = Layout(**d["layout"]), d["hardware"]
        out[key] = {}
        for foil in foils:
            sig = (x.body, x.phase, x.tip, x.loading, foil)
            if sig not in cache:
                cache[sig] = blade_test(x, foil, n)
            ans = cache[sig].copy()
            out[key][foil] = ans
            if ans["valid"]:
                ans["installed"] = {s: translate_hover(x, hw, ans["points"][s]) for s in ("clean", "tripped")}
                print(key, foil, "slope %.1f" % ans["twist"], *[
                    "%.0f bus, %.2f Nm spare" % (p["bus_W"], p["torque_margin_Nm"]) for p in ans["installed"].values()])
            else:
                print(key, foil, "unresolved", ans["clean_min_missing"])
    label = "full" if all_foils else "pilot"
    report = dict(**EVIDENCE, source=json.loads(a.POLARS.read_text())["source"], records=out, wall_s=time.perf_counter()-start)
    ps.save(OUT/f"endurance_blades_{label}.json", report)
    return report


PILOT_BLADES = ["optimized_high","ratio_8","priced","slack_8","optimized_slack","robust17",
                "loss17","loss_slack","ratio_7","H_high"]
FULL_BLADES = [k for k in PILOT_BLADES if k != "ratio_7"]
TAPERED = ["slack_8","optimized_slack","robust17","optimized_high"]


def taper_checks():
    start = time.perf_counter()
    cases = json.loads((OUT/"endurance_retained.json").read_text())["trials"]
    out = {}
    for key in TAPERED:
        d = cases[key]
        x, hw = Layout(**d["layout"]), d["hardware"]
        out[key] = {}
        for foil in ("SD2030 (B)", "E387 (E)"):
            r = blade_test(x, foil, 64, tapers=(.20,.4,.6))
            out[key][foil] = r
            if r["valid"]:
                r["installed"] = {k: translate_hover(x, hw, r["points"][k]) for k in ("clean","tripped")}
    ps.save(OUT/"endurance_taper.json", dict(**EVIDENCE, records=out, wall_s=time.perf_counter()-start))


def local_options():
    cases = json.loads((OUT/"endurance_retained.json").read_text())["trials"]
    choices = {}
    def add(label, ref, series, forecast, *, blade="taper", foil="E387 (E)", **edits):
        base = Layout(**cases[ref]["layout"])
        x = replace(base, blade=f"{blade}/{ref}/{foil}", series=series, **edits)
        choices[label] = (ref, "measured-section hover and rated gear", forecast, x)

    for ns in (103,104,105):
        add(f"straight_{ns}", "slack_8", ns, "Test series count at constant rotor and drive. Expect lower than 1645 s.")
    add("thin_104", "optimized_high", 104, "A 0.74 kg allowance may fail the measured load and torque test.")
    add("offset_103", "optimized_high", 103, "Fund a 650 g motor and the larger gear. Target 1600 s.", motor=.65)
    for ns in (102,103):
        add(f"center_{ns}", "optimized_slack", ns, "Seek 1550 s with torque margin on the .10 blade.")
        add(f"swept_{ns}", "robust17", ns, "Seek 1600 s with torque margin on the .11 blade.")
    add("seven", "robust17", 103, "Check 7x with similar delivered torque and lower specific losses.", ratio=7., motor=.71)
    add("control_104", "H_high", 104, "Original frame coefficients. Retain seven percent over H with a real blade proxy.",
        blade="blades_full", foil="SD2030 (B)")
    for name, ref in (("swept_low", "robust17"), ("offset_low", "optimized_high")):
        add(name, ref, 103, "Prior optimistic motor coefficients with all installation costs. Test 1700 s.",
            motor=.65 if ref == "optimized_high" else .64, cu=5., fe=.40, friction=.02)
    assert len(choices) == 13 and len({x[-1] for x in choices.values()}) == 13
    return choices


def local(proto):
    info = run_batch(local_options(), proto, "integrated")
    ps.save(OUT/"endurance_local.json", info)
    show(info)


UNCOVERED = {"neutral": (0., .04), "debit": (-.25, .08)}


def cross_trim(x, regime, n=80):
    """A controller tracks thrust by speed. The blade and all installed hardware stay fixed."""
    return _trim_curve(x.blade, x.body, x.phase, x.yaw_offset, x.tip, x.loading, x.cross, regime, n)


@lru_cache(None)
def _trim_curve(blade, body, phase, yaw, tip, loading, sensitivity, regime, n):
    x = Layout(body=body, phase=phase, tip=tip, loading=loading, blade=blade, yaw_offset=yaw)
    b = tested_blade(x)
    cd, down, profile, induced = ASSUMPTIONS[body]
    wake = flow(body, phase, yaw, regime)
    weight = 280*m.G*(1+down)
    u, h = UNCOVERED[sensitivity]
    radius = a.D/2
    r = .25 + .75*(np.arange(n)+.5)/n
    psi = np.sin((np.arange(2*n)+.5)*np.pi/n)[:, None]
    chord = b["points"]["isolated"]["chord_m"]*(1+b.get("taper",0.)*(.625-r)+b.get("curve",0.)*((.625-r)**2-.046875))
    theta = b["pitch75"] + b["twist"]*(.75-r) + b.get("bend",0.)*(.75-r)**2 + b.get("collective",0.)
    extra = np.zeros((2,2))
    rate = extra.copy()
    checks = []
    for i, (rho, speed) in enumerate(zip(WEATHER, DUTY)):
        ref = tip*np.sqrt(ps.COOL/rho)
        base = ps.Design(tip=ref, profile=profile, induced=induced, cda=cd, download=down, wake=wake[i], loading=loading)
        parts, f, _ = ps.aero(base, rho, speed)
        for j, v in enumerate(speed[1:], 1):
            drag = .5*rho*v*v*cd
            need = np.hypot(weight, drag)
            target = need/N
            axial = am.inflow(need * wake[i, j]/(2*rho*a.AREA), v) + v*drag/need
            ip = v*weight/need*psi
            area = .5*rho*3*chord*radius*.75/n/(2*n)
            # Trigger the same response for all cases. A missed control point never
            # receives credit for lower power. No extrapolated data are called measured.
            solutions = []
            for state in (["clean"] if regime=="nominal" else ["clean","tripped"]):
                curves = a.sections(blade.split("/")[-1].split("|")[0],state)
                def evaluate(fraction):
                    tangential = ref*fraction*r+ip
                    w = np.hypot(tangential,axial)
                    phi = np.arctan2(axial, tangential)
                    alpha = theta-np.degrees(phi)
                    cl, local_cd, inside = a.polar_at(curves,rho*w*chord/1.90e-5,alpha)
                    inside &= tangential>0
                    force = area*w**2
                    drag_weight = force*w
                    normal = np.where(inside,cl*np.cos(phi)-local_cd*np.sin(phi),u)
                    thrust = np.sum(force*normal)
                    work = np.sum(drag_weight*np.where(inside,local_cd,h))
                    return (thrust, work, inside.mean(), drag_weight[inside].sum()/drag_weight.sum(),
                            np.sum(force[inside]*normal[inside]), np.min(tangential))
                # Follow the first ascending crossing, bracketed before bisection.
                lo = .62
                hi = None
                for frac in np.linspace(.65, np.sqrt(m.THRUST_MARGIN), 23):
                    if evaluate(frac)[0] >= target:
                        hi = frac
                        break
                    lo = frac
                bracket = hi is not None
                if bracket:
                    for _ in range(17):
                        center = .5*(lo+hi)
                        if evaluate(center)[0] >= target:
                            hi = center
                        else:
                            lo = center
                else:
                    hi = lo
                thrust, work, covered, weighted, known, tmin = evaluate(hi)
                # Preserve at least the original profile work and charge the
                # greater of the measured+missing estimate and the new RPM polar.
                floor = need/N * (ref*hi) * profile * m._drag(loading/hi**2)/m._drag(.09)
                floor *= (1+4.65*(v/(ref*hi))**2)/(8*loading/hi**2)
                delta = max(0., N*1.1*max(work, floor)-parts[1,j])
                rpm = ref*hi/radius*30/np.pi
                point = dict(state=state, rho=rho, v=v, target_N=target, known_N=known, total_N=thrust,
                             residual_N=thrust-target, covered=covered, covered_work_fraction=weighted,
                             min_section_speed=tmin, profile_W=work, floor_W=floor, extra_shaft_W=delta,
                             rpm=rpm, before_rpm=ref*f[j]/radius*30/np.pi,
                             feasible=bool(bracket and 0 <= thrust-target < .01*target))
                checks.append(point)
                solutions.append(point)
            # Independent maxima prevent selecting the favorable surface once in flight.
            extra[i,j-1] = max(s["extra_shaft_W"] for s in solutions)
            rate[i,j-1] = max(s["rpm"] for s in solutions)*np.pi/30
    return dict(extra_W=extra, omega=rate, points=checks, valid=all(s["feasible"] for s in checks),
                min_residual_N=min(s["residual_N"] for s in checks))


def trim_options():
    selections = {}
    for key, (_, _, _, x) in local_options().items():
        if key in ("thin_104","seven","straight_103"):
            continue
        selections[key] = x
    for ref, name, foil in (("optimized_high","offset_fx","FX 63-137 (C)"),
                            ("robust17","swept_fx","FX 63-137 (C)"),
                            ("optimized_slack","center_fx","FX 63-137 (C)"),
                            ("optimized_high","offset_flat","E387 (E)"),
                            ("robust17","swept_flat","E387 (E)"),
                            ("optimized_slack","center_flat","E387 (E)"),
                            ("optimized_slack","center_sd","SD2030 (B)")):
        orig = json.loads((OUT/"endurance_retained.json").read_text())["trials"][ref]
        x = Layout(**orig["layout"])
        selections[name] = replace(x, blade=f"blades_full/{ref}/{foil}",
                                   series=102 if name=="center_sd" else 103,
                                   motor=.65 if ref=="optimized_high" else x.motor)
    return selections


def trim_batch(proto, choices, label="trimmed"):
    opts = {name+"_"+cross:(name,"forward thrust control",
             "Re-solving RPM can add several kW. Test for 2% after charging measured drag, unsupported stations and gearing.",
             replace(x,cross=cross)) for name,x in choices.items() for cross in UNCOVERED}
    info = run_batch(opts, proto, label)
    info["distinct_installations"] = len(choices)
    ps.save(OUT/f"endurance_{label}.json",info)
    for name in choices:
        d, alt = [info["trials"][name+"_"+cross] for cross in UNCOVERED]
        b = alt["conditions"]["envelope"]
        print(name, *[int(case["conditions"][w]["time"]["planned_s"]) for case in [d,alt] for w in MEASURES],
              "%.2fkg,%.2fNm,%.2f%%,%.0fW" % (alt["hardware"]["margin_kg"], b["torque_margin_Nm"],
              b["strict_pct"], b["bus_W"][1]), alt["vs_H"]["both"]["status"], list(b["defects"]), flush=True)
    print("Batch wall s", round(info["wall_s"],1))


def shape_search():
    """Choose a twist for duty work instead of a clean isolated hover minimum."""
    start = time.perf_counter()
    name, foil = "optimized_high", "FX 63-137 (C)"
    x = trim_options()["offset_fx"]
    shapes = blade_test(x, foil, n=96, tapers=(0., .2, .4, .6), all_valid=True)
    data = dict(**EVIDENCE, records={name:shapes})
    path = OUT/"endurance_shapes.json"
    ps.save(path,data)
    for handle, elt in shapes.items():
        y = replace(x, blade=f"shapes/{name}/{handle}", cross="debit")
        hw = cost(y)
        q = loads(y,hw,"envelope")
        q["regime"] = "envelope"
        elt["screen"] = dict(kg=hw["kg"], torque=hw["capacity_Nm"]-q["peak_Nm"],
                             reduction=q["strict_pct"], kWh=q["normal_kWh"], bus_W=q["bus_W"],
                             defects=defects(y,hw,q))
    data["wall_s"] = time.perf_counter()-start
    ps.save(path,data)
    good = [(k,v) for k,v in shapes.items() if not v["screen"]["defects"]]
    print(len(shapes), "in measured hover range,", len(good), "sized.")
    for key,v in sorted(good,key=lambda z:z[1]["screen"]["kWh"])[:9]:
        s = v["screen"]
        print(key, v["twist"],v["taper"],round(s["kg"],3),round(s["torque"],2),
              [round(t) for t in s["bus_W"]],round(s["kWh"],3),round(s["reduction"],2))


def final_options():
    # The 14 degree/radius shear was selected by adverse fixed-duty Wh, before battery replay.
    x = replace(trim_options()["offset_fx"],blade="shapes/optimized_high/FX 63-137 (C)|46")
    economy = replace(x,series=104,motor=.62)
    efficient = dict(cu=5.,fe=.4,friction=.02)
    return {"balanced":x, "extra":economy, "light":replace(x,series=102),
            "seven_ratio":replace(x,ratio=7.,motor=.70), "mid_ratio":replace(x,ratio=7.5),
            "balanced_hyp":replace(x,**efficient), "extra_hyp":replace(economy,**efficient)}
