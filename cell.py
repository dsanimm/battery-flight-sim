"""Molicel P45B cell: published circuit model (ECM), DFN reference, axial heat network, data replay.

Sign convention inside this project: discharge current and power are POSITIVE.
(The published data use negative for discharge; loaders flip it.)
"""
from __future__ import annotations

import hashlib
import io
import urllib.request
import warnings
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).parent / "data"
SOURCES = {  # file: (url, md5) - Zenodo files CC BY 4.0
    "p45b_ecm.csv": (
        "https://zenodo.org/api/records/19052626/files/Molicel_INR-21700-P45B_ECM.csv/content",
        "2b670bf683b99e59124f4b2454f17a75"),
    "p45b_data.zip": (
        "https://zenodo.org/api/records/19052626/files/molicel_p45b_data.zip/content",
        "0bd40f92dfabcea679900696cc2c0077"),
    "p45b_module.zip": (
        "https://zenodo.org/api/records/18405243/files/1s4p%20Battery%20Module%20Measurement.zip/content",
        "dea7c0e8c7146f517d71979ac546249d"),
    "nmc622_loading.zip": (  # CC0; inner zip matches the sha256 published by Mendeley for 10.17632/wwhm2frfmy.1
        "https://cellatlas.warwick.ac.uk/files/cathode_calendering_nmc622/cathode_calendering_nmc622.zip",
        "1425adc3d83fec378c19307969ba5fd0"),
}
CAPACITY_AH = 4.5
MASS_KG = 0.070
V_MIN = 2.5
KELVIN = 273.15


def fetch():
    """Download the public datasets, refusing any file whose checksum differs."""
    DATA.mkdir(exist_ok=True)
    for name, (url, md5) in SOURCES.items():
        path = DATA / name
        if not path.exists():
            with urllib.request.urlopen(url, timeout=120) as r:
                path.write_bytes(r.read())
        got = hashlib.md5(path.read_bytes()).hexdigest()
        if got != md5:
            raise RuntimeError(f"{name}: md5 {got} != {md5}")
        print(f"ok {name} {path.stat().st_size/1e6:.1f} MB")


# ---------------------------------------------------------------- measured data
def load_cell_test(name):
    """name such as '040degC_eVTOL'. Returns dict of arrays, discharge positive."""
    with zipfile.ZipFile(DATA / "p45b_data.zip") as z:
        d = np.genfromtxt(io.BytesIO(z.read(f"MOLICEL_P45B_{name}.csv")), names=True, delimiter=",")
    t = d["t_s"]
    k = np.concatenate([[True], np.diff(t) > 1e-6])
    out = {"t": t[k], "I": -d["I_exp_A"][k], "V": d["V_exp_V"][k], "T": d["T_exp_degC"][k]}
    if "V_sim_V" in d.dtype.names:
        out |= {"V_pub": d["V_sim_V"][k], "I_pub": -d["I_sim_A"][k], "Ocv_pub": d["E_OCV_V"][k],
                "Q_pub": d["Q_sim_W"][k], "soc_pub": d["SOC_sim"][k]}
    return out


def load_module_run(run):
    """Active-discharge part of one 1s4p module run. Temperatures in degC.

    cells has shape (time, 4 cells, 3 heights) ordered top, middle, bottom (bottom sits on the plate).
    """
    with zipfile.ZipFile(DATA / "p45b_module.zip") as z:
        n = next(x for x in z.namelist() if x.endswith(f"ID_{run:02d}.csv"))
        a = np.loadtxt(io.BytesIO(z.read(n)), skiprows=2, delimiter=",")
    k = np.where(a[:, 1] < -10)[0]
    a = a[k[0] - 1:k[-1] + 1]  # one rest sample first: gives the initial temperatures
    return {"t": a[:, 0] - a[0, 0], "I": -a[:, 1] / 4, "V": a[:, 2], "soc": a[:, 3] / 100, "flow": a[:, 4],
            "Tamb": a[:, 5] - KELVIN, "Tin": a[:, 6] - KELVIN, "plate": a[:, 8:18] - KELVIN,
            "cells": a[:, 18:].reshape(-1, 4, 3) - KELVIN}


