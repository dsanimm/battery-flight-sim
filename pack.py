"""Pack layer: buildable cell layout, cooling mass, worst-cell mission simulation, longest safe flight."""
from __future__ import annotations

import numpy as np

import firecheck
from mission import at
from cell import CAPACITY_AH, ECM, MASS_KG, fitted_heat

TAKEOFF_S, LANDING_S, GOAROUND_S = 75.0, 105.0, 60.0  # hover power; first two match the measured eVTOL cycle. A go-around is GOAROUND_S + a second landing
DETECT_S, DIVERT_S = 15.0, 180.0         # emergency at any moment: hover power while it is noticed and isolated, then best-range cruise to a landing place (user decision: 3 min)
RESERVE_LAST = 0.05                      # charge floor once the normal reserve has been spent on an emergency or a second landing
V_PACK_MIN, V_CELL_MIN, I_MAX = 2.8, 2.5, 45.0        # per series cell after wiring; weakest cell; weakest cell A
V_BUS_MIN = 280.0                        # lowest input of the 400 V class drive units the weights come from (Hobbywing P50M: 280-480 V)
# Case, busbars, BMS per kg of cells. "light": OpenPPG paramotor packs (4.8 kWh 22.5 kg, older 4 kWh 20.5 kg) with 231-262 Wh/kg cells give
# 0.08-0.34. "contained": NASA X-57 pack, built to stop one burning cell spreading (225 Wh/kg cells, 149 Wh/kg pack = 0.51).
# The light packs have NOT been shown to contain a cell fire.
OVERHEADS = dict(light=(0.10, 0.21, 0.34), contained=(0.40, 0.51, 0.65))
OVERHEAD = OVERHEADS["contained"]       # user and review decision 2026-12-23: no crewed flight on a pack not shown to stop a cell fire
R_WIRING = (0.5e-3, 2.0e-3, 6.8e-3)      # ohm per cell; ASSUMED except the last = measured module
# ASSUMED weakest series group: all its cells are 10% more resistive and 2% smaller, and it carries the full string
# current. (A single odd cell inside a parallel group sheds current to its neighbours, so this is the harder case.)
SPREAD = dict(r=1.10, q=0.98)
AMBIENT = (1.0, 0.5, 0.0)                # share of the module's measured heat loss to air that survives in a pack; ASSUMED
PRECOOL_C = 99.0                         # pack temperature at lift-off if it is cooled on the ground below the air temperature; 99 = not cooled
PACKS = 4                                # independent packs; every motor can draw from all that are left
PACK_EXTRA_KG = (0.8, 1.2, 1.8)          # ASSUMED contactors, fuse, monitoring and plugs for each pack beyond four (four are in mission.SYSTEMS_KG)
CELL = dict(q=1.0, r=1.0, kg=MASS_KG, i_max=I_MAX, heat=1.0, copper=1.0, pouch=False)   # cell under study relative to the P45B; Phase 3 changes this per job
COOLANT_G = (0, 15, 40)                  # g of water-glycol per cell; 0 = no cooling system at all
PUMP_KG = 1.5                            # ASSUMED pump, hoses, controller

