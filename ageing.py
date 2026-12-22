"""Measured wear: capacity left against resistance growth, from 22 cells flown to end of life (CMU eVTOL dataset, CC BY 4.0).

Cells are Sony-Murata VTC6 (18650, 3 Ah): the closest open flight-duty data, NOT our cells. Capacity is the C/5 test about every
50 missions. Resistance is taken from the 15 A takeoff hover of the missions right after each test, 10 s after
the load comes on: later than that a worn cell warms itself, and the flight model already accounts for temperature.
"""
from __future__ import annotations

import hashlib
import urllib.request
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from cell import DATA, ECM

DIR = DATA / "ageing"
URL = "https://ndownloader.figshare.com/files/"  # record 14226830 at kilthub.cmu.edu
FILES = {  # cell: (file id, md5, what was changed from the baseline flight)
    "01": ("26855147", "5b0ac8963f1d161d4b74c731f8d8640a", "baseline"),
    "02": ("26855078", "1e52367cbe1d1c97834ebc406446eb91", "long cruise"),
    "05": ("26855114", "e656158721e03b68c24c12d167930a29", "10% less power"),
    "06": ("26855138", "48fe5eed2cb98e3e44852efb8dd6538a", "C/2 charge"),
    "07": ("26855069", "7ba1092696df05426bee98a40ca5fe22", "charge to 4.0 V"),
    "09": ("26855105", "34a2ddb60ea304aecd48b090e3728a58", "20 degC"),
    "10": ("26855099", "3878134738ac2321474d1e79fbec21f9", "30 degC"),
    "11": ("26855117", "b8c40f60bfcf49e901f598b22fec9ad1", "20% less power"),
    "12": ("26855090", "0e83559d8060526c1c79deb8bb81850a", "short cruise"),
    "13": ("26855252", "cf15d329ddbe429ef55256ccb85549e4", "short cruise"),
    "15": ("26855075", "c0401fbec3e626f0565d86b9630daefd", "long cruise"),
    "16": ("26855126", "b49c28bd6355af9f27a3a59076bebcf5", "1.5C charge"),
    "17": ("26855144", "30419d4152fd0a1cd00f4725cbdcfc49", "baseline"),
    "20": ("26855120", "4f8f2155724b2485dcc9b26bf9e1018a", "1.5C charge"),
    "22": ("26855072", "be391caaf8a06af7e9b4fab0a3d92654", "long cruise"),
    "23": ("26855066", "d5f0f9aebb672bec8a59ce517b5da854", "charge to 4.1 V"),
    "24": ("26855129", "d1205279db4359f7f034148fbdf2fd8e", "C/2 charge"),
    "25": ("26855102", "ef187dc740443fee6875d8f33246406b", "20 degC"),
    "26": ("26855258", "7cc437a0c3f49d603c2561c870a8644c", "short cruise"),
    "27": ("26855141", "8512c658d755d456d7c65c68d4f10f49", "baseline"),
    "28": ("26855111", "b5f709421414add938c4124ef975bc76", "10% less power"),
    "30": ("26855096", "5d48dc40b509bf197b45cc0c3d2a9eeb", "35 degC"),
}
KEYS = ("missions", "q_ah", "r10", "r20", "r75", "r_land", "soc_land", "t_land", "t0", "t75", "r_small", "m_takeoff", "m_land", "miss_mV", "soc_end")
MISSIONS = 5  # missions after each capacity test whose median resistance is used


def _fetch_one(k):
    fid, md5, _ = FILES[k]
    p = DIR / f"VAH{k}.csv"
    if not p.exists():
        with urllib.request.urlopen(URL + fid, timeout=120) as r:
            p.write_bytes(r.read())
    if hashlib.md5(p.read_bytes()).hexdigest() != md5:
        raise RuntimeError(f"{p.name}: checksum differs")


def fetch():
    """1.5 GB, so kept apart from `run.py fetch`."""
    DIR.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(_fetch_one, FILES))
    print("ok", len(FILES), "ageing histories")


def _runs(on):
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return e[::2], e[1::2]


R_GRID = np.geomspace(1.2, 7, 30)  # multiples of the P45B's resistance tried; a 3 Ah VTC6 starts near 2


def multipliers(t, I, V, T, i, l, q, ocv):
    """Replay one flight in the P45B circuit model with this cell's NEW open-circuit curve and its present capacity q, and find the
    resistance multiple that best reproduces the measured hover voltage at takeoff and at landing. This is how pack.py wears a cell."""
    e = l + int(np.searchsorted(t[l:l + 200], t[l] + 104))
    e = min(e, l + int(np.argmax(np.r_[I[l:e + 1] < 7, True])) - 1)  # a failed landing stops early
    t, I, V, T, l = t[i:e + 1], I[i:e + 1].copy(), V[i:e + 1], T[i:e + 1], l - i
    I[0], I[l] = I[1], I[l + 1]  # the logger caught the current while it was still rising
    m = ECM(R_GRID)
    m.q_ah = q
    m.tab[:, :, :2] = np.interp(m.soc, *ocv)[None, :, None]
    x, v = m.start(R_GRID.shape), np.empty((len(t), len(R_GRID)))
    for k in range(len(t)):
        v[k] = m.step(x, t[k + 1] - t[k] if k + 1 < len(t) else 0.0, T[k], I=I[k])["V"]
    out = []
    for w in ((t - t[0] > 5) & (t - t[0] < 74), np.arange(len(t)) > l):
        fine = np.linspace(0, len(R_GRID) - 1.001, 1500)
        best = fine[np.argmin(((_col(v[w], fine) - V[w][:, None]) ** 2).mean(0))]
        out.append(float(np.interp(best, np.arange(len(R_GRID)), R_GRID)))
        low = _col(v[w], best).min() - V[w].min()
    return (*out, 1000 * low)