# ---------------------------------------------------------------- circuit model
class ECM:
    """Two-RC circuit with SOC x temperature lookup. Vectorised over any batch shape."""

    COLS = ["E_OCV_ch_V", "E_OCV_dch_V", "R_R0_Ohm", "R_R1_Ohm", "C_C1_F", "R_R2_Ohm", "C_C2_F", "gamma", "dUdT"]

    def __init__(self, r_scale=1.0, q_scale=1.0):
        d = np.genfromtxt(DATA / "p45b_ecm.csv", names=True, delimiter=",")
        self.T = np.unique(d["T_degC"])
        self.soc = np.unique(d["SOC"])
        # each temperature covers its own SOC range; hold end values flat outside it
        self.tab = np.empty((len(self.T), len(self.soc), len(self.COLS)))
        for j, T in enumerate(self.T):
            k = np.where(d["T_degC"] == T)[0]
            k = k[np.argsort(d["SOC"][k])]
            for i, c in enumerate(self.COLS):
                self.tab[j, :, i] = np.interp(self.soc, d["SOC"][k], d[c][k])
        self.r_scale, self.q_ah = r_scale, CAPACITY_AH * np.asarray(q_scale, float)

    def params(self, soc, T):
        soc, T = np.broadcast_arrays(np.asarray(soc, float), np.asarray(T, float))
        s, T = np.clip(soc, self.soc[0], self.soc[-1]), np.clip(T, self.T[0], self.T[-1])
        i = np.clip(np.searchsorted(self.soc, s, "right") - 1, 0, len(self.soc) - 2)
        j = np.clip(np.searchsorted(self.T, T, "right") - 1, 0, len(self.T) - 2)
        a = ((s - self.soc[i]) / (self.soc[i + 1] - self.soc[i]))[..., None]
        b = ((T - self.T[j]) / (self.T[j + 1] - self.T[j]))[..., None]
        p = ((1 - b) * ((1 - a) * self.tab[j, i] + a * self.tab[j, i + 1])
             + b * ((1 - a) * self.tab[j + 1, i] + a * self.tab[j + 1, i + 1]))
        return np.moveaxis(p, -1, 0)

    def start(self, shape=(), soc=1.0):
        z = np.zeros(shape)
        return {"soc": z + soc, "u1": z.copy(), "u2": z.copy(), "h": z - 1.0}  # h=-1: discharge branch

    def step(self, x, dt, T, I=None, P=None, r_ext=0.0):
        """Outputs at the current instant, then advance x by dt. NaN current = power not deliverable.

        r_ext is wiring resistance per cell; V is measured after it and its heat is not put in the cell.
        """
        ch, dch, r0, r1, c1, r2, c2, gam, dudt = self.params(x["soc"], T)
        r0, r1, r2 = r0 * self.r_scale, r1 * self.r_scale, r2 * self.r_scale
        c1, c2 = c1 / self.r_scale, c2 / self.r_scale
        ocv = 0.5 * (ch + dch) + 0.5 * x["h"] * (ch - dch)
        e = ocv - x["u1"] - x["u2"]
        if I is None:  # V*I = P with V = e - I*r0; the smaller root is the physical one
            disc = e * e - 4 * (r0 + r_ext) * P
            with np.errstate(invalid="ignore"):
                I = np.where(disc >= 0, (e - np.sqrt(disc)) / (2 * (r0 + r_ext)), np.nan)
        V = e - I * (r0 + r_ext)
        q_irr = I * (0.5 * (ch + dch) - (e - I * r0))  # same definition as the published Q_sim_W
        q = q_irr - I * (np.asarray(T) + KELVIN) * dudt
        a1, a2 = np.exp(-dt / (r1 * c1)), np.exp(-dt / (r2 * c2))
        x["u1"] = x["u1"] * a1 + I * r1 * (1 - a1)
        x["u2"] = x["u2"] * a2 + I * r2 * (1 - a2)
        ah = np.exp(-np.abs(gam * I) * dt / (3600 * self.q_ah))
        x["h"] = x["h"] * ah - np.sign(I) * (1 - ah)
        x["soc"] = x["soc"] - I * dt / (3600 * self.q_ah)
        return {"I": I, "V": V, "ocv": ocv, "q": q, "q_irr": q_irr}

    def replay(self, t, T, I=None, P=None):
        x, out = self.start(), {k: np.empty(len(t)) for k in ("I", "V", "ocv", "q", "q_irr", "soc")}
        T = np.broadcast_to(T, t.shape)
        for k in range(len(t)):
            out["soc"][k] = x["soc"]
            dt = t[k + 1] - t[k] if k + 1 < len(t) else 0.0
            o = self.step(x, dt, T[k], **({"I": I[k]} if P is None else {"P": P[k]}))
            for n, v in o.items():
                out[n][k] = v
        return out


