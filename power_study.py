"""Exploratory heavy-SA88 power study. All powers refer to the electrical load bus.

Run with the project interpreter after batlib_flight.py. Geometry, diameter,
cell count, pilot, heavy housing and parachute are locked to H unless explicitly
reported as a diagnostic. No candidate is a propulsion or flight qualification.
"""

from __future__ import annotations

import itertools
import json
import os
from dataclasses import asdict, dataclass, replace

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from scipy.optimize import brentq

import batlib_flight as bat
import mission as m
import pack
import run

OUT = bat.OUT
H = bat.load_airframes()["H"]
D = H["aircraft"]
N, NS = D["n"], D["series"]
PACK = H["cells_kg"] + H["housing_kg"] + H["extra_switches_kg"]
MASS = D["masses"]
TARGET = np.array([H["hot"][k] for k in ("hover", "loiter", "cruise")])
LOW = np.array([H["mild"][k] for k in ("hover", "loiter", "cruise")])
STRESS = json.loads((OUT / "sa88_batlib.json").read_text())
HOLD = max(x["hold_s"] for x in STRESS["results"])
APPROACH = STRESS["lift"]
FLOOR = STRESS["floor_V"]
HOT, COOL = 1.10, m.RHO0
SPEED = [0.0, H["hot"]["v_loiter"], H["hot"]["v_cruise"]]
LOADS = np.array([75 + 105 * APPROACH, 1320 + HOLD, 0.0])
NAMES = list(pack.CASES)
VIEWS = ("hover", "loiter", "divert")


@dataclass(frozen=True)
class Design:
    """The modified component values are questions, never measured gains."""

    diameter: float = 1.0  # diameter and arm radius relative to H, same hub spacing in D
    tip: float = D["vtip"]
    gear: float = 1.0
    trim: str = "peak"
    kg: float = 0.0  # 0 sizes to required torque. A positive value fixes the installed motor.
    box_scale: float = 1.0
    box_loss: float = 0.03  # fraction of peak shaft W at hover RPM, not load efficiency
    copper: float = 6.5
    iron: float = 0.5
    esc_min: float = 0.8
    download: float = 0.05
    cda: float = 0.6
    profile: float = 0.010
    loading: float = 0.09
    area_fraction: float = 0.0  # share of the anchor rotor mass following the relative blade weight law
    induced: float = 1.15
    coax: float = 1.28
    extra: float = 1.10
    kit: float = 0.0  # total incremental mass of blade, fairing, control, cooling changes
    lift_share: float = 0.0  # hypothetical scheduled fraction of weight carried by a lifting brace
    lift_span: float = 5.0
    lift_e: float = 0.8
    lift_cd0: float = 0.014
    gross: float = 280.0
    frame_saving: float = 0.0
    # None uses the H wake model. Otherwise prescribe a diagnostic interaction factor at each speed.
    wake: tuple | None = None
    split: float = 0.0  # sensitivity on hover electrical power only, unavailable after a motor failure
    gap: float = 0.25


def aero(x, rho, speeds):
    """Same Glauert, fixed pitch, loading polar and far wake as mission.py.
    The returned power components include the forward-flight allowance once.
    """
    v = np.asarray(speeds, float)
    q = 0.5 * rho * v * v
    moving = v > 0.0
    W = x.gross * m.G
    q19 = 0.5 * HOT * SPEED[1] ** 2
    S = x.lift_share * W / (q19 * 0.90)
    lift = np.minimum(x.lift_share * W, q * S * 0.90)
    drag = q * (x.cda + S * x.lift_cd0) + lift**2 / (np.where(moving, q, 1.0) * np.pi * x.lift_span**2 * x.lift_e)
    thrust = (W - lift) * (1.0 + x.download)
    t = np.hypot(thrust, drag)
    vh2 = thrust / (2 * rho * (m._geometry(D)[0] * x.diameter**2))
    slow = m.slowing(x.tip, x.loading, vh2, v, drag / thrust)
    if x.wake is None:
        orig = m.COAX_GAP
        try:
            m.COAX_GAP = x.gap
            wake = m.wake_factor(D, v, vh2, drag / thrust, x.coax**2)
        finally:
            m.COAX_GAP = orig
    else:
        wake = np.asarray(x.wake)[: len(v)]
    vh = t / (2 * rho * (m._geometry(D)[0] * x.diameter**2)) * wake
    vi = np.sqrt(np.sqrt(v**4 / 4 + vh**2) - v**2 / 2)
    allowance = np.where(moving, x.extra, 1.0)
    u = x.tip * slow
    cd = x.profile * m._drag(x.loading / slow**2) / m._drag(0.09)
    losses = (
        np.stack([x.induced * t * vi, t * u * cd / (8 * x.loading / slow**2) * (1 + 4.65 * (v / u) ** 2), drag * v])
        * allowance
    )
    return losses, slow, wake


def hardware(x):
    """The project peak sizing is at 1.225 kg/m³. Cross-check hot torque separately."""
    shaft = float(aero(x, COOL, [0.0])[0].sum())
    fail, high, heat = m.motor_out("coax", N, x.trim)
    peak = max(m.THRUST_MARGIN, 1.1 * high)
    p = shaft / N * peak**1.5
    w = x.tip / (D["D"] * x.diameter / 2)
    torque = p / (w * np.sqrt(peak))
    kg = torque / (x.gear * m.TORQUE_NM_KG[1])
    min_kg = max(kg, m.SMALL_KG**0.25 * kg**0.75)
    esc = max(x.esc_min, p / m.ESC_W_KG[1])
    rpm = w * np.sqrt(peak) * 30 / np.pi
    box = (
        x.box_scale * 0.87 * 0.4536 * 95.7634 * (p / 745.7) ** 0.78137 * (x.gear * rpm) ** 0.09899 / rpm**0.80686
        if x.gear > 1
        else 0.0
    )
    boom = MASS["booms"] * x.diameter * peak / m.THRUST_MARGIN
    # Fixed count and planform shape. NASA NDARC relative blade mass at fixed flap frequency ratio.
    # No mass credit below the H reference, even for a narrower replacement.
    chord = x.gross / 280 * (1 + x.download) / 1.05 * (D["vtip"] / x.tip) ** 2 * 0.09 / x.loading / x.diameter
    weight_ratio = x.diameter**1.3371 * chord**0.9959 * (x.tip / D["vtip"]) ** 0.6682
    blade = MASS["rotor"] * x.area_fraction * max(weight_ratio - x.diameter**2.5, 0.0)
    fixed = (
        blade
        + MASS["rotor"] * x.diameter**2.5
        + PACK
        + boom
        + x.kit
        - x.frame_saving
        + sum(MASS[k] for k in ("pilot", "body", "systems", "parachute"))
    )
    cap = ((x.gross - fixed) / N - box) / 1.1 - esc
    motor = x.kg if x.kg else min_kg
    drive = N * ((motor + esc) * 1.1 + box)
    return {
        "chord": chord,
        "weight_ratio": weight_ratio,
        "blade_increment": blade,
        "motor": motor,
        "min_motor": min_kg,
        "max_motor": cap,
        "box": box,
        "esc": esc,
        "torque": torque,
        "peak_W": p,
        "peak": peak,
        "omega": w,
        "boom": boom,
        "drive": drive,
        "installed": fixed + drive,
        "margin_kg": x.gross - fixed - drive,
        "fail": fail,
        "heat": heat,
    }


