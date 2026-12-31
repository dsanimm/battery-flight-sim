"""Open multicopter drag, overlap and trim study. Run with the project interpreter.

Exploratory engineering screens. Keep H as the reference. Treat replacement
blades and the two MAD AM40 tables as separate sensitivity cases.
Use the existing H power model and an explicit family of hover hypotheses.
The wake integral models mean induced power, not the aerodynamic or dynamic
feasibility of operating interleaved rotors near a pilot.
"""

from __future__ import annotations

import hashlib
import json
import itertools
from dataclasses import replace
from functools import lru_cache

import am40_study as am
import mission as m

import power_study as ps
import numpy as np
from scipy.optimize import brentq, linprog, minimize

H = ps.H0
N, AUX = ps.N, am.AUX
D = ps.D["D"]
RING = m._geometry(ps.D)[1]
DISC = np.pi * D**2 / 4
GAP = 0.25
AREA = DISC * N
MASS = ps.D["gross"]
REFERENCE = am.control("reference_both")
BASE = am.metrics(REFERENCE, REFERENCE)
CAP = BASE["bus_W"] * 0.83
ENERGY_CAP = BASE["normal_kWh"] * 0.83
# Positions are indexed lower, upper, lower, upper going round the aircraft.
TIER = np.arange(N) % 2
PAIRS = np.triu_indices(N, 1)
ALTERNATING = "+-+-+-+-"
MIXED = "++-+--+-"
COUNTER = "+-+--+-+"
DUTY = np.array([ps.SPEED, am.MILD])
OUT = ps.OUT / "aero_results.json"


