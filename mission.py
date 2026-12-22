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
PILOT_KG = (75.0, 80.0, 95.0)
ETA_ELEC = (0.90, 0.87, 0.83)        # ASSUMED motor + controller
TORQUE_NM_KG = (20.0, 15.0, 10.0)    # ASSUMED direct-drive motors at peak thrust (T-Motor U15 ~20, EMRAX ~14)
ESC_W_KG = (20e3, 15e3, 10e3)        # ASSUMED
BOOM_KG_NM = (1.8e-3, 2.5e-3, 3.5e-3)  # ASSUMED boom kg per N of peak thrust per m of arm
WING_KG_M2 = (3.5, 5.0, 7.0)         # ASSUMED at 4 m span, scales with sqrt(span)
GROSS_FRAC = 0.04                    # ASSUMED landing gear and joints
SYSTEMS_KG = 4.0                     # ASSUMED avionics, contactors for four packs
THRUST_MARGIN = 1.5                  # peak / hover thrust, raised if motor-out trim needs more

LAYOUTS = {
    "multicopter": dict(kappa=1.15, vtip=140.0, cd0=0.015, ct_sigma=0.09, tail=0.0, download=0.0,
                        body_kg=(18.0, 28.0, 45.0), drag_area=(0.4, 0.6, 0.9)),      # body: seat, frame, parachute
    "helicopter": dict(kappa=1.15, vtip=170.0, cd0=0.011, ct_sigma=0.07, tail=0.08, download=0.03,
                       body_kg=(35.0, 45.0, 65.0), drag_area=(0.35, 0.5, 0.8)),
    "winged": dict(kappa=1.15, vtip=150.0, cd0=0.015, ct_sigma=0.09, tail=0.0, download=0.03,
                   body_kg=(30.0, 42.0, 55.0), drag_area=(0.15, 0.22, 0.35)),
}
COAX = 1.25                          # ASSUMED extra induced power of stacked rotors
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
    kappa = L["kappa"] * (COAX if d["rotors"] == "coax" else 1.0)
    hover = rotor_shaft_w(L, m, area, 0.0, rho, 0.0, kappa) / eta
    v = np.arange(6.0, 45.0, 1.0)
    q = 0.5 * rho * v**2
    if d["layout"] == "winged":
        S, W = d["wing_area"], m * G
        drag = q * (at(L["drag_area"], s, "drag:" + d["layout"]) + S * WING["cd0"]) + W**2 / (q * np.pi * d["span"] ** 2 * WING["oswald"])
        p = np.where(W / (q * S) <= WING["cl_max"], drag * v / WING["eta_prop"] / eta, np.inf)
    else:
        p = rotor_shaft_w(L, m, area, v, rho, q * at(L["drag_area"], s, "drag:" + d["layout"]), kappa) / eta
    i, j = int(np.argmin(p)), int(np.argmin(p / v))
    return dict(hover=hover, loiter=p[i], v_loiter=v[i], cruise=p[j], v_cruise=v[j], v=v, p=p)


def masses(d, s):
    """Component masses in kg; 'battery' is what remains for cells, case, wiring and cooling."""
    L, name, gross = LAYOUTS[d["layout"]], d["layout"], d["gross"]
    _, arm, _ = _geometry(d)
    shaft = powers(d, s)["hover"] * at(ETA_ELEC, s, "eta")
    m = dict(pilot=at(PILOT_KG, s, "pilot"), body=at(L["body_kg"], s, "body:" + name) + GROSS_FRAC * gross, systems=SYSTEMS_KG)
    if name == "helicopter":
        m["rotor"] = at(ROTOR_KG_M2, s, "rotor") * np.pi * d["D"] ** 2 / 4
        m["drive"] = 2.0 * shaft / at(DRIVE_W_KG, s, "drive")  # two motors, each able to hover alone
    else:
        n, kind = d["n"], "tandem" if name == "winged" else d["rotors"]
        peak = max(THRUST_MARGIN, 1.1 * motor_out(kind, n, d["trim"])[1]) if n == 8 else THRUST_MARGIN
        p1 = shaft / n * peak**1.5
        m["rotor"] = n * 0.25 * d["D"] ** 2.5                      # ASSUMED fixed-pitch carbon propeller
        omega = L["vtip"] * np.sqrt(peak) / (d["D"] / 2)
        m["drive"] = n * (p1 / omega / at(TORQUE_NM_KG, s, "torque") + p1 / at(ESC_W_KG, s, "esc")) * 1.1  # +10% cable
        if name == "multicopter":
            m["booms"] = at(BOOM_KG_NM, s, "boom") * gross * G * peak * arm
        else:
            m["booms"] = 0.5 * at(BOOM_KG_NM, s, "boom") * gross * G * peak * arm
            m["wing"] = at(WING_KG_M2, s, "wing") * d["wing_area"] * np.sqrt(d["span"] / 4)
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
