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