def positions(phi, heading=0.0, gap=GAP, rise=0.0):
    """Centres in rotor diameters. Phase rotates upper tier about the pilot,
    heading rotates both tiers relative to the freestream, rise tilts the hub
    height distribution without tilting individual rotors.
    """
    phi, heading, gap, rise = [a[..., None] for a in np.broadcast_arrays(phi, heading, gap, rise)]
    angle = np.radians(np.arange(N) // 2 * 90 + TIER * phi + heading)
    return np.stack(
        [
            RING / D * np.cos(angle),
            RING / D * np.sin(angle),
            gap * TIER + rise * (1 - np.cos(angle) / np.max(np.cos(angle), axis=-1, keepdims=True)) / 2,
        ],
        -1,
    )


def fraction(d, r=1.0):
    """Fraction of a circular source footprint (radius r in blade radii)
    intercepted by a receiver disc of unit radius. d in diameters.
    """
    x = np.maximum(1e-14, 2 * np.asarray(d))
    z = np.clip((x * x + r * r - 1) / (2 * x * r), -1, 1)
    w = np.clip((x * x + 1 - r * r) / (2 * x), -1, 1)
    overlap = (
        r * r * np.arccos(z)
        + np.arccos(w)
        - 0.5 * np.sqrt(np.maximum(0, ((1 + r) ** 2 - x * x) * (x * x - (1 - r) ** 2)))
    )
    return np.where(x <= 1 - r, 1.0, np.where(x >= 1 + r, 0.0, overlap / (np.pi * r * r)))


def coverage(phi, r=1.0):
    # No same-tier overlap, so a triple intersection has zero area.
    d = 2 * RING / D * np.sin(np.radians(np.abs(np.asarray(phi)[..., None] + np.arange(4) * 90)) / 2)
    return np.sum(fraction(d, r), axis=-1)


def interaction(phi, method="area", k=1.28):
    """All hypotheses recover the original coaxial induced factor at zero phase.
    None is an empirical law for this 8-rotor airframe.
    """
    if method == "union":
        # Optimistic: preserve figure of merit based on projected union.
        return k / np.sqrt(2 - coverage(phi))
    if method == "contracted":
        return 1 + (k - 1) * coverage(phi, 1 / np.sqrt(2))
    if method == "area":
        return 1 + (k - 1) * coverage(phi)
    raise ValueError(method)


@lru_cache(None)
def quadrature(n):
    # Both endpoints of each section have zero Jacobian. A v^4 mapping
    # resolves the steep gradient just off a tip as well as the on-tip limit.
    t, w = np.polynomial.legendre.leggauss(n)
    t = 0.5 * (t + 1)
    den = t**4 + (1 - t) ** 4
    return t**4 / den, 2 * w * t**3 * (1 - t) ** 3 / den**2


def influence(y, z, n=32):
    """Project elliptical wake integral. Split where the projected tip
    crosses the receiving span. An unsplit midpoint rule there can create
    a spurious optimum when a rotor grazes a wake edge.
    """
    y, z = np.broadcast_arrays(np.abs(y)[..., None], np.abs(z)[..., None])
    cross = np.arccos(np.clip(1 - 2 * y, -1, 1))
    u, w = quadrature(n)
    value = 0.0
    for off, length in ((0.0, cross), (np.pi, cross - np.pi)):
        t = off + u * length
        Z = y + 0.5 * np.cos(t) + 1j * (z + 1e-12)
        vel = np.real(1 - Z / (np.sqrt(Z - 0.5) * np.sqrt(Z + 0.5)))
        value += abs(length[..., 0]) * ((np.sin(t) ** 2 * vel) @ w)
    return value * (2 / np.pi)


def far_field(points, slopes, n=32, interpolate=False):
    """Batched version of mission._wake_at at the needed slopes. Use reciprocal
    rotor pairs once. Interpolation matches the project's 601-point grid.
    """
    xyz = np.atleast_3d(points) if np.ndim(points) == 3 else np.asarray(points)[None]
    s = np.broadcast_to(np.asarray(slopes, float), (len(xyz), np.shape(slopes)[-1]))
    if interpolate:
        f = np.clip(s, 0, 1.5) * 400
        low = np.minimum(599, np.floor(f))
        s = np.concatenate([low, low + 1], 1) / 400
    theta = (np.arange(n) + 0.5) * np.pi / n
    u = 0.5 * np.cos(theta)
    w = np.sin(theta) ** 2
    w /= w.sum()
    out = np.empty(s.shape)
    count = xyz.shape[1]
    i, j = PAIRS if count == N else np.triu_indices(count, 1)
    for start in range(0, len(xyz), 32):
        sel = slice(start, start + 32)
        dx, dy, dz = np.moveaxis(xyz[sel, i] - xyz[sel, j], -1, 0)
        height = np.abs(dz[:, None, :] - dx[:, None, :] * s[sel, :, None])
        if not interpolate:
            out[sel] = 1 + 2 * influence(dy[:, None, :], height, n).sum(-1) / count
            continue
        z = dy[:, None, :, None] + u + 1j * (height[..., None] + 1e-9)
        induced = np.real(1 - z / (np.sqrt(z - 0.5) * np.sqrt(z + 0.5)))
        out[sel] = 1 + 2 * (induced @ w).sum(-1) / count
    if interpolate:
        a, b = np.split(out, 2, axis=1)
        return a + (b - a) * (f - low)
    return out


def mad_array(x, p, y, arm, failed=None, rho=ps.HOT, v=ps.SPEED, contract=False, n=48):
    """Reuse AM40 stand physics. At ideal peak-first trim, the opposite
    rotor in the failed tier unloads and six carry 4/3. This exact solution
    keeps net moments zero for COUNTER, even when the tier torque slopes differ.
    """
    ids = np.arange(N)
    if failed is not None:
        ids = ids[(ids != failed) & (ids != (failed + 4) % N)]
    xyz = positions(np.atleast_1d(p), np.atleast_1d(y))[:, ids].copy()
    xyz[:, :, :2] *= arm / RING * D / am.D
    xyz[:, :, 2] = TIER[ids] * x.gap_m / am.D
    sign = np.array([1 if s == "+" else -1 for s in COUNTER])[ids]
    np.testing.assert_allclose(xyz[:, :, :2].sum(axis=1), 0.0, atol=1.0e-9)
    assert sign.sum() == 0
    d = np.linalg.norm(xyz[:, :, None, :2] - xyz[:, None, :, :2], axis=-1)
    paired = TIER[ids, None] != TIER[ids]
    covered = (fraction(d, 1 / np.sqrt(2) if contract else 1.0) * paired).sum(-1)
    near = (1 + 0.28 * covered[..., None]) ** 2

    def far(slope):
        z = far_field(xyz, slope[:, 1:], n=n)
        return np.column_stack([np.ones(len(z)), z])[:, None, :]

    w = np.full((len(ids), 1), N / len(ids))
    return am.response(x, rho, v, ids, w, near, far)["total_W"]


def mad_relative(results):
    """The same AM40 kit on the old H frame, compared table by table.
    A second denominator only. Do not change the common H gate.
    """
    comparison = {}
    for template in (355, 400):
        original = am.evaluate(am.Case(table=template, download=H.download, drag=H.cda))
        case = results[f"extended_{template}_centered"]
        comparison[str(template)] = dict(baseline=am.metrics(original, original), centered=am.metrics(case, original))
    return comparison


def mad_sweep():
    """Select by the three intact caps, then compute all eight failures for each
    selected geometry. A failure of any intact cap rejects that point outright.
    """
    p, y = np.meshgrid(np.arange(0.0, 45.1, 1.25), np.arange(-45.0, 45.0, 1.25), indexing="ij")
    p, y = p.flatten(), y.flatten()
    out = {}
    for ring, arm in [("retained", RING), ("extended", (5 - am.D) / 2)]:
        for template in (355, 400):
            x = am.Case(table=template, download=0.01, drag=0.4)
            hot = mad_array(x, p, y, arm)
            cut = 100 * (1 - (hot + AUX) / BASE["bus_W"][:3])
            j = np.argmax(cut.min(1))
            # The grid ranks intact power only. Evaluate the centered geometry on both maps.
            for label, ph, angle in [("best_intact", p[j], y[j]), ("centered", P0, -P0 / 2)]:
                a = mad_array(x, ph, angle, arm, n=96)[0]
                b = mad_array(x, ph, angle, arm, rho=ps.COOL, v=am.MILD, n=96)[0]
                f = np.vstack([mad_array(x, ph, angle, arm, i, v=[0.0, 30.0], n=96) for i in range(N)])
                r = dict(hot_W=a, mild_W=b, fault_W=f.max(0))
                out[f"{ring}_{template}_{label}"] = dict(
                    params=dict(
                        phi=ph,
                        yaw=angle,
                        cd=x.drag,
                        d=x.download,
                        arm_m=arm,
                        span_m=2 * arm + am.D,
                        gap_m=x.gap_m,
                        template=template,
                        signs=COUNTER,
                    ),
                    mass_proxy=am.aircraft(replace(x, layout="stagger" if ring == "extended" else "coax"))[
                        "installed_kg"
                    ],
                    grid=grid_summary(p, y, cut),
                    **r,
                    **am.metrics(r, REFERENCE),
                    outage_W=f,
                )
    return out


def geometry_budget(phi, gap=GAP, rise=0.0, peak=1.5):
    """Do not award a mass credit for tighter spacing or simpler joints.
    H has no measured spare mass for a fork. Use its bending model for extra
    vertical structure and peak load, separately report the unresolved fork.
    """
    hw = installed()
    extra = (max(gap - GAP, 0.0) + abs(rise)) * D / 2
    boom = hw["boom"] * peak / m.THRUST_MARGIN + m.BOOM_KG_NM[1] * MASS * m.G * peak * extra
    separated = 2 * RING * np.sin(np.radians(phi) / 2)
    return dict(
        diameter_m=2 * RING + D,
        central_clear_radius_m=RING - D / 2,
        same_tier_edge_m=np.sqrt(2) * RING - D,
        closest_cross_hub_plan_m=separated,
        gap_m=gap * D,
        projected_union_m2=DISC * 4 * (2 - coverage(phi)),
        covered_fraction=coverage(phi),
        contracted_fraction=coverage(phi, 1 / np.sqrt(2)),
        fork_half_width_m=separated / 2,
        boom_kg=boom,
        # A second structure sensitivity. The original four radial
        # trunks now end at the pair bisectors, with half-load branches.
        right_angle_fork_extra_kg=hw["boom"] * (np.cos(np.radians(phi / 2)) + np.sin(np.radians(phi / 2)) - 1),
        margin_before_new_joints_kg=hw["margin_kg"] - (boom - hw["boom"]),
    )


def budget_power(hi, trim):
    hw = installed()
    peak = max(m.THRUST_MARGIN, 1.1 * trim["peak"])
    omega = hi["omega"][0, 0]
    demand = hi["shaft"][0, 0] / N / omega * peak
    return dict(
        peak_factor=peak,
        proxy_peak_torque_Nm=demand,
        proxy_peak_W=demand * omega * np.sqrt(peak),
        torque_budget_Nm=hw["motor"] * m.TORQUE_NM_KG[1],
        esc_budget_W=hw["esc"] * m.ESC_W_KG[1],
    )


def solve(phi, yaw, cd=0.48, d=0.02, *, signs=COUNTER, n=64, **opts):
    """Back-translate a concept to the same five loads. Independently solve
    all eight ideal static trims. Direction-sensitive loads remain unverified.
    """
    hi, lo = rows(phi, yaw, cd, d, n=n, **opts)
    trim = allocation(phi, signs)
    b, e, c = margin(hi, lo, trim["induced"], trim["heat"])
    drive = budget_power(hi, trim)
    info = geometry_budget(phi, opts.get("gap", GAP), opts.get("rise", 0.0), drive["peak_factor"])
    r = dict(hot_W=hi["bus"][0], mild_W=lo["bus"][0], fault_W=b[0, 3:] - AUX)
    return dict(
        params=dict(phi=phi, yaw=yaw, cd=cd, d=d, signs=signs, n=n, **opts),
        geometry=info,
        drive=drive,
        trim={k: v for k, v in trim.items() if k != "failures"},
        hot_components_W=dict(zip(["induced", "profile", "parasite"], hi["parts"][0])),
        hot_copper_W=hi["cu"][0],
        hot_iron_W=hi["fe"][0],
        hot_wake=hi["wake"][0],
        **r,
        **am.metrics(r, REFERENCE),
    )


def battery_trials(results, dense):
    """Use the existing hot/worn six-case simulation. Check selected maxima
    on a finer grid and separately replay the exact requested mission.
    """
    proto = ps.run.rows_for([ps.D], 1, ps.NAMES)
    runs = [(name, "primary", am.battery_row(r, proto)) for name, r in results.items()]
    score = ps.score_rows(runs, 1.25, 5.0)
    for name, tag, row in runs:
        r = results[name]
        result = score[name][tag]
        r["battery"] = result
        if name in dense:
            r["refined"] = am.refine(row, result["planned_s"])
            r["at_25min"] = ps.bat.check_25min(row, ps.NAMES, ps.HOLD, dt=0.625, planned_s=1500.0)
            r["late_pack_loss_25min"] = ps.late_trace(row, 1500, dt=0.3125)
            r["pass_battery_grid_25min"] = all(v["failed"] == 0 for v in r["at_25min"].values())


def airloads(points, cd, download, rho, v, skew=1.5, n=32, interpolate=False):
    v = np.asarray(v)[None, :]
    w = (1 + np.asarray(download).reshape(-1, 1)) * MASS * m.G
    drag = 0.5 * rho * v**2 * np.asarray(cd).reshape(-1, 1)
    vh2 = w / (2 * rho * AREA)
    vi = am.inflow(vh2, v)
    slope = skew * vi / np.maximum(1.0, v) + drag / w
    blend = v**2 / (v**2 + vi**2)
    far = far_field(points, slope[:, 1:], n=n, interpolate=interpolate)
    return blend, np.column_stack([np.ones(len(far)), far])


@lru_cache(None)
def installed():
    return ps.hardware(H)


def loads(
    cd,
    download,
    k,
    rho,
    v,
    flow,
    *,
    split=0.0,
    override=None,
    profile=0.010,
    induced=1.15,
    extra=1.10,
    constant_ct=False,
):
    """Project H direct-drive equations for a batch of fixed installations.
    An optional hover saving applies to intact hover only.
    """
    cd, download, k, split = [np.atleast_1d(u).reshape(-1, 1) for u in (cd, download, k, split)]
    flat, far = flow
    wake = (1 - flat) * k**2 + flat * far
    if override is not None:
        wake = np.broadcast_to(override, wake.shape)
    cd, download, split = [np.broadcast_to(a, (len(wake), 1)) for a in (cd, download, split)]
    hw = installed()
    scale = np.sqrt(ps.COOL / rho)
    if constant_ct:
        scale = scale * np.sqrt((1 + download) / (1 + H.download))
    x = replace(
        H,
        tip=H.tip * np.asarray(scale).T,
        download=download.T,
        cda=cd.T,
        wake=wake.T,
        profile=np.asarray(profile),
        induced=np.asarray(induced),
        extra=extra,
    )
    shaft_parts, slow, _ = ps.aero(x, rho, np.asarray(v)[:, None])
    shaft = shaft_parts.sum(0).T
    omega = hw["omega"] * scale * slow.T
    cu = N * x.copper * hw["motor"] ** (-5 / 3) * (shaft / N / omega) ** 2
    fe = np.broadcast_to(N * x.iron * hw["motor"] * omega, shaft.shape)
    base = shaft + cu + fe
    bus = base.copy()
    bus[:, 0] *= 1.0 - split[:, 0]
    return dict(
        bus=bus,
        raw=base,
        shaft=shaft,
        cu=cu,
        fe=fe,
        omega=np.broadcast_to(omega, shaft.shape),
        wake=wake,
        parts=np.moveaxis(shaft_parts, -1, 0),
    )


def margin(hi, lo, fail=None, heat=None):
    # Same convention as power_study.fixed_installation for the five comparisons.
    hw = installed()
    f = hw["fail"] if fail is None else fail
    h = hw["heat"] if heat is None else heat
    factor = 1 + ((f - 1) * lo["shaft"][:, 0] + (h - 1) * lo["cu"][:, 0]) / lo["raw"][:, 0]
    emergency = hi["raw"][:, [0, 2]] * factor[:, None]
    bus = np.column_stack([hi["bus"], emergency]) + AUX
    normal = (hi["bus"] @ ps.LOADS + AUX * (am.TARGET_S + ps.HOLD)) / 3.6e6
    return bus, normal, 100 * (1 - bus / BASE["bus_W"])


def rows(
    phi,
    yaw,
    cd=0.48,
    d=0.02,
    method="area",
    k=None,
    split=0.0,
    gap=GAP,
    rise=0.0,
    skew=1.5,
    n=32,
    interpolate=False,
    **options,
):
    phi, yaw, cd, d, gap, rise = np.broadcast_arrays(*[np.atleast_1d(a) for a in (phi, yaw, cd, d, gap, rise)])
    point = positions(phi, yaw, gap, rise)
    k = interaction(phi, method) if k is None else np.broadcast_to(k, phi.shape)
    return [
        loads(
            cd,
            d,
            k,
            rho,
            v,
            airloads(point, cd, d, rho, v, skew=skew, n=n, interpolate=interpolate),
            split=split,
            **options,
        )
        for rho, v in zip((ps.HOT, ps.COOL), DUTY)
    ]


@lru_cache(None)
def allocation(phi, signs=COUNTER, mismatch=0.0, solve_power=True):
    """Eight static failures. A positive mismatch means upper-tier yaw
    torque per unit thrust rises and lower-tier torque falls by this fraction.
    Same peak-first LP and secondary induced-power minimum as mission.motor_out.
    """
    p = positions(phi)
    signs = np.array([1.0 if s == "+" else -1.0 for s in signs])
    a = np.vstack([np.ones(N), p[:, :2].T, signs * (1 + mismatch * (2 * TIER - 1))])
    target = np.array([N, 0.0, 0.0, 0.0])
    records = []
    for dead in range(N):
        lp = linprog(
            np.r_[np.zeros(N), 1.0],
            A_ub=np.c_[np.eye(N), -np.ones(N)],
            b_ub=np.zeros(N),
            A_eq=np.c_[a, np.zeros(4)],
            b_eq=target,
            bounds=[(0, 0) if i == dead else (0, None) for i in range(N)] + [(0, None)],
            method="highs",
        )
        if not lp.success:
            raise RuntimeError((phi, signs, dead, lp.message))
        # HiGHS can return a tiny negative value at an active zero bound.
        assert lp.x[:-1].min() > -1.0e-8
        w = np.maximum(lp.x[:-1], 0.0)
        if solve_power:
            r = minimize(
                lambda x: np.sum(x**1.5),
                w,
                jac=lambda x: 1.5 * np.sqrt(x),
                bounds=[(0, 0) if i == dead else (0, lp.fun * 1.0005) for i in range(N)],
                method="SLSQP",
                constraints={"type": "eq", "fun": lambda x: a @ x - target, "jac": lambda x: a},
                options={"ftol": 1e-10, "maxiter": 300},
            )
            if not r.success:
                raise RuntimeError((phi, signs, dead, r.message))
            w = r.x
        residual = np.max(np.abs(a @ w - target))
        assert residual < 1.0e-7 and w[dead] == 0.0
        records.append(
            dict(
                dead=dead,
                weights=w,
                peak_lp=lp.fun,
                peak=w.max(),
                residual=residual,
                induced=np.mean(w**1.5),
                heat=np.mean(w**2),
            )
        )
    return dict(
        failures=records, **{k: max(r[k] for r in records) for k in ("peak_lp", "peak", "residual", "induced", "heat")}
    )


def spin_sweep(phi):
    """Fix sign 0 positive, leaving 35 balanced patterns up to a global reversal."""
    out = {}
    for subset in itertools.combinations(range(1, N), 3):
        s = "".join("+" if i == 0 or i in subset else "-" for i in range(N))
        out[s] = allocation(phi, s, solve_power=False)["peak_lp"]
    return out


# Define the grid on a fixed aircraft. The sign of heading is paired with
# the sign of phase. Reflecting *both* gives its mirror image.
P0, Y0 = 22.5, -20.0
BLADE = dict(profile=0.008, induced=1.08)
FRAME = dict(cd=0.4, d=0.01)
SPECS = dict(phi=P0, yaw=Y0, **BLADE, **FRAME)
CENTER = SPECS | dict(yaw=-P0 / 2)
LABELS = am.PHASES + ["duty_energy"]


def grid_summary(p, y, cut):
    """Six columns: five total-bus reductions and the normal energy reduction."""
    floor = cut.min(axis=-1)
    winner = np.argmax(floor)
    return dict(
        phi=p[winner],
        yaw=y[winner],
        cut_pct=cut[winner],
        floor_pct=floor[winner],
        binding=LABELS[int(np.argmin(cut[winner]))],
        passing=int(sum(floor >= 17)),
        points=len(floor),
    )


def sweep():
    p, y = np.meshgrid(np.arange(0.0, 45.1, 2.5), np.arange(-45.0, 45.0, 2.5), indexing="ij")
    sh = p.shape
    p = p.flatten()
    y = y.flatten()
    archive = dict(phase_deg=p, heading_deg=y, labels=LABELS)
    a = [allocation(angle) for angle in np.unique(p)]
    f, h = [np.repeat([x[key] for x in a], sh[1]) for key in ("induced", "heat")]
    points = positions(p, y)
    # Same airloads can drive all proposed blade and hover hypotheses.
    report = {}
    for name, cd, d in [
        ("original", 0.6, 0.05),
        ("cleanup", 0.48, 0.02),
        ("stretch", 0.4, 0.01),
        ("partial", 0.4, 0.02),
    ]:
        for skew in [1.5, 1.35, 1.65]:
            flow = [airloads(points, cd, d, rho, v, skew, n=48) for rho, v in zip((ps.HOT, ps.COOL), DUTY)]
            for method in ["area", "contracted"]:
                k = interaction(p, method)
                for blade, prof, ind in [
                    ("stock", 0.010, 1.15),
                    ("profile", 0.008, 1.15),
                    ("mid", 0.008, 1.10),
                    ("low", 0.008, 1.08),
                ]:
                    scenario = name + "_" + blade
                    hi, lo = [
                        loads(cd, d, k, rho, v, b, profile=prof, induced=ind)
                        for rho, v, b in zip((ps.HOT, ps.COOL), DUTY, flow)
                    ]
                    bus, e, c = margin(hi, lo, f, h)
                    cut = np.column_stack([c, 100 * (1 - e / BASE["normal_kWh"])])
                    archive[f"{scenario}_{method}_{skew}"] = cut
                    r = report.setdefault(scenario, {})
                    if skew == 1.5 and method == "area":
                        r["nominal"] = grid_summary(p, y, cut)
                        r["best_by_angle"] = [grid_summary(p[p == z], y[p == z], cut[p == z]) for z in np.unique(p)]
                        r["worst"] = cut.copy()
                    r["worst"] = np.minimum(r["worst"], cut)
    for r in report.values():
        worst = r.pop("worst").reshape(*sh, -1)
        for bound in [0, 5, 10]:
            j = int(bound / 2.5)
            worst_y = np.minimum.reduce([np.roll(worst, i, axis=1) for i in range(-j, j + 1)])
            r[f"screen_{bound}deg"] = grid_summary(p, y, worst_y.reshape(len(p), -1))
    filename = ps.OUT / "aero_grid.npz"
    np.savez_compressed(filename, **archive)
    return dict(
        results=report,
        file=filename.name,
        sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),
        combinations=(len(archive) - 3) * len(p),
        shape=sh,
    )


