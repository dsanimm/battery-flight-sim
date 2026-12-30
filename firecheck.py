"""Reject-only heat check for a clamped stack of flat cells: ONE cell burns, the others only warm up. It can show that a design is too weak.
It cannot show that a design is safe: gas, flame, melting parts and the neighbours' own reactions are not in it."""
from __future__ import annotations

import numpy as np
from scipy.linalg import lu_factor, lu_solve

OUTER = [0, 1, -3, -2]  # gaps with the thicker insulation: gap i lies between cell i and i + 1
OUTER_FINS = [0, 1, -2, -1]  # cells with the thicker fin
PAD = 0.01          # m2K/W between the last cell and its end plate: 1 mm of compressible foam, ASSUMED
LAYERS = 5          # nodes through the thickness of each cell
# Sandia, stacks of five 3 Ah LCO pouch cells, one nailed (Torres-Castro et al. 2020, doi 10.1149/1945-7111/ab84fa, Tables I, III, IV):
# share of full charge, plate mm, plate J/m3/K, what happened. Contact 12e-3 m2K/W between cells, 5e-3 between cell and plate, as they measured;
# 45 kJ per cell and 54.3 J/K (45 kJ / 828 degC) as in their Table IV, plates 135 x 38 mm.
AL, CU = 2707 * 903.0, 8933 * 395.0
SANDIA = {"100%, no plates": (1.0, 0, 0, "all"), "0.8 mm aluminium": (1.0, .8, AL, "all"), "0.8 mm copper": (1.0, .8, CU, "all"), "80%, no plates": (.8, 0, 0, "mixed"),
          "1.6 mm aluminium": (1.0, 1.6, AL, "one more"), "75%, no plates": (.75, 0, 0, "one more"), "1.6 mm copper": (1.0, 1.6, CU, "one more"),
          "3.2 mm aluminium": (1.0, 3.2, AL, "none"), "3.2 mm copper": (1.0, 3.2, CU, "none"), "50%, no plates": (.5, 0, 0, "none")}
LIMIT_C = 184.0     # Sandia in this model: no spread up to 189, spread from 204. 184 was fixed with an earlier version of this check and is kept: do not raise it to pass a design
# Heat left in the SA88 body as a share of its 126.7 kJ of charge, ASSUMED, on Sandia's scale, where all of the charge counts as heat. Middle: temperature rise over stored energy per
# heat capacity is 0.46 in NASA Glenn's clamped, overcharged 410 Wh/kg Amprius cell and 0.76 at Sandia, ratio 0.60. Other cell, other trigger, other thermocouples: a guess to vary, not data.
SHARE = (0.50, 0.64, 1.00)
SA88 = dict(area=.125 * .0603, thick=.0052, c=92.0, k=0.5, q=35.19 * 3600)   # datasheet size; J/K and W/m/K ASSUMED (Sandia measured 0.5)
# The stack housing, optimistic / nominal / pessimistic: aluminium fin on every cell, aerogel sheet, two aluminium side walls that hold the clamping
# force, two end plates. pack.PARTS takes its weights from here.
STACK = dict(fin=(.2e-3, .3e-3, .5e-3), gap=(1.5e-3, 2.5e-3, 3e-3), wall=(.8e-3, 1.25e-3, 1.75e-3), plate=(.05, .10, .16))   # m, m, m, kg of ONE plate
HEAVY = dict(fin=(.5e-3,) * 3, gap=(4e-3,) * 3, wall=(2e-3,) * 3, plate=(.35,) * 3)  # fallback if ALL of the cell's charge stays in it as heat; passes the check then
STACK_CELLS = 35    # three stacks per pack of 105
CELL_PITCH = .0055  # m, cell with swelling, without fin and insulation; datasheet 5.2 +- 0.25 at 30% charge, swelling ASSUMED
MICA = 2e-4         # m, two sheets of 0.1 mm per cell
FIN_W, FIN_L = .0603 + .016, .125   # m, two 8 mm flanges against the side walls


def stack_length(cells, fin, gap, plate):
    """m: cells, fins, insulation with 0.2 mm of mica per cell, thicker outer layers, two foam pads, two plates counted as solid aluminium."""
    return cells * (CELL_PITCH + fin + gap + MICA) + len(OUTER) * (STACK["fin"][2] - fin + STACK["gap"][2] - gap) + 0.002 + 2 * plate / (2700 * FIN_L * 0.0603)


def stack_grams():
    """Per cell: fins, side walls, insulation (aerogel 230 kg/m3, mica paper 2100 kg/m3). The thicker outer layers count in full."""
    f, g, w, p = (STACK[k] for k in ("fin", "gap", "wall", "plate"))
    mix = lambda v, i: v[i] + (v[2] - v[i]) * len(OUTER) / STACK_CELLS
    return dict(fins=[2700e3 * FIN_W * FIN_L * mix(f, i) for i in range(3)],
                walls=[2700e3 * 2 * FIN_L * w[i] * stack_length(STACK_CELLS, f[i], g[i], p[i]) / STACK_CELLS for i in range(3)],
                insulation=[1e3 * SA88["area"] * (230 * mix(g, i) + 2100 * MICA) for i in range(3)])