def point(x, hw, rho, speeds):
    loads, slow, wake = aero(x, rho, speeds)
    shaft = loads.sum(axis=0)
    kg = hw["motor"]
    rate = hw["omega"] * x.gear * slow
    cu = N * x.copper * kg ** (-5 / 3) * (shaft / N / rate) ** 2
    fe = N * x.iron * kg * rate
    box = N * x.box_loss * hw["peak_W"] * slow if x.gear > 1 else np.zeros_like(rate)
    raw = shaft + cu + fe + box
    # Do not use the upper/lower RPM saving in translation or when one motor is lost.
    bus = raw * np.where(np.asarray(speeds) == 0.0, 1.0 - x.split, 1.0)
    factor = (hw["fail"] * shaft[0] + hw["heat"] * cu[0] + fe[0] + box[0]) / raw[0]
    return bus, factor, np.vstack([loads, cu, fe, box]), slow, wake


def performance(x):
    hw = hardware(x)
    hot, _, parts, slow, wake = point(x, hw, HOT, SPEED)
    low, factor, _, _, _ = point(x, hw, COOL, [0.0, H["mild"]["v_loiter"], H["mild"]["v_cruise"]])
    ratio = hot / TARGET
    fault = ratio[[0, 2]] * factor / H["motor_multiplier"] / [1.0 - x.split, 1.0]
    worst = max(max(ratio), max(fault))
    ct = x.gross * m.G * (1 + x.download) / (HOT * (m._geometry(D)[0] * x.diameter**2) * x.tip**2)
    hot_tau = parts[:3, 0].sum() / N / hw["omega"] * hw["peak"]
    torque_capacity = x.gear * hw["motor"] * m.TORQUE_NM_KG[1] * min(1.0, (hw["motor"] / m.SMALL_KG) ** (1 / 3))
    ok = (
        hw["margin_kg"] >= -1.0e-8
        and hw["motor"] >= hw["min_motor"] - 1.0e-8
        and ct <= m.CT_MAX
        and x.gross <= 280.0
        and x.diameter <= 1.0
    )
    advance = np.array(SPEED) / (x.tip * slow)
    equivalent_loading = x.loading / (slow**2)
    return {
        "advance": advance,
        "implied_loading": equivalent_loading,
        "design": asdict(x),
        "hardware": hw,
        "hot_W": hot,
        "mild_W": low,
        "parts_W": parts,
        "rpm_fraction": slow,
        "wake": wake,
        "motor_factor": factor,
        "ratio": ratio,
        "motor_out_ratio": fault,
        "worst_ratio": worst,
        "energy_kWh": hot @ LOADS / 3.6e6,
        "energy_ratio": hot @ LOADS / (TARGET @ LOADS),
        "ct_hot": ct,
        "hot_torque_Nm": hot_tau,
        "available_Nm": torque_capacity,
        "hot_torque_ok": hot_tau <= torque_capacity,
        "sized": ok,
        "power_target": worst <= 0.83 + 1.0e-10,
        "energy_target": hot @ LOADS <= 0.83 * (TARGET @ LOADS) + 1.0e-8,
    }


def budget(x):
    """Fix all other parts first. Spend spare mass on active motor, up to the gross limit."""
    hw = hardware(x)
    return replace(x, kg=max(hw["min_motor"], hw["max_motor"]))


# Keep H motors installed for the one-lever sensitivities.
H0 = Design()
FIX = replace(H0, kg=H["aircraft"]["masses"]["drive"] / N / 1.1 - 0.8)
AIR = Design(profile=0.008, cda=0.50, download=0.02, kit=1.0)
# A complete engineering target, with an on-board mass charge. All changed values are hypotheses.
TEST = replace(
    AIR, gear=6.0, tip=120.0, loading=0.10, area_fraction=1.0, esc_min=1.2, kg=0.90, box_loss=0.015, cda=0.48
)
# Keep gearbox drag at the low end of the project range. Require the motor + controller
# to attain both low-loss coefficients at the same mass and operating points.
BENCH = replace(TEST, box_loss=0.02, copper=5.0, iron=0.4)
BALANCED = replace(BENCH, gear=8.0, kg=0.72)
FINE = replace(BENCH, gear=8.0, tip=125.7, loading=0.084, kg=0.685)


def trials():
    """Define one unmodified comparator per mechanism and the physical costs it can hide."""
    slow = replace(AIR, gear=6.0, tip=92.0)
    partial = replace(TEST, tip=113.0, loading=0.09, esc_min=0.8, kg=0.0, cda=0.5)
    # For the single lift surface, use the tandem mass at the same area and AR 10 only
    # as a diagnostic. It is not a validated structural model. Also try perfect integration.
    S = 0.20 * 280 * m.G / (0.5 * HOT * SPEED[1] ** 2 * 0.90)
    brace_cost = m.wing_kg(280, np.sqrt(5 * S), S) - MASS["booms"]
    return {
        "reference": H0,
        "split": replace(FIX, split=0.05),
        "clean_air": replace(FIX, wake=(1.0, 1.0, 1.0)),
        "zero_download": replace(FIX, download=0.0),
        "drag_only": replace(FIX, cda=0.48),
        "light_frame": replace(FIX, frame_saving=20.0, gross=260.0, download=0.02, cda=0.45),
        "lifting_brace_free": replace(FIX, lift_share=0.20),
        "lifting_brace_mass": replace(FIX, lift_share=0.20, kit=brace_cost),
        "gear_original": budget(Design(tip=92.0, gear=6.0)),
        "slow_unpriced": budget(slow),
        "slow_priced": budget(replace(slow, area_fraction=1.0)),
        "ordinary_gear": budget(replace(partial, box_loss=0.03)),
        "light_controller": budget(partial),
        "drive_target": TEST,
        "low_gear": replace(TEST, box_loss=0.02),
        "low_gear_drag": replace(TEST, box_loss=0.02, cda=0.44),
        "lifting_fairing": replace(TEST, box_loss=0.02, lift_share=0.015, lift_span=2.5, lift_cd0=0.025, kit=1.3),
        "low_turning": replace(BENCH, copper=6.5),
        "mid_copper": replace(BENCH, copper=5.85),
        "bench": BENCH,
        "balanced": BALANCED,
        "fine": FINE,
        "bench_stock_gear": replace(BENCH, box_loss=0.03),
        "bench_stock_blade": replace(BENCH, profile=0.01),
        "bench_stock_wash": replace(BENCH, download=0.05),
        "bench_stock_drag": replace(BENCH, cda=0.60),
        "bench_extra_kg": replace(BENCH, kit=2.0),
        "energy_only": replace(TEST, tip=121.0, cda=0.50),
        "ordinary_loss": replace(TEST, box_loss=0.03),
        "gear_heavy": replace(TEST, box_scale=1.10),
        "lower_copper": replace(TEST, copper=5.85),
        "power_trim": replace(TEST, trim="power"),
        "less_streamlining": replace(TEST, cda=0.55),
        "higher_download": replace(TEST, download=0.035),
        "stock_profile": replace(TEST, profile=0.01),
        "higher_wake": replace(TEST, coax=1.34),
        "extra_cruise": replace(TEST, extra=1.15),
        "joint_miss": replace(TEST, download=0.035, cda=0.55, box_loss=0.03, profile=0.009),
        "boost": replace(TEST, tip=116.0, gear=8.0, kg=0.76, box_loss=0.01, copper=5.85, iron=0.4),
    }


def row_for(x, r, prototype, floor):
    """Use project battery, temperatures and wear. Overwrite only the changed bus loads."""
    row = {k: v.copy() for k, v in prototype.items()}
    p = np.where((row["t_air"] > 25.0)[:, None], r["hot_W"], r["mild_W"]) / D["cells"]
    row["p_hover"], row["p_cruise"], row["p_divert"] = p.T.copy()
    row["approach"] = np.full(len(NAMES), APPROACH)
    row["v_min"] = np.maximum(row["v_min"], floor)
    i = NAMES.index("motor out")
    # Split credit is unavailable on motor failure. No credit was given in diversion.
    row["land"][i] = r["motor_factor"] / (1.0 - x.split)
    row["p_divert"][i] *= 1.0 - x.split
    return row