def variants():
    """Extra height pays the same local beam and frontal-area rules as H.
    Savings for the uncharged and charged versions are both retained.
    """
    p, y = np.meshgrid(np.arange(0.0, 45.1, 2.5), np.arange(-45.0, 45.0, 2.5), indexing="ij")
    p, y = p.flatten(), y.flatten()
    table = []
    for g, rise in [
        (0.15, 0.0),
        (0.20, 0.0),
        (0.225, 0.0),
        (0.25, 0.0),
        (0.30, 0.0),
        (0.4, 0.0),
        (0.5, 0.0),
        (0.75, 0.0),
        (0.25, 0.1),
        (0.25, 0.2),
    ]:
        penalty = m.RAISED_DRAG * D * (2 * max(g - GAP, 0.0) + abs(rise))
        row = dict(
            gap_D=g, rise_D=rise, extra_cd=penalty, margin_kg=geometry_budget(0, g, rise)["margin_before_new_joints_kg"]
        )
        for tag, cd in [("fixed_drag", 0.4), ("charged", 0.4 + penalty)]:
            if tag == "charged" and penalty == 0.0:
                row[tag] = row["fixed_drag"]
                continue
            hot = loads(
                cd,
                0.01,
                interaction(p),
                ps.HOT,
                ps.SPEED,
                airloads(positions(p, y, g, rise), cd, 0.01, ps.HOT, ps.SPEED, n=48),
            )
            cut = 100 * (1 - (hot["bus"] + AUX) / BASE["bus_W"][:3])
            row[tag] = grid_summary(p, y, cut)
        table.append(row)
    return table