# ---------------------------------------------------------------- DFN reference
DFN_OPTIONS = {"particle phases": ("2", "1"), "contact resistance": "true",
               "open-circuit potential": (("single", "one-state hysteresis"), "single")}


def dfn_replay(t, T_degC, I=None, P=None, mesh=1.0):
    """Isothermal DFN driven by a measured current or power trace."""
    import pybamm
    warnings.filterwarnings("ignore")
    pybamm.set_logging_level("ERROR")
    y = I if P is None else P
    tol = 0.15
    keep, last = np.zeros(len(t), bool), 0
    keep[[0, -1]] = True
    for i in range(1, len(t) - 1):
        if abs(y[i] - y[last]) > tol or t[i] - t[last] > 2 or abs(y[i + 1] - y[i]) > 0.5:
            keep[i], last = True, i
    pv = pybamm.ParameterValues("MolicelP45B_AboutEnergy2026")
    drive = pybamm.Interpolant(t[keep], y[keep], pybamm.t)
    opt = dict(DFN_OPTIONS)
    if P is None:
        pv.update({"Current function [A]": drive})
    else:
        opt["operating mode"] = "power"
        pv.update({"Power function [W]": drive})
    pv.update({"Ambient temperature [K]": T_degC + KELVIN, "Initial temperature [K]": T_degC + KELVIN,
               "Lower voltage cut-off [V]": 1.5})
    model = pybamm.lithium_ion.DFN(opt)
    sim = pybamm.Simulation(model, parameter_values=pv,
                            var_pts={k: int(v * mesh) for k, v in model.default_var_pts.items()},
                            solver=pybamm.IDAKLUSolver(options={"dt_init": 1e-6}))
    sol = sim.solve(np.unique([0.0, t[1], t[2], t[-1]]), initial_soc=1.0)
    k = t <= sol.t[-1]
    return {"V": sol["Terminal voltage [V]"](t[k]), "I": sol["Current [A]"](t[k]), "frac": sol.t[-1] / t[-1],
            "ce_min": float(sol["Electrolyte concentration [mol.m-3]"].entries.min())}


