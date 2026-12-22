import numpy as np

import cell
import mission


def test_brief_hover_reproduced():
    p = mission.ideal_hover_w(140, 3.0) / 0.70
    assert abs(p / 26.8e3 - 1) < 0.01
    assert abs(0.8 * 7500 / p * 60 - 13.4) < 0.1


def test_ecm_matches_published_simulation():
    d = cell.load_cell_test("025degC_eVTOL")
    r = cell.ECM().replay(d["t"], d["T"], I=d["I"])
    k = abs(d["I"] - d["I_pub"]) < 0.05
    assert np.sqrt(np.mean((r["V"] - d["V_pub"])[k] ** 2)) < 1e-3
    assert np.sqrt(np.mean((r["q_irr"] - d["Q_pub"])[k] ** 2)) < 0.05


def test_power_mode_delivers_requested_power_or_nan():
    e = cell.ECM()
    x = e.start((3,))
    o = e.step(x, 1.0, 25.0, P=np.array([20.0, 80.0, 5000.0]), r_ext=0.002)
    assert np.allclose((o["I"] * o["V"])[:2], [20.0, 80.0]) and np.isnan(o["I"][2])


def test_heat_network_conserves_energy_when_insulated():
    th = np.array([60.0, 0.2, 1e-12, 0.0, 4.0, 0.3, 30.0, 0.0])
    A, B = cell.Heat(th).matrices(1.0, 100.0)
    x = A @ np.full(13, 25.0) + B @ np.array([6.0] * 4 + [0, 25.0, 25.0])
    assert np.allclose(x[:12].reshape(4, 3).mean(1) - 25, 6.0 * 100 / 60)


def test_edgewise_rotor_power_reduces_to_hover():
    L = mission.LAYOUTS["multicopter"]
    a = mission.rotor_shaft_w(L, 200, 4, 0.0, 1.225, 0.0)
    b = L["kappa"] * mission.ideal_hover_w(200, 4) + 200 * 9.81 * L["vtip"] * L["cd0"] / (8 * L["ct_sigma"])
    assert np.isclose(a, b)


def test_motor_out_trim_is_balanced_and_costs_power():
    for kind in ("flat", "coax", "tandem"):
        total, peak = mission.motor_out(kind)
        assert 1.0 < total < 1.3 and 8 / 7 < peak < 2.0
        t2, p2 = mission.motor_out(kind, trim="peak")
        assert p2 <= peak + 1e-3 and t2 >= total - 1e-3


def test_masses_close_and_pack_is_buildable():
    import pack
    d = dict(layout="multicopter", gross=280, D=1.6, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power")
    m = mission.masses(d, 1)
    assert np.isclose(sum(m.values()), 280)
    b = pack.build(m["battery"], 1, 0)
    assert b["cells"] == 4 * b["series"] * b["parallel"]
    assert b["cells"] * cell.MASS_KG * 1.25 <= m["battery"]


def test_longest_flight_matches_direct_replay():
    """The claimed flight, flown directly on the weakest cell, lands at or just above the 20% reserve."""
    import pack
    c = pack.CASES["new"]
    row = {k: np.array([v]) for k, v in dict(p_hover=38.0, p_cruise=22.0, r_ext=2e-3, coolant_g=0, amb=0.5, t0=c["t0"], r=c["r"],
           q=c["q"], land=c["land"], goaround=c["goaround"], t_max=c["t_max"], soc_min=c["soc_min"]).items()}
    t, why, log = pack.longest(row)
    assert why[0] == "energy" and 0.20 <= log["soc_land"][0] < 0.22
    ah = (38 * 180 + 22 * (t[0] - 180)) / 3600 / 3.6 / (4.5 * 0.98)  # rough charge count at 3.6 V
    assert abs((1 - ah) - log["soc_land"][0]) < 0.05