def battery(designs, cases, extra_floors=(), dt=1.25, mark=5.0):
    """Batch every required ending for each premise. Fixed 101s, no spending spare mass."""
    prototype = run.rows_for([D], 1, NAMES)
    runs = []
    for tag, x in designs.items():
        floors = {"project": FLOOR}
        if tag in extra_floors:
            floors.update(bus315=315.0 / NS, extra27mV=FLOOR + 0.027)
        for label, floor in floors.items():
            runs.append((tag, label, row_for(x, cases[tag], prototype, floor)))
    return score_rows(runs, dt, mark)


def add_auxiliary(row, watts):
    """Add a constant bus load. Do not apply the motor-out or landing increment to that load."""
    r = {k: v.copy() for k, v in row.items()}
    out = np.ones(len(NAMES))
    out[NAMES.index("pack out")] = pack.PACKS / (pack.PACKS - 1)
    extra = watts / D["cells"]
    h = row["p_hover"] * row["land"]
    r["p_hover"] += extra
    r["p_cruise"] += extra
    r["land"] = (h + out * extra) / r["p_hover"]
    r["p_divert"] = (row["p_divert"] * row["land"] + out * extra) / r["land"]
    r["approach"] = (h * row["approach"] + out * extra) / (h + out * extra)
    np.testing.assert_allclose(
        r["p_hover"] * r["land"] * r["approach"] - h * row["approach"], out * extra, atol=1.0e-10
    )
    return r


def auxiliary_runs(choices, cases):
    """Include the same unknown accessory load in H and every paired design."""
    prototype = run.rows_for([D], 1, NAMES)
    runs = []
    for tag in ("reference_both", "bench_both", "grid_bench_both", "balanced_both", "fine_both"):
        r = row_for(choices[tag], cases[tag], prototype, FLOOR)
        for w in (0, 250, 500, 1000):
            runs.append((tag, str(w), add_auxiliary(r, w)))
    scores = score_rows(runs, 1.25, 5.0)
    # Recheck the limiting, near-25-minute auxiliary examples independently of the search.
    dense = {("balanced_both", "500"), ("grid_bench_both", "1000"), ("fine_both", "500")}
    for tag, label, row in runs:
        if (tag, label) in dense:
            result = scores[tag][label]
            result["dense"] = bat.check_25min(row, NAMES, HOLD)
            result["late_path"] = late_trace(row, 1500.0)
            np.testing.assert_allclose(
                result["dense"]["pack out"]["min_landing_path_V"] * NS, result["late_path"]["land"]["bus_V"], atol=0.001
            )
    for tag, outcomes in scores.items():
        for w, outcome in outcomes.items():
            outcome["normal_kWh"] = cases[tag]["energy_kWh"] + float(w) * (1500 + HOLD) / 3.6e6
            outcome["normal_energy_cut_pct"] = 100 * (
                1 - outcome["normal_kWh"] / scores["reference_both"][w]["normal_kWh"]
            )
    return scores


def score_rows(runs, dt, mark):
    t, why, _ = pack.longest({k: np.concatenate([r[k] for _, _, r in runs]) for k in runs[0][2]}, dt=dt, mark_s=mark)
    results = {}
    for i, (tag, name, row) in enumerate(runs):
        j = i * len(NAMES)
        z = t[j : j + len(NAMES)] - HOLD
        binding = int(np.argmin(z))
        planned = float(z[binding]) if z[binding] >= 180 else 0.0
        result = {
            "planned_s": planned,
            "limiting_case": NAMES[binding],
            "limit": str(why[j + binding]),
            "cases_s": dict(zip(NAMES, np.where(z < 180.0, 0.0, z).tolist())),
            "floor_after_wire_V": float(row["v_min"][0] * NS),
        }
        results.setdefault(tag, {})[name] = result
    return results


def prepare(groups):
    choices = trials() | grid_designs(groups)
    cases = {t: performance(x) for t, x in choices.items()}
    alternate = alternate_cases(choices)
    for t in (
        "reference",
        "drive_target",
        "low_turning",
        "mid_copper",
        "bench",
        "bench_stock_gear",
        "grid_bench",
        "grid_matched",
        "grid_fairing",
        "grid_stock",
        "grid_low_gear",
        "balanced",
        "fine",
    ):
        choices[t + "_both"] = choices[t]
        cases[t + "_both"] = alternate[t + "_both"]
    return choices, cases, alternate


def simulate(groups):
    choices, cases, alternate = prepare(groups)
    values = {
        "views": VIEWS,
        "parts": ["induced", "profile", "parasite", "copper", "iron", "gear"],
        "cap_W": 0.83 * TARGET,
        "baseline": H["aircraft"]["airframe"],
        "normal_hot_seconds": LOADS,
        "design_cases": {k: r for k, r in cases.items() if not k.endswith("_both")},
        "sensitivity": alternate,
        "limits": {
            "drive_target": thresholds(),
            "bench": thresholds(BENCH),
            "bench_both": thresholds(BENCH, True),
            "balanced": thresholds(BALANCED, True),
        },
        "matched_refinement": refine(),
        "published_static_check": static_check(),
        "exercise": loads_to_measure(choices, cases),
        "auxiliary_W": auxiliary_runs(choices, cases),
        "accessory_stress": accessory_worlds(choices),
    }
    save(OUT / "power_cases.json", values)
    runs = mission_runs(choices, cases)
    save(OUT / "power_missions.json", runs)
    for tag in ("reference", "grid_stock", "grid_fairing", "drive_target", "drive_target_both", "bench", "bench_both"):
        print(tag, [v["planned_s"] for v in runs[tag].values()], flush=True)
    save(OUT / "power_endings.json", dense_check(choices, cases))


def save(path, data):
    def scalar(v):
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, np.generic):
            return v.item()
        raise TypeError(type(v))

    path.write_text(json.dumps(data, indent=1, default=scalar, allow_nan=False) + "\n", encoding="utf-8")


def uniform(factors):
    r = performance(H0)
    r.update(hot_W=TARGET * factors, mild_W=LOW * factors)
    return r


def mission_runs(choices, cases):
    # Separate controls for the inverse question. These are not costed designs.
    names = (
        "reference",
        "drive_target",
        "light_controller",
        "ordinary_loss",
        "boost",
        "uniform17",
        "bench",
        "bench_both",
        "low_turning",
        "mid_copper",
        "lifting_fairing",
        "grid_fairing",
        "grid_bench",
        "grid_bench_both",
        "fine_both",
        "balanced_both",
    )
    controls = {"uniform17": uniform(0.83), "loiter29": uniform(np.array([1.0, 0.71, 1.0]))}
    inverse = {f"cut{q}": uniform(1.0 - q / 100) for q in range(14, 33)}
    raw = battery(choices | dict.fromkeys(controls | inverse, H0), cases | controls | inverse, (*names, *inverse))
    assert raw["reference"]["project"]["planned_s"] == 1060.0 and raw["uniform17"]["project"]["planned_s"] == 1520.0
    assert raw["loiter29"]["project"]["planned_s"] == 1515.0
    return raw