# Battery housing built part by part. HOUSING = None uses the OVERHEAD ratio above; "block" and "sleeve" (round cells) or "stack" (the SA88 pouch, clamped)
# use this table. Each part: (optimistic, nominal, pessimistic), unit, concepts. Units: g per cell; kg per pack; kg per clamped stack; kg/m2 of pack
# surface or footprint; kg per aircraft. Contactors, fuses and plugs are in mission.SYSTEMS_KG and PACK_EXTRA_KG, not here.
HOUSING = None
ROUND, ALL, _G = "block sleeve", "block sleeve stack", firecheck.stack_grams()
PARTS = {
    # ordinary pack
    "current collectors, cell fuses": ((1.2, 2.0, 3.0), "cell", ROUND),         # CALCULATED 1.4 g for 0.2 mm copper strip, both ends
    "tab joints, tab board": ((1.5, 2.5, 4.0), "cell", "stack"),                # ASSUMED; 1 g for a 0.3 x 25 x 15 mm copper bar, rest glass-fibre board
    "cell holders": ((1.5, 2.5, 4.0), "cell", ROUND),                           # CALCULATED 1.4-2.8 g for two 2-3 mm glass-fibre plates
    "monitoring board, sense wires": ((0.4, 0.6, 1.0), "pack", ALL),            # ASSUMED
    "power cable, mounts": ((0.3, 0.55, 0.9), "pack", ALL),                     # ASSUMED
    "case": ((1.2, 1.8, 2.6), "surface", ALL),                                  # ASSUMED 0.8 mm carbon to 1 mm aluminium
    # clamps the pouch cells at 0.21 MPa. CALCULATED: 1560 N on a stack; the side walls carry it at 5 MPa. 100 g = 4.9 mm aluminium plate, bends
    # 0.05 mm. Independent check: 2.8-11% of cell weight for stacks of 20 at 0.36 MPa (battery-energy-density, g6_pressure_mass)
    "two end plates, foam": (tuple(2 * x + 0.01 for x in firecheck.STACK["plate"]), "stack", "stack"),
    # stops one burning cell spreading
    "aluminium block": ((12.0, 15.0, 20.0), "cell", "block"),                   # CALCULATED 12-16 g for 0.5-1.0 mm webs; NASA 19-cell block 20 g
    "mica wrap, base pad, glue": ((1.5, 2.2, 3.0), "cell", "block"),            # CALCULATED 1.1 g mica, rest ASSUMED; same build as the X-57 module
    "glass-fibre sleeve, glue": ((8.3, 8.5, 9.0), "cell", "sleeve"),            # Allen et al. 2025: 8 g on the P45B, no neighbour lost in 4 tests
    "aluminium fins": (tuple(_G["fins"]), "cell", "stack"),                     # CALCULATED from firecheck.STACK, sized by the heat check there
    "aluminium side walls": (tuple(_G["walls"]), "cell", "stack"),              # CALCULATED, same
    "aerogel, mica paper": (tuple(_G["insulation"]), "cell", "stack"),          # CALCULATED, same
    "end shields": ((2.0, 4.0, 6.0), "footprint", ROUND),                       # ASSUMED 1 mm mica or glass-fibre at both ends; P45B bottoms rupture in 20% of NASA tests
    "shield over tabs and under cells": ((2.0, 4.0, 6.0), "footprint", "stack"),  # ASSUMED as above; NASA Glenn: Amprius pouches vent near the tabs, a loose one burst
    # keeps a multi-cell fire away from everything else for 12 min. NO TEST EVIDENCE that this is enough
    "vent, flame trap, hose": ((0.2, 0.4, 0.8), "pack", ALL),                   # ASSUMED
    "fire liner, half the surface": ((0.3, 0.55, 1.0), "surface", ALL),         # ASSUMED 3 mm ceramic felt and 0.1 mm steel on faces towards pilot and other packs
    "shield for pilot and parachute": ((0.5, 0.9, 1.5), "aircraft", ALL),       # ASSUMED 0.6 m2
}
CONCEPTS = ("block", "sleeve")            # the round-cell concepts
PITCH_MM = dict(block=22.95, sleeve=23.2)  # cell spacing: bore 22.2 + 0.75 web; sleeve 21.55 cell + 2 x 0.75 wall + fit
H_OUT = (40.0, 25.0, 15.0)               # W/m2/K outside the case. CALCULATED 24 for a 0.35 m plate in 12 m/s air; range ASSUMED
LINER_R = 0.1                            # m2K/W, 3 mm ceramic felt
SOAK = {"block": (("aluminium block",), 0.9), "sleeve": (("glass-fibre sleeve, glue",), 0.8),
        "stack": (("aluminium fins", "aluminium side walls"), 0.9)}  # parts that warm up with the cells, J/g/K
SOAK_SHARE = 1.0                         # share of that heat capacity the cells can use. ASSUMED: the part follows its cell within about 10 s if it
                                         # touches through 0.1 mm of air; a loose fit gives less. Only a test of the built module can tell.


def heavy_stack():
    """Switch this process to the fallback stack; every other part keeps its three values."""
    firecheck.STACK.update(firecheck.HEAVY)
    g = firecheck.stack_grams()
    for part, k in (("aluminium fins", "fins"), ("aluminium side walls", "walls"), ("aerogel, mica paper", "insulation")):
        PARTS[part] = (tuple(g[k]), "cell", "stack")
    PARTS["two end plates, foam"] = (tuple(2 * x + 0.01 for x in firecheck.STACK["plate"]), "stack", "stack")


