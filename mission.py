"""Aircraft layer: component mass build-up, hover and forward-flight power, motor-failure trim.

Triples are (optimistic, nominal, pessimistic). A scenario s is 0, 1 or 2, or a dict giving each uncertain
parameter its own position between 0 and 2 (used by the uncertainty test). ASSUMED = estimate, not data.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

G = 9.81
RHO0 = 1.225
SCENARIOS = ("optimistic", "nominal", "pessimistic")
PILOT_KG = (95.0,) * 3                # user decision 2026-12-23, so not an uncertainty
ETA_ELEC = (0.90, 0.87, 0.83)        # ASSUMED motor + controller
# Weights below were grounded on 2026-12-23; sources and the aircraft check are in HANDOFF.md and `run.py anchors`.
TORQUE_NM_KG = (20.0, 15.5, 13.0)    # bench tables at full throttle: T-Motor U15XXL PRO 18.0 / 15.5, U15XL PRO 15.1, U15XXL 15.0
                                     # hover asks at most 10.8; the same motor's table shows 14.7 held for 7 min at 32 degC
ESC_W_KG = (25e3, 22e3, 17e3)        # shaft W per kg: Hobbywing 400 V controller 1.2 kg for about 27 kW (P50M, P65V)
ESC_MIN_KG = (0.5, 0.8, 1.2)         # ASSUMED floor for a small 400 V controller; 1.2 kg is the smallest one found on sale
PROP_KG = (0.24, 0.29, 0.32)         # kg / m^2.5, carbon two-blade: 62 in 0.92 kg, 72 in 1.08 kg, 78 in 1.72 kg
BOOM_KG_NM = (1.0e-3, 1.6e-3, 2.4e-3)  # kg per N peak thrust per m. CALCULATED 1.0e-3 (350 MPa, factor 3, 12 Hz, +35% joints); rest margin
WING_FACTOR = (0.75, 1.0, 1.4)       # on the mean of the Nicolai and Raymer light-aircraft wing equations, 5.7 g ultimate
SYSTEMS_KG = (3.0, 5.0, 8.0)         # ASSUMED avionics, radios, contactors and fuses for four packs
CHUTE_KG = 9.5                       # Galaxy GRS 270-280 kg class: 8.8-10.2 kg
THRUST_MARGIN = 1.5                  # peak / hover thrust, raised if motor-out trim needs more

LAYOUTS = {
    "multicopter": dict(kappa=1.15, vtip=140.0, cd0=0.015, ct_sigma=0.09, tail=0.0, download=0.0,
                        drag_area=(0.4, 0.6, 0.9)),
    "helicopter": dict(kappa=1.15, vtip=170.0, cd0=0.011, ct_sigma=0.07, tail=0.08, download=0.03,
                       drag_area=(0.35, 0.5, 0.8)),
    "winged": dict(kappa=1.15, vtip=150.0, cd0=0.015, ct_sigma=0.09, tail=0.0, download=0.03,
                   drag_area=(0.15, 0.22, 0.35)),
}
# Body = seat, frame or shell, controls, landing gear. It is what a real aircraft leaves after the parts above are subtracted, worked out
# again for every draw of those parts, so an error in a part cancels at the size of the real aircraft and only its scaling remains.
# empty = published weight without batteries, kg. remove = things that aircraft carries and ours does not (or that are added separately).
BODY_FROM = {
    # Jetson ONE: 55 kg without batteries, 210 kg takeoff, open aluminium frame; 1.2 m rotors are a guess.
    # It has a parachute, but whether the 55 kg includes it is not published; ASSUMED not (if it does, +5 min nominal at P60B, 90%)
    "multicopter": dict(empty=(53.0, 55.0, 60.0), remove=dict(), parts=("systems", "rotor", "drive", "booms"),
                        d=dict(layout="multicopter", gross=210, D=1.2, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power")),
    # Pivotal Helix: 158 kg with an 8 kWh battery (180-215 Wh/kg), 258 kg takeoff, closed carbon shell, parachute, emergency floats on the
    # wings (mass ASSUMED), motors reported at about 4 lb each
    "winged": dict(empty=(114.0, 118.0, 121.0), remove=dict(parachute=(9.5,) * 3, floats=(10.0, 5.0, 0.0)), motors_kg=14.5,
                   parts=("systems", "rotor", "drive", "booms", "wing"),
                   d=dict(layout="winged", gross=258, D=0.91, rotors="flat", n=8, span=4.14, wing_area=5.0, trim="power")),
    # Mosquito Air: 115 kg less a 38 kg engine and about 3 kg of fuel system, 240 kg takeoff; belts and gears ASSUMED; simple instruments
    "helicopter": dict(empty=(71.0, 74.0, 77.0), remove=dict(gears=(13.0, 10.0, 7.0), instruments=(3.0, 1.5, 1.0)), parts=("rotor",),
                       d=dict(layout="helicopter", gross=240, D=5.5, rotors="flat", n=1, span=0.0, wing_area=0.0, trim="power")),
}
BODY_TRANSFER = (0.85, 1.0, 1.25)    # ASSUMED: one aircraft per layout, so carrying its body to our design is itself uncertain
BODY_EXTRA_KG = 0.0                  # for sensitivity runs
CABIN_EXTRA_KG = dict(standard=0.0, shell=26.0, cabin=65.0)  # multicopter only: Helix-like shell, EHang 184-like closed cabin
CHOICE = dict(cabin="standard", chute=True, wing="closed")   # parachute on every layout: user decision
# Winged with an open frame: the multicopter's body plus what ties two wings to it. CALCULATED: 280 kg at 5.7 g on two wings 2.4 m apart is
# 9.4 kN.m; an aluminium tube 150 x 2 mm carries it with 6 kg, fittings and landing loads ASSUMED 4 kg. No real aircraft behind it.
OPEN_WING_KG = (7.0, 10.0, 14.0)
OPEN_WING_DRAG = (0.35, 0.5, 0.7)    # ASSUMED m2: seated pilot in the open plus frame and gear, without the multicopter's arms
COAX = (1.22, 1.28, 1.41)            # extra induced power of stacked rotors, both discs counted: momentum theory with the lower rotor in the
                                     # contracted wake 1.22-1.28, both in one plane 1.41 (https://www.sciepublish.com/article/pii/396, Table 1)
ROTOR_KG_M2 = (0.7, 0.9, 1.3)        # ASSUMED helicopter rotor, hub, mast per disc m2
DRIVE_W_KG = (3500.0, 2500.0, 1800.0)  # ASSUMED helicopter dual motor + gearbox
WING = dict(cd0=0.012, oswald=1.4, cl_max=1.2, eta_prop=0.75)  # tandem; drag tuned to BlackFly's published range
TRIMS = ("power", "peak")
WING_ASPECT = (6.0, 8.0, 10.0)        # span / chord of each of the two wings; 10 is a practical cap for this size
MAX_WIDTH_M = {"multicopter": 5.0, "winged": 8.0, "helicopter": 8.0}


def at(triple, s, key):
    """Value of an uncertain parameter in scenario s."""
    return triple[s] if not isinstance(s, dict) else float(np.interp(s.get(key, 1.0), (0, 1, 2), triple))


@lru_cache(maxsize=None)
def motor_out(kind, n=8, trim="power"):
    """(total power factor, highest single-rotor thrust factor) after losing the worst rotor.

    Trim holds lift, roll, pitch and yaw. trim="power" spends least emergency power; trim="peak" first minimises the
    largest rotor thrust (lighter motors), then power. Both are offered to the sizing search.
    """
    from scipy.optimize import linprog, minimize
    if kind == "flat":
        a = 2 * np.pi * np.arange(n) / n
        x, y, s = np.cos(a), np.sin(a), (-1.0) ** np.arange(n)
    elif kind == "coax":
        a = np.repeat(2 * np.pi * np.arange(n // 2) / (n // 2), 2)
        x, y, s = np.cos(a), np.sin(a), np.tile([1.0, -1.0], n // 2)
    else:  # tandem wings, n/2 rotors on each
        half = np.array([-1.5, -0.5, 0.5, 1.5])
        x, y = np.repeat([1.0, -1.0], 4), np.tile(half, 2)
        s = np.array([1, -1, 1, -1, -1, 1, -1, 1.0])
    A = np.stack([np.ones(n), x, y, 0.05 * s])
    worst = (0.0, 0.0)
    for k in range(n):
        cap = 3.0
        if trim == "peak":
            lp = linprog(np.r_[np.zeros(n), 1], A_ub=np.c_[np.eye(n), -np.ones(n)], b_ub=np.zeros(n),
                         A_eq=np.c_[A, np.zeros(4)], b_eq=[n, 0, 0, 0],
                         bounds=[(0, 0) if i == k else (0, None) for i in range(n)] + [(0, None)])
            if not lp.success:
                return np.inf, np.inf
            cap = lp.fun * 1.0005
        b = [(0, 0) if i == k else (0, cap) for i in range(n)]
        r = minimize(lambda t: np.sum(t**1.5), np.ones(n), bounds=b, method="SLSQP",
                     constraints={"type": "eq", "fun": lambda t: A @ t - np.array([n, 0, 0, 0])},
                     options={"maxiter": 300})
        if not r.success or np.abs(A @ r.x - [n, 0, 0, 0]).max() > 1e-4:
            return np.inf, np.inf
        worst = max(worst, (r.fun / n, r.x.max()))
    return worst


def ideal_hover_w(m, area, rho=RHO0):
    return (m * G) ** 1.5 / np.sqrt(2 * rho * area)


def rotor_shaft_w(L, m, area, v, rho, drag_n, kappa=None):
    """Edgewise rotor: induced (Glauert) + profile + parasite. v=0 is hover."""
    T = np.hypot(m * G * (1 + L["download"]), drag_n)
    vh2 = T / (2 * rho * area)
    vi = np.sqrt(np.sqrt(v**4 / 4 + vh2**2) - v**2 / 2)
    p0 = T * L["vtip"] * L["cd0"] / (8 * L["ct_sigma"])
    return ((kappa or L["kappa"]) * T * vi + p0 * (1 + 4.65 * (v / L["vtip"]) ** 2) + drag_n * v) * (1 + L["tail"])


def _geometry(d):
    n, D = d["n"], d["D"]
    area = n * np.pi * D**2 / 4
    if d["layout"] == "winged":
        return area, 0.25 * d["span"], d["span"]          # mean arm carried by the wing; overall width
    if d["layout"] == "helicopter":
        return area, 0.0, D
    m = n // 2 if d["rotors"] == "coax" else n
    ring = 1.05 * D / (2 * np.sin(np.pi / m))
    return area, ring, 2 * ring + D


def powers(d, s, rho=RHO0):
    """Electrical W for hover, best loiter and best range of design d."""
    L, eta, m = LAYOUTS[d["layout"]], at(ETA_ELEC, s, "eta"), d["gross"]
    area = _geometry(d)[0]
    kappa = L["kappa"] * (at(COAX, s, "coax") if d["rotors"] == "coax" else 1.0)
    hover = rotor_shaft_w(L, m, area, 0.0, rho, 0.0, kappa) / eta
    v = np.arange(6.0, 45.0, 1.0)
    q = 0.5 * rho * v**2
    if d["layout"] == "winged":
        S, W = d["wing_area"], m * G
        area_m2 = OPEN_WING_DRAG if CHOICE["wing"] == "open" else L["drag_area"]
        drag = q * (at(area_m2, s, "drag:" + d["layout"]) + S * WING["cd0"]) + W**2 / (q * np.pi * d["span"] ** 2 * WING["oswald"])
        p = np.where(W / (q * S) <= WING["cl_max"], drag * v / WING["eta_prop"] / eta, np.inf)
    else:
        p = rotor_shaft_w(L, m, area, v, rho, q * at(L["drag_area"], s, "drag:" + d["layout"]), kappa) / eta
    i, j = int(np.argmin(p)), int(np.argmin(p / v))
    return dict(hover=hover, loiter=p[i], v_loiter=v[i], cruise=p[j], v_cruise=v[j], v=v, p=p)


def wing_kg(gross, span, area):
    """Both tandem wings: mean of two light-aircraft equations (Nicolai LSA; Raymer general aviation), each wing lifting half."""
    W, b, S, n_ult, tc, kt = gross / 2 / 0.4536, span / 0.3048, area / 2 / 0.0929, 5.7, 0.13, 60.0
    A, q = b * b / S, 0.5 * 0.002377 * (kt * 1.688) ** 2
    nicolai = 96.948 * ((W * n_ult / 1e5) ** 0.65 * A**0.57 * (S / 100) ** 0.61 * (1 / tc) ** 0.36 * (1 + kt / 500) ** 0.5) ** 0.993
    raymer = 0.036 * S**0.758 * A**0.6 * q**0.006 * (100 * tc) ** -0.3 * (n_ult * W) ** 0.49
    return 2 * 0.4536 * np.sqrt(nicolai * raymer)


def _parts(d, s, motors_kg=None):
    """Every component that scales with the design, kg."""
    L, name, gross = LAYOUTS[d["layout"]], d["layout"], d["gross"]
    _, arm, _ = _geometry(d)
    shaft = powers(d, s)["hover"] * at(ETA_ELEC, s, "eta")
    m = dict(systems=at(SYSTEMS_KG, s, "systems"))
    if name == "helicopter":
        m["rotor"] = at(ROTOR_KG_M2, s, "rotor") * np.pi * d["D"] ** 2 / 4
        m["drive"] = 2.0 * shaft / at(DRIVE_W_KG, s, "drive")  # two motors, each able to hover alone
        return m
    n, kind = d["n"], "tandem" if name == "winged" else d["rotors"]
    peak = max(THRUST_MARGIN, 1.1 * motor_out(kind, n, d["trim"])[1]) if n == 8 else THRUST_MARGIN
    p1 = shaft / n * peak**1.5
    m["rotor"] = n * at(PROP_KG, s, "prop") * d["D"] ** 2.5
    omega = L["vtip"] * np.sqrt(peak) / (d["D"] / 2)
    motor = p1 / omega / at(TORQUE_NM_KG, s, "torque") if motors_kg is None else motors_kg / n
    esc = max(p1 / at(ESC_W_KG, s, "esc"), at(ESC_MIN_KG, s, "esc"))
    m["drive"] = n * (motor + esc) * 1.1  # +10% cable
    m["booms"] = (1.0 if name == "multicopter" else 0.5) * at(BOOM_KG_NM, s, "boom") * gross * G * peak * arm
    if name == "winged":
        m["wing"] = at(WING_FACTOR, s, "wing") * wing_kg(gross, d["span"], d["wing_area"])
    return m


@lru_cache(maxsize=4096)
def _body(name, key):
    s = dict(key) if isinstance(key, tuple) else key
    b = BODY_FROM[name]
    p = _parts(b["d"], s, b.get("motors_kg"))
    return (at(b["empty"], s, "empty:" + name) - sum(p[k] for k in b["parts"])
            - sum(at(v, s, "remove:" + name) for v in b["remove"].values())) * at(BODY_TRANSFER, s, "body:" + name)


def body_kg(name, gross, s):
    return _body(name, tuple(sorted(s.items())) if isinstance(s, dict) else s) * (gross / BODY_FROM[name]["d"]["gross"]) ** 0.7


def masses(d, s):
    """Component masses in kg; 'battery' is what remains for cells, case, wiring and cooling."""
    name, gross = d["layout"], d["gross"]
    body = body_kg("multicopter", gross, s) + at(OPEN_WING_KG, s, "open_wing") if name == "winged" and CHOICE["wing"] == "open" else body_kg(name, gross, s)
    m = dict(pilot=at(PILOT_KG, s, "pilot"), body=body + BODY_EXTRA_KG
             + (CABIN_EXTRA_KG[CHOICE["cabin"]] if name == "multicopter" else 0.0)) | _parts(d, s)
    if CHOICE["chute"]:
        m["parachute"] = CHUTE_KG
    m["battery"] = gross - sum(m.values())
    return m


def candidates(gross_list):
    base = dict(n=8, rotors="flat", span=0.0, wing_area=0.0, trim="power")
    out = []
    for g in gross_list:
        for r in ("flat", "coax"):
            ring = 1.05 / np.sin(np.pi / (4 if r == "coax" else 8))
            top = MAX_WIDTH_M["multicopter"] / (1 + ring)          # largest rotor inside the width limit
            for D in top * np.array([1.0, 0.95, 0.9, 0.85, 0.8, 0.7, 0.6]):
                for trim in TRIMS:
                    out.append(base | dict(layout="multicopter", gross=g, D=float(D) - 1e-9, rotors=r, trim=trim))
        for D in (5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0):
            out.append(base | dict(layout="helicopter", gross=g, D=D, n=1))
        for span in (4.0, 4.25, 4.5, 4.75, 5.0, 5.25, 5.5, 5.75, 6.0, 6.5, 7.0, 8.0):
            top = (span - 0.4) / 4                                 # four per wing plus body, small tip overhang
            for D in (top, 0.9 * top, 0.8 * top):
                for ar in WING_ASPECT:
                    for trim in TRIMS:
                        out.append(base | dict(layout="winged", gross=g, D=D, span=span, wing_area=2 * span**2 / ar,
                                               trim=trim))
    return [d for d in out if _geometry(d)[2] <= MAX_WIDTH_M[d["layout"]]]