def late_trace(row, duration, dt=0.625):
    """Independent replay of the late one-pack-loss trajectory, keeping the voltage minimum per leg."""
    i = NAMES.index("pack out")
    rr = {k: v[[i]] for k, v in row.items()}
    b = pack._Batch(rr)
    later = rr["r"].copy()
    path = {}
    steps = (
        ("takeoff", 75, "p_hover", 1.0),
        ("loiter", duration - 180 + HOLD, "p_cruise", 1.0),
        ("isolate", 15, "p_hover", rr["land"][0]),
        ("divert", 180, "p_divert", rr["land"][0]),
        ("land", 105, "p_hover", rr["land"][0] * rr["approach"][0]),
    )
    for name, seconds, field, mult in steps:
        rr["r"] = rr["r_takeoff"] if name == "takeoff" else later
        watts = rr[field] * mult
        min_V, peak_C, peak_A, fail = 9.0, 0.0, 0.0, ""
        for k in range(round(seconds / dt) + 1):
            w, o = b.step(watts, dt if k < round(seconds / dt) else 0.0)
            if not fail and w[0]:
                fail = str(w[0])
            min_V = min(min_V, float(o["V"][0]))
            peak_C = max(peak_C, float(o["hot"][0]))
            peak_A = max(peak_A, float(o["I"][0]))
        path[name] = {
            "seconds": seconds,
            "bus_V": min_V * NS,
            "hottest_C": peak_C,
            "peak_A": peak_A,
            "end_weak_soc": float(o["soc"][0]),
            "after_wire_W_per_cell": float(watts[0]),
            "violation": fail,
        }
    return path


def dense_check(choices, cases):
    prototype = run.rows_for([D], 1, NAMES)
    result = {}
    # Test the 25-minute boundary without the duration search, including earlier failures.
    for tag in (
        "drive_target",
        "ordinary_loss",
        "light_controller",
        "energy_only",
        "boost",
        "bench",
        "bench_both",
        "grid_fairing",
        "grid_stock",
        "mid_copper_both",
        "grid_bench_both",
        "fine_both",
        "balanced_both",
        "uniform17",
        "uniform29",
        "uniform30",
    ):
        x, r = (H0, uniform(1.0 - int(tag[-2:]) / 100)) if tag.startswith("uniform") else (choices[tag], cases[tag])
        floor = 315 / NS if tag in ("uniform29", "uniform30") else FLOOR
        row = row_for(x, r, prototype, floor)
        test = bat.check_25min(row, NAMES, HOLD)
        trace = late_trace(row, 1500.0)
        passed = all(not x["failed"] for x in test.values())
        if passed:
            np.testing.assert_allclose(
                test["pack out"]["min_landing_path_V"] * NS,
                min(trace[k]["bus_V"] for k in ("isolate", "divert", "land")),
                atol=0.001,
            )
            assert not any(p["violation"] for p in trace.values())
        result[tag] = {"initial_floor_V": floor * NS, "checks": test, "late_path": trace, "model_pass": passed}
        print(
            tag,
            sum(z["failed"] for z in test.values()),
            "failed endings",
            [round(y["bus_V"], 2) for y in trace.values()],
            round(trace["land"]["end_weak_soc"], 3),
            flush=True,
        )
    return result


def sweep():
    """Minimax screen with the full pack and install costs, not a claim about physical achievability."""
    stock = Design(area_fraction=1.0)
    matched = replace(TEST, kg=0.0, gear=1.0, tip=140.0, loading=0.09)
    groups = {
        "stock": stock,
        "stock_esc": replace(stock, esc_min=1.2),
        "fairing": replace(matched, box_loss=0.03),
        "drive_target": matched,
        "low_gear": replace(matched, box_loss=0.02),
        "bench": replace(matched, box_loss=0.02, copper=5.0, iron=0.4),
        "normal_gear_low_motor": replace(matched, box_loss=0.03, copper=5.0, iron=0.4),
        "gear_and_esc_only": replace(stock, esc_min=1.2, box_loss=0.015),
        "half_blade": replace(matched, area_fraction=0.5, box_loss=0.03),
        "light_esc": replace(matched, esc_min=0.8),
        "optimistic_motor": replace(matched, iron=0.4, copper=5.0),
    }
    header = [
        "group",
        "diameter",
        "gear",
        "tip",
        "loading",
        "motor_kg",
        "mass_kg",
        "torque_margin_Nm",
        "ct",
        "strict_cut_pct",
        "energy_cut_pct",
        "hover_W",
        "loiter_W",
        "divert_W",
        "loading_max",
        "alternative_pct",
        "alternative_margin_Nm",
        "alternative_loading",
        "worst_pct",
    ]
    rows = []
    summaries = {}
    ref_load = max(performance(H0)["implied_loading"])
    altref = fixed_installation(H0, 1, True, True)
    k = np.sqrt(COOL / HOT)
    for gid, (name, base) in enumerate(groups.items()):
        start = len(rows)
        # Include the direct-drive weight/size space, even when that requires smaller propellers.
        for diam, gear, tip, loading in itertools.product(
            (1.0, 0.975, 0.95, 0.9, 0.85), (1, 2, 3, 4, 5, 6, 7, 8), range(88, 161, 2), (0.08, 0.09, 0.10, 0.11)
        ):
            x = replace(base, diameter=diam, gear=gear, tip=tip, loading=loading)
            h = hardware(x)
            # Once shaft power is known, varying allocated motor mass is cheap.
            lo = h["min_motor"]
            hi = max(lo, h["max_motor"])
            kg = np.linspace(lo, hi, 5) if hi > lo + 1e-7 else np.array([lo])
            ct = x.gross * m.G * (1 + x.download) / (HOT * m._geometry(D)[0] * x.diameter**2 * x.tip**2)
            ca, sl, _ = aero(x, HOT, SPEED)
            cl, sl0, _ = aero(x, COOL, [0.0])
            cg, slg, _ = aero(replace(x, tip=tip * k), HOT, SPEED)

            def watts(parts, slow, mechanical=False, *, x=x, h=h, gear=gear, kg=kg):
                shaft = parts.sum(axis=0)
                w = h["omega"] * gear * slow
                cu = N * x.copper * kg[:, None] ** (-5 / 3) * (shaft / N / w) ** 2
                fe = N * x.iron * kg[:, None] * w
                box = N * x.box_loss * h["peak_W"] * slow if gear > 1 else 0.0
                bus = shaft + cu * ((1.0 + box / shaft) ** 2 if mechanical else 1.0) + fe + box
                return bus, 1.0 + ((h["fail"] - 1) * shaft + (h["heat"] - 1) * cu) / bus

            hot, _ = watts(ca, sl)
            factor = watts(cl, sl0)[1][:, 0]
            ratio = hot / TARGET
            strict = np.maximum(ratio.max(axis=1), ratio[:, [0, 2]].max(axis=1) * factor / H["motor_multiplier"])
            alt = watts(cg, slg * k, True)[0] / altref["hot_W"]
            altfactor = watts(cl, sl0, True)[1][:, 0]
            stress = np.maximum(alt.max(axis=1), alt[:, [0, 2]].max(axis=1) * altfactor / altref["motor_factor"])
            cost = x.gross + (kg - h["max_motor"]) * N * 1.1
            margin = (
                gear * kg * m.TORQUE_NM_KG[1] * np.minimum(1.0, (kg / m.SMALL_KG) ** (1 / 3))
                - ca[:, 0].sum() / N / h["omega"] * h["peak"]
            )
            margin2 = margin + (ca[:, 0].sum() - cg[:, 0].sum() / k) / N / h["omega"] * h["peak"]
            if gear > 1:
                margin2 -= h["peak_W"] * x.box_loss / h["omega"]
            for i in range(len(kg)):
                rows.append(
                    [
                        gid,
                        diam,
                        gear,
                        tip,
                        loading,
                        kg[i],
                        cost[i],
                        margin[i],
                        ct,
                        100 * (1 - strict[i]),
                        100 * (1 - hot[i] @ LOADS / (TARGET @ LOADS)),
                        *hot[i],
                        max(loading / sl**2),
                        100 * (1 - stress[i]),
                        margin2[i],
                        max(loading / slg**2),
                        100 * (1 - max(strict[i], stress[i])),
                    ]
                )
        sub = np.asarray(rows[start:])
        sized = (sub[:, 6] <= 280.0 + 1.0e-8) & (sub[:, 8] <= m.CT_MAX)
        ready = sized & (sub[:, 7] >= -1.0e-8)
        both = ready & (sub[:, 16] >= -1.0e-8)
        matched = both & (sub[:, 14] <= ref_load + 1.0e-8) & (sub[:, 17] <= altref["load_max"] + 1.0e-8)

        def best(keep, score=9, *, sub=sub, base=base):
            z = sub[keep]
            if not len(z):
                return None
            t = z[np.argmax(z[:, score])]
            # Recheck every grid summary through the scalar aircraft and trim model.
            d = replace(base, diameter=t[1], gear=t[2], tip=t[3], loading=t[4], kg=t[5])
            r = performance(d)
            np.testing.assert_allclose(
                [
                    r["hardware"]["installed"],
                    r["available_Nm"] - r["hot_torque_Nm"],
                    100 * (1 - r["worst_ratio"]),
                    100 * (1 - r["energy_ratio"]),
                    *r["hot_W"],
                ],
                t[[6, 7, 9, 10, 11, 12, 13]],
                atol=1.0e-7,
            )
            y = fixed_installation(d, 1, True, True)
            np.testing.assert_allclose(
                [paired(y, altref)["strict_pct"], y["torque_margin_Nm"], y["load_max"]], t[15:18], atol=1.0e-7
            )
            return dict(zip(header[1:], t[1:])) | {"n": len(z), "meet17": int(sum(z[:, score] >= 17))}

        summaries[name] = {
            "base": asdict(base),
            "tested": len(sub),
            "sized": int(sum(sized)),
            "misses_mass": int(sum(sub[:, 6] > 280.0 + 1e-8)),
            "misses_ct": int(sum(sub[:, 8] > m.CT_MAX)),
            "hot_screened": int(sum(ready)),
            "direct": best(ready & (sub[:, 2] == 1)),
            "geared": best(ready & (sub[:, 2] > 1)),
            "to6": best(ready & (sub[:, 2] <= 6)),
            "matched_loading": best(ready & (sub[:, 14] <= ref_load + 1e-8)),
            "both": best(both, 18),
            "both_matched": best(matched, 18),
            "both_to6": best(both & (sub[:, 2] <= 6), 18),
            "nominal_loading": best(ready & (sub[:, 4] == 0.09) & (sub[:, 2] <= 6)),
        }
        print(
            name,
            len(sub),
            int(sum(ready)),
            [
                (key, round(float(summaries[name][key]["worst_pct"]), 2))
                for key in ("both", "both_matched", "both_to6")
                if summaries[name][key]
            ],
            flush=True,
        )
    np.savez_compressed(OUT / "power_grid.npz", rows=np.asarray(rows), columns=header, groups=list(groups))
    return summaries