def selected():
    # Values altered in an ablation replace only that mechanism. The same
    # airframe mass, accessories, and 10% forward allowance remain throughout.
    return {
        "H": solve(0, 0, 0.6, 0.05, signs=ALTERNATING, n=200, interpolate=True),
        "CdA_only": solve(0, 0, 0.4, 0.05),
        "CdA_zero": solve(0, 0, 0.0, 0.05),
        "download_only": solve(0, 0, 0.6, 0.01),
        "ordinary": solve(0, 0),
        "ordinary_split": solve(0, 0, split=0.05),
        "ordinary_offset": solve(17.5, -15),
        "ordinary_45": solve(45, 10),
        "ordinary_45_union": solve(45, 10, method="union"),
        "stretch_body": solve(0, 0, **FRAME),
        "stretch_offset": solve(17.5, -15, **FRAME),
        "body_offset_22": solve(P0, Y0, **FRAME),
        "body_only_22": solve(0, Y0, **FRAME),
        "offset_only_22": solve(P0, Y0, 0.6, 0.05),
        "heading_only": solve(0, Y0, 0.6, 0.05),
        "clean_no_interaction": solve(0, 0, override=np.ones(3)),
        "low_profile": solve(P0, Y0, **FRAME, profile=0.008),
        "mild_blade": solve(20, -17.5, **FRAME, profile=0.008, induced=1.10),
        "mild_contracted": solve(20, -17.5, **FRAME, profile=0.008, induced=1.10, method="contracted"),
        "blade_only": solve(0, 0, 0.60, 0.05, **BLADE),
        "blade_aligned": solve(0, 0, **FRAME, **BLADE),
        "blade_heading": solve(0, Y0, **FRAME, **BLADE),
        "blade_offset": solve(**SPECS),
        "blade_contracted": solve(**SPECS, method="contracted"),
        "no_hover_relief": solve(**SPECS, k=1.28),
        "offset_45_blade": solve(45, 10, **FRAME, **BLADE),
        "blade_at_2pct": solve(**(SPECS | dict(d=0.02))),
        "blade_at_048": solve(**(SPECS | dict(cd=0.48))),
        "blade_ct": solve(**SPECS, constant_ct=True),
        "blade_conservative": solve(**SPECS, method="contracted", extra=1.13),
        "centered": solve(**CENTER),
        "centered_ctr": solve(**CENTER, method="contracted"),
        "centered_original": solve(P0, -P0 / 2, 0.6, 0.05),
        "centered_stock": solve(P0, -P0 / 2, **FRAME),
        "centered_profile": solve(P0, -P0 / 2, **FRAME, profile=0.008),
        "centered_2pct": solve(**(CENTER | dict(d=0.02)), method="contracted"),
        "centered_048": solve(**(CENTER | dict(cd=0.48)), method="contracted"),
        "centered_extra": solve(**CENTER, method="contracted", extra=1.13),
        "centered_no_relief": solve(**CENTER, k=1.28),
        "centered_small_gap": solve(**CENTER, gap=0.20),
        "aligned_forward": solve(0, -P0 / 2, **FRAME, **BLADE),
        "aligned_stagger_body": solve(0, -P0 / 2, **FRAME),
        "aligned_original": solve(0, -P0 / 2, 0.6, 0.05),
    }