def _stacks(cells):
    """Clamped stacks in one pack."""
    return np.ceil(cells / firecheck.STACK_CELLS - 1e-9)


def _faces(cells, concept, s=1):
    """Footprint and total surface in m2 of one flat pack: one layer of standing cells, 40 mm of vent space above them. Stacks stand side by side."""
    if concept == "stack":
        n, st = _stacks(cells), {k: at(v, s, "overhead") for k, v in firecheck.STACK.items()}
        long = firecheck.stack_length(np.ceil(cells / n), st["fin"], st["gap"], st["plate"]) + 0.002
        wide = n * (0.0603 + 2 * st["wall"] + 0.003)
        return long * wide, 2 * long * wide + 2 * (long + wide) * 0.185  # 145 mm cell with tabs
    foot = cells * 0.866 * (PITCH_MM[concept] / 1e3) ** 2
    return foot, 2 * foot + 4 * np.sqrt(foot) * 0.11


def housing(concept, packs, cells, s):
    """Mass of every part in kg for the whole aircraft."""
    foot, surf = _faces(cells / packs, concept, s)
    size = dict(cell=cells / 1e3, pack=packs, stack=packs * _stacks(cells / packs), surface=packs * surf, footprint=packs * foot, aircraft=1.0)
    return {k: at(v, s, "overhead") * size[u] for k, (v, u, c) in PARTS.items() if concept in c.split()}


def housing_heat(concept, packs, cells, s):
    """(share of the test module's heat loss to air, extra heat capacity J/K per cell). Block: aluminium carries heat to every face.
    Sleeve: glass fibre and still air, so only the floor under the cell bases works, plus a little through the air above.
    Stack: fins and walls carry heat to the floor and the sides, half of the sides lined; nothing through the tab end. Metal and sleeves soak up heat."""
    parts, c_g = SOAK[concept]
    foot, surf = _faces(cells / packs, concept, s)
    h = at(H_OUT, s, "ambient")
    lined = 1 / (1 / h + LINER_R)
    ua = {"block": surf * (h + lined) / 2, "sleeve": foot * h + foot / (1 / 8.0 + 1 / lined), "stack": foot * h + (surf - 2 * foot) * (h + lined) / 2}[concept]
    return ua / (cells / packs) / (3 * fitted_heat().th["G_amb"]), SOAK_SHARE * c_g * sum(at(PARTS[p][0], s, "overhead") for p in parts)


# Operating cases. A design must pass all six. land = power multiplier after a failure ('motor' and 'pack' are filled per design).
# Heat limits are on the predicted surface: 60 degC leaves 10 degC for the hot-spot miss seen in validation.
# Tightened 2026-12-23, agreed with the reviewer before the rerun: emergencies used to start with a new battery at 25 degC during the landing
# only, with a 70 degC limit. They now happen to the worn battery on the hot day, at any moment from lift-off on, keep the 60 degC limit and
# include DIVERT_S on what is left. A failure during the landing itself needs less than one just before it, so it is covered.
CASES = {
    "new":       dict(t0=25.0, r=1.0, q=1.0, land=1.0, goaround=True, t_max=60.0, soc_min=0.20, rho=1.225),
    "worn":      dict(t0=25.0, r=1.41, r_takeoff=1.74, q=0.8, land=1.0, goaround=True, t_max=60.0, soc_min=0.20, rho=1.225),
    "hot day":   dict(t0=35.0, r=1.0, q=1.0, land=1.0, goaround=True, t_max=60.0, soc_min=0.20, rho=1.10),
    # Added 2026-12-23 after review: Phase 2 flew "worn" and "hot day" only separately. Together they bind for every layout.
    "worn hot":  dict(t0=35.0, r=1.41, r_takeoff=1.74, q=0.8, land=1.0, goaround=True, t_max=60.0, soc_min=0.20, rho=1.10),
    "motor out": dict(t0=35.0, r=1.41, r_takeoff=1.74, q=0.8, land="motor", goaround=False, t_max=60.0, soc_min=RESERVE_LAST, rho=1.10),
    "pack out":  dict(t0=35.0, r=1.41, r_takeoff=1.74, q=0.8, land="pack", goaround=False, t_max=60.0, soc_min=RESERVE_LAST, rho=1.10),
}