def thresholds(test=TEST, both=False):
    """Local requirements at fixed geometry and equipment, not independent allowances."""
    h = hardware(test)
    ref = fixed_installation(H0, 1, both, both)
    r = fixed_installation(test, 1, both, both)
    stat = paired(r, ref)
    target = ref["hot_W"]

    # Keep the gearbox and motor rating fixed across the miss, including friction at a given rpm.
    def observe(x):
        return paired(fixed_installation(x, 1, both, both, h), ref)["worst_ratio"]

    values = {}
    for key, cap in {
        "profile": 0.012,
        "download": 0.05,
        "cda": 0.75,
        "box_loss": 0.04,
        "iron": 0.65,
        "copper": 10.0,
        "coax": 1.4,
        "extra": 1.3,
        "induced": 1.25,
    }.items():
        lo = getattr(test, key)
        root = brentq(lambda t, key=key: observe(replace(test, **{key: t})) - 0.83, lo, cap)
        values[key] = {"assumed": lo, "max_alone": root}
    # Three individually tolerable misses, also test all their pairs and the triple.
    keys = ("profile", "download", "box_loss")
    misses = {k: values[k]["assumed"] + 0.4 * (values[k]["max_alone"] - values[k]["assumed"]) for k in keys}
    combos = {}
    for n in (1, 2, 3):
        for ks in itertools.combinations(keys, n):
            x = replace(test, **{k: misses[k] for k in ks})
            cut = 100 * (1 - observe(x))
            bus = fixed_installation(x, 1, both, both, h)["hot_W"]
            combos["+".join(ks)] = {"strict_pct": cut, "loiter_margin_W": 0.83 * target[1] - bus[1]}
            assert (cut >= 17) == (n < 3)
    budgets = 0.83 * target - r["hot_W"]
    rated = h["peak_W"]
    angles = r["rpm_fraction"]
    shaft = r["parts_W"][:3].sum(0)
    drive_floor = shaft / (0.83 * target)
    # Baseline system power is not metered. Bound an unmodelled fixed load common to the two designs.
    same_aux = min(min(budgets), min((0.83 - stat["motor_out_ratio"]) * target[[0, 2]] * ref["motor_factor"])) / 0.17
    return {
        "reference_W": target,
        "caps_W": 0.83 * target,
        "energy_cap_kWh": 0.83 * target @ LOADS / 3.6e6,
        "headroom_W": budgets,
        "same_constant_aux_W": same_aux,
        "added_only_aux_W": budgets.min(),
        "individual": values,
        "perturbations": misses,
        "combinations": combos,
        "hover_pair_kgf": 2 * test.gross * (1 + test.download) / N,
        "pair_power_cap_W": 2 * 0.83 * target[0] / N,
        "peak_hot_torque_at_rotor_speed_Nm": r["peak_Nm"],
        "rotor_rpm": h["omega"] * angles * 30 / np.pi,
        "box_mass_max_each_kg": h["box"] + h["margin_kg"] / N,
        "box_loss_max_each_W": values["box_loss"]["max_alone"] * rated * angles,
        "drive_loss_max_each_W": (0.83 * target - shaft) / N,
        "required_efficiency": drive_floor,
        "shaft_each_W": shaft / N,
        "required_efficiency_unchanged_rotors": ref["parts_W"][:3].sum(0) / (0.83 * target),
        "saving_by_component_kWh": (ref["parts_W"] - r["parts_W"]) @ LOADS / 3.6e6,
    }