def required_wake(cd, d, **blade):
    """Back out per-phase break-even factors separately. Keep allowance and
    RPM model fixed. Values are targets on effective loading, not velocity.
    """

    def residual(w, j):
        hi, lo = rows(0.0, 0.0, cd, d, override=np.full(3, w), **blade)
        power = margin(hi, lo)[0][0]
        return power[j] - CAP[j]

    v = [brentq(residual, 0.2, 3.0, args=(j,)) for j in range(3)]
    return dict(
        cd=cd,
        d=d,
        **blade,
        hover_k=np.sqrt(v[0]),
        wake_factors=v,
        solo_bus_W=margin(*rows(0.0, 0.0, cd, d, override=np.ones(3), **blade))[0][0],
    )


def design_limits(spec=CENTER):
    """One change at a time around a specified point. Do not combine limits."""
    limits = []
    for method in ["area", "contracted"]:

        def residual(x, key):
            r = solve(**(spec | dict(method=method) | {key: x}))
            return max(np.max(r["bus_W"] / CAP), r["normal_kWh"] / ENERGY_CAP) - 1

        limits.append(
            dict(
                method=method,
                **{
                    k: brentq(residual, l, u, args=(k,))
                    for k, l, u in [
                        ("cd", 0.4, 0.7),
                        ("d", 0.01, 0.05),
                        ("profile", 0.008, 0.010),
                        ("induced", 1.08, 1.16),
                        ("extra", 1.10, 1.22),
                        ("k", 1.10, 1.35),
                    ]
                },
            )
        )
    area = [
        dict(
            d_target=d,
            downforce_removed_N=(H.download - d) * MASS * m.G,
            equiv_far_slipstream_CdA_m2=4 * DISC * (H.download / (1 + H.download) - d / (1 + d)),
        )
        for d in (0.02, 0.01)
    ]
    return dict(
        thresholds=limits,
        download=area,
        boom_proxy_m2=4 * (D / 2) * 0.06,
        stock_wake=[required_wake(cd, d) for cd, d in [(0.0, 0.0), (0.6, 0.05), (0.48, 0.02), (0.4, 0.01)]],
        new_blade_wake=required_wake(**FRAME, **BLADE),
        drag_work_saved_per_0p1_W=0.05 * ps.HOT * np.array(ps.SPEED) ** 3,
    )


def mad_diagnostic():
    """Use the two measured AM40 templates unchanged, including their
    isolated forward RPM model. Unity interaction is a reference only.
    """
    out = {}
    for table in (355, 400):

        def alone(cd, d):
            x = am.Case(table=table, download=d, drag=cd, no_wake=True)
            return am.metrics(am.evaluate(x), REFERENCE)

        def diff(cd, d):
            return alone(cd, d)["bus_W"][1] - CAP[1]

        out[str(table)] = dict(
            original=alone(0.60, 0.05),
            cleanup=alone(0.48, 0.02),
            stretch=alone(0.4, 0.01),
            max_cd_at_0_download=brentq(diff, 0.0, 0.4, args=(0.0,)),
            max_cd_at_1pct_download=brentq(diff, 0.0, 0.4, args=(0.01,)),
        )
    return out


def sensitivity():
    """Instrument fixed geometries without changing them as the wind moves.
    The grid spans a full 90-degree symmetry interval. Wide-band performance
    uses the bisector as the fixed forward axis, still at 19 and 30 m/s.
    """
    angles = np.arange(-45.0, 45.0, 0.25)
    y, sk = np.meshgrid(angles, np.linspace(1.20, 1.80, 25))
    sh = y.shape
    y, sk = y.ravel(), sk.ravel()
    record = []
    trim = allocation(P0)
    flow = [
        airloads(positions(P0, y), FRAME["cd"], FRAME["d"], rho, v, sk[:, None], n=64)
        for rho, v in zip((ps.HOT, ps.COOL), DUTY)
    ]
    floors = []
    for method in ("area", "contracted"):
        hi, lo = [
            loads(FRAME["cd"], FRAME["d"], interaction(P0, method), rho, v, b, **BLADE)
            for rho, v, b in zip((ps.HOT, ps.COOL), DUTY, flow)
        ]
        b, e, c = margin(hi, lo, trim["induced"], trim["heat"])
        floors.append(np.minimum(c.min(1), 100 * (1 - e / BASE["normal_kWh"])).reshape(sh))
        for center, width, sk_range in [
            (Y0, 5, 0.15),
            (Y0, 10, 0.15),
            (-P0 / 2, 15, 0.15),
            (-P0 / 2, 15, 0.30),
            (-P0 / 2, 45, 0.15),
        ]:
            distance = np.abs((y - center + 45) % 90 - 45)
            mask = (distance <= width) & (np.abs(sk - 1.5) <= sk_range + 1.0e-10)
            ix = np.where(mask)[0]
            worst = ix[np.argmax(b[mask], axis=0)]
            record.append(
                dict(
                    method=method,
                    yaw=center,
                    width=width,
                    skew_range=sk_range,
                    points=len(ix),
                    floor_pct=c[mask].min(),
                    max_bus_W=b[mask].max(0),
                    max_energy_kWh=e[mask].max(),
                    binding=am.PHASES[np.argmin(c[mask].min(0))],
                    worst_yaw=y[worst],
                    worst_skew=sk[worst],
                    peak_mild_W=lo["bus"][mask].max(0),
                )
            )
    bound = np.minimum(*floors)[6:19].min(axis=0)
    good = angles[bound >= 17.0]
    return dict(
        records=record,
        yaw_deg=angles,
        floor_pct=bound,
        acceptable_segments=[(v[0], v[-1]) for v in np.split(good, np.flatnonzero(np.diff(good) > 0.3) + 1) if len(v)],
    )


def envelope(stress, width, skew_range):
    """Allow a different worst setting for every phase. Deliberately more
    demanding than completing the whole flight with a single disturbance.
    """
    rr = [r for r in stress if r["width"] == width and r["skew_range"] == skew_range]
    power = np.max([r["max_bus_W"] for r in rr], axis=0)
    r = dict(hot_W=power[:3] - AUX, mild_W=np.max([a["peak_mild_W"] for a in rr], axis=0), fault_W=power[3:] - AUX)
    return dict(params=dict(width=width, skew_range=skew_range), **r, **am.metrics(r, REFERENCE))


def verification():
    """Recover H before applying a new quadrature. Check the previously
    spurious 37.5-degree peak and the designs used in the decision.
    """
    h = margin(*rows(0, 0, 0.6, 0.05, interpolate=True, n=200))[0][0]
    np.testing.assert_allclose(h, BASE["bus_W"], rtol=0, atol=1.0e-6)
    out = {}
    for tag, options in dict(
        H=dict(phi=0.0, yaw=0.0, cd=0.6, d=0.05),
        grazing=dict(phi=37.5, yaw=-27.5, **FRAME),
        offset=dict(phi=17.5, yaw=-15.0, **FRAME),
        blade=SPECS,
    ).items():
        r = {str(n): margin(*rows(**options, n=n))[0][0] for n in [24, 32, 48, 64, 96, 128]}
        r["midpoint_100"] = margin(*rows(**options, n=100, interpolate=True))[0][0]
        r["midpoint_200"] = margin(*rows(**options, n=200, interpolate=True))[0][0]
        r["error_64_vs_128_W"] = np.max(np.abs(r["64"] - r["128"]))
        assert r["error_64_vs_128_W"] < 0.025
        out[tag] = r
    return out


