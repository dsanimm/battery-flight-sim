"""Exploratory MAD AM40 10 KV / 61x17 direct-drive study on the heavy SA88 aircraft.

Run with the project interpreter, after the existing Batlib and power studies.
Force, RPM and power come from the two isolated-rotor tables. Installed inflow,
off-stand losses, forward flight, thermal exposure and fault control are estimates.
No thrust, voltage compatibility or safety qualification follows from this model.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from functools import lru_cache

import power_study as ps
import mission as m
import pack
import numpy as np
from scipy.optimize import brentq, nnls

SOURCE = ps.OUT / "am40_input.json"
DATA = json.loads(SOURCE.read_text(encoding="utf-8"))
D = DATA["diameter_m"]
R = D / 2
A = np.pi * R**2
N = 8
ARM = m._geometry(ps.D)[1]
SPAN = m.MAX_WIDTH_M["multicopter"]
AUX = 500.0
TARGET_S = 1500
PHASES = ["hover", "loiter", "divert", "motor_out_hover", "motor_out_divert"]
MILD = [0.0, ps.H["mild"]["v_loiter"], ps.H["mild"]["v_cruise"]]
FLOOR_V = ps.FLOOR * ps.NS
# Projected chord. Weighting with r^2 for lift, r^3 for profile power.
RADII = np.linspace(0.10, 1.0, len(DATA["chord_px"]))
CHORD = np.asarray(DATA["chord_px"]) / DATA["radius_px"]
SIGMA_L, SIGMA_P = [2 / np.pi * (j + 1) * np.trapezoid(CHORD * RADII**j, RADII) for j in (2, 3)]


@dataclass(frozen=True)
class Case:
    table: int = 355  # use this whole stand map, not the battery's operating voltage
    density: float = 1.184  # test air, unknown
    gross: float = 280.0
    download: float = 0.02
    drag: float = 0.48
    cd0: float = 0.010  # at CT/sigma = 0.09
    interference: float = 1.28  # induced power ratio in hover, two discs counted
    forward: float = 1.10
    layout: str = "coax"
    gap_m: float = 0.25 * ps.D["D"]  # existing hub positions throughout
    induced_rpm: bool = True
    fixed_efficiency: bool = False
    no_wake: bool = False
    loss_scale: float = 1.0


def aircraft(x):
    """Allow for the supplied leads only, unchanged equipment, 1 kg for other changes."""
    stagger = x.layout == "stagger"
    arm = (SPAN - D) / 2 if stagger else ARM
    peak = max(m.THRUST_MARGIN, 1.1 * (np.sqrt(2.0) if stagger else 4 / 3))
    booms = m.BOOM_KG_NM[1] * ps.D["gross"] * m.G * peak * (arm + x.gap_m / 2) if stagger else ps.MASS["booms"]
    rest = sum(ps.MASS[k] for k in ("pilot", "body", "systems", "parachute")) + ps.PACK + 1.0
    kits = DATA["kit_kg"] * N
    installed = rest + kits + booms
    return dict(
        kit_total_kg=kits,
        other_kg=rest,
        booms_kg=booms,
        installed_kg=installed,
        margin_kg=ps.D["gross"] - installed,
        heavy_kit_margin_kg=ps.D["gross"] - installed - N * DATA["kg_tolerance"],
        arm_m=arm,
        span_m=2 * arm + D,
        gap_D=x.gap_m / D,
        neighbor_spacing_D=2 * arm * np.sin(np.pi / (8 if stagger else 4)) / D,
        peak_factor=peak,
    )


@lru_cache(None)
def motor(table):
    """Nonnegative local loss law. Relative DC error weights stop the peak dominating.
    Use it only to scale measured loss as torque changes off the static curve.
    Static data cannot separate speed-dependent and load-dependent losses uniquely.
    """
    points = np.array(DATA[f"p61_{table}"])
    _, _, pin, pout, torque, _, _ = points.T
    mat = np.column_stack([np.ones(len(points)), torque**2])
    coef, _ = nnls(mat / pin[:, None], (pin - pout) / pin)
    return points, coef


def stand(table, kgf):
    pts, _ = motor(table)
    if np.min(kgf) < pts[0, -1] or np.max(kgf) > pts[-1, -1]:
        raise ValueError("Outside the published isolated thrust map")
    return [np.interp(kgf, pts[:, -1], pts[:, i]) for i in (2, 3, 5)]


def check_tables():
    checks = {}
    for table in (355, 400):
        a, c = motor(table)
        v, i, pin, pout, tq, rpm, thrust = a.T
        assert a.shape == (15, 7) and np.all(np.diff(thrust) > 0) and np.all(pout < pin)
        np.testing.assert_allclose(stand(table, thrust), a[:, [2, 3, 5]].T)
        b = np.array(DATA[f"p55_{table}"])
        balance = np.r_[pout - tq * rpm * np.pi / 30, b[:, 1] - b[:, 2] * b[:, 3] * np.pi / 30]
        assert abs(balance).max() < 4 and np.max(abs(v * i - pin)) < 3
        transfer_dc = b[:, 1] + c[0] + c[1] * b[:, 2] ** 2
        delta = transfer_dc / b[:, 0] - 1
        loo = np.interp(thrust[1::2], thrust[::2], pin[::2]) / pin[1::2] - 1
        checks[table] = dict(
            max_VI_difference_W=max(abs(v * i - pin)),
            max_shaft_difference_W=max(abs(balance)),
            loss_constant_W=c[0],
            loss_W_per_Nm2=c[1],
            other_prop_rms_dc_pct=100 * np.sqrt(np.mean(delta**2)),
            other_prop_max_abs_dc_pct=100 * max(abs(delta)),
            alternate_row_max_abs_dc_pct=100 * max(abs(loo)),
            voltage_span_V=[v.min(), v.max()],
            single_at_35p7_W_rpm=stand(table, 35.7),
        )
    return checks


def trim(layout, failed):
    """Peak-minimizing symmetric solutions for the project's linear lift/roll/pitch/yaw trim.
    Loss of one coax rotor unloads the diametrically opposite, counter-rotating unit.
    The two remaining singles get no benefit or debit from stopped blades.
    """
    if failed is None:
        return np.ones(N)
    if layout == "coax":
        w = np.full(N, 4 / 3)
        w[[failed, (failed ^ 1) ^ 4]] = 0.0
        return w
    a = np.sqrt(2.0)
    return np.roll([0.0, a, a, 2 - a, 4 - 2 * a, 2 - a, a, a], failed)


@lru_cache(None)
def geometry(layout, gap, failed):
    w = trim(layout, failed)
    ids = np.flatnonzero(w > 0)
    if layout == "coax":
        theta = np.arange(N) // 2 * np.pi / 2
        radius = ARM
        paired = w[ids ^ 1] > 0
    else:
        theta = np.arange(N) * np.pi / 4
        radius = (SPAN - D) / 2
        paired = np.ones(len(ids), bool)
    z = np.arange(N) % 2 * gap
    xyz = np.array([radius * np.cos(theta), radius * np.sin(theta), z]).T / D
    force = np.column_stack([np.ones(N), xyz[:, :2], (-1.0) ** np.arange(N)])
    np.testing.assert_allclose(w @ force, [N, 0, 0, 0], atol=1e-12)
    slopes, far = m._wake_at(xyz[ids].tolist())
    return ids, w[ids, None], paired[:, None], slopes, far


def inflow(vh2, v):
    """Glauert edgewise approximation, written without subtraction at high speed."""
    return vh2 / np.sqrt(np.hypot(0.5 * v**2, vh2) + 0.5 * v**2)


class IncompatibleProfile(ValueError):
    """At this drag the remaining shaft power would be below ideal."""


def operating(x, rho, speeds, failed=None):
    """Rows are active rotors, columns are speeds. Shaft and electrical watts stay distinct."""
    ids, load, paired, slopes, far = geometry(x.layout, x.gap_m, failed)
    near = np.where(paired, x.interference**2, 1.0)
    return response(x, rho, speeds, ids, load, near, lambda slope: np.interp(slope, slopes, far))


def response(x, rho, speeds, ids, load, near, far_wake):
    """Same stand-calibrated rotor equations for any specified array geometry.
    The caller supplies local thrust fractions and both wake factors.
    """
    v = np.asarray(speeds, float)[None, :]
    lift = x.gross * m.G * (1 + x.download)
    drag = 0.5 * rho * x.drag * v**2
    total = np.hypot(lift, drag)
    thrust = load * total / N
    dc0, shaft0, rpm0 = stand(x.table, thrust / m.G)
    u0 = rpm0 * np.pi * D / 60
    # Partition measured power once. Recalibrate kappa for every assumed reference
    # density and profile polar, preserving the original isolated-rotor measurement.
    ct = thrust / (x.density * A * u0**2)
    loading = ct / SIGMA_L
    profile0 = x.density * A * u0**3 * SIGMA_P * x.cd0 * m._drag(loading) / 8
    kappa = (shaft0 - profile0) / (thrust * np.sqrt(thrust / (2 * x.density * A)))
    if kappa.min() < 1.0:
        raise IncompatibleProfile("Profile assumption leaves less than ideal isolated induced power")

    # The two discs are counted separately. Apply the interaction to induced
    # velocity, not a blanket factor on the whole motor/ESC input.
    single = thrust / (2 * rho * A)
    mean = lift / (len(ids) * 2 * rho * A)
    vi0 = inflow(mean, v)
    blend = v**2 / (v**2 + vi0**2)
    slope = 1.5 * vi0 / np.maximum(v, 1.0) + drag / lift
    far_factor = far_wake(slope)
    wake = (1 - blend) * near + blend * far_factor
    if x.no_wake:
        wake = np.ones_like(wake)
    vi = inflow(single * wake, v)
    # Project fixed-pitch relation with a measured hover reference for each load.
    # v_i seen by the blades is uncertain. Also run with isolated-rotor RPM.
    u = u0 * np.sqrt(x.density / rho)
    a = loading / 2.85 + np.sqrt(single) / (2 * u)
    b = ((vi if x.induced_rpm else inflow(single, v)) + v * drag / total) / (2 * u)
    c = a * 1.5 * (v / u) ** 2 - loading / 2.85
    speed = (b + np.sqrt(b * b - 4 * a * c)) / (2 * a)
    tip = u * speed
    mu = v / tip
    rpm = tip * 60 / (np.pi * D)
    profile = rho * A * tip**3 * SIGMA_P * x.cd0 * m._drag(loading / speed**2) * (1 + 4.65 * mu**2) / 8
    induced = kappa * thrust * vi
    airframe = load * drag * v / N
    shaft = (induced + profile + airframe) * np.where(v > 0, x.forward, 1.0)
    torque = shaft * R / tip
    c0, c2 = motor(x.table)[1]
    scale = (c0 + c2 * torque**2) / (c0 + c2 * (shaft0 * R / u0) ** 2)
    loss = (dc0 - shaft0) * (shaft / shaft0 if x.fixed_efficiency else scale) * x.loss_scale
    dc = shaft + loss
    if not np.isfinite(dc).all():
        raise ArithmeticError("No finite fixed-pitch solution")
    return dict(
        ids=ids,
        thrust_kgf=thrust / m.G,
        shaft_W=shaft,
        dc_W=dc,
        loss_W=loss,
        rpm=rpm,
        torque_Nm=torque,
        tip_m_s=tip,
        induced_W=induced,
        profile_W=profile,
        drag_W=airframe,
        inflow=vi,
        kappa=kappa,
        advance=mu,
        ct=ct / speed**2,
        total_W=dc.sum(axis=-2),
    )


def station(r):
    out = {
        k: r[k].max(0)
        for k in ("rpm", "torque_Nm", "shaft_W", "thrust_kgf", "ct", "advance", "tip_m_s", "dc_W", "loss_W")
    }
    return dict(
        bus_W=r["total_W"],
        max_single=out,
        component_W={k: r[k].sum(0) for k in ("induced_W", "profile_W", "drag_W", "shaft_W", "loss_W")},
        kappa=[r["kappa"].min(), r["kappa"].max()],
    )


def evaluate(x, detail=False):
    hot = operating(x, ps.HOT, ps.SPEED)
    mild = operating(x, ps.COOL, MILD)
    faults = [operating(x, ps.HOT, [0, ps.SPEED[-1]], f) for f in range(N)]
    # Worst hover and worst diversion may come from different failed positions.
    failed = np.stack([f["total_W"] for f in faults])
    result = dict(hot_W=hot["total_W"], mild_W=mild["total_W"], fault_W=failed.max(0))
    if detail:
        result.update(
            hot=station(hot),
            mild=station(mild),
            outage_W=failed,
            worst_fault_loads={
                k: np.stack([f[k].max(0) for f in faults]).max(0)
                for k in ("thrust_kgf", "shaft_W", "dc_W", "loss_W", "torque_Nm", "rpm")
            },
            motor_plus_esc_heat_kJ_each=hot["loss_W"][0, 1] * (1320 + ps.HOLD) / 1000,
        )
    return result


def metrics(case, ref, aux=AUX):
    def phases(r):
        return np.r_[r["hot_W"], r["fault_W"]] + aux

    p, base = phases(case), phases(ref)
    cut = 100 * (1 - p / base)

    def energy(r):
        return (np.dot(r["hot_W"], ps.LOADS) + aux * (TARGET_S + ps.HOLD)) / 3.6e6

    return dict(
        bus_W=p,
        reduction_pct=cut,
        strict_pct=min(cut),
        weakest=PHASES[int(np.argmin(cut))],
        normal_kWh=energy(case),
        energy_cut_pct=100 * (1 - energy(case) / energy(ref)),
        pass_17=bool(min(cut) >= 17 and energy(case) <= 0.83 * energy(ref)),
    )


def control(tag):
    r = json.loads((ps.OUT / "power_cases.json").read_text(encoding="utf-8"))["sensitivity"][tag]
    p = np.array(r["hot_W"])
    return dict(hot_W=p, mild_W=np.array(r["mild_W"]), fault_W=p[[0, 2]] * r["motor_factor"])


def battery_row(result, prototype, aux=AUX, floor=FLOOR_V):
    # Use the same terminal and weak-cell convention as power_study.
    # Set the two post-failure loads separately before adding accessory power.
    h, _, _ = result["hot_W"]
    fh, fd = result["fault_W"]
    row = ps.row_for(ps.H0, dict(result, motor_factor=fh / h), prototype, floor / ps.NS)
    i = ps.NAMES.index("motor out")
    row["p_divert"][i] = fd / (row["land"][i] * ps.D["cells"])
    r = ps.add_auxiliary(row, aux)
    for j, n, hover, div in [(i, 505, fh, fd), (ps.NAMES.index("pack out"), 404, h, result["hot_W"][2])]:
        np.testing.assert_allclose(
            [r["p_hover"][j], r["p_divert"][j], r["p_hover"][j] * r["approach"][j]],
            np.array([hover + aux, div + aux, ps.APPROACH * hover + aux]) / (n * r["land"][j]),
        )
    return r


def restrung(row, mass, count, ns):
    """Rescale delivered watts per cell, recalculate housing, bus floor and pack loss.
    Retain the per-cell wiring and Batlib sag allowance. Gross weight stays at 280 kg.
    """
    cells = count * ns
    kg = cells * pack.CELL["kg"] + sum(pack.housing("stack", count, cells, 1).values())
    kg += (count - 4) * (pack.PACK_EXTRA_KG[1] - pack.PARTS["monitoring board, sense wires"][0][1])
    amb, capacity = pack.housing_heat("stack", count, cells, 1)
    out = {k: v.copy() for k, v in row.items()}
    for name in ("p_hover", "p_cruise", "p_divert"):
        out[name] *= ps.D["cells"] / cells
    out["land"][ps.NAMES.index("pack out")] = count / (count - 1)
    out["amb"][:] = amb
    out["c_extra"][:] = capacity
    out["v_min"][:] = max(pack.V_PACK_MIN, pack.V_BUS_MIN / ns, ps.FLOOR)
    return out, dict(
        packs=count,
        series=ns,
        cells=cells,
        full_V=4.2 * ns,
        kg=kg,
        installed_kg=mass["installed_kg"] + kg - ps.PACK,
        floor_V=ns * out["v_min"][0],
    )


def scenarios():
    """Use both tables as independent choices of template, not independent samples."""
    for table in (355, 400):
        x = Case(table=table)
        alt = replace(
            x, layout="stagger", gap_m=0.25 * D, interference=1.094, drag=x.drag + 2 * m.RAISED_DRAG * 0.25 * D
        )
        # Test each change by itself before combining favorable assumptions.
        cases = {
            "coax": x,
            "stock_frame": replace(x, download=0.05, drag=0.60),
            "nominal_mass": replace(x, gross=aircraft(x)["installed_kg"]),
            "low_interference": replace(x, interference=1.22),
            "high_interference": replace(x, interference=1.41),
            "no_wakes": replace(x, no_wake=True),
            "no_wakes_no_forward_allowance": replace(x, no_wake=True, forward=1.0),
            "isolated_rpm": replace(x, induced_rpm=False),
            "constant_efficiency": replace(x, fixed_efficiency=True),
            "loss_up_10": replace(x, loss_scale=1.10),
            "loss_down_10": replace(x, loss_scale=0.90),
            "less_profile": replace(x, cd0=0.008),
            "more_profile": replace(x, cd0=0.012),
            "no_forward_allowance": replace(x, forward=1.0),
            "high_forward_allowance": replace(x, forward=1.30),
            "thin_test_air": replace(x, density=1.10),
            "dense_test_air": replace(x, density=1.225),
            "favorable_coax": replace(
                x, interference=1.22, density=1.10, forward=1.0, cd0=0.008, fixed_efficiency=True, induced_rpm=False
            ),
            "stagger": alt,
            "stagger_low": replace(alt, interference=1.047),
            "stagger_high": replace(alt, interference=1.15),
            "stagger_favorable": replace(alt, interference=1.047, drag=x.drag, cd0=0.008, forward=1.0),
        }
        for name, value in cases.items():
            yield f"{name}_{table}", value


def extra_checks(x, r, ref):
    """Necessary hover thresholds, isolated loads, high-thrust screens and speed sensitivity."""
    cap = 0.83 * (ref["hot_W"][0] + AUX) - AUX

    def gap(y):
        return operating(y, ps.HOT, [0.0])["total_W"][0] - cap

    k = brentq(lambda u: gap(replace(x, interference=u)), 1.0, 1.6)
    mass = brentq(lambda u: gap(replace(x, gross=u)), 175.0, 330.0)
    iso = operating(replace(x, no_wake=True), ps.HOT, [0.0])["total_W"][0]
    c = aircraft(x)
    worst = operating(replace(x, gross=x.gross * c["peak_factor"]), ps.HOT, [0.0])
    data = dict(
        hover_cap_prop_W=cap,
        hot_isolated_W=iso,
        allowable_uplift_pct=100 * (cap / iso - 1),
        predicted_uplift_pct=100 * (r["hot_W"][0] / iso - 1),
        max_hover_interference=k,
        hover_break_even_kg=mass,
        mass_gap_kg=c["installed_kg"] - mass,
        peak_screen=station(worst),
        proposed_approach_W=(ps.APPROACH * r["hot_W"][0] + AUX),
        motor_out_approach_W=(ps.APPROACH * r["fault_W"][0] + AUX),
    )
    # Also report the upper/lower thrust exposure, without assuming either
    # split independently balances the reaction torques.
    if x.layout == "coax":
        pair = 2 * x.gross * (1 + x.download) / N
        data.update(
            upper_fraction_at_rating=DATA["recommended_kgf"] / pair,
            split_60_40_kgf=[0.6 * pair, 0.4 * pair],
            split_60_40_fault_paired_kgf=[0.8 * pair, 0.4 * pair * 4 / 3],
        )
    return data


def retime(x, r):
    # Only the cruise/loiter leg is changed. Preserve diversion speed and time.
    out, tuned = {}, dict(r)
    grid = np.arange(60, 441) / 10
    for name, density in [("hot", ps.HOT), ("mild", ps.COOL)]:
        p = operating(x, density, grid)
        best = int(np.argmin(p["total_W"]))
        out[name] = dict(
            best_m_s=grid[best],
            min_prop_W=p["total_W"][best],
            integer_speed_m_s=grid[::10],
            prop_W=p["total_W"][::10],
            advance=p["advance"][:, best].max(),
            ct=p["ct"][:, best].max(),
        )
        key = name + "_W"
        tuned[key] = r[key].copy()
        tuned[key][1] = p["total_W"][best]
    return out, tuned


def original_speed(name, rec, proto):
    """Apply the same 0.1 m/s grid to the existing direct drive. Keep its installed hardware."""
    x = ps.H0 if name == "reference_both" else replace(ps.H0, download=0.02, cda=0.48)
    hw = ps.hardware(ps.H0)
    assert x.gear == 1 and x.split == 0
    grid = np.arange(60, 441) / 10
    tuned = dict(rec["loads"])
    detail = {}
    for label, rho, speeds in [("hot", ps.HOT, ps.SPEED), ("mild", ps.COOL, MILD)]:
        k = np.sqrt(ps.COOL / rho)
        y = replace(x, tip=x.tip * k)
        p = ps.point(y, hw | {"omega": hw["omega"] * k}, rho, np.r_[speeds, grid])[0]
        np.testing.assert_allclose(tuned[label + "_W"], p[:3])
        best = int(np.argmin(p[3:]))
        detail[label] = dict(best_m_s=grid[best], min_prop_W=p[best + 3], integer_speed_m_s=grid[::10], prop_W=p[3::10])
        tuned[label + "_W"] = p[:3].copy()
        tuned[label + "_W"][1] = p[best + 3]
    rec["original_speed_search"] = detail
    rec["retimed_comparison"] = metrics(tuned, control("reference_both"))
    return (name, "retimed", battery_row(tuned, proto))


def sweep():
    ps.bat.configure("H")
    assert ps.D["cells"] == 505 and ps.NS == 101 and pack.PACKS == 5 and ps.HOLD == 180 and ps.APPROACH == 1.1
    assert ps.SPEED == [0.0, 19.0, 30.0] and m.HEADING == "corner" and ps.NAMES == list(pack.CASES)
    prototype = ps.run.rows_for([ps.D], 1, ps.NAMES)
    ref = control("reference_both")
    runs, records = [], {}
    for name in ("reference_both", "balanced_both"):
        r = control(name)
        records[name] = dict(loads=r, comparison=metrics(r, ref))
        runs.append((name, "standard", battery_row(r, prototype)))
    original = ps.fixed_installation(ps.H0, density=True, mechanical=True)
    for k in ("hot_W", "mild_W"):
        np.testing.assert_allclose(original[k], ref[k])
    np.testing.assert_allclose(original["hot_W"][[0, 2]] * original["motor_factor"], ref["fault_W"])
    # Airframe-only counterfactual with the original hardware and the same assumed
    # download and drag as the improved AM40 configuration.
    z = ps.fixed_installation(
        replace(ps.H0, download=0.02, cda=0.48), density=True, mechanical=True, installed=ps.hardware(ps.H0)
    )
    clean = dict(hot_W=z["hot_W"], mild_W=z["mild_W"], fault_W=z["hot_W"][[0, 2]] * z["motor_factor"])
    records["airframe_only"] = dict(loads=clean, comparison=metrics(clean, ref))
    runs.append(("airframe_only", "standard", battery_row(clean, prototype)))
    for name in ("reference_both", "airframe_only"):
        runs.append(original_speed(name, records[name], prototype))
    for name, x in scenarios():
        inspect = name in {f"{k}_{x.table}" for k in ("coax", "stagger", "stock_frame")}
        r = evaluate(x, inspect)
        record = dict(inputs=asdict(x), mass=aircraft(x), loads=r, comparison=metrics(r, ref))
        records[name] = record
        runs.append((name, "standard", battery_row(r, prototype)))
        if inspect:
            record["loiter_search"], faster = retime(x, r)
            record["retimed_comparison"] = metrics(faster, ref)
            runs.append((name, "retimed", battery_row(faster, prototype)))
            if name.startswith("stock"):
                row, spec = restrung(battery_row(r, prototype), record["mass"], 5, 96)
                record["battery_options"] = {"pack_5x96": spec}
                runs.append((name, "pack_5x96", row))
                continue
            record["diagnostics"] = extra_checks(x, r, ref)
            for floor in (315.0, 355.0):
                runs.append((name, f"floor_{floor:g}", battery_row(r, prototype, floor=floor)))
            for aux in (0.0, 1000.0):
                runs.append((name, f"aux_{aux:g}", battery_row(r, prototype, aux=aux)))
            if name.startswith("coax"):
                record["battery_options"] = {}
                base = battery_row(r, prototype)
                for count, ns in ((5, 96), (5, 101), (5, 103), (6, 84)):
                    row, spec = restrung(base, record["mass"], count, ns)
                    if (count, ns) == (5, 101):
                        np.testing.assert_allclose(spec["kg"], ps.PACK)
                        for key in base:
                            np.testing.assert_allclose(row[key], base[key])
                        record["battery_options"]["standard"] = spec
                    else:
                        key = f"pack_{count}x{ns}"
                        record["battery_options"][key] = spec
                        runs.append((name, key, row))
                # No credit in motor-out response. A 5% hover-only change is a sensitivity.
                split = dict(r)
                for key in ("hot_W", "mild_W"):
                    split[key] = r[key] * [0.95, 1.0, 1.0]
                record["hover_split_sensitivity"] = metrics(split, ref)
                runs.append((name, "hover_minus_5pct", battery_row(split, prototype)))
    return records, runs


def pair_comparison():
    """Scale measured paired DC watts at unchanged ideal-to-electrical efficiency.
    This checks order of magnitude only. It supplies no AM40 model inputs.
    """
    pairs = {}
    for r in DATA["other_pairs"]:
        assert r["kgf"][0] < 71.4 < r["kgf"][1]
        p = np.interp(71.4, r["kgf"], r["W"])
        pairs[r["name"]] = dict(
            measured_interpolation_W=p,
            if_same_efficiency_at_hot_61in_W=p * np.sqrt(1.184 / ps.HOT) * r["diameter_in"] / 61,
        )
    return pairs


def refine(row, t):
    """Challenge each 5 s result up to the next checkpoint on a 0.625 s grid."""
    dt = 0.625
    endings = ps.bat.check_25min(row, ps.NAMES, ps.HOLD, dt=dt, planned_s=t + 5)
    bad = [v["first_failure_start_s"] for v in endings.values() if v["failed"]]
    first = min(bad) + pack.LANDING_S - ps.HOLD if bad else None
    # A coarser sweep can miss a limit very close to the boundary.
    safe = min(t, 5.0 * np.floor((first - dt) / 5)) if bad else t
    path = ps.late_trace(row, safe, dt=0.3125)
    assert not any(v["violation"] for v in path.values())
    return dict(
        endings_dt_s=dt,
        checked_through_planned_s=t + 5,
        by_case=endings,
        first_failing_plan_s=first,
        verified_5s_plan_s=safe,
        pack_out_dt_s=0.3125,
        late_pack_out=path,
    )


def loaded_step(b, low, high, penalty, aux, dt):
    """Self-consistent DC demand and terminal voltage for a late pack-loss sensitivity.
    low/high and aux are W per live cell. Interpolate the two whole propulsion
    templates and clamp outside them. Add only the stated low-bus perturbation.
    """
    x = b.xa
    ch, dch, r0 = pack._AVERAGE.params(x["soc"], b.T[:3].mean(0))[:3]
    e = 0.5 * (ch + dch) + 0.5 * x["h"] * (ch - dch) - x["u1"] - x["u2"]
    r = r0 * b.row["r"] + b.row["r_ext"]
    p = low
    for _ in range(8):
        v = 0.5 * ps.NS * (e + np.sqrt(np.maximum(0.0, e**2 - 4 * r * p)))
        p = (
            low
            + (high - low) * np.clip((v - 355) / 45, 0.0, 1.0)
            + penalty * (low - aux) * np.clip((355 - v) / (355 - FLOOR_V), 0.0, 1.0)
        )
    why, o = b.step(p, dt)
    good = why == ""
    if np.max(abs(ps.NS * o["V"] - v), initial=0.0, where=good) > 1e-4:
        raise ArithmeticError("Power and battery bus voltage did not converge")
    return why, ps.NS * o["V"]


def voltage_sensitivity(runs, rec):
    """Pack-loss branch only. Compare fixed maps and voltage interpolation on identical trajectories."""
    dt, mark = 1.25, 5
    data = {(tag, key): row for tag, key, row in runs}
    names = ("fixed_355", "fixed_400", "blend", "blend_plus_5pct", "blend_plus_10pct")
    penalty = np.array([0.0, 0.0, 0.0, 0.05, 0.10])
    low_limit = min(motor(355)[0][:, 0])
    i = ps.NAMES.index("pack out")
    results = {}
    for design, mode in (("stock_frame", "standard"), ("coax", "standard"), ("coax", "retimed")):
        rows = [data[f"{design}_{t}", mode] for t in (355, 400)]
        b = pack._Batch({k: np.repeat(v[i], len(names)) for k, v in rows[0].items()})

        def demand(field, post=False, land=False):
            def watts(row):
                w = row[field][i]
                return w * (row["land"][i] if post else 1.0) * (row["approach"][i] if land else 1.0)

            lo, hi = map(watts, rows)
            return np.array([lo, hi, lo, lo, lo]), np.array([lo, hi, hi, hi, hi])

        takeoff, level = demand("p_hover"), demand("p_cruise")
        starts = np.arange(0, TARGET_S + ps.HOLD - pack.LANDING_S + 1, mark)
        later = b.row["r"].copy()
        snapshots, valid, exposure = [], [], []
        passed = np.ones(len(names), bool)
        below = np.zeros(len(names))
        for k in range(round(starts[-1] / dt) + 1):
            t = k * dt
            if t % mark == 0:
                snapshots.append(b.vector())
                valid.append(passed.copy())
                exposure.append(below.copy())
            if t == starts[-1]:
                break
            b.row["r"] = b.row["r_takeoff"] if t < pack.TAKEOFF_S else later
            load = takeoff if t < pack.TAKEOFF_S else level
            why, bus = loaded_step(b, *load, penalty, AUX / 505, dt)
            passed &= why == ""
            below += dt * (bus < low_limit)
        case, at = np.where(np.array(valid).T)
        branches = b.pick(case).load(np.stack(snapshots, axis=-1)[:, case, at])
        rr = branches.row
        rr["r"] = np.where(starts[at] < pack.TAKEOFF_S, rr["r_takeoff"], rr["r"])
        ok = np.ones(len(case), bool)
        minimum = np.full(len(case), np.inf)
        exposure = np.array(exposure)[at, case]
        fault_below = np.zeros(len(case))
        for seconds, load in [
            (pack.DETECT_S, demand("p_hover", True)),
            (pack.DIVERT_S, demand("p_divert", True)),
            (pack.LANDING_S, demand("p_hover", True, True)),
        ]:
            for k in range(round(seconds / dt) + 1):
                step = dt if k * dt < seconds else 0.0
                why, bus = loaded_step(branches, load[0][case], load[1][case], penalty[case], AUX / 404, step)
                ok &= why == ""
                minimum = np.minimum(minimum, bus)
                fault_below += step * (bus < low_limit)
        out = {}
        for j, name in enumerate(names):
            good = np.flatnonzero((case == j) & ok)
            if not len(good) or not np.array_equal(at[good], np.arange(len(good))):
                raise ValueError("No continuous series of successful outage starts")
            last = good[-1]
            plan = starts[at[last]] + pack.LANDING_S - ps.HOLD
            if name.startswith("fixed"):
                score = rec[design + "_" + name[-3:]]["mission"][mode]
                assert score["limiting_case"] == "pack out" and plan == score["planned_s"]
            out[name] = dict(
                pack_out_plan_s=plan,
                min_outage_V=minimum[last],
                prefix_below_test_s=exposure[last],
                outage_below_test_s=fault_below[last],
                through_touchdown_s=starts[at[last]] + pack.DETECT_S + pack.DIVERT_S + pack.LANDING_S,
            )
        results[design if mode == "standard" else design + "_retimed"] = out
    return dict(
        dt_s=dt,
        outage_grid_s=mark,
        low_test_V=low_limit,
        model="Interpolate DC between 355 and 400 V. Clamp. Optional extra propulsion demand ramps linearly from 0 at 355 V to 5 or 10% at the project floor. Pack failure only.",
        results=results,
    )


def paired_airframes():
    """Same 96 background draws as the project. Hold kits, hub locations and all 505 cells fixed."""
    path = ps.bat.ROOT / "results/stress_280_SA88_90_stack_six_packs_cooled_corner_first.json"
    worlds = json.loads(path.read_text())["worlds"]
    designs = {key: x for key, x in scenarios() if key.startswith(("stock_frame_", "coax_"))}
    rows, entries, incompatible = [], [], []
    for w in worlds:
        s, key = w["s"], str(w["seed"])
        proto = ps.run.rows_for([ps.D], s, ps.NAMES)
        z = ps.fixed_installation(ps.H0, s, density=True, mechanical=True)
        ref = dict(hot_W=z["hot_W"], mild_W=z["mild_W"], fault_W=z["hot_W"][[0, 2]] * z["motor_factor"])
        rows.append(("reference", key, battery_row(ref, proto)))
        z = ps.fixed_installation(
            replace(ps.H0, download=0.02, cda=0.48), s, density=True, mechanical=True, installed=ps.hardware(ps.H0)
        )
        clean = dict(hot_W=z["hot_W"], mild_W=z["mild_W"], fault_W=z["hot_W"][[0, 2]] * z["motor_factor"])
        rows.append(("clean", key, battery_row(clean, proto)))
        parts = m.masses(ps.D, s)
        mass = sum(parts[k] for k in ("pilot", "body", "systems", "parachute", "booms")) + 1 + N * DATA["kit_kg"]
        mass += (
            ps.H["cells_kg"]
            + sum(pack.housing("stack", 5, 505, s).values())
            + m.at(pack.PACK_EXTRA_KG, s, "packs")
            - m.at(pack.PARTS["monitoring board, sense wires"][0], s, "overhead")
        )
        for name, x in designs.items():
            # A measured rotor table takes precedence over generic mass and drive-loss draws.
            y = replace(
                x,
                download=x.download * m.at(m.DOWNLOAD, s, "download") / 0.05,
                drag=x.drag * m.at(m.LAYOUTS["multicopter"]["drag_area"], s, "drag:multicopter") / 0.60,
                cd0=m.at(m.ROTOR_CD0, s, "rotor_cd0"),
                interference=m.at(m.COAX, s, "coax"),
                forward=m.at(m.CRUISE_EXTRA, s, "cruise_extra"),
            )
            try:
                r = evaluate(y)
            except IncompatibleProfile as exc:
                incompatible.append(dict(seed=key, design=name, cd0=y.cd0, reason=str(exc)))
                continue
            a = metrics(r, ref)
            rows.append((name, key, battery_row(r, proto)))
            entries.append(
                dict(
                    seed=key,
                    design=name,
                    kg=mass,
                    min_cut_pct=a["strict_pct"],
                    energy_cut_pct=a["energy_cut_pct"],
                    pass_17=a["pass_17"],
                )
            )
    scores = ps.score_rows(rows, 1.25, 5.0)
    counts = {}
    for e in entries:
        t = scores[e["design"]][e["seed"]]
        e.update(
            battery_s=t["planned_s"],
            ref_s=scores["reference"][e["seed"]]["planned_s"],
            same_airframe_s=scores["clean" if e["design"].startswith("coax") else "reference"][e["seed"]]["planned_s"],
            limiting_case=t["limiting_case"],
            limit=t["limit"],
        )
    for name in designs:
        data = [e for e in entries if e["design"] == name]
        q = lambda k: np.percentile([e[k] for e in data], [10, 50, 90])
        counts[name] = dict(
            n=len(data),
            incompatible=len(worlds) - len(data),
            fits_kg=sum(e["kg"] <= 280 for e in data),
            battery_25=sum(e["battery_s"] >= TARGET_S for e in data),
            beats_reference_time=sum(e["battery_s"] > e["ref_s"] for e in data),
            beats_same_airframe=sum(e["battery_s"] > e["same_airframe_s"] for e in data),
            pass_17=sum(e["pass_17"] for e in data),
            joint=sum(e["pass_17"] and e["kg"] <= 280 and e["battery_s"] >= TARGET_S for e in data),
            p10_p50_p90_s=q("battery_s"),
            p10_p50_p90_min_cut_pct=q("min_cut_pct"),
        )
    return dict(
        source=path.name,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        counts=counts,
        records=entries,
        incompatible=incompatible,
        note="Paired input sensitivities only. Fixed kits at nominal mass. Durations evaluated at 280 kg even when over mass. Incompatible drag and induced-power splits excluded. No flight probabilities.",
    )


def required_loiter(rec, runs):
    """Loiter-only inverse. Keep the real hover, divert, fault and accessory loads.
    A common fraction applies to hot and mild propulsion loiter power, including the hold.
    """
    grid = range(17000, 23501, 100)
    rows = []
    for name, label, row in runs:
        if label != "standard" or "loiter_search" not in rec[name]:
            continue
        for power in grid:
            factor = (power - AUX) / rec[name]["loads"]["hot_W"][1]
            p = (row["p_cruise"] - AUX / 505) * factor + AUX / 505
            rows.append((name, power, row | dict(p_cruise=p)))
    scores = ps.score_rows(rows, 1.25, 5.0)
    for name, values in scores.items():
        good = [power for power in grid if values[power]["planned_s"] >= TARGET_S]
        assert good and good == list(range(grid.start, max(good) + 1, grid.step)) and good[-1] < grid[-1]
        last, first = good[-1], good[-1] + grid.step
        rec[name]["loiter_only_25min"] = dict(
            max_passing_W=last,
            first_failing_W=first,
            cut_from_model_pct=100 * (1 - last / rec[name]["comparison"]["bus_W"][1]),
            at_last=values[last],
            at_next=values[first],
        )
        if name.startswith("coax"):
            row = next(r for tag, p, r in rows if tag == name and p == last)
            check = ps.bat.check_25min(row, ps.NAMES, ps.HOLD)
            rec[name]["loiter_only_25min"]["dense_at_last"] = check
    return dict(
        min_W=grid.start,
        max_W=grid[-1],
        step_W=grid.step,
        sets=len(rows),
        note="Vary only loiter including reserve hold, in proportion to hot and mild propulsion. Fixed accessory watts.",
    )


def main():
    ps.bat.configure("H")
    checks = check_tables()
    ps.check_model()
    rec, runs = sweep()
    print(f"{len(rec)} aircraft cases, {len(runs)} load sets, {len(runs)*len(ps.NAMES)} battery cases", flush=True)
    scored = ps.score_rows(runs, dt=1.25, mark=5.0)
    previous = json.loads((ps.OUT / "power_cases.json").read_text())["auxiliary_W"]
    for name, r in rec.items():
        r["mission"] = scored[name]
        for key, spec in r.get("battery_options", {}).items():
            r["mission"][key]["floor_after_wire_V"] = spec["floor_V"]
        if name in ("reference_both", "balanced_both"):
            prev = previous[name]["500"]
            assert r["mission"]["standard"]["cases_s"] == prev["cases_s"]
            np.testing.assert_allclose(r["comparison"]["normal_kWh"], prev["normal_kWh"])
        if "loiter_search" in r or "inputs" not in r:
            print(
                name,
                "W",
                np.round(r["comparison"]["bus_W"]),
                "s",
                {k: v["planned_s"] for k, v in r["mission"].items()},
                flush=True,
            )
    for name, label, row in runs:
        base = label == "standard" and "loiter_search" in rec[name]
        tuned = label == "retimed" and name in ("coax_355", "coax_400", "airframe_only")
        if base or tuned:
            score = rec[name]["mission"][label]
            d = refine(row, score["planned_s"])
            rec[name]["dense" if base else "dense_retimed"] = d
            print(
                name,
                label,
                "checked plan",
                d["verified_5s_plan_s"],
                "first failure",
                d["first_failing_plan_s"],
                flush=True,
            )
    out = dict(
        scope="Exploratory. No independent flight truth, safety, fire or equipment compatibility guarantee.",
        guarantee_class="CONDITIONAL_INDEPENDENT_CHANNELS",
        uniform_audits=0,
        zero_error_fdp_floor_95=1.0,
        audit_note="No independent audit. The error bound is vacuous. All templates share models.",
        source_sha256={
            f: hashlib.sha256((ps.OUT / f).read_bytes()).hexdigest()
            for f in (SOURCE.name, "aircraft.json", "sa88_batlib.json", "power_cases.json")
        },
        duty=dict(
            hot_kg_m3=ps.HOT,
            mild_kg_m3=ps.COOL,
            hot_m_s=ps.SPEED,
            mild_m_s=MILD,
            aux_W=AUX,
            phases=PHASES,
            target_s=TARGET_S,
            hold_s=ps.HOLD,
            approach=ps.APPROACH,
            floor_V=FLOOR_V,
            takeoff_s=pack.TAKEOFF_S,
            landing_s=pack.LANDING_S,
            divert_s=pack.DIVERT_S,
            detect_s=pack.DETECT_S,
            goaround_s=pack.GOAROUND_S,
            mark_s=5.0,
            dt_s=1.25,
            sets=len(runs),
            battery_cases=len(runs) * len(ps.NAMES),
            cap_W=0.83 * rec["reference_both"]["comparison"]["bus_W"],
            energy_cap_kWh=0.83 * rec["reference_both"]["comparison"]["normal_kWh"],
        ),
        blades=dict(lift_solidity=SIGMA_L, power_solidity=SIGMA_P),
        table_checks=checks,
        other_pairs=pair_comparison(),
        cases=rec,
        voltage_sensitivity=voltage_sensitivity(runs, rec),
        loiter_inverse=required_loiter(rec, runs),
        paired=paired_airframes(),
    )
    ps.save(ps.OUT / "am40_results.json", out)
    print("Saved am40_results.json", flush=True)


if __name__ == "__main__":
    main()
