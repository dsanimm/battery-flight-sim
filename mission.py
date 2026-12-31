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
ETA_ELEC = (0.90, 0.87, 0.83)        # ASSUMED motor + controller; only for the helicopter's drive and the winged cruise
# Direct-drive motor + controller loss = COPPER * kg^(-5/3) * torque^2 + IRON * kg * speed (W, N.m, rad/s). Fitted to maker tables on 2026-12-23:
# T-Motor U15XXL PRO, U15XL PRO, U15XXL and Hobbywing P50M, P65M give copper 2.5-8.5 and iron 0.2-0.67.
COPPER = (5.0, 6.5, 8.5)
IRON = (0.40, 0.50, 0.60)
SMALL_KG = 3.0                       # below this, torque per kg falls with kg^(1/3): about 10 N.m/kg at 1 kg (T-Motor U13 II)
# Optional reduction gear between a small fast motor and the rotor. NO such drone drive with published weight and power table was found.
# Weight: helicopter correlation AFDD00 (NDARC theory manual) at peak power, less the 13% it counts for the rotor shaft. Used far below its
# data range, so the spread is ASSUMED. Loss: share of PEAK power, turning at all loads; ASSUMED.
# The copper and iron formula overstates the loss of two real small motors at 4-5 kW (U12 II, U13 II) by about 30%.
GEAR_KG = (0.7, 1.0, 1.4)
GEAR_LOSS = (0.02, 0.03, 0.045)
WING_CRUISE_RPM = 0.75               # winged layout: propeller speed in cruise over hover, for the gear loss; ASSUMED (0.5-1 moves the geared wing by about 4 min)
RAISED_DRAG = 0.10                   # m2 of extra drag area per m by which the rear rotors are raised: two 50 mm masts; ASSUMED
# Blade drag at blade loading 0.09. The same tables (seven propellers, 52-73 in, thrust coefficient 0.0072-0.0136) hover at 77-84% of ideal; the
# nominal value here gives 74%, the pessimistic one is the old guess and gives 69%. Blind check: a real stacked pair (H15MD, set none of these)
# uses 7-22% LESS than nominal and about what optimistic says. Bench tables flatter an installed rotor, so nominal was NOT moved to them.
ROTOR_CD0 = (0.008, 0.010, 0.015)
# Rotor wash pushing on arms and seat, share of thrust. NASA measured 5% on a quadcopter with thin arms and up to 15% with thick ones
# (https://ntrs.nasa.gov/api/citations/20160007399/downloads/20160007399.pdf). Was 0 until 2026-12-29.
DOWNLOAD = (0.02, 0.05, 0.08)
CT_MAX = 0.0136                      # highest thrust coefficient among those propellers; it limits how slowly a rotor may turn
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
    "multicopter": dict(kappa=1.15, vtip=140.0, cd0=ROTOR_CD0, ct_sigma=0.09, tail=0.0, download=0.0,
                        drag_area=(0.4, 0.6, 0.9)),
    "helicopter": dict(kappa=1.15, vtip=170.0, cd0=(0.011,) * 3, ct_sigma=0.07, tail=0.08, download=0.03,
                       drag_area=(0.35, 0.5, 0.8)),
    "winged": dict(kappa=1.15, vtip=150.0, cd0=ROTOR_CD0, ct_sigma=0.09, tail=0.0, download=0.03,
                   drag_area=(0.15, 0.22, 0.35)),
}
# Body = seat, frame or shell, controls, landing gear. It is what a real aircraft leaves after the parts above are subtracted, worked out
# again for every draw of those parts, so an error in a part cancels at the size of the real aircraft and only its scaling remains.
# empty = published weight without batteries, kg. remove = things that aircraft carries and ours does not (or that are added separately).
BODY_FROM = {
    # Jetson ONE: 55 kg without batteries, 210 kg takeoff, open aluminium frame; 1.2 m rotors are a guess.
    # It has a parachute, but whether the 55 kg includes it is not published; ASSUMED not (if it does, +5 min nominal at P60B, 90%)
    "multicopter": dict(empty=(53.0, 55.0, 60.0), remove=dict(), parts=("systems", "rotor", "drive", "booms"),
                        d=dict(layout="multicopter", gross=210, D=1.2, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power", spacing=1.05)),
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
WING = dict(cd0=0.012, eta_prop=0.75)  # drag tuned to BlackFly's published range
# Two wings in tandem, against one wing of the same span carrying everything. Same far-wake theory: 1.14 when the wakes pass 6% of the span
# apart, 1.25 at 20%, less the usual 5-10% for a real wing. Was 1.4 until 2026-12-29, which no realistic spacing gives.
OSWALD = (1.25, 1.10, 1.00)
# Highest lift coefficient used in flight. Helix flies at 1.05 (258 kg, 5 m2, 28 m/s); 0.9 keeps 15% speed above the stall at 1.2. Was 1.2.
CL_FLIGHT = (1.05, 0.90, 0.80)
TRIMS = ("power", "peak")
WING_ASPECT = (6.0, 8.0, 10.0)        # span / chord of each of the two wings; 10 is a practical cap for this size
MAX_WIDTH_M = {"multicopter": 5.0, "winged": 8.0, "helicopter": 8.0}


def at(triple, s, key):
    """Value of an uncertain parameter in scenario s."""
    if not isinstance(s, dict):
        return triple[s]
    x = s.get(key, 1.0)
    return float(triple[2] if x >= 2 else (triple[1] - triple[0]) * x + triple[0] if x < 1 else (triple[2] - triple[1]) * (x - 1) + triple[1])


@lru_cache(maxsize=None)
def motor_out(kind, n=8, trim="power"):
    """(shaft power factor, highest single-rotor thrust factor, torque-squared factor) after losing the worst rotor.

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
    worst = (0.0, 0.0, 0.0)
    for k in range(n):
        cap = 3.0
        if trim == "peak":
            lp = linprog(np.r_[np.zeros(n), 1], A_ub=np.c_[np.eye(n), -np.ones(n)], b_ub=np.zeros(n),
                         A_eq=np.c_[A, np.zeros(4)], b_eq=[n, 0, 0, 0],
                         bounds=[(0, 0) if i == k else (0, None) for i in range(n)] + [(0, None)])
            if not lp.success:
                return np.inf, np.inf, np.inf
            cap = lp.fun * 1.0005
        b = [(0, 0) if i == k else (0, cap) for i in range(n)]
        r = minimize(lambda t: np.sum(t**1.5), np.ones(n), bounds=b, method="SLSQP",
                     constraints={"type": "eq", "fun": lambda t: A @ t - np.array([n, 0, 0, 0])},
                     options={"maxiter": 300})
        if not r.success or np.abs(A @ r.x - [n, 0, 0, 0]).max() > 1e-4:
            return np.inf, np.inf, np.inf
        worst = max(worst, (r.fun / n, r.x.max(), np.mean(r.x**2)))
    return worst


def ideal_hover_w(m, area, rho=RHO0):
    return (m * G) ** 1.5 / np.sqrt(2 * rho * area)


def rotor_shaft_w(L, m, area, v, rho, drag_n, kappa=None, vtip=None, cd0=None, download=None, slow=1.0, wake=1.0):
    """Edgewise rotor: induced (Glauert) + profile + parasite. v=0 is hover. slow = tip speed over hover tip speed at the same thrust."""
    vtip, cd0 = (vtip or L["vtip"]) * slow, (cd0 or L["cd0"][1]) * _drag(L["ct_sigma"] / slow**2) / _drag(L["ct_sigma"])
    T = np.hypot(m * G * (1 + (L["download"] if download is None else download)), drag_n)
    vh2 = T / (2 * rho * area) * wake
    vi = np.sqrt(np.sqrt(v**4 / 4 + vh2**2) - v**2 / 2)
    p0 = T * vtip * cd0 / (8 * L["ct_sigma"] / slow**2)
    return ((kappa or L["kappa"]) * T * vi + p0 * (1 + 4.65 * (v / vtip) ** 2) + drag_n * v) * (1 + L["tail"])


def _drag(x):
    """Blade drag at blade loading x over drag at 0.09: the usual helicopter polar 0.0087 - 0.0216 a + 0.4 a^2 at the mean blade angle a."""
    f = lambda a: 0.0087 - 0.0216 * a + 0.4 * a * a
    return f(6 * x / 5.7) / f(6 * 0.09 / 5.7)


# Multicopter cruise power over what the wake theory gives. Fixed on 2026-12-29 before any of our designs was rerun. Jetson ONE (95 kg pilot, 60 kg of
# battery) then flies 19 min in the model; its maker says about 20 and flew 17.7 km at 60 km/h. DJI drones publish a cruise-to-hover power ratio of 0.86-1.00
# where the theory gives 0.68-0.78 (stacked cargo drones FlyCart 30 and 100 are the worst), hence the long upper end.
CRUISE_EXTRA = (1.0, 1.10, 1.30)
# Which way a multicopter flies: "edge" = two arms in front (every one on sale), "corner" = one arm in front. DLR wind tunnel, four single rotors
# (elib.dlr.de/207785, /223961), never used to set anything here: one arm in front makes up to 5% MORE thrust than four rotors alone, best at a hub spacing of
# 1.2 D; two in front lose thrust at every spacing; raising the rear rotors helps two in front, raising the last one hurts one in front. In DLR's
# conditions this theory agrees at 1.2 D (gain 1% against 5%) but NOT at 0.96-1.05 D, where it favours two in front. So DLR supports the choice, not the size
# of our gain, which is theory for stacked pairs.
HEADING = "edge"
REAR_UP = 0.0                        # height of the rearmost rotors above the front ones over rotor diameter, so that they miss the front wake
SPACING = 1.05                       # distance between neighbouring rotor hubs over rotor diameter; the outside width stays inside MAX_WIDTH_M
COAX_GAP = 0.25                      # vertical distance inside a stacked pair over rotor diameter; ASSUMED


@lru_cache(maxsize=None)
def _wake_table(arms, stacked, heading, rear_up=0.0, gap=0.25, spacing=1.05):
    """Cruise induced power over that of the same rotors flying alone, against the slope at which the wake sinks (0 to 1.5).

    Far-wake wing theory (Munk): fore-and-aft distance does not matter, only sideways and vertical distance to the other wakes. Elliptic loading."""
    ring = spacing / (2 * np.sin(np.pi / arms))
    a = 2 * np.pi * np.arange(arms) / arms + (np.pi / arms if heading == "edge" else 0.0)
    front = np.cos(a).max()
    at_ = [(ring * np.cos(x), ring * np.sin(x), k * gap + rear_up * (1 - np.cos(x) / front) / 2) for x in a for k in range(2 if stacked else 1)]
    return _wake_at(at_)


def _wake_at(at_):
    """Same wake calculation for arbitrary rotor centres (x, y, z), in diameters."""
    t = (np.arange(200) + 0.5) / 200 * np.pi
    u, w = 0.5 * np.cos(t), np.sin(t) ** 2 / (np.sin(t) ** 2).sum()

    def felt(y, z):  # share of a rotor's own downwash that an equal rotor y sideways and z above or below its wake feels, one value per z
        Z = (u + y) + 1j * (np.abs(z)[:, None] + 1e-9)
        return np.real(1 - Z / (np.sqrt(Z - 0.5) * np.sqrt(Z + 0.5))) @ w

    slopes = np.linspace(0, 1.5, 601)  # 31 points cut the corners of the curve and gave the best design 20 s too much
    return slopes, 1 + sum(felt(p[1] - q[1], p[2] - q[2] + (q[0] - p[0]) * slopes) for p in at_ for q in at_ if p is not q) / len(at_)


def wake_factor(d, v, vh2, lean, hover):
    """Factor on disc loading for the wakes of the other rotors: `hover` at rest, the far-wake value at speed, blended by how flat the wake lies."""
    if d["layout"] != "multicopter":
        return hover
    v = np.asarray(v, float)
    vi = np.sqrt(np.sqrt(v**4 / 4 + vh2**2) - v**2 / 2)
    slope, table = _wake_table(d["n"] // 2 if d["rotors"] == "coax" else d["n"], d["rotors"] == "coax", HEADING, REAR_UP, COAX_GAP, SPACING)
    flat = v**2 / (v**2 + vi**2)
    return hover + flat * (np.interp(1.5 * vi / np.maximum(v, 1.0) + lean, slope, table) - hover)


def slowing(vtip, loading, vh2, v, sin_a):
    """Tip speed of a FIXED-PITCH rotor in forward flight over its hover tip speed, at the same thrust. Air coming from ahead meets less of the
    rotor's own downwash, so the blades carry more and the rotor turns slower. Blade-element theory; it gives 17-22% more lift at
    equal speed for the 3DR SOLO rotor at 6.1 m/s, NASA measured 21% (same report as DOWNLOAD)."""
    v, half_a = np.asarray(v, float), 5.7 / 2
    pitch = loading / half_a + np.sqrt(vh2) / vtip / 2
    inflow = np.sqrt(np.sqrt(v**4 / 4 + vh2**2) - v**2 / 2) + v * sin_a
    # loading / r^2 = half_a * (pitch * (1 + 1.5 v^2 / (r vtip)^2) - inflow / (2 r vtip)), a quadratic in r
    a, b, c = half_a * pitch, half_a * inflow / vtip / 2, 1.5 * half_a * pitch * (v / vtip) ** 2 - loading
    return (b + np.sqrt(b * b - 4 * a * c)) / (2 * a)


def _geometry(d):
    n, D = d["n"], d["D"]
    area = n * np.pi * D**2 / 4
    if d["layout"] == "winged":
        return area, 0.25 * d["span"], d["span"]          # mean arm carried by the wing; overall width
    if d["layout"] == "helicopter":
        return area, 0.0, D
    m = n // 2 if d["rotors"] == "coax" else n
    ring = d.get("spacing", SPACING) * D / (2 * np.sin(np.pi / m))
    return area, ring, 2 * ring + D


def _shaft(d, s, v, rho, drag_n, slow=1.0):
    L, stacked = LAYOUTS[d["layout"]], at(COAX, s, "coax") if d["rotors"] == "coax" else 1.0
    load = at(DOWNLOAD, s, "download") if d["layout"] != "helicopter" else L["download"]
    W, area = d["gross"] * G * (1 + load), _geometry(d)[0]
    return rotor_shaft_w(L, d["gross"], area, v, rho, drag_n, L["kappa"], d.get("vtip"), at(L["cd0"], s, "rotor_cd0"), load, slow,
                         wake_factor(d, v, W / (2 * rho * area), drag_n / W, stacked**2))


def _slowing(d, s, v, rho, drag_n):
    """The same for a whole multicopter; helicopters hold their rotor speed and the winged layout cruises on its wings."""
    if d["layout"] != "multicopter":
        return 1.0
    W = d["gross"] * G * (1 + at(DOWNLOAD, s, "download"))
    return slowing(d.get("vtip", LAYOUTS["multicopter"]["vtip"]), LAYOUTS["multicopter"]["ct_sigma"], W / (2 * rho * _geometry(d)[0]), v, drag_n / W)


def _kind(d):
    return "tandem" if d["layout"] == "winged" else d["rotors"]


def _motor(d, s):
    """(motor kg, controller kg, rotor speed rad/s in hover, peak thrust factor, gearbox kg, peak shaft W), each rotor. d["motor"] = motor weight
    over the least that carries the peak torque: a heavier motor wastes less. d["gear"] = motor speed over rotor speed."""
    peak, g = max(THRUST_MARGIN, 1.1 * motor_out(_kind(d), d["n"], d["trim"])[1]), d.get("gear", 1.0)
    p1 = _shaft(d, s, 0.0, RHO0, 0.0) / d["n"] * peak**1.5
    omega = d.get("vtip", LAYOUTS[d["layout"]]["vtip"]) / (d["D"] / 2)
    kg = p1 / (g * omega * np.sqrt(peak)) / at(TORQUE_NM_KG, s, "torque")
    kg = d.get("motor", 1.0) * (kg if kg > SMALL_KG else SMALL_KG**0.25 * kg**0.75)
    rpm, box = omega * np.sqrt(peak) * 30 / np.pi, 0.0
    if g > 1:
        box = at(GEAR_KG, s, "gear_kg") * 0.87 * 0.4536 * 95.7634 * (p1 / 745.7) ** 0.78137 * (g * rpm) ** 0.09899 / rpm**0.80686
    return kg, max(p1 / at(ESC_W_KG, s, "esc"), at(ESC_MIN_KG, s, "esc")), omega, peak, box, p1


def _losses(d, s, shaft, slow=1.0):
    """Losses of all direct or geared motors, W: the part that grows with torque squared, and the part that only depends on speed."""
    kg, _, omega, _, _, p1 = _motor(d, s)
    omega = omega * slow
    g = d.get("gear", 1.0)
    turning = at(IRON, s, "iron") * kg * g * omega + (at(GEAR_LOSS, s, "gear_loss") * p1 * slow if g > 1 else 0.0)
    return d["n"] * at(COPPER, s, "copper") * kg ** (-5 / 3) * (shaft / d["n"] / omega / g) ** 2, d["n"] * turning


def failure_factor(d, s):
    """Electrical power after losing the worst rotor over power before."""
    if d["layout"] == "helicopter":
        return 1.0
    f, _, f2 = motor_out(_kind(d), d["n"], d["trim"])
    P = _shaft(d, s, 0.0, RHO0, 0.0)
    cu, fe = _losses(d, s, P)
    return (f * P + f2 * cu + fe) / (P + cu + fe)


def powers(d, s, rho=RHO0):
    """Electrical W for hover, best loiter and best range of design d."""
    L, eta, m = LAYOUTS[d["layout"]], at(ETA_ELEC, s, "eta"), d["gross"]
    elec = (lambda P, slow=1.0: P / eta) if d["layout"] == "helicopter" else (lambda P, slow=1.0: P + sum(_losses(d, s, P, slow)))
    hover = elec(_shaft(d, s, 0.0, rho, 0.0))
    v = np.arange(6.0, 45.0, 1.0)
    q = 0.5 * rho * v**2
    if d["layout"] == "winged":
        S, W = d["wing_area"], m * G
        area_m2 = OPEN_WING_DRAG if CHOICE["wing"] == "open" else L["drag_area"]
        drag = q * (at(area_m2, s, "drag:" + d["layout"]) + S * WING["cd0"]) + W**2 / (q * np.pi * d["span"] ** 2 * at(OSWALD, s, "oswald"))
        gear = d["n"] * at(GEAR_LOSS, s, "gear_loss") * _motor(d, s)[5] * WING_CRUISE_RPM if d.get("gear", 1.0) > 1 else 0.0
        p = np.where(W / (q * S) <= at(CL_FLIGHT, s, "cl_flight"), (drag * v / WING["eta_prop"] + gear) / eta, np.inf)
    else:
        drag = q * (at(L["drag_area"], s, "drag:" + d["layout"]) + (RAISED_DRAG * REAR_UP * d["D"] if d["layout"] == "multicopter" else 0.0))
        slow = _slowing(d, s, v, rho, drag)
        p = elec(_shaft(d, s, v, rho, drag, slow) * (at(CRUISE_EXTRA, s, "cruise_extra") if d["layout"] == "multicopter" else 1.0), slow)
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
    m = dict(systems=at(SYSTEMS_KG, s, "systems"))
    if name == "helicopter":
        m["rotor"] = at(ROTOR_KG_M2, s, "rotor") * np.pi * d["D"] ** 2 / 4
        m["drive"] = 2.0 * _shaft(d, s, 0.0, RHO0, 0.0) / at(DRIVE_W_KG, s, "drive")  # two motors, each able to hover alone
        return m
    n = d["n"]
    motor, esc, _, peak, box, _ = _motor(d, s)
    m["rotor"] = n * at(PROP_KG, s, "prop") * d["D"] ** 2.5
    m["drive"] = n * ((motor if motors_kg is None else motors_kg / n) + esc) * 1.1 + n * box  # +10% cable
    m["booms"] = (1.0 if name == "multicopter" else 0.5) * at(BOOM_KG_NM, s, "boom") * gross * G * peak * (arm + (REAR_UP * d["D"] / 2 if name == "multicopter" and d is not BODY_FROM[name]["d"] else 0.0))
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


VTIP = (140.0, 130.0, 120.0, 105.0, 95.0, 87.0, 80.0)   # m/s in hover. Slower rotors waste less but need more torque, so heavier motors
MOTOR = (1.0, 1.1, 1.2, 1.35)
ROTORS = (8,)                        # 12 stacked or flat rotors were tried on 2026-12-23 and are worse inside the same width
GEARS = (1.0,)                       # direct drive. (5.0, 6.0) = geared; a choice, because no such drone drive with published data exists


def _tuned(d):
    """d with every tip speed that a measured propeller could turn at this load, every motor weight and gear."""
    area = _geometry(d)[0]
    return [d | dict(vtip=v, motor=k, gear=g) for v in VTIP for k in MOTOR for g in GEARS
            if d["gross"] * G * (1 + DOWNLOAD[1]) / (RHO0 * area * v * v) <= CT_MAX]


def candidates(gross_list):
    base = dict(n=8, rotors="flat", span=0.0, wing_area=0.0, trim="power")
    out = []
    for g in gross_list:
        for r, n in ((r, n) for r in ("flat", "coax") for n in ROTORS):
            ring = SPACING / np.sin(np.pi / (n // 2 if r == "coax" else n))
            top = MAX_WIDTH_M["multicopter"] / (1 + ring)          # largest rotor inside the width limit
            for D in top * np.array([1.0, 0.95, 0.9, 0.85, 0.8, 0.7, 0.6]):
                for trim in TRIMS:
                    out += _tuned(base | dict(layout="multicopter", gross=g, D=float(D) - 1e-9, rotors=r, n=n, trim=trim))
        for D in (5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0):
            out.append(base | dict(layout="helicopter", gross=g, D=D, n=1))
        for span in (4.0, 4.25, 4.5, 4.75, 5.0, 5.25, 5.5, 5.75, 6.0, 6.5, 7.0, 8.0):
            top = (span - 0.4) / 4                                 # four per wing plus body, small tip overhang
            for D in (top, 0.9 * top, 0.8 * top):
                for ar in WING_ASPECT:
                    for trim in TRIMS:
                        out += _tuned(base | dict(layout="winged", gross=g, D=D, span=span, wing_area=2 * span**2 / ar, trim=trim))
    return [d for d in out if _geometry(d)[2] <= MAX_WIDTH_M[d["layout"]]]


def undominated(designs, s, rho=1.10):
    """Drop designs that load each cell harder than some other design in hover, loiter, dash and after a motor failure, in thin and normal air,
    with the same cooling. They cannot win."""
    X = []
    for d in designs:
        f, cool = failure_factor(d, s), d.get("coolant_g", 0)  # designs with different cooling are never compared
        p = [powers(d, s, r) for r in (rho, RHO0)]
        X.append([x / d["cells"] for q in p for x in (q["hover"], q["loiter"], q["cruise"], q["hover"] * f, q["cruise"] * f)]
                 + [max(280.0 / d["series"], 2.8), cool, -cool])
    X = np.array(X)
    keep, order = [], np.argsort(X[:, 0] + X[:, 1])
    for i in order:
        if not any((X[k] <= X[i] + 1e-9).all() for k in keep):
            keep.append(i)
    return [designs[i] for i in keep]