def angular_limit():
    """For eight azimuths on the same circle, the eight adjacent angular
    gaps average pi/4. Lens fraction is convex and decreasing in distance.
    Chord distance is concave on the angular interval, so Jensen applies.
    Same-tier lenses vanish and additional cross-tier lenses are nonnegative.
    At equal spacing only adjacent disks intersect. Bound only the area model.
    """
    best = 2 * fraction(2 * RING / D * np.sin(np.pi / 8))
    np.testing.assert_allclose(best, coverage(45.0), atol=1e-12)
    k = 1 + (H.coax - 1) * best
    cases = []
    for d in (0.0, 0.01, 0.02):
        limit = required_wake(0.4, d)["hover_k"]
        c = (limit - 1) / (H.coax - 1)
        radius = brentq(lambda r: 2 * fraction(2 * r / D * np.sin(np.pi / 8)) - c, RING, 2 * RING)
        h = solve(45.0, 0.0, 0.4, d)
        cases.append(
            dict(
                download=d,
                min_hover_W=h["bus_W"][0],
                max_hover_cut_pct=h["reduction_pct"][0],
                permitted_k=limit,
                max_coverage=c,
                diameter_for_hover_m=2 * radius + D,
                max_penalty_per_overlap=(limit - 1) / best,
            )
        )
    return dict(min_coverage=best, min_k=k, cases=cases)


def probes():
    """Outputs for sizing non-flight tests. Compare like thrust, speeds and
    drive losses. Margins here are local to one specified physical design.
    """
    lift = (1 + FRAME["d"]) * MASS * m.G / N
    ideal = lift * np.sqrt(lift / (2 * DISC * ps.HOT))
    single = {}
    for tag, blade in [("original", {}), ("redesign", BLADE)]:
        hi = rows(P0, -P0 / 2, **FRAME, **blade, override=np.ones(3))[0]
        shaft = hi["shaft"][0, 0] / N
        single[tag] = dict(
            lift_N=lift,
            ideal_W=ideal,
            shaft_W=shaft,
            dc_W=hi["bus"][0, 0] / N,
            FM=ideal / shaft,
            rpm=hi["omega"][0, 0] * 30 / np.pi,
        )
    ys = np.arange(-26.25, 3.76, 0.25)
    y, sk = np.meshgrid(ys, np.linspace(1.35, 1.65, 13))
    y, sk = y.ravel(), sk.ravel()
    point = positions(P0, y)
    exposures = {}
    for tag, params in dict(
        base={},
        download=dict(d=0.015),
        side_area=dict(edge=0.04),
        blade_drag=dict(profile=0.00825),
        induced=dict(induced=1.09),
        forward=dict(extra=1.11),
        simultaneous=dict(cd=0.42, d=0.015, profile=0.00825),
    ).items():
        obj = FRAME | BLADE | dict(extra=1.10, edge=0.0) | params
        cd = obj["cd"] + obj["edge"] * (np.sin(np.radians(y + P0 / 2)) / np.sin(np.pi / 12)) ** 2
        d = obj["d"]
        flow = airloads(point, cd, d, ps.HOT, ps.SPEED, sk[:, None], n=64)
        hot = loads(
            cd,
            d,
            interaction(P0, "contracted"),
            ps.HOT,
            ps.SPEED,
            flow,
            profile=obj["profile"],
            induced=obj["induced"],
            extra=obj["extra"],
        )
        peak = hot["bus"].max(0) + AUX
        i = np.argmax(hot["bus"][:, 1])
        exposures[tag] = dict(
            params=obj,
            max_healthy_W=peak,
            min_healthy_pct=100 * (1 - np.max(peak / BASE["bus_W"][:3])),
            loiter_yaw=y[i],
            loiter_skew=sk[i],
        )
    return dict(isolated=single, exposures=exposures)


def paired_changes():
    """When a modeling nuisance affects both aircraft, repeat the relative
    comparison. The absolute electrical requirements never change.
    """
    out = []
    for sk in (1.35, 1.5, 1.65):
        for extra in (1.1, 1.13):
            base = solve(0, 0, 0.6, 0.05, skew=sk, extra=extra, signs=ALTERNATING)
            case = solve(**CENTER, method="contracted", skew=sk, extra=extra)
            out.append(
                dict(
                    skew=sk,
                    forward=extra,
                    base_W=base["bus_W"],
                    new_W=case["bus_W"],
                    paired_pct=100 * (1 - case["bus_W"] / base["bus_W"]),
                    paired_energy_pct=100 * (1 - case["normal_kWh"] / base["normal_kWh"]),
                    fixed_min_pct=case["strict_pct"],
                )
            )
    return out


POLARS = ps.OUT / "aero_polars.json"


@lru_cache(None)
def sections(foil, state):
    """Experimental section polars. Exclude SD2030 spot checks of 1-2
    points, not full sweeps. Retain run IDs and actual Reynolds numbers.
    """
    curves = json.loads(POLARS.read_text(encoding="utf8"))["airfoils"][foil][state]
    return [(run["Re"], np.array(run["points"]).T) for run in curves if len(run["points"]) > 2]


def polar_at(curves, re, alpha):
    """Linear interpolation in measured angle and Re, tagging every
    extrapolation for rejection before a result can be used.
    """
    reynolds = np.array([r for r, _ in curves])
    q = np.clip(np.searchsorted(reynolds, re), 1, len(curves) - 1)
    w = np.clip((re - reynolds[q - 1]) / (reynolds[q] - reynolds[q - 1]), 0, 1)
    inside = (re >= reynolds[0]) & (re <= reynolds[-1])
    cl, cd = np.zeros_like(alpha), np.zeros_like(alpha)
    for i, (_, (angle, lift, drag)) in enumerate(curves):
        share = (q == i) * w + (q - 1 == i) * (1 - w)
        cl += share * np.interp(alpha, angle, lift)
        cd += share * np.interp(alpha, angle, drag)
        inside &= (share == 0) | ((alpha >= angle[0]) & (alpha <= angle[lift.argmax()]))
    return cl, cd, inside