def fixed_installation(x, s=1, density=False, mechanical=False, installed=None):
    """Two sensitivity changes to the H model. Keep rotor, motor, controller and gear installed.

    (1) A fixed-pitch rotor keeping constant hover CT speeds up in thinner air.
    (2) Transmitting friction torque through the motor also raises its copper loss.
    Never give a speed, load or component choice a second optimisation in a sampled world.
    """
    h = hardware(x) if installed is None else installed

    def scaled(key, triple, value):
        return value * m.at(triple, s, key) / triple[1]

    y = replace(
        x,
        profile=scaled("rotor_cd0", m.ROTOR_CD0, x.profile),
        cda=scaled("drag:multicopter", m.LAYOUTS["multicopter"]["drag_area"], x.cda),
        download=scaled("download", m.DOWNLOAD, x.download),
        coax=scaled("coax", m.COAX, x.coax),
        extra=scaled("cruise_extra", m.CRUISE_EXTRA, x.extra),
        box_loss=scaled("gear_loss", m.GEAR_LOSS, x.box_loss),
        copper=scaled("copper", m.COPPER, x.copper),
        iron=scaled("iron", m.IRON, x.iron),
    )
    scale = np.sqrt(COOL / HOT) if density else 1.0

    def one(rho, v, k):
        z = replace(y, tip=y.tip * k, box_loss=y.box_loss * k)
        _, _, part, slow, wake = point(z, h | {"omega": h["omega"] * k}, rho, v)
        shaft = part[:3].sum(0)
        old_cu = part[3].copy()
        if mechanical:
            part[3] *= (1.0 + part[5] / shaft) ** 2
        # As in the original trim, sum of normalised thrust, hence first torque moment,
        # is unchanged. The second moment multiplies only the load-dependent part.
        # Retain all no-load losses after a failure, as in mission.failure_factor.
        bus = part.sum(0)
        factor = 1.0 + ((h["fail"] - 1) * shaft[0] + (h["heat"] - 1) * old_cu[0]) / bus[0]
        return bus, factor, part, slow, wake

    hot, _, parts, slow, wake = one(HOT, SPEED, scale)
    mild, fac, _, _, _ = one(COOL, [0.0, H["mild"]["v_loiter"], H["mild"]["v_cruise"]], 1.0)
    friction = h["peak_W"] * y.box_loss / h["omega"] if mechanical and y.gear > 1 else 0.0
    tau = parts[:3, 0].sum() / N / (h["omega"] * scale) * h["peak"] + friction
    capacity = x.gear * h["motor"] * m.at(m.TORQUE_NM_KG, s, "torque") * min(1.0, (h["motor"] / m.SMALL_KG) ** (1 / 3))
    peak = tau * h["omega"] * scale * np.sqrt(h["peak"])
    return {
        "hot_W": hot,
        "mild_W": mild,
        "motor_factor": fac,
        "parts_W": parts,
        "wake": wake,
        "rpm_fraction": slow * scale,
        "torque_margin_Nm": capacity - tau,
        "peak_Nm": tau,
        "peak_W": peak,
        "peak_esc_margin_W": h["esc"] * m.at(m.ESC_W_KG, s, "esc") - peak,
        "load_max": max(x.loading / slow**2),
        "hot_tip_m_s": y.tip * scale,
    }


def paired(case, ref):
    ratio = case["hot_W"] / ref["hot_W"]
    fault = ratio[[0, 2]] * case["motor_factor"] / ref["motor_factor"]
    worst = max(max(ratio), max(fault))
    return {
        "ratio": ratio,
        "motor_out_ratio": fault,
        "worst_ratio": worst,
        "strict_pct": 100 * (1 - worst),
        "energy_kWh": case["hot_W"] @ LOADS / 3.6e6,
        "energy_pct": 100 * (1 - case["hot_W"] @ LOADS / (ref["hot_W"] @ LOADS)),
        "headroom_W": 0.83 * ref["hot_W"] - case["hot_W"],
    }


def alternate_cases(choices):
    results = {}
    for name, density, mechanical in (
        ("same", False, False),
        ("rpm", True, False),
        ("friction", False, True),
        ("both", True, True),
    ):
        base = fixed_installation(H0, 1, density, mechanical)
        for t in (
            "reference",
            "drive_target",
            "ordinary_loss",
            "low_gear",
            "low_gear_drag",
            "lifting_fairing",
            "low_turning",
            "mid_copper",
            "bench",
            "bench_stock_gear",
            "bench_stock_blade",
            "bench_stock_drag",
            "bench_stock_wash",
            "grid_stock",
            "grid_fairing",
            "grid_low_gear",
            "grid_bench",
            "grid_matched",
            "grid_normal_gear_low_motor",
            "balanced",
            "fine",
        ):
            x = choices[t]
            r = fixed_installation(x, 1, density, mechanical)
            if name == "same":
                orig = performance(x)
                for k in ("hot_W", "mild_W", "motor_factor", "parts_W"):
                    np.testing.assert_allclose(r[k], orig[k], atol=1e-8)
            results[t + "_" + name] = r | paired(r, base)
    return results


def grid_designs(groups):
    results = {}
    for tag, key in (
        ("stock", "geared"),
        ("fairing", "geared"),
        ("low_gear", "geared"),
        ("bench", "geared"),
        ("normal_gear_low_motor", "geared"),
        ("bench", "matched_loading"),
        ("stock", "direct"),
    ):
        rec = groups[tag][key]
        name = {"geared": tag, "matched_loading": "matched", "direct": "direct"}[key]
        results["grid_" + name] = replace(
            Design(**groups[tag]["base"]),
            kg=rec["motor_kg"],
            **{k: rec[k] for k in ("gear", "tip", "diameter", "loading")},
        )
    return results


def installed_mass(x, s):
    """Fixed bill of materials in a project draw. No removal of cells on an overweight draw."""
    assert x.diameter == 1.0 and x.trim == "peak" and x.gross == 280.0 and not x.frame_saving
    mm = m.masses(D, s)
    h = hardware(x)
    air = sum(mm[k] for k in ("pilot", "body", "systems", "parachute", "booms"))
    blades = mm["rotor"] * (1 + h["blade_increment"] / MASS["rotor"])
    drive = N * ((h["motor"] + h["esc"]) * 1.1 + h["box"] * m.at(m.GEAR_KG, s, "gear_kg"))
    extra = m.at(pack.PACK_EXTRA_KG, s, "packs") - m.at(pack.PARTS["monitoring board, sense wires"][0], s, "overhead")
    battery = H["cells_kg"] + sum(pack.housing("stack", 5, D["cells"], s).values()) + extra
    return air + drive + blades + x.kit + battery