# Commercial cells beside the P45B, from the maker's datasheets. dV = open-circuit voltage minus the P45B's at the same charge,
# taken from both makers' 1C curves at 45 degC (the P45B sheet matches the measured cell within 20 mV). q = Ah to 2.5 V.
# r: P50B from its 10 and 30 A curves; P60B only from the quoted 12.8 against 15 mohm. Heat capacity, heat paths, temperature
# dependence and wear are ASSUMED equal to the P45B. kg is the datasheet maximum. The 45 A limit is kept.
SOC_DV = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 0.97)
CELLS = {
    "P45B": dict(q=1.0, r=1.0, kg=MASS_KG, dv=(0,) * 8),
    "P50B": dict(q=5.0 / 4.5, r=0.91, kg=0.071, dv=(-0.153, -0.176, -0.153, -0.155, -0.079, -0.040, -0.018, -0.056)),
    "P60B": dict(q=5.8 / 4.5, r=0.853, kg=0.075, dv=(-0.148, -0.200, -0.244, -0.223, -0.134, -0.062, -0.048, -0.060)),
    # Amprius SA88 silicon-anode pouch cell, 365 Wh/kg, 10C (datasheet AMP-TDS-SA88-R3). q, r and dv FITTED to the maker's 1C, 2C and 4C curves
    # (`run.py newcell`); the 6C and 8C curves, not used in the fit, come back within 30 mV rms. heat: J/K as a P45B of the same weight, ASSUMED.
    # copper: joint and wiring ohm per cell; the same copper per Ah as with the P60B. Temperature dependence and wear are ASSUMED as for the others.
    # kg is the datasheet maximum (96.5 + 2 g), as for the others. It needs 30 PSI of clamping and has NO public fire test. The maker gives 200 cycles (1C up, 3C down) to 80%.
    "SA88": dict(q=10.19 / 4.5, r=0.301, kg=0.0985, dv=(-0.195, -0.212, -0.264, -0.265, -0.202, -0.132, -0.137, -0.092),
                 i_max=102.0, heat=0.0965 / 0.070, copper=5.8 / 10.19, pouch=True),
}
# Capacity left at retirement and the resistance growth that goes with it: medians MEASURED on 20 Sony VTC6 cells flown to end of life
# (ageing.py, results/ageing.json). Growth is larger for the takeoff hover (cool cell) than for the landing hover (warm cell).
# The 80% values come from the 9 cells that got that far; 8 others hit the voltage cutoff first. wear="harsh" covers their last flights.
# Using it for the P45B, P50B and P60B is ASSUMED. Until 2026-12-23 these were guesses: 1.5 at 80%, 1.25 at 90%, for the whole flight.
RETIRE = {80: dict(q=0.8, r=1.41, r_takeoff=1.74), 90: dict(q=0.9, r=1.13, r_takeoff=1.26)}
WORN = ("worn", "worn hot", "motor out", "pack out")
_AVERAGE, _WEAKEST = ECM(), ECM()


def use(name="P45B", retire=80, r_new=None, wear="measured"):
    """Select the cell and the retirement rule for every later calculation in this process. r_new overrides the cell's resistance.
    wear="harsh" keeps the larger takeoff growth for the whole flight."""
    c = CELLS[name]
    CELL.update(q=c["q"], r=c["r"] if r_new is None else r_new, kg=c["kg"],
                i_max=c.get("i_max", I_MAX), heat=c.get("heat", 1.0), copper=c.get("copper", 1.0), pouch=c.get("pouch", False))
    for m in (_AVERAGE, _WEAKEST):
        m.tab = ECM().tab
        m.tab[:, :, :2] += np.interp(m.soc, SOC_DV, c["dv"])[None, :, None]
    for k in WORN:
        CASES[k].update(worn(retire, wear))


def worn(retire, wear="measured"):
    x = RETIRE[retire]
    return x | dict(r=x["r_takeoff"]) if wear == "harsh" else dict(x)


