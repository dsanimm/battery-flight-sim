"""Pack layer: turn aircraft power into cell power, fly the mission, find the longest safe flight."""
from __future__ import annotations

import numpy as np

from cell import CAPACITY_AH, ECM, MASS_KG, fitted_heat

LIMITS = dict(v_min=2.8, i_max=45.0, t_max=60.0, soc_reserve=0.20)
# t_max: tests stop at 70 degC on the surface; 10 degC margin covers the worst hot-spot miss seen in validation.
TAKEOFF_S, LANDING_S, GOAROUND_S = 75.0, 105.0, 60.0  # hover power; first two match the measured eVTOL cycle
CELL_FRACTION = {"optimistic": 0.80, "nominal": 0.75, "pessimistic": 0.65}      # ASSUMED cells / whole pack
R_WIRING = {"optimistic": 0.5e-3, "nominal": 2.0e-3, "pessimistic": 6.8e-3}     # ohm per cell; last = measured module
COOLING = ("none", "module")  # no cooling at all / the measured bottom plate at 0.025 L/min per cell


def fly(p_hover, p_cruise, t_cruise, r_ext, cooling, t0=25.0, dt=2.0, aged=(1.0, 1.0), limits=LIMITS):
    """Fly takeoff, cruise, landing, go-around for a batch of cells (arrays of W per cell).

    Returns a boolean 'ok' and the first limit each cell hit ('' if none).
    """
    p_hover, p_cruise, t_cruise, r_ext, cooling = np.broadcast_arrays(p_hover, p_cruise, t_cruise, r_ext, cooling)
    n, th = p_hover.shape, fitted_heat().th
    ecm = ECM(r_scale=aged[0], q_scale=aged[1])
    x, Tn, Tp = ecm.start(n), np.full((3, *n), float(t0)), np.full(n, float(t0))
    on = (cooling == "module").astype(float)
    g_cool = fitted_heat().g_cool(0.1) / 4
    c, cp = th["C_cell"] / 3, th["C_plate"] / 4
    land0 = TAKEOFF_S + t_cruise
    land1 = land0 + LANDING_S
    end = land1 + GOAROUND_S
    why = np.full(n, "", dtype="<U8")
    peak, vlow, soc_land = Tn.max(0), np.full(n, 9.0), np.full(n, np.nan)
    for t in np.arange(0.0, end.max(), dt):
        live = (t < end) & (why == "")
        if not live.any():
            break
        P = np.where((t >= TAKEOFF_S) & (t < land0), p_cruise, p_hover)
        o = ecm.step(x, dt, Tn.mean(0), P=P, r_ext=r_ext)
        bad = ~np.isfinite(o["I"])
        I, V, q = (np.where(bad, 0.0, o[k]) for k in ("I", "V", "q"))
        for k in ("soc", "u1", "u2", "h"):
            x[k] = np.where(np.isfinite(x[k]), x[k], 0.0)
        f1, f2 = th["G_ax"] * (Tn[1] - Tn[0]), th["G_ax"] * (Tn[2] - Tn[1])
        fb = on * th["G_base"] * (Tp - Tn[2])
        Tn = Tn + dt / c * np.stack([q / 3 + f1, q / 3 - f1 + f2, q / 3 - f2 + fb])
        Tp = Tp + dt / cp * (-fb + on * g_cool * (t0 - Tp))
        landed = (t < land1) & (t + dt >= land1)
        soc_land = np.where(landed, x["soc"], soc_land)
        for name, hit in (("voltage", bad | (V < limits["v_min"])), ("current", I > limits["i_max"]),
                          ("heat", Tn.max(0) > limits["t_max"]),
                          ("energy", (t < land1) & (x["soc"] < limits["soc_reserve"]))):
            why = np.where(live & (why == "") & hit, name, why)
        peak = np.where(live, np.maximum(peak, Tn.max(0)), peak)
        vlow = np.where(live & ~bad, np.minimum(vlow, V), vlow)
    return dict(ok=why == "", why=why, peak=peak, vlow=vlow, soc_land=soc_land)


def longest(p_hover, p_cruise, r_ext, cooling, t_hi=3 * 3600.0, iters=11, **kw):
    """Longest cruise (s) that still lands and goes around inside every limit; also what stops a longer one."""
    p_hover = np.asarray(p_hover, float)
    lo, base = np.zeros(p_hover.shape), fly(p_hover, p_cruise, np.zeros(p_hover.shape), r_ext, cooling, **kw)
    # energy alone gives a safe upper bound, so the search never simulates absurd durations
    hi = np.minimum(t_hi, 1.05 * CAPACITY_AH * 4.0 * 3600 / np.maximum(p_cruise, 1e-9))
    why = base["why"].copy()
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        r = fly(p_hover, p_cruise, mid, r_ext, cooling, **kw)
        ok = r["ok"] & base["ok"]
        why = np.where(~ok & base["ok"], r["why"], why)
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    total = np.where(base["ok"], lo + TAKEOFF_S + LANDING_S, 0.0)
    return total, why


def cell_power(pack_w, battery_kg, cell_fraction):
    return np.asarray(pack_w) / (np.asarray(battery_kg) * cell_fraction / MASS_KG)
