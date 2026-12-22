"""Phase 3, step 1: can a DFN tuned on thin electrodes predict thicker ones? (NMC622 half-cells, Warwick/Mendeley)

Groups 1-9 are low loading, i+9 is the same calendering at 1.5x loading. High-loading rate results stay locked behind
load_groups(..., unblind=True) and are read once, after the fit and the gate below are committed.
"""
from __future__ import annotations

import io
import re
import warnings
import zipfile
from functools import lru_cache

import numpy as np

from cell import DATA

F, Q_THEORY, RHO_AM, M_AM = 96485.0, 276.5, 4.75e3, 96.93e-3  # NMC622: mAh/g, kg/m3, kg/mol
# P45B jelly roll: coatings and separator from the PyBaMM set, foils from the teardown (doi 10.1149/1945-7111/aea1c1)
LOADINGS = (0.85, 1.0, 1.15, 1.30, 1.50)
L_COAT, L_SEP, FOIL, AREA = (40.0, 51.0), 12.0, (14.6, 7.8), 0.1647  # um, um, um (Al, Cu; each shared by two layers), m2
RHO_WET, RHO_SEP, RHO_FOIL = (3.76, 1.89), 1.07, (2.70, 8.96)  # g/cm3 with electrolyte in the pores; densities ASSUMED

RATES = {"C/2": 0.5, "1C": 1.0, "2C": 2.0, "5C": 5.0, "10C": 10.0}
FIT_RATES, GATE_RATES = ("C/2", "1C", "2C", "5C"), ("2C", "5C")  # 10C is a diagnostic only
# Fixed with the independent reviewer before any high-loading result was opened.
B_UPPER = 2.5  # training scan: Bruggeman 1 to 2.5 fit the thin electrodes equally well, 3 clearly worse
GATE = dict(mae_points=5.0, vs_zero=0.70, vs_spm_ratio=0.80, vs_spm_points=1.0, min_contrast=5.0)


def geometry(f, foil=1.0):
    """Scale both coatings by f in the same can. Returns capacity ratio, coated-area ratio, cell mass in kg."""
    pitch = lambda f: f * sum(L_COAT) + L_SEP + foil * sum(FOIL) / 2
    gsm = lambda f: f * sum(l * r for l, r in zip(L_COAT, RHO_WET)) + L_SEP * RHO_SEP + foil * sum(l * r for l, r in zip(FOIL, RHO_FOIL)) / 2
    a = pitch(1.0) / pitch(f)
    return f * a, a, 0.070 + 1e-3 * AREA * (a * gsm(f) - gsm(1.0))


@lru_cache
def _archive():
    outer = zipfile.ZipFile(DATA / "nmc622_loading.zip")
    return zipfile.ZipFile(io.BytesIO(outer.read(outer.infolist()[0])))


@lru_cache
def _book():
    import openpyxl
    z = _archive()
    n = next(n for n in z.namelist() if n.endswith("Half-cell (Cathode) Electrochemical Performance.xlsx"))
    return openpyxl.load_workbook(io.BytesIO(z.read(n)), data_only=True)


def load_groups(groups, unblind=False):
    """Mean geometry, C/5 reference and (if allowed) rate capacities normalised per cell to the sixth C/5 discharge.

    Rows are found by label because Group14 is shifted.
    """
    out = []
    for g in groups:
        rows, sect = {}, ""
        for r in _book()[f"Group{g}"].iter_rows(values_only=True):
            sect = str(r[0]).strip() if r[0] else sect
            if r[1] is not None:
                rows.setdefault((sect.split("(")[0].strip(), str(r[1]).strip()), r[2:5])
        def get(label, section=None):
            v = next(v for (s, l), v in rows.items() if l == label and (section is None or s == section))
            return np.array([x if isinstance(x, (int, float)) and x else np.nan for x in v], float)
        d = dict(group=g, ids=next(v for (s, l), v in rows.items() if l == "Cathode cell ID"),
                 L=np.nanmean(get("Coating thickness (um)")) * 1e-6, area=np.nanmean(get("Area (cm2)")) * 1e-4,
                 eps=np.nanmean(get("Porosity (%)")) / 100, am_kg=np.nanmean(get("Active material mass (g)")) * 1e-3)
        q5 = get("At C/5- 6", "Capacity Discharge")
        d["q5"] = np.nanmean(q5) * 1e-3  # Ah; for high loading this only sets the test current
        if g <= 9 or unblind:
            lab = {"C/2": "At C/2", "1C": "At C", "2C": "At 2C", "5C": "At 5C", "10C": "At 10C"}
            q = {k: 100 * get(v, "Capacity Discharge") / q5 for k, v in lab.items()}
            d |= dict(ret={k: float(np.nanmean(v)) for k, v in q.items()}, sd={k: float(np.nanstd(v)) for k, v in q.items()})
        if g <= 9:
            asi = {i: a for i, a in zip(d["ids"], get("0.9", "ASI Discharge")) if i != "DD020"}  # DD020: no raw file
            d["asi"] = float(np.nanmedian(list(asi.values()))) * 1e-4  # ohm m2
        out.append(d)
    return out