# ---------------------------------------------------------------- heat network
class Heat:
    """Three axial nodes per cell on a liquid-cooled plate.

    theta: C_cell J/K, G_ax W/K, G_base W/K (cell to plate), G_amb W/K per node, UA W/K at 1 L/min,
    flow exponent, C_plate J/K, R_joint ohm (extra resistance at the top of the worst cell).
    """
    NAMES = ["C_cell", "G_ax", "G_base", "G_amb", "UA1", "n_flow", "C_plate", "R_joint"]
    X0 = np.array([66.0, 0.4, 0.5, 0.01, 10.0, 0.4, 300.0, 5e-4])
    LO = np.array([45.0, 0.02, 0.02, 0.0, 0.5, 0.0, 20.0, 0.0])
    HI = np.array([90.0, 5.0, 20.0, 0.3, 300.0, 1.0, 5000.0, 2e-2])

    def __init__(self, theta):
        self.th = dict(zip(self.NAMES, theta))

    def g_cool(self, flow):
        mcp = max(flow, 1e-3) / 60 * 4180
        return mcp * (1 - np.exp(-self.th["UA1"] * flow ** self.th["n_flow"] / mcp))

    def matrices(self, flow, dt):
        """Exact step for x=[4 cells x 3 nodes, plate], u=[q of 4 cells, joint heat, Tin, Tamb]."""
        from scipy.linalg import expm
        th, n = self.th, 13
        A, B = np.zeros((n, n)), np.zeros((n, 7))
        c = th["C_cell"] / 3
        for i in range(4):
            for j in range(3):
                k = 3 * i + j
                A[k, k] -= th["G_amb"] / c
                B[k, 6] += th["G_amb"] / c
                B[k, i] += 1 / 3 / c
                if j < 2:
                    A[k, k] -= th["G_ax"] / c
                    A[k, k + 1] += th["G_ax"] / c
                    A[k + 1, k + 1] -= th["G_ax"] / c
                    A[k + 1, k] += th["G_ax"] / c
            b = 3 * i + 2
            A[b, b] -= th["G_base"] / c
            A[b, 12] += th["G_base"] / c
            A[12, b] += th["G_base"] / th["C_plate"]
            A[12, 12] -= th["G_base"] / th["C_plate"]
        B[0, 4] = 1 / c
        g = self.g_cool(flow)
        A[12, 12] -= g / th["C_plate"]
        B[12, 5] = g / th["C_plate"]
        M = np.zeros((n + 7, n + 7))
        M[:n, :n], M[:n, n:] = A, B
        E = expm(M * dt)
        return E[:n, :n], E[:n, n:]

    def module(self, run, ecm=None, q=None):
        """Predict one module run. With q given the heat is prescribed (used for fitting);
        otherwise heat comes from the circuit model at the predicted temperatures (coupled test)."""
        t, I = run["t"], run["I"]
        dt = float(np.median(np.diff(t)))
        Ad, Bd = self.matrices(float(np.median(run["flow"])), dt)
        x = np.concatenate([run["cells"][0].ravel(), [run["plate"][0].mean()]])
        X, V, st = np.empty((len(t), 13)), np.full(len(t), np.nan), ecm.start((4,)) if ecm else None
        for k in range(len(t)):
            X[k] = x
            if q is None:
                o = ecm.step(st, dt, x[:12].reshape(4, 3).mean(1), I=np.full(4, I[k]))
                qk, V[k] = o["q"], o["V"].mean()
            else:
                qk = np.full(4, q[k])
            u = np.concatenate([qk, [I[k] ** 2 * self.th["R_joint"], run["Tin"][k], run["Tamb"][k]]])
            x = Ad @ x + Bd @ u
        return {"cells": X[:, :12].reshape(-1, 4, 3), "plate": X[:, 12], "V": V}


TRAIN_RUNS = (1, 2, 11, 12, 14, 15)           # <=80 A, flow 0.5 and 1.5 L/min
HOLDOUT_RUNS = (13, 16, 17, 18, 19, 20, 21, 22)  # all 120 A, all 0.1 L/min, a repeat, 5 degC coolant


def fit_heat(runs=TRAIN_RUNS):
    from scipy.optimize import least_squares
    ecm, data = ECM(), []
    for r in runs:
        d = load_module_run(r)
        data.append((d, ecm.replay(d["t"], d["cells"].mean((1, 2)), I=d["I"])["q"]))

    def resid(z):
        h = Heat(z * Heat.X0)
        out = []
        for d, q in data:
            m, w = h.module(d, q=q), 1 / np.sqrt(len(d["t"]))
            out += [w * (m["cells"] - d["cells"]).ravel(), w * 2 * (m["plate"] - d["plate"].mean(1))]
        return np.concatenate(out)

    s = least_squares(resid, np.ones(8), bounds=(Heat.LO / Heat.X0, Heat.HI / Heat.X0), x_scale=1.0)
    return s.x * Heat.X0


@lru_cache
def fitted_heat():
    import json
    d = json.loads((Path(__file__).parent / "results" / "heat_fit.json").read_text())
    return Heat([d["theta"][n] for n in Heat.NAMES])


# ---------------------------------------------------------------- metrics
def voltage_metrics(t, V, Vm, I, Im):
    """Time-weighted errors. Landing = lowest voltage in the last 35% of the trace."""
    n = len(V)
    t, Vm, Im = t[:n], Vm[:n], Im[:n]
    late = t > 0.65 * t[-1]
    return {"rmse_mV": 1e3 * np.sqrt(np.trapezoid((V - Vm) ** 2, t) / np.ptp(t)),
            "vmin_err_mV": 1e3 * (V[late].min() - Vm[late].min()),
            "energy_err_pct": 100 * (np.trapezoid(V * I, t) / np.trapezoid(Vm * Im, t) - 1)}