def stress_worlds(designs):
    """Re-use the same paired variation as Batlib but keep 505 cells, drives and speeds fixed.

    Relative improvements are assumed to survive every draw. Both drawings use the
    same uncertain background, including the body model calibrated to the reference.
    The counts describe these inputs only. They are not qualification probabilities.
    """
    import hashlib

    path = bat.ROOT / "results/stress_280_SA88_90_stack_six_packs_cooled_corner_first.json"
    worlds = json.loads(path.read_text())["worlds"]
    entries = []
    batches = []
    for x in designs.values():
        np.testing.assert_allclose(installed_mass(x, 1), hardware(x)["installed"], atol=1.0e-7)
    for w in worlds:
        s = w["s"]
        raw = run.rows_for([D], s, NAMES)
        for suffix, both in (("", False), ("_both", True)):
            ref = fixed_installation(H0, s, both, both)
            for name, x in designs.items():
                a = ref if name == "reference" else fixed_installation(x, s, both, both)
                metric = paired(a, ref)
                mass = installed_mass(x, s)
                power = metric["strict_pct"] >= 17.0
                weight = mass <= 280.0
                torque = a["torque_margin_Nm"] >= 0.0 and a["peak_esc_margin_W"] >= 0.0
                item = {
                    "name": name + suffix,
                    "seed": w["seed"],
                    "mass_kg": mass,
                    "torque_margin_Nm": a["torque_margin_Nm"],
                    "hot_W": a["hot_W"],
                    "strict_pct": metric["strict_pct"],
                    "energy_pct": metric["energy_pct"],
                    "power_ok": power,
                    "mass_ok": weight,
                    "torque_and_esc_ok": torque,
                }
                entries.append(item)
                batches.append(row_for(x, a, raw, FLOOR))
    for j in range(0, len(batches), 192):
        segment = batches[j : j + 192]
        t, why, _ = pack.longest({k: np.concatenate([r[k] for r in segment]) for k in segment[0]}, dt=1.25, mark_s=5.0)
        for i, r in enumerate(entries[j : j + 192]):
            start = i * len(NAMES)
            z = t[start : start + len(NAMES)] - HOLD
            k = int(np.argmin(z))
            planned = float(z[k]) if z[k] >= 180 else 0.0
            fit = r["mass_ok"] and r["torque_and_esc_ok"]
            r.update(
                battery_only_s=planned,
                limiting_case=NAMES[k],
                limit=str(why[start + k]),
                fits=fit,
                mission_ok=planned >= 1500,
                joint_ok=fit and planned >= 1500 and r["power_ok"],
            )
    counts = {}
    for name in sorted({i["name"] for i in entries}):
        rows = [i for i in entries if i["name"] == name]
        counts[name] = {
            k: int(sum(r[k] for r in rows))
            for k in ("power_ok", "mass_ok", "torque_and_esc_ok", "fits", "mission_ok", "joint_ok")
        }
        counts[name].update(
            n=len(rows),
            energy_ok=int(sum(r["energy_pct"] >= 17.0 for r in rows)),
            power_and_mission=int(sum(r["power_ok"] and r["mission_ok"] for r in rows)),
            fits_and_mission=int(sum(r["fits"] and r["mission_ok"] for r in rows)),
            strict_p10_50_90=np.percentile([r["strict_pct"] for r in rows], [10, 50, 90]),
            mass_p10_50_90=np.percentile([r["mass_kg"] for r in rows], [10, 50, 90]),
        )
        print(
            name,
            "power / mass / torque / endurance / joint",
            [counts[name][k] for k in ("power_ok", "mass_ok", "torque_and_esc_ok", "mission_ok", "joint_ok")],
            flush=True,
        )
    return {
        "input": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "nominal_gross_kg": 280,
        "series": NS,
        "packs": 5,
        "hold_s": HOLD,
        "dt_s": 1.25,
        "checkpoint_s": 5.0,
        "counts": counts,
        "records": entries,
    }


def verify_worlds(worlds, key, design):
    """Recheck each joint survivor of the double sensitivity on the dense grid.
    Also report how many meet the original absolute power targets in every draw.
    """
    path = bat.ROOT / "results" / worlds["input"]
    samples = {z["seed"]: z["s"] for z in json.loads(path.read_text())["worlds"]}
    cases = {r["seed"]: r for r in worlds["records"] if r["name"] == "reference_both"}
    rows = [r for r in worlds["records"] if r["name"] == key]
    for r in rows:
        seed = r["seed"]
        s = samples[seed]
        a = fixed_installation(design, s, True, True)
        r["absolute_nominal_ok"] = paired(a, performance(H0))["worst_ratio"] <= 0.83
        r["reference_fits"] = cases[seed]["fits"]
        if r["joint_ok"]:
            row = row_for(design, a, run.rows_for([D], s, NAMES), FLOOR)
            r["dense"] = bat.check_25min(row, NAMES, HOLD)
            r["dense_ok"] = not any(t["failed"] for t in r["dense"].values())
            print("Dense world", seed, r["dense_ok"], flush=True)
    worlds["counts"][key].update(
        absolute_nominal=int(sum(t["absolute_nominal_ok"] for t in rows)),
        absolute_nominal_fits_and_mission=int(
            sum(t["fits"] and t["mission_ok"] and t["absolute_nominal_ok"] for t in rows)
        ),
        joint_dense=int(sum(t.get("dense_ok", False) for t in rows)),
        joint_dense_with_reference_fit=int(sum(t.get("dense_ok", False) and t["reference_fits"] for t in rows)),
        joint_dense_also_absolute=int(sum(t.get("dense_ok", False) and t["absolute_nominal_ok"] for t in rows)),
    )
    return worlds


def refine():
    """Probe whether a coarse tip/loading grid made the H loading limit look binding.
    Local constrained optima, not impossibility proofs. Hold H's full diameter.
    """
    from scipy.optimize import minimize

    base = fixed_installation(H0, 1, True, True)
    cap = performance(H0)["implied_loading"].max()

    def design(z):
        return replace(BENCH, tip=120 + 10 * z[0], loading=z[1] * 0.1, kg=z[2], gear=z[3])

    records = []
    for spare, tau in [(0.0, 0.0), (0.50, 2.0)]:

        def limits(z, *, spare=spare, tau=tau):
            x = design(z)
            n = performance(x)
            r = fixed_installation(x, 1, True, True)
            rel = paired(r, base)
            h = n["hardware"]
            ratios = np.r_[n["ratio"], n["motor_out_ratio"], rel["ratio"], rel["motor_out_ratio"]]
            return np.r_[
                h["margin_kg"] - spare,
                (x.kg - h["min_motor"]) * 10,
                (m.CT_MAX - n["ct_hot"]) * 100,
                n["available_Nm"] - n["hot_torque_Nm"] - tau,
                r["torque_margin_Nm"] - tau,
                r["peak_esc_margin_W"] / 1e3,
                100 * (cap - n["implied_loading"].max()),
                100 * (base["load_max"] - r["load_max"]),
                100 * (1 - ratios) - z[-1],
            ]

        for gear in [6.0, 7.0, 8.0]:
            seed = [0.8, 0.80, 0.90 if gear == 6 else 0.75, gear, 14.0]
            result = minimize(
                lambda z: -z[-1],
                seed,
                method="SLSQP",
                constraints={"type": "ineq", "fun": limits},
                bounds=[(-3.2, 4.0), (0.8, 1.1), (0.45, 1.5), (5.0, 8.0), (0.0, 30.0)],
                options={"ftol": 1.0e-9, "maxiter": 120},
            )
            design_x = design(result.x)
            n = performance(design_x)
            r = fixed_installation(design_x, 1, True, True)
            rel = paired(r, base)
            feasible = min(limits(result.x)) >= -1.0e-6
            records.append(
                {
                    "spare_kg": spare,
                    "torque_buffer_Nm": tau,
                    "start_ratio": gear,
                    "solver": result.message,
                    "feasible": feasible,
                    "design": asdict(design_x),
                    "nominal_pct": 100 * (1 - n["worst_ratio"]),
                    "corrected_pct": rel["strict_pct"],
                    "actual_margin_kg": n["hardware"]["margin_kg"],
                    "worst_torque_margin_Nm": min(r["torque_margin_Nm"], n["available_Nm"] - n["hot_torque_Nm"]),
                    "nominal_loading": max(n["implied_loading"]),
                    "corrected_loading": r["load_max"],
                }
            )
    return records


def static_check():
    """Equal projected disc loading. Compare DC input, never transplant the measured system.
    H15MD 69 V, MSC 64x23 coaxial table, page 4. Sea level, 25 C, density assumed.
    """
    url = "https://www.hobbywing.com/uploads/file/20260306/b7d1110af3ded647084fcefbdda6e17b.pdf#page=4"
    diameter = 64 * 0.0254
    fraction = (diameter / D["D"]) ** 2
    samples = [[43.682, 5060.0], [47.985, 5804.5]]
    kgf = 2 * BENCH.gross * (1 + BENCH.download) / N
    stand = kgf * fraction
    assert samples[0][0] < stand < samples[1][0]
    dc = np.interp(stand, *np.array(samples).T)
    scaled = dc / fraction * np.sqrt(1.184 / HOT)
    ideal = (kgf * m.G) ** 1.5 / np.sqrt(2 * HOT * np.pi * (D["D"] / 2) ** 2)
    cap = fixed_installation(H0, 1, True, True)["hot_W"][0] * 0.83 / 4
    return {
        "source": url,
        "samples_kgf_W": samples,
        "assumed_density": 1.184,
        "equivalent_thrust_kgf": stand,
        "measured_curve_interpolated_W": dc,
        "ideal_target_pair_W": ideal,
        "required_ideal_to_bus_ratio": ideal / cap,
        "comparison_ideal_to_bus_ratio": ideal / scaled,
        "if_unchanged_ratio_W": scaled,
        "notes": "Static only. Different motor, voltage, diameter, loading limits and installation. No mission credit.",
    }


