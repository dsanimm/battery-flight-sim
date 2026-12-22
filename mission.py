"""Aircraft layer: mass closure and electrical power for three personal-aircraft layouts.

All coefficients marked ASSUMED are engineering estimates, given as (optimistic, nominal, pessimistic).
Empty mass fractions come from published specs of real aircraft (see ANCHORS), battery excluded.
"""
from __future__ import annotations

import numpy as np

G = 9.81
SCENARIOS = ("optimistic", "nominal", "pessimistic")
RHO = (1.225, 1.225, 1.10)          # pessimistic = hot day / altitude
PILOT_KG = (75.0, 80.0, 95.0)
ETA_ELEC = (0.90, 0.87, 0.83)       # ASSUMED motor + controller

LAYOUTS = {
    "multicopter": dict(
        empty_frac=(0.26, 0.35, 0.44),      # Jetson ONE 55/210; LIFT HEXA (196-60)/309
        kappa=1.25, vtip=140.0, cd0=0.015, ct_sigma=0.09, tail=0.0,  # ASSUMED
        drag_area=(0.4, 0.6, 0.9),          # ASSUMED, open cockpit, m2
        area_ref=3.0, area_kg_m2=2.0,       # ASSUMED extra airframe per m2 of disc beyond ref
        areas=(2, 3, 4, 5, 6, 8, 10), spans=(0,)),
    "helicopter": dict(
        empty_frac=(0.40, 0.50, 0.57),      # Aquinea Volta (420-~122)/520 at the top end; rest ASSUMED
        kappa=1.15, vtip=170.0, cd0=0.011, ct_sigma=0.07, tail=0.08,
        drag_area=(0.35, 0.5, 0.8), area_ref=25.0, area_kg_m2=0.8,
        areas=(20, 25, 30, 35, 40), spans=(0,)),
    "winged": dict(
        empty_frac=(0.36, 0.44, 0.50),      # Pivotal Helix (158-~44)/258
        kappa=1.15, vtip=150.0, cd0=0.015, ct_sigma=0.09, tail=0.0,
        drag_area=(0.15, 0.22, 0.35), area_ref=4.0, area_kg_m2=2.0,
        areas=(2, 3, 4, 5, 6), spans=(4, 6, 8, 10)),
}
# ASSUMED; tandem wings (span efficiency >1) and enclosed hull. Nominal drag was tuned to BlackFly's published
# range, so BlackFly is a calibration point for this layout, not an independent check.
WING = dict(aspect=7.0, cd0=0.012, oswald=1.4, cl_max=1.2, eta_prop=0.75, kg_m2=5.0, area_ref=3.0)

ANCHORS = {  # published specs, used only as sanity checks
    "LIFT HEXA": "196 kg empty incl. 133 lb batteries, 250 lb payload, 15 min + reserve (evtol.news, NAVAIR)",
    "Jetson ONE": "55 kg without / 115 kg with batteries, 95 kg pilot, ~20 min (jetson.com)",
    "Pivotal Helix": "158 kg empty, 8 kWh, 258 kg max, 32 km with 20% reserve at 101 km/h (evtol.news, AOPA)",
    "Pivotal BlackFly": "255 kg, 12 kWh, 8 x 0.91 m props, 4.14 m span, 64 km + reserve at 130 km/h (Wikipedia)",
    "Aquinea Volta": "520 kg, 22 kWh, 7 m rotor, 40 min PROPOSED (evtol.news)",
}


def ideal_hover_w(m, area, rho=1.225):
    return (m * G) ** 1.5 / np.sqrt(2 * rho * area)


def rotor_shaft_w(L, m, area, v, rho, drag_n):
    """Edgewise rotor: induced (Glauert) + profile + parasite. v=0 is hover."""
    T = np.hypot(m * G, drag_n)
    vh2 = T / (2 * rho * area)
    vi = np.sqrt(np.sqrt(v**4 / 4 + vh2**2) - v**2 / 2)
    p0 = T * L["vtip"] * L["cd0"] / (8 * L["ct_sigma"])
    return (L["kappa"] * T * vi + p0 * (1 + 4.65 * (v / L["vtip"]) ** 2) + drag_n * v) * (1 + L["tail"])


def powers(layout, s, m, area, span=0.0, wing_area=None):
    """Electrical W: hover, best-loiter, best-range, plus the two speeds. s = scenario index."""
    L, rho, eta = LAYOUTS[layout], RHO[s], ETA_ELEC[s]
    hover = rotor_shaft_w(L, m, area, 0.0, rho, 0.0) / eta
    v = np.arange(6.0, 45.0, 1.0)
    q = 0.5 * rho * v**2
    if layout == "winged":
        S = wing_area or span**2 / WING["aspect"]
        W = m * G
        cl = W / (q * S)
        drag = q * (L["drag_area"][s] + S * WING["cd0"]) + W**2 / (q * np.pi * span**2 * WING["oswald"])
        p = np.where(cl <= WING["cl_max"], drag * v / WING["eta_prop"] / eta, np.inf)
    else:
        p = rotor_shaft_w(L, m, area, v, rho, q * L["drag_area"][s]) / eta
    i, j = int(np.argmin(p)), int(np.argmin(p / v))
    if not np.isfinite(p[i]):
        return None
    return dict(hover=hover, loiter=p[i], v_loiter=v[i], cruise=p[j], v_cruise=v[j], v=v, p=p)


def battery_kg(layout, s, gross, area, span=0.0):
    """Whatever mass is left for the whole battery pack (cells, case, wiring, cooling)."""
    L = LAYOUTS[layout]
    m = gross * (1 - L["empty_frac"][s]) - PILOT_KG[s] - L["area_kg_m2"] * max(0.0, area - L["area_ref"])
    if span:
        m -= WING["kg_m2"] * max(0.0, span**2 / WING["aspect"] - WING["area_ref"])
    return m


def designs(gross_list, scenarios=(0, 1, 2)):
    """Enumerate every layout x geometry x gross mass x scenario with a positive battery mass."""
    out = []
    for name, L in LAYOUTS.items():
        for s in scenarios:
            for gross in gross_list:
                for area in L["areas"]:
                    for span in L["spans"]:
                        mb = battery_kg(name, s, gross, area, span)
                        p = powers(name, s, gross, area, span) if mb > 2 else None
                        if p:
                            out.append(dict(layout=name, scenario=SCENARIOS[s], gross=gross, area=area, span=span,
                                            battery_kg=mb, **{k: float(p[k]) for k in
                                                              ("hover", "loiter", "v_loiter", "cruise", "v_cruise")}))
    return out