def _raw(cell_id, part):
    z = _archive()
    n = next(n for n in z.namelist() if re.search(rf"/{cell_id}_{part}_.*mpt$", n))
    t = z.read(n).decode("latin1").splitlines()
    h = int(re.search(r"\d+", t[1]).group())
    col = [t[h - 1].split("\t").index(c) for c in ("time/s", "Ecell/V", "I/mA")]
    return np.array([[float(q[i]) for i in col] for q in (s.split("\t") for s in t[h:]) if len(q) > max(col)])


@lru_cache
def quasi_ocp():
    """Pooled low-loading C/20 discharge as OCP(x), plus the window: lithium content when full and when empty."""
    s, curves, first, spec = np.linspace(0, 1, 201), [], [], []
    for g in load_groups(range(1, 10)):
        for c in g["ids"]:
            if c == "DD020":
                continue
            a = _raw(c, "01")
            k = np.where(a[:, 2] < -0.05)[0]  # first discharge: C/20 from 4.2 to 2.5 V
            k = k[: np.argmax(np.diff(k) > 1) + 1]
            q = -np.cumsum(np.r_[0, np.diff(a[k, 0])] * a[k, 2]) / 3600
            curves.append(np.interp(s, q / q[-1], a[k, 1]))
            m = g["am_kg"] * 1e3
            spec.append(q[-1] / m)
            first.append(np.trapezoid(np.maximum(a[: k[0], 2], 0), a[: k[0], 0]) / 3600 / m)
    v, spec, first = np.minimum.accumulate(np.median(curves, 0)), np.median(spec), np.median(first)
    x0 = 1 - first / Q_THEORY
    return x0 + s * spec / Q_THEORY, v, float(spec)