def loads_to_measure(choices, cases):
    """Translate aerodynamic assumptions into testable DC-to-shaft budgets at the same duty.
    An approach here is a bus pulse. It does not determine an actual thrust or motor rating.
    """
    result = {}
    b = cases["reference_both"]
    for t in ("bench", "grid_bench", "balanced", "fine"):
        x = choices[t]
        a = cases[t + "_both"]
        h = hardware(x)
        omega = h["omega"] * a["rpm_fraction"]
        shaft = a["parts_W"][:3].sum(0) / N
        cap = 0.83 * b["hot_W"] / N
        dissipated = a["hot_W"] / N - shaft
        drivelimit = (h["drive"] + h["margin_kg"]) / N
        phase = np.r_[a["hot_W"], a["hot_W"][[0, 2]] * a["motor_factor"]]
        ref = np.r_[b["hot_W"], b["hot_W"][[0, 2]] * b["motor_factor"]]
        spare = min(0.83 * ref - phase)
        result[t] = {
            "installed_kg": h["installed"],
            "drive_incl_wiring_kg": h["drive"] / N,
            "drive_incl_wiring_limit_each_kg": drivelimit,
            "box_limit_each_kg": h["box"] + h["margin_kg"] / N,
            "rotor_rpm": omega * 30 / np.pi,
            "motor_rpm": omega * x.gear * 30 / np.pi,
            "output_shaft_W": shaft,
            "output_shaft_torque_Nm": shaft / omega,
            "bus_cap_each_W": cap,
            "combined_loss_limit_each_W": cap - shaft,
            "modeled_loss_each_W": dissipated,
            "modeled_loiter_loss_each_kJ": dissipated[1] * LOADS[1] / 1000,
            "max_extra_only_W": spare,
            "max_shared_aux_W": spare / 0.17,
            "shared_aux_sensitivity_pct": {w: 100 * (1 - max((phase + w) / (ref + w))) for w in (0, 250, 500, 1000)},
            "motor_out_W": phase[3:],
            "pack_out_last_landing_W": phase[0] * APPROACH,
            "gear_assumed_loss_W": a["parts_W"][-1] / N,
        }
        np.testing.assert_allclose(cap - (shaft + dissipated), a["headroom_W"] / N)
    return result


def check_model():
    """Cross-check the unmodified special case at two diameters and three ratios."""
    assert pack.PACKS == 5 and D["cells"] == 505 and NS == 101 and MASS["pilot"] == 95.0 and MASS["parachute"] > 0.0
    assert m.HEADING == "corner" and np.isclose(m._geometry(D)[2], 5.0) and np.isclose(PACK, 96.10604791445256)
    np.testing.assert_allclose(performance(H0)["hot_W"], TARGET)
    np.testing.assert_allclose(performance(H0)["mild_W"], LOW)
    np.testing.assert_allclose(performance(H0)["motor_factor"], H["motor_multiplier"])
    for diam, gear in itertools.product((1.0, 0.95), (1.0, 4.0, 8.0)):
        x = Design(diameter=diam, gear=gear, tip=120.0 if gear > 1 else 140.0)
        d = D | {"D": D["D"] * diam, "gear": gear, "vtip": x.tip, "motor": 1.0}
        h = hardware(x)
        np.testing.assert_allclose([h[k] for k in ("motor", "esc", "omega", "peak", "box", "peak_W")], m._motor(d, 1))
        r = performance(x)
        v = np.asarray(SPEED)
        drag = 0.5 * HOT * v * v * x.cda
        sl = m._slowing(d, 1, v, HOT, drag)
        shaft = m._shaft(d, 1, v, HOT, drag, sl) * np.where(v > 0.0, 1.1, 1.0)
        np.testing.assert_allclose(r["hot_W"], shaft + sum(m._losses(d, 1, shaft, sl)), atol=1.0e-7)
        np.testing.assert_allclose(r["motor_factor"], m.failure_factor(d, 1))
        np.testing.assert_allclose(h["installed"], 280.0 - m.masses(d, 1)["battery"] + PACK)
    assert np.isclose(HOLD, 180) and np.isclose(APPROACH, 1.10) and np.isclose(FLOOR, 2.88)
    print("H and six independent mission.py comparisons reproduced", flush=True)


def accessory_worlds(choices, watts=500):
    """Re-evaluate both gains and the absolute battery mission with a shared accessory load."""
    path = bat.ROOT / "results/stress_280_SA88_90_stack_six_packs_cooled_corner_first.json"
    worlds = json.loads(path.read_text())["worlds"]
    runs, entries, counts = [], [], {}
    for w in worlds:
        s = w["s"]
        ref = fixed_installation(H0, s, True, True)
        template = run.rows_for([D], s, NAMES)
        for key in ("bench", "balanced", "grid_bench", "fine"):
            x = choices[key]
            r = fixed_installation(x, s, True, True)

            def demand(z):
                p = z["hot_W"]
                return np.r_[p, p[[0, 2]] * z["motor_factor"]] + watts

            cut = 100 * (1 - max(demand(r) / demand(ref)))
            fit = installed_mass(x, s) <= 280 and min(r["torque_margin_Nm"], r["peak_esc_margin_W"]) >= 0
            row = add_auxiliary(row_for(x, r, template, FLOOR), watts)
            runs.append((key, str(w["seed"]), row))
            entries.append({"name": key, "seed": w["seed"], "fit": fit, "strict_pct": cut})
    for j in range(0, len(runs), 192):
        part = runs[j : j + 192]
        sc = score_rows(part, 1.25, 5.0)
        for item, (name, seed, row) in zip(entries[j : j + 192], part):
            item.update(battery_only_s=sc[name][seed]["planned_s"])
            if item["fit"] and item["strict_pct"] >= 17 and item["battery_only_s"] >= 1500:
                item["dense"] = bat.check_25min(row, NAMES, HOLD)
                item["dense_ok"] = not any(c["failed"] for c in item["dense"].values())
    for key in sorted({r["name"] for r in entries}):
        data = [r for r in entries if r["name"] == key]
        counts[key] = {
            "n": len(data),
            "power_ok": int(sum(t["strict_pct"] >= 17 for t in data)),
            "endurance_ok": sum(t["battery_only_s"] >= 1500 for t in data),
            "fits": int(sum(t["fit"] for t in data)),
            "joint_dense": sum(t.get("dense_ok", False) for t in data),
        }
        print("Accessory stress", key, counts[key], flush=True)
    return {"shared_W": watts, "counts": counts, "records": entries}


def main():
    bat.configure("H")
    check_model()
    groups = sweep()
    save(OUT / "power_sweep.json", groups)
    simulate(groups)
    choices = trials() | grid_designs(groups)
    designs = {
        k: choices[k] for k in ("reference", "drive_target", "bench", "grid_bench", "grid_matched", "balanced", "fine")
    }
    worlds = stress_worlds(designs)
    for key in ("bench", "grid_bench", "grid_matched", "balanced", "fine"):
        verify_worlds(worlds, key + "_both", choices[key])
    save(OUT / "power_worlds.json", worlds)


if __name__ == "__main__":
    main()