def _col(v, z):
    k = np.minimum(np.asarray(z).astype(int), v.shape[1] - 2)
    return v[:, k] + (z - k) * (v[:, k + 1] - v[:, k])


def history(t, V, I, T):
    """One row per capacity test. I in A, discharge positive. Returns dict of arrays."""
    # C/5 discharge in three parts, with 30 s rests after 20% and 60% of nominal charge
    parts = [(a, b) for a, b in zip(*_runs((I > 0.45) & (I < 0.75))) if t[b - 1] - t[a] > 1800]
    tests, k = [], 0
    while k + 2 < len(parts):
        (a1, b1), (a2, b2), (a3, b3) = parts[k:k + 3]
        if t[a2] - t[b1 - 1] < 120 and t[a3] - t[b2 - 1] < 120 and V[b3 - 1] < 2.51:
            tests.append(parts[k:k + 3])
            k += 3
        else:
            k += 1
    # takeoff = 75 s and landing = 105 s well above cruise current. The first sample of each is the instant the load comes on.
    a, b = _runs(I > 7.0)
    n = np.diff(np.r_[t[a], np.inf])
    fly = []
    for j in range(len(a) - 1):
        if a[j] > 3 and 70 < t[b[j] - 1] - t[a[j]] < 80 and np.abs(I[a[j] - 3:a[j] - 1]).max() < 0.05 and V[a[j] - 2] > 3.9:
            fly.append((a[j], b[j], a[j + 1] if n[j] < 1300 and t[b[j + 1] - 1] - t[a[j + 1]] > 25 else -1))
    fly = np.array(fly)
    ah = lambda i, j: float(np.sum(0.5 * (I[i:j - 1] + I[i + 1:j]) * np.diff(t[i:j])) / 3600)
    out = {n: [] for n in KEYS}
    for p in tests:
        after = fly[fly[:, 0] > p[2][1]][:MISSIONS]
        if len(after) < MISSIONS:  # the cell failed before flying again
            continue
        q = sum(ah(i, j) for i, j in p)
        i, j = p[0]
        q5 = np.r_[0, np.cumsum(0.5 * (I[i:j - 1] + I[i + 1:j]) * np.diff(t[i:j])) / 3600]
        k = (q5 > 0.1) & (q5 < 0.5)
        slope = np.polyfit(q5[k], V[i:j][k], 1)[0]  # V per Ah near full
        if not out["q_ah"]:  # open-circuit curve of the new cell: its C/5 voltage plus the small drop at 0.6 A
            w = np.concatenate([np.arange(i + 5, j) for i, j in p])
            used = np.cumsum(np.r_[0, np.where(np.diff(t[w]) < 5, I[w][1:] * np.diff(t[w]), 0)]) / 3600
            ocv = (1 - used / used[-1])[::-1][::20], (V[w] + 0.61 * 0.03)[::-1][::20]
        r = []
        for i, j, l in after:
            at = lambda i, dt: i + int(np.searchsorted(t[i:i + 200], t[i] + dt - 0.5))
            row = [(V[i - 1] + slope * ah(i, m + 1) - V[m]) / I[m] for m in (at(i, 10), at(i, 20), at(i, 75))]  # less the drop due to charge removed
            if l > 0:  # landing: step from cruise to hover current
                m = at(l, 10)
                row += [(V[l - 1] - V[m]) / (I[m] - I[l - 1]), 1 - ah(i, l) / q, T[l]]
                fit = (*multipliers(t, I, V, T, i, l, q, ocv), 1 - ah(i, at(l, 104) + 1) / q)
            else:
                row, fit = row + [np.nan] * 3, [np.nan] * 4
            r.append(row + [T[i], T[at(i, 75)], *fit])
        e = p[1][1]  # relaxation 30 s after the 0.6 A discharge: the dataset's own "impedance"
        m = e + int(np.searchsorted(t[e:], t[e - 1] + 29))
        for key, x in zip(KEYS, (int((fly[:, 0] < p[0][0]).sum()), q, *np.nanmedian(r, 0)[:8], (V[m] - V[e - 1]) / I[e - 1],
                              *np.nanmedian(r, 0)[8:])):
            out[key].append(x)
    out = {n: np.array(x) for n, x in out.items()} | dict(flown=len(fly))
    # The flights that ended each life fall between capacity tests, so the medians above never see them. Vmin 2.5 = voltage cutoff.
    last = []
    for i, j, l in fly[-60:]:
        if l > 0:
            e = l + int(np.argmax(np.r_[I[l:l + 200] < 7, True]))
            last.append((multipliers(t, I, V, T, i, l, out["q_ah"][-1], ocv)[1] / out["m_land"][0], float(V[l:e].min()), float(T[l:e].max())))
    out["last"] = np.array(last)
    return out


def load(k):
    d = np.loadtxt(DIR / f"VAH{k}.csv", delimiter=",", skiprows=1, usecols=(0, 1, 2, 7)).T
    return history(d[0], d[1], -d[2] / 1000, d[3])


def at_capacity(h, q, name="r10"):
    """Resistance multiple and missions flown when capacity first reaches the fraction q; NaN if the cell failed before."""
    f = h["q_ah"] / h["q_ah"][0]
    k = np.flatnonzero(f <= q)
    if not len(k):
        return np.nan, np.nan
    k = k[0]
    w = (f[k - 1] - q) / (f[k - 1] - f[k])
    y = h[name] / h[name][0]
    return float(y[k - 1] + w * (y[k] - y[k - 1])), float(h["missions"][k - 1] + w * (h["missions"][k] - h["missions"][k - 1]))


def all_cells():
    with ProcessPoolExecutor(8) as ex:
        return dict(zip(FILES, ex.map(load, FILES)))