def simulate(model, g, bruggeman, D_s, r_ext=None, rates=tuple(RATES)):
    """Run the published test sequence on one group. Returns capacity at each rate in % of C/5, and the residual resistance.

    r_ext (ohm m2) is everything the pulse test shows that the model itself does not: coin-cell contacts, lithium film.
    """
    import pybamm
    warnings.filterwarnings("ignore")
    pybamm.set_logging_level("CRITICAL")
    x, v, _ = quasi_ocp()
    xs, vs = np.r_[x[0] - 0.10, x, x[-1] + 0.02], np.r_[v[0] + 0.10, v, v[-1] - 1.0]
    p, src = pybamm.ParameterValues("Xu2019"), pybamm.ParameterValues("ORegan2022")
    elyte = ("Cation transference number", "Thermodynamic factor", "Electrolyte diffusivity [m2.s-1]", "Electrolyte conductivity [S.m-1]")
    c_max = RHO_AM / M_AM
    p.update({k: src[k] for k in elyte})
    p.update({"Positive electrode OCP [V]": lambda sto: pybamm.Interpolant(xs, vs, sto, interpolator="linear"),
              "Maximum concentration in positive electrode [mol.m-3]": c_max,
              "Positive electrode thickness [m]": g["L"], "Positive electrode porosity": g["eps"],
              "Positive electrode active material volume fraction": g["am_kg"] / RHO_AM / (g["L"] * g["area"]),
              "Positive electrode Bruggeman coefficient (electrolyte)": bruggeman, "Positive particle diffusivity [m2.s-1]": D_s,
              "Separator thickness [m]": 16e-6, "Separator porosity": 0.50,  # Celgard H1609 datasheet
              "Electrode width [m]": g["area"] / 0.01, "Electrode height [m]": 0.01, "Nominal cell capacity [A.h]": g["q5"],
              "Lower voltage cut-off [V]": 1.0, "Upper voltage cut-off [V]": 4.6, "Contact resistance [Ohm]": 0.0,
              "Ambient temperature [K]": 298.15, "Initial temperature [K]": 298.15, "Reference temperature [K]": 298.15})
    make = lambda: getattr(pybamm.lithium_ion, model)({"working electrode": "positive", "contact resistance": "true"})
    I = pybamm.step.current

    def run(steps, sto):
        p.update({"Initial concentration in positive electrode [mol.m-3]": sto * c_max})
        sim = pybamm.Simulation(make(), parameter_values=p, experiment=pybamm.Experiment([tuple(steps)]),
                                solver=pybamm.IDAKLUSolver(rtol=1e-5, atol=1e-7))
        sol = sim.solve(calc_esoh=False)
        done = sol.cycles[0].steps
        if len(done) != len(steps):
            raise RuntimeError(f"group {g['group']}: stopped at step {len(done)} of {len(steps)}")
        return done

    raw = np.nan
    if r_ext is None:  # 5 s pulse at 1.8C and 90% charge, as in the test
        amps = 1.8 * g["q5"]
        V = run([pybamm.step.rest(1, period=0.5), I(amps, duration=5, period=1)], x[0] + 0.1 * (x[-1] - x[0]))
        raw = g["asi"] - (V[0]["Terminal voltage [V]"].entries[-1] - V[1]["Terminal voltage [V]"].entries[-1]) / amps * g["area"]
        r_ext = max(0.0, raw)
    p.update({"Contact resistance [Ohm]": r_ext / g["area"]})
    c5, steps = g["q5"] / 5, []
    for k in ("ref", *rates):
        steps += [I(-c5, termination="4.2 V", duration=10 * 3600, period=120)]
        if k == "ref":
            steps += [pybamm.step.voltage(4.2, duration=300, period=30)]
        steps += [pybamm.step.rest(2410 if k == "ref" else 10, period=600 if k == "ref" else 5)]
        amps = c5 if k == "ref" else RATES[k] * g["q5"]
        steps += [I(amps, termination="2.5 V", duration=7 * 3600 * c5 / amps, period=max(1.0, 60 * c5 / amps))]
    done = run(steps, x[0] + 0.15 * (x[-1] - x[0]))
    q = [float(s["Discharge capacity [A.h]"].entries[-1] - s["Discharge capacity [A.h]"].entries[0])
         for s in done if s["Current [A]"].entries[-1] > 1e-6]
    return {k: 100 * z / q[0] for k, z in zip(rates, q[1:])}, dict(r_ext=r_ext, raw=float(raw), q_ref=q[0] / g["q5"])


# ---------------------------------------------------------------- fit on thin electrodes, then one blind test
BOUNDS = {"DFN": np.array([[1.0, -16.0], [5.0, -12.5]]), "SPM": np.array([[1.5, -16.0], [1.5, -12.5]])}  # Bruggeman, log10 D


def _job(a):
    model, g, z, r_ext, rates = a
    try:
        return simulate(model, g, z[0], 10 ** z[1], r_ext, rates)
    except Exception as e:
        return {k: np.nan for k in rates}, dict(error=str(e)[:200])