def blade_station(foil, state, twist, pitch75, rpm_factor=1.0, n=96, hub_loss=True, external=0.0,
                  *, tip=H.tip, loading=H.loading, download=FRAME["d"], taper=0., re_iterations=6):
    """Isolated hovering rotor only, no crossflow, Mach or rotation correction.
    Annular blade element momentum with tangential induction. Optional
    linear taper keeps the active span, blade count and planform area fixed.
    Cl and Cd are interpolated from UIUC tunnel measurements. Work against
    section drag plus axial and swirl kinetic power must equal shaft power.
    """
    rho = ps.HOT
    mu = 1.90e-5  # assumed dynamic viscosity in hot air
    blades = 3
    radius = D / 2
    U = tip * np.sqrt(ps.COOL / rho)
    target = (1 + download) * MASS * m.G / N
    sigma = target / (rho * DISC * U**2) / loading
    chord = sigma * np.pi * radius / blades
    root = 0.25
    dx = (1 - root) / n
    x = root + (np.arange(n) + 0.5) * dx
    shape = 1. + np.atleast_1d(taper)[:, None] * ((1. + root)/2 - x)
    if np.min(shape) <= 0:
        raise ValueError("The chord must be positive at every station")
    local_chord = chord * shape
    theta = np.atleast_1d(pitch75)[:, None] + np.atleast_1d(twist)[:, None] * (0.75 - x)
    speed = U * np.atleast_1d(rpm_factor)[:, None] * x
    curves = sections(foil, state)
    axial_in = np.atleast_1d(external)[:, None]
    re = np.broadcast_to(rho * speed * local_chord / mu, theta.shape)
    # Keep Re fixed within a bisection so its two endpoints solve the same
    # equation. Update it from converged velocities in an outer iteration.
    for _ in range(re_iterations):
        lo = np.zeros_like(theta)
        hi = np.full_like(theta, np.deg2rad(40.0))
        for _ in range(27):
            phi = 0.5 * (lo + hi)
            s, c = np.sin(phi), np.cos(phi)
            F = 2 / np.pi * np.arccos(np.exp(-0.5 * blades * (1 - x) / (x * s)))
            if hub_loss:
                F *= 2 / np.pi * np.arccos(np.exp(-0.5 * blades * (x - root) / (root * s)))
            alpha = theta - np.degrees(phi)
            cl, cd, inside = polar_at(curves, re, alpha)
            normal = cl * c - cd * s
            tangent = cl * s + cd * c
            # v_theta = (W sin(phi) - V_in) Ct/Cn. Tangential momentum
            # gives W from Omega*r, phi and the prescribed upstream speed.
            W = np.clip((speed * normal + axial_in * tangent) / np.maximum(cl, 1.0e-7), 0.2 * speed, 1.1 * speed)
            balance = sigma * shape * normal / (8 * x) - F * s * (s - axial_in / W)
            lo, hi = np.where(balance > 0, phi, lo), np.where(balance > 0, hi, phi)
        # Re is evaluated from the converged relative velocity.
        prev_re, re = re, rho * W * local_chord / mu
        if np.max(np.abs(re / prev_re - 1)) < 1.0e-6:
            break
    re_delta = np.abs(re / prev_re - 1)
    area = 0.5 * rho * W**2 * blades * local_chord * radius * dx
    lift = area * normal
    tangential = area * tangent
    shaft = np.sum(speed * tangential, axis=1)
    profile = np.sum(W * area * cd, axis=1)
    axial = np.sum(W * s * lift, axis=1)
    swirl = np.sum((speed - W * c) * tangential, axis=1)
    thrust = lift.sum(1)
    ideal = thrust * np.sqrt(np.maximum(0, thrust) / (2 * rho * DISC))
    valid = inside & (re_delta < 1.0e-4) & (normal > 0) & (np.abs(balance) < 2.0e-6)
    return dict(
        thrust_N=thrust,
        shaft_W=shaft,
        FM=ideal / shaft,
        profile_W=profile,
        axial_W=axial,
        swirl_W=swirl,
        effective_kappa=(axial + swirl) / np.maximum(ideal, 1.0),
        effective_cd=profile * 8 * loading / (target * U),
        valid=valid.all(1),
        first_invalid_r=np.where(valid, 1., x).min(1),
        last_invalid_r=np.where(valid, 0., x).max(1),
        invalid_force_N=np.where(valid, 0., lift).sum(1),
        invalid_work_W=np.where(valid, 0., speed*tangential).sum(1),
        outside_polar_fraction=1.-inside.mean(1),
        max_re_delta=re_delta.max(1),
        unconverged_re_fraction=(re_delta >= 1.e-4).mean(1),
        min_normal=normal.min(1),
        unmodeled_fraction=1 - valid.mean(1),
        max_residual=np.abs(balance).max(1),
        Re_min=re.min(1),
        Re_max=re.max(1),
        alpha_min=alpha.min(1),
        alpha_max=alpha.max(1),
        chord_m=chord,
        solidity=sigma,
        rpm=np.broadcast_to(rpm_factor, shaft.shape) * U / radius * 30 / np.pi,
    )


def blade_comparison(foil, twist, n=96, hub_loss=True):
    """Select pitch for each twist at fixed reference RPM on clean data.
    Preserve geometry and restore thrust by RPM on tripped data.
    """
    target = (1 + FRAME["d"]) * MASS * m.G / N

    def trim(state, pitch, low, high):
        l, u = np.full(len(twist), low), np.full(len(twist), high)
        for _ in range(25):
            x = (l + u) / 2
            r = blade_station(
                foil, state, twist, x if pitch is None else pitch, 1.0 if pitch is None else x, n, hub_loss
            )
            short = r["thrust_N"] < target
            l, u = np.where(short, x, l), np.where(short, u, x)
        r["valid"] &= np.abs(r["thrust_N"] - target) < 0.02
        np.testing.assert_allclose(r["axial_W"] + r["swirl_W"] + r["profile_W"], r["shaft_W"], atol=0.005, rtol=0.0)
        return x, r

    pitch, clean = trim("clean", None, -2.0, 18.0)
    _, tripped = trim("tripped", pitch, 0.85, 1.15)
    return dict(twist_deg=twist, pitch75_deg=pitch, clean=clean, tripped=tripped)


def rotor_in_crossflow(pitch, twist, foil, n=128, rpm_factor=1.0):
    """Can the clean section support the assumed operating point? Use two
    plausible mean inflows. Integrate measured stations ONLY. Missing samples
    get no inferred drag or lift, so no full-rotor prediction is reported.
    """
    hi = rows(**CENTER, method="contracted", n=96)[0]
    rho = ps.HOT
    weight = (1 + FRAME["d"]) * MASS * m.G
    sigma = (weight / N) / (rho * DISC * (H.tip * np.sqrt(ps.COOL / rho)) ** 2) / H.loading
    chord = sigma * np.pi * (D / 2) / 3
    x = 0.25 + 0.75 * (np.arange(n) + 0.5) / n
    angle = (np.arange(2 * n) + 0.5) * np.pi / n
    psi = np.sin(angle)[:, None]
    records = []
    for j, v in enumerate(ps.SPEED[1:], 1):
        drag = 0.5 * rho * FRAME["cd"] * v**2
        total = np.hypot(weight, drag)
        omega = hi["omega"][0, j] * rpm_factor
        ut = omega * D / 2 * x + v * weight / total * psi
        for which, k in (("isolated", 1.0), ("array", hi["wake"][0, j])):
            wa = am.inflow(total * k / (2 * rho * AREA), v) + v * drag / total
            W = np.hypot(ut, wa)
            phi = np.arctan2(wa, ut)
            alpha = pitch + twist * (0.75 - x) - np.degrees(phi)
            re = rho * W * chord / 1.9e-5
            cl, cd, inside = polar_at(sections(foil, "clean"), re, alpha)
            inside &= ut > 0
            force = 0.5 * rho * 3 * chord * W**2 * D / 2 * 0.75 / n / (2 * n)
            covered_lift = np.sum((force * (cl * np.cos(phi) - cd * np.sin(phi)))[inside])
            known_drag = np.sum((force * W * cd)[inside])
            loss = hi["parts"][0][:, j]

            def residual(profile):
                shaft = loss[0] + loss[2] + profile * H.extra * N
                return (
                    shaft
                    + hi["cu"][0, j] * (shaft / hi["shaft"][0, j] / rpm_factor) ** 2
                    + hi["fe"][0, j] * rpm_factor
                    + AUX
                    - CAP[j]
                )

            allowance = brentq(residual, 0, 3000.0)
            missing = ~inside
            records.append(
                dict(
                    speed=v,
                    inflow=which,
                    rpm=omega * 30 / np.pi,
                    factor=rpm_factor,
                    missing_mean_normal_coefficient=(
                        (total / N - covered_lift) / force[missing].sum() if missing.any() else None
                    ),
                    missing_mean_drag_budget=(
                        (allowance - known_drag) / (force * W)[missing].sum() if missing.any() else None
                    ),
                    re_range=[re.min(), re.max()],
                    alpha_range=[alpha.min(), alpha.max()],
                    covered_fraction=inside.mean(),
                    covered_cubic_weight=(force * W)[inside].sum() / (force * W).sum(),
                    covered_thrust_N=covered_lift,
                    needed_thrust_N=total / N,
                    covered_drag_W=known_drag,
                    allowed_drag_W_per_rotor=allowance,
                    assumed_drag_W_per_rotor=loss[1] / (H.extra * N),
                )
            )
    return records