def build(battery_kg, s, coolant_g):
    """Largest layout that fits: PACKS x (series x parallel). Returns None if nothing fits."""
    if HOUSING:
        if coolant_g or CELL["pouch"] != (HOUSING == "stack"):  # "stack" is drawn for the SA88, the others for round cells
            return None
        # PACK_EXTRA_KG includes monitoring, which the parts table already charges to every pack
        room = battery_kg - (PACKS - 4) * (at(PACK_EXTRA_KG, s, "packs") - at(PARTS["monitoring board, sense wires"][0], s, "overhead"))
        for n, ns, np_ in sorted(((PACKS * ns * np_, ns, np_) for ns in range(84, 113) for np_ in range(1, 5)), reverse=True):
            if n * CELL["kg"] < room and n * CELL["kg"] + sum(housing(HOUSING, PACKS, n, s).values()) <= room:
                return dict(cells=n, series=ns, parallel=np_, cooling_kg=0.0)
        return None
    plate_kg = fitted_heat().th["C_plate"] / 4 / 900 if coolant_g else 0.0  # aluminium, 900 J/kg/K
    per_cell = CELL["kg"] * (1 + at(OVERHEAD, s, "overhead")) + plate_kg + coolant_g / 1000
    n_max = int((battery_kg - (PUMP_KG if coolant_g else 0.0) - (PACKS - 4) * at(PACK_EXTRA_KG, s, "packs")) / per_cell)
    fits = [(PACKS * ns * np_, ns, np_) for ns in range(84, 113) for np_ in [n_max // (PACKS * ns)] if np_ > 0]
    if not fits:
        return None
    n, ns, np_ = max(fits)
    return dict(cells=n, series=ns, parallel=np_, cooling_kg=n * (plate_kg + coolant_g / 1000) + (PUMP_KG if coolant_g else 0))


class _Batch:
    """State of a batch of flights: the average cell (sets pack voltage and current) and the weakest cell (sets limits)."""

    def __init__(self, row):
        self.row, n = row, len(row["p_hover"])
        self.xa, self.xw = ECM().start((n,)), ECM().start((n,))
        self.T = np.repeat(np.asarray(row["t0"], float)[None], 5, 0)  # weakest cell top, middle, bottom, plate, coolant

    def pick(self, idx):
        b = object.__new__(_Batch)
        b.row = {k: v[idx] for k, v in self.row.items()}
        b.xa, b.xw = ({k: v[idx] for k, v in x.items()} for x in (self.xa, self.xw))
        b.T = self.T[:, idx]
        return b

    def vector(self):
        return np.stack([*self.xa.values(), *self.xw.values(), *self.T])

    def load(self, z):
        self.xa, self.xw = dict(zip(self.xa, z[:4])), dict(zip(self.xw, z[4:8]))
        self.T = z[8:].copy()
        return self

    def step(self, P, dt):
        """Advance dt at average-cell power P. Returns the limit hit per flight ('' = none) and a log."""
        a, w = _AVERAGE, _WEAKEST
        r, th, T = self.row, fitted_heat().th, self.T
        c, cp, g_cool = (th["C_cell"] * CELL["heat"] + r["c_extra"]) / 3, th["C_plate"] / 4, fitted_heat().g_cool(0.1) / 4
        a.r_scale, a.q_ah = r["r"], CAPACITY_AH * r["q"]
        w.r_scale, w.q_ah = r["r"] * SPREAD["r"], CAPACITY_AH * r["q"] * SPREAD["q"]
        Tm = T[:3].mean(0)
        o = a.step(self.xa, dt, Tm, P=P, r_ext=r["r_ext"])
        bad = ~np.isfinite(o["I"])
        iw = np.where(bad, 0.0, o["I"])
        z = w.step(self.xw, dt, Tm, I=iw)
        for x in (self.xa, self.xw):
            for k in x:
                x[k] = np.where(np.isfinite(x[k]), x[k], 0.0)
        on, q = r["coolant_g"] > 0, z["q"] / 3
        qj, air = iw**2 * th["R_joint"] * CELL["copper"], r["amb"] * th["G_amb"] * (r["t_air"] - T[:3])  # joint heats the top node
        f1, f2 = th["G_ax"] * (T[1] - T[0]), th["G_ax"] * (T[2] - T[1])
        fb, fc = on * th["G_base"] * (T[3] - T[2]), on * g_cool * (T[4] - T[3])
        self.T = T + dt * np.stack([(q + qj + f1 + air[0]) / c, (q - f1 + f2 + air[1]) / c, (q - f2 + fb + air[2]) / c, (fc - fb) / cp,
                                    -fc / np.maximum(r["coolant_g"] * 3.5, 1.0)])
        hot = self.T[:3].max(0)
        why = np.where(bad | (o["V"] < r["v_min"]) | (z["V"] < V_CELL_MIN), "voltage",
                       np.where(iw > CELL["i_max"], "current", np.where(hot > r["t_max"], "heat",
                                np.where(self.xw["soc"] < r["soc_min"], "energy", "")))).astype("<U8")
        return why, dict(hot=hot, V=o["V"], I=iw, soc=self.xw["soc"])


def _land(b, dt):
    """What must still work after leaving the cruise at this moment. Normal: landing on the full reserve, then where required a climb-out and
    a second landing on RESERVE_LAST. After a failure: notice it, divert, land, all on what is left."""
    r, n = b.row, len(b.row["p_hover"])
    e, reserve = r["divert"], r["soc_min"]
    t_div, t_end = DETECT_S + DIVERT_S, np.where(e, DETECT_S + DIVERT_S + LANDING_S, np.where(r["goaround"], 2 * LANDING_S + GOAROUND_S, LANDING_S))
    why = np.full(n, "", dtype="<U8")
    log = dict(peak=b.T[:3].max(0), vlow=np.full(n, 9.0), i_max=np.zeros(n), soc_land=np.zeros(n))
    for k in range(int(np.ceil(t_end.max() / dt)) + 1):  # one step more than the flight: the voltage a step reports is the one at its start, so this gives touchdown
        t = k * dt
        r["soc_min"] = np.where(~e & (t >= LANDING_S), RESERVE_LAST, reserve)
        power = np.where(e & (t >= DETECT_S) & (t < t_div), r["p_divert"], r["p_hover"]) * r["land"]
        if "approach" in r:
            # An extra demand on the landing pulses only, including touchdown.
            landing = np.where(e, t >= t_div, (t < LANDING_S) | (t >= LANDING_S + GOAROUND_S))
            if t == LANDING_S:
                # The first approach ends just before the go-around sheds its extra load.
                first = np.flatnonzero(~e & (r["approach"] > 1) & (why == ""))
                if len(first):
                    w1, o1 = b.pick(first).step((power * r["approach"])[first], 0.)
                    why[first] = w1
                    log["vlow"][first] = np.fmin(log["vlow"][first], o1["V"])
            power = np.where(landing, power * r["approach"], power)
        w, o = b.step(power, dt)
        use = (why == "") & (t < t_end)
        down = (why == "") & (t >= t_end) & (t < t_end + dt)
        log["soc_land"] = np.where(e & use | (t < LANDING_S), o["soc"], log["soc_land"])
        log["peak"] = np.where(use, np.maximum(log["peak"], o["hot"]), log["peak"])
        log["vlow"], log["i_max"] = np.where(use | down, np.fmin(log["vlow"], o["V"]), log["vlow"]), np.where(use, np.maximum(log["i_max"], o["I"]), log["i_max"])
        why = np.where(use | (down & (w == "voltage")), w, why)
        if ((why != "") | (t >= t_end)).all():
            break
    return why, log


def longest(row, dt=2.5, mark_s=10.0):
    """Longest flight that passes every limit: total airborne s (0 = cannot fly), binding limit, landing log.

    Takeoff and cruise are flown once with a checkpoint every mark_s; landings are then tried from the checkpoints.
    """
    n = len(row["p_hover"])
    row = dict(divert=np.zeros(n, bool), p_divert=np.zeros(n), v_min=np.full(n, V_PACK_MIN), t_air=row["t0"], c_extra=np.zeros(n)) | row
    out, why = np.zeros(n), np.full(n, "power", dtype="<U8")
    log = {k: np.full(n, np.nan) for k in ("peak", "vlow", "i_max", "soc_land")}
    act = np.where(row["p_hover"] < 165 * CELL["q"])[0]  # beyond ~2.4 kW/kg a P45B cannot even take off
    b = _Batch(row).pick(act)
    fail = np.full(len(act), "", dtype="<U8")
    r_later = b.row["r"]
    b.row["r"] = b.row.get("r_takeoff", r_later)
    for k in range(int(np.ceil(TAKEOFF_S / dt))):
        if k % 10 == 0 and b.row["divert"].any():  # a failure during the takeoff itself, every 25 s
            w = _land(b.pick(np.arange(len(act))), dt)[0]
            fail = np.where((fail == "") & b.row["divert"], w, fail)
        w, _o = b.step(b.row["p_hover"], dt)
        fail = np.where(fail == "", w, fail)
    b.row["r"] = r_later
    why[act] = fail
    act, b = act[fail == ""], b.pick(np.where(fail == "")[0])
    if not len(act):
        return out, why, log
    m, per = len(act), int(round(mark_s / dt))
    live, last, stop = np.arange(m), np.zeros(m, int), np.full(m, "energy", dtype="<U8")
    marks, c = [b.vector()], b
    while len(live):  # cruise until each flight breaks a limit; its last clean checkpoint bounds the search
        w = np.full(len(live), "", dtype="<U8")
        for _ in range(per):
            x, _o = c.step(c.row["p_cruise"], dt)
            w = np.where(w == "", x, w)
        stop[live[w != ""]] = w[w != ""]
        z = np.full_like(marks[0], np.nan)
        ok = np.where(w == "")[0]
        live, c = live[ok], c.pick(ok)
        z[:, live] = c.vector()
        marks.append(z)
        last[live] = len(marks) - 1
    marks = np.stack(marks)

    def attempt(k):
        t = b.pick(np.arange(m)).load(marks[k, :, np.arange(m)].T)
        return _land(t, dt)

    # A flight must be able to land at any moment of the cruise, so walk forward to the FIRST landing that fails
    # (hot cells after takeoff can make an early landing unsafe although a later one would pass).
    lo, hi, lim = np.zeros(m, int), last + 1, stop.copy()  # hi = first mark known to fail; last+1 failed in cruise
    w0, g = attempt(lo)
    ok0 = w0 == ""
    lim, hi = np.where(ok0, lim, w0), np.where(ok0, hi, 0)
    coarse = max(1, int(round(60 / mark_s)))
    walking = ok0.copy()
    while walking.any():
        k = np.where(walking, np.minimum(lo + coarse, last), lo)
        w, h = attempt(k)
        good, bad = walking & (w == ""), walking & (w != "")
        lim, hi = np.where(bad, w, lim), np.where(bad, k, hi)
        lo = np.where(good, k, lo)
        g = {q: np.where(good, h[q], g[q]) for q in g}
        walking = good & (k < last)
    while (hi - lo > 1).any():  # refine inside the last minute
        mid = np.where(hi - lo > 1, (lo + hi) // 2, lo)
        w, h = attempt(mid)
        good, bad = (w == "") & (hi - lo > 1), (w != "") & (hi - lo > 1)
        lim = np.where(bad, w, lim)
        lo, hi = np.where(good, mid, lo), np.where(bad, mid, hi)
        g = {q: np.where(good, h[q], g[q]) for q in g}
    out[act] = np.where(ok0, TAKEOFF_S + lo * mark_s + LANDING_S, 0.0)
    why[act] = lim
    for k in log:
        log[k][act] = g[k]
    return out, why, log


def fit_maker(name, rates=(1, 2, 4)):
    """Fit q, r and dv of a new cell to the maker's discharge curves at the given C-rates, flown at the maker's measured temperature.
    Returns (entry for CELLS, {rate: voltage error in V over 0-93% discharge, model minus maker}) for every rate on the sheet."""
    import json
    from pathlib import Path
    from scipy.optimize import least_squares
    d = json.loads((Path(__file__).parent / "results" / "maker_curves.json").read_text())[name]
    q, runs = d["curves"]["0.2"]["ah"][-1], {}
    for k, c in d["curves"].items():
        ah, current = np.linspace(0, c["ah"][-1], 160), float(k) * d["rated_ah"]
        runs[float(k)] = (ah, ah / current * 3600, np.full(160, current), np.interp(ah, c["ah"], c["V"]), np.interp(ah, c["ah_T"], c["T"]))

    def errors(p, use):
        m = ECM(r_scale=np.exp(p[0]))
        m.q_ah = q
        m.tab[:, :, :2] += np.interp(m.soc, SOC_DV, p[1:])[None, :, None]
        return {r: (m.replay(t, T, I=i)["V"] - V)[ah < 0.93 * q] for r, (ah, t, i, V, T) in runs.items() if r in use}

    s = least_squares(lambda p: np.concatenate([*errors(p, rates).values(), 0.02 * p[1:]]), np.r_[np.log(0.4), np.zeros(len(SOC_DV))])
    return dict(q=q / CAPACITY_AH, r=float(np.exp(s.x[0])), dv=s.x[1:].tolist()), errors(s.x, runs)