def fit(model, pool, iters=7):
    """Damped Gauss-Newton on groups 1-9; every group and rate has equal weight. The SPM has no electrolyte, so only D is free."""
    G = load_groups(range(1, 10))
    y = np.array([[g["ret"][k] for k in FIT_RATES] for g in G]).ravel()
    lo, hi = BOUNDS[model]
    free = np.where(hi > lo)[0]
    z, damp, step, log = np.array([2.0 if model == "DFN" else 1.5, -14.0]), 1.0, np.array([0.1, 0.03]), []

    def batch(points):
        r = list(pool.map(_job, [(model, g, p, None, FIT_RATES) for p in points for g in G]))
        v = np.array([[a[0][k] for k in FIT_RATES] for a in r]).reshape(len(points), -1)
        return v, r[: len(G)]

    best = None
    for _ in range(iters):
        v, r = batch([z] + [z + step * np.eye(2)[i] for i in free])
        sse = float(np.sum((v[0] - y) ** 2))
        log.append([*z.tolist(), sse])
        if best is None or sse < best[0]:
            J = np.stack([(v[1 + j] - v[0]) / step[i] for j, i in enumerate(free)], 1)
            gain = (best[0] - sse) / best[0] if best else 1.0
            best, damp = (sse, z.copy(), v[0], r, J), damp * 0.2
            if gain < 1e-3:
                break
        else:
            damp *= 10
        J, e = best[4], y - best[2]
        H = J.T @ J
        dz = np.linalg.solve(H + damp * np.diag(np.diag(H) + 1e-9), J.T @ e)
        z = best[1].copy()
        z[free] = np.clip(z[free] + dz, lo[free], hi[free])
    sse, z, v, r, J = best
    s2 = sse / (len(y) - len(free))
    return dict(model=model, bruggeman=float(z[0]), log10_D=float(z[1]), rmse=float(np.sqrt(sse / len(y))),
                sd=np.sqrt(np.diag(np.linalg.pinv(J.T @ J)) * s2).tolist(), log=log,
                r_ext=[float(a[1]["r_ext"]) for a in r], r_raw=[float(a[1]["raw"]) for a in r],
                pred=v.reshape(len(G), -1).tolist(), meas=y.reshape(len(G), -1).tolist())


def blind_test(fits, pool):
    """Predict groups 10-18 with everything frozen, then open the measured values and score. Loading contrast = high - low.

    'DFN upper' is a diagnostic declared before unblinding: the strongest electrolyte limit the thin data still allow.
    """
    low, high = load_groups(range(1, 10)), load_groups(range(10, 19))
    runs = {m: (m, f["bruggeman"], f["log10_D"], f["r_ext"]) for m, f in fits.items()}
    runs["DFN upper"] = ("DFN", B_UPPER, *runs["DFN"][2:])
    jobs = [(m, g, (b, d), r, k) for m, b, d, R in runs.values() for G in (low, high) for g, r in zip(G, R) for k in (FIT_RATES, ("10C",))]
    res = [a[0] for a in pool.map(_job, jobs)]
    v = np.array([[(x | y)[k] for k in RATES] for x, y in zip(res[::2], res[1::2])]).reshape(len(runs), 2, 9, -1)
    pred = dict(zip(runs, v[:, 1] - v[:, 0]))
    high = load_groups(range(10, 19), unblind=True)
    meas = np.array([[h["ret"][k] - g["ret"][k] for k in RATES] for g, h in zip(low, high)])
    return dict(rates=list(RATES), measured=meas.tolist(), predicted={m: p.tolist() for m, p in pred.items()}, **score(meas, pred))


def score(meas, pred):
    k = [list(RATES).index(r) for r in GATE_RATES]
    M, mae = meas[:, k], {m: np.abs(p[:, k] - meas[:, k]) for m, p in pred.items()}
    zero, dfn, spm = np.abs(M).mean(), mae["DFN"].mean(), mae["SPM"].mean()
    big = np.abs(M) > GATE["min_contrast"]
    checks = {"contrast large enough": bool((np.abs(M).mean(0) > GATE["min_contrast"]).any()),
              "DFN error <= 5 points at 2C and 5C": bool((mae["DFN"].mean(0) <= GATE["mae_points"]).all()),
              "DFN beats zero effect by 30%": bool(dfn <= GATE["vs_zero"] * zero),
              "right direction": bool((np.sign(pred["DFN"][:, k]) == np.sign(M))[big].all()),
              "DFN beats SPM by 20% and 1 point": bool(dfn <= GATE["vs_spm_ratio"] * spm and spm - dfn >= GATE["vs_spm_points"])}
    return dict(mean_abs_contrast=np.abs(M).mean(0).tolist(), mae={m: v.mean(0).tolist() for m, v in mae.items()},
                pooled=dict(zero=float(zero), DFN=float(dfn), SPM=float(spm)), checks=checks, passed=all(checks.values()))