def loaded_blade(foil, pitch, twist, state, n=384):
    """Axial inflow sensitivity, not a coupled rotor wake solution. Set
    V_in so an ideal disc would see k times the isolated induced velocity.
    Re-trim RPM for the same fixed geometry and thrust. No further k debit.
    """
    target = (1.0 + FRAME["d"]) * MASS * m.G / N
    k = np.array([1.0, interaction(P0), interaction(P0, "contracted")])
    external = (k - 1 / k) * np.sqrt(target / (2 * DISC * ps.HOT))
    low, high = np.full(3, 0.9), np.full(3, 1.2)
    for _ in range(24):
        rate = 0.5 * (low + high)
        r = blade_station(foil, state, np.full(3, twist), np.full(3, pitch), rate, n=n, external=external)
        short = r["thrust_N"] < target
        low, high = np.where(short, rate, low), np.where(short, high, rate)
    omega = r["rpm"] * np.pi / 30
    shaft = r["shaft_W"]
    motor = installed()["motor"]
    bus = N * (shaft + H.copper * motor ** (-5 / 3) * (shaft / omega) ** 2 + H.iron * motor * omega) + AUX
    np.testing.assert_allclose(r["thrust_N"], target, atol=0.01, rtol=0.0)
    np.testing.assert_allclose(r["axial_W"] + r["swirl_W"] + r["profile_W"], shaft, atol=0.005, rtol=0.0)
    return dict(
        order=["isolated", "area", "contracted"],
        external_m_s=external,
        bus_W=[float(v) if good else None for good, v in zip(r["valid"], bus)],
        **r,
    )


def section_study():
    """Separate check on whether two independent slider settings can be
    realized together. No section result is injected into flight duration.
    """
    source = json.loads(POLARS.read_text(encoding="utf8"))
    twist = np.arange(0.0, 26.0, 2.0)
    tests = {}
    for foil in source["airfoils"]:
        a = blade_comparison(foil, twist, n=96)
        valid = a["clean"]["valid"] & a["tripped"]["valid"]
        assert np.any(valid)
        i = int(np.argmin(np.where(valid, a["clean"]["shaft_W"], np.inf)))
        for state in ("clean", "tripped"):
            assert np.all(a[state]["effective_kappa"][valid] >= 1.0)
        a["best_clean_index"] = i
        tests[foil] = a

    def rank(name):
        a = tests[name]
        return a["clean"]["shaft_W"][a["best_clean_index"]]

    name = min(tests, key=rank)
    t = twist[tests[name]["best_clean_index"]]
    refinements = {}
    for n in [192, 384, 768]:
        check = blade_comparison(name, np.array([t]), n=n)
        refinements[str(n)] = check
        assert check["clean"]["valid"][0] and check["tripped"]["valid"][0]
    pitch = check["pitch75_deg"][0]
    axial = {s: loaded_blade(name, pitch, t, s, n=384) for s in ("clean", "tripped")}
    forward = rotor_in_crossflow(pitch, t, name, n=256)
    scan = [
        r
        for k in np.arange(0.96, 1.081, 0.0025)
        for r in rotor_in_crossflow(pitch, t, name, n=96, rpm_factor=k)
        if r["inflow"] == "array"
    ]
    return dict(
        citation=source["source"],
        n=96,
        twist_convention="degrees per unit r/R, root cutout 0.25, twist is pitch at root minus pitch at tip divided by 0.75",
        excluded_spot_runs=["BM05133", "BM05134", "BM05135"],
        trials=tests,
        screened_section=name,
        fine=refinements,
        external_inflow=axial,
        forward_coverage=forward,
        rpm_diagnostic=scan,
    )


def gap_check():
    """Fixed pair bisector, compressed gap. Use the larger of the two hover
    penalties and re-evaluate the original airspeed and hot-day requirements.
    """
    g, y, sk = np.meshgrid(
        [0.15, 0.175, 0.20, 0.225, 0.2375, 0.25],
        np.arange(-15.0, 15.1, 1.25),
        np.linspace(1.35, 1.65, 7),
        indexing="ij",
    )
    p = positions(P0, y.ravel() - P0 / 2, g.ravel())
    flow = airloads(p, FRAME["cd"], FRAME["d"], ps.HOT, ps.SPEED, sk.ravel()[:, None], n=48)
    hot = loads(FRAME["cd"], FRAME["d"], k=interaction(P0, "contracted"), rho=ps.HOT, v=ps.SPEED, flow=flow, **BLADE)
    cut = 100 * (1 - (hot["bus"] + AUX) / BASE["bus_W"][:3])
    return dict(gap_D=g[:, 0, 0], min_healthy_pct=cut.reshape(*g.shape, 3).min((1, 2, 3)))


def main():
    ps.bat.configure("H")
    controls = verification()
    results = selected()
    print("Checking the 22.5 degree pair against changes in inflow", flush=True)
    stress = sensitivity()
    for width, sk in [(5, 0.15), (10, 0.15), (15, 0.15), (15, 0.30), (45, 0.15)]:
        key = f"envelope_{width}_{sk}"
        r = envelope(stress["records"], width, sk)
        results[key] = r
        print(key, r["bus_W"].round(1), round(r["strict_pct"], 3), round(r["normal_kWh"], 3), flush=True)
    print("Checking both AM40 maps", flush=True)
    results.update(mad_sweep())
    limits = design_limits()
    print("Single-change limits", limits["thresholds"], flush=True)
    spins = {}
    for p in (0.0, 20.0, P0, 45.0):
        record = spins[str(p)] = {}
        for signs in (ALTERNATING, COUNTER, MIXED):
            record[signs] = {str(delta): allocation(p, signs, delta) for delta in (-0.1, 0.0, 0.1)}
        if p > 0:
            record["balanced_peak_lp"] = spin_sweep(p)
    print("Sweeping common frame and blade scenarios", flush=True)
    grid = sweep()
    data = dict(
        study="Open H multicopter, changed rotor positions, download and drag. Exploratory only.",
        phases=am.PHASES,
        reference=BASE,
        power_caps_W=CAP,
        energy_cap_kWh=ENERGY_CAP,
        speeds_m_s=ps.SPEED,
        hot_density=ps.HOT,
        aux_W=AUX,
        propulsion_duty_s=ps.LOADS,
        gate="All five reductions and duty energy at least 17 percent. Separately require 1500 s plus hold.",
        guarantee_class="CONDITIONAL_INDEPENDENT_CHANNELS",
        uniform_audits=0,
        zero_error_fdp_floor_95=1.0,
        interpretation="No independent physical audits. Screening only. Correlated wake and drive errors make the bound vacuous.",
        verification=controls,
        grid=grid,
        height=variants(),
        gap_check=gap_check(),
        trim=spins,
        stress=stress,
        angular_bound=angular_limit(),
        rig=probes(),
        paired=paired_changes(),
        sections=section_study(),
        balanced_signs=COUNTER,
        centred_design=CENTER,
        thresholds=limits,
        mad_isolated=mad_diagnostic(),
        mad_relative=mad_relative(results),
        cases=results,
        inputs_sha256={
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in [am.SOURCE, POLARS, ps.OUT / "power_cases.json", ps.OUT / "sa88_batlib.json"]
        },
    )
    dense = ["centered", "envelope_15_0.15"]
    print("Replaying six battery cases and all emergency start times", flush=True)
    battery_trials(results, dense)
    for name in dense:
        r = results[name]
        print(
            name,
            r["refined"]["verified_5s_plan_s"],
            r["pass_battery_grid_25min"],
            r["late_pack_loss_25min"]["land"],
            flush=True,
        )
    ps.save(OUT, data)
    print("Saved", OUT, flush=True)


if __name__ == "__main__":
    main()