def neighbour(n, burn, cell_c, r_cell, q, r_gap, fin=None, wall=None, plate=None, loss=0.02, t0=60.0, left=1.0, t_end=600.0, dt=0.5, layer=False):
    """Hottest average temperature that any other cell reaches, or with layer=True the hottest of its LAYERS (runaway starts there).
    r in K/W, c in J/K. Between two cells: cell | fin | insulation | cell.
    fin = (c, r cell-fin, r fin-wall, share of the burning cell's own fin that survives); wall = (c, r) per cell; plate = (c, r to wall, r to cell) at
    both ends. fin c, fin-wall r and r_gap may be one value or one per cell."""
    m, size = LAYERS, n * LAYERS + (2 * n + 2 if fin else 0)
    K, C, src = np.zeros((size, size)), np.full(size, 1e-3), np.zeros(size)
    F, W, E = n * m, n * m + n, n * m + 2 * n

    def link(i, j, r):
        for a, b in ((i, j), (j, i)):
            K[a, a] += 1 / r
            K[a, b] -= 1 / r

    half, r_gap = r_cell / m / 2, np.broadcast_to(r_gap, n)
    fin_c, fin_r = (np.broadcast_to(fin[i], n) for i in (0, 2)) if fin else (None, None)
    for c in range(n):
        a, last = c * m, c * m + m - 1
        C[a:last + 1] = cell_c / m * (left if c == burn else 1.0)
        K[range(a, last + 1), range(a, last + 1)] += loss / m
        for i in range(a, last):
            link(i, i + 1, 2 * half)
        if fin:
            C[F + c], C[W + c] = fin_c[c], wall[0]
            link(last, F + c, fin[1] + half)
            link(F + c, W + c, fin_r[c] / (fin[3] if c == burn else 1.0))
            if c:
                link(W + c - 1, W + c, wall[1])
        if c < n - 1:
            link(F + c if fin else last, last + 1, r_gap[c] + half * (1 if fin else 2))
    if fin:
        C[E:] = plate[0]
        for e, w, f in ((E, W, 0), (E + 1, W + n - 1, F + n - 1)):
            link(e, w, plate[1])
            link(e, f, plate[2])
    src[burn * m:(burn + 1) * m] = q / 10.0 / m  # burns out in 10 s
    lu, T, hot = lu_factor(np.diag(C / dt) + K), np.zeros(size), np.zeros(n)
    for i in range(int(t_end / dt)):
        T = lu_solve(lu, C / dt * T + src * (i * dt < 10.0))
        hot = np.maximum(hot, T[:n * m].reshape(n, m).max(1) if layer else T[:n * m].reshape(n, m).mean(1))
    return t0 + float(np.delete(hot, burn).max())


def sandia():
    """Model temperature of the hottest neighbour in each Sandia stack."""
    a, no, out = .130 * .036, 1e9, {}
    for name, (soc, mm, cv, seen) in SANDIA.items():   # a plate is a fin without a wall
        plates = dict(fin=(mm * 1e-3 * .135 * .038 * cv, 5e-3 / a, no, 1.0), wall=(1.0, no), plate=(1.0, no, no)) if mm else {}
        out[name] = (neighbour(5, 0, 45e3 / 828, .0074 / .5 / a, 45e3 * soc, (5e-3 if mm else 12e-3) / a, t0=25.0, **plates), seen)
    return out


def sa88(parts=1, heat=1, burn=STACK_CELLS // 2, melted=False, fins=True, k_ins=0.045, contact=1e-3, cells=STACK_CELLS, start=60.0, layer=False):
    """Hottest neighbour in an SA88 stack. parts / heat: 0 optimistic, 1 nominal, 2 pessimistic. The outermost gaps get the thickest fin and insulation,
    because an end cell has only one neighbour to share its heat with. melted: the burning cell's own fin no longer reaches the walls."""
    x, (tf, tg, tw, plate) = SA88, (v[parts] for v in STACK.values())
    w, length, rc = .0603, FIN_L, 900.0
    pitch, tf, tg = CELL_PITCH + tf + tg + MICA, np.full(cells, tf), np.full(cells, tg)
    tf[OUTER_FINS], tg[OUTER] = STACK["fin"][2], STACK["gap"][2]
    kw = dict(fin=(length * FIN_W * tf * 2700 * rc, contact / x["area"], w / (12 * 170 * length * tf) + 0.2, 0.02 if melted else 1.0),
              wall=(2 * length * pitch * tw * 2700 * rc, pitch / (2 * 170 * length * tw)), plate=(plate * rc, 0.3, PAD / x["area"])) if fins else {}
    return neighbour(cells, burn, x["c"], x["thick"] / x["k"] / x["area"], x["q"] * SHARE[heat], tg / k_ins / x["area"], left=0.8, t0=start, layer=layer, **kw)


def worst(parts=1, heat=1, burn=range(STACK_CELLS), **kw):
    """(degC, burning cell counted from 0, fin melted) for the worst place to start the fire."""
    return max((sa88(parts, heat, b, m, **kw), b, m) for b in burn for m in (False, True))
