from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pytest

import ageing
import electrode
import cell
import json

import firecheck
import mission
import pack
import run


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
    b = L["kappa"] * mission.ideal_hover_w(200, 4) + 200 * 9.81 * L["vtip"] * L["cd0"][1] / (8 * L["ct_sigma"])
    assert np.isclose(a, b)


def test_motor_out_trim_is_balanced_and_costs_power():
    for kind in ("flat", "coax", "tandem"):
        total, peak, _ = mission.motor_out(kind)
        assert 1.0 < total < 1.3 and 8 / 7 < peak < 2.0
        t2, p2, _ = mission.motor_out(kind, trim="peak")
        assert p2 <= peak + 1e-3 and t2 >= total - 1e-3


def test_masses_close_and_pack_is_buildable():
    import pack
    d = dict(layout="multicopter", gross=280, D=1.6, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power")
    m = mission.masses(d, 1)
    assert np.isclose(sum(m.values()), 280)
    b = pack.build(m["battery"], 1, 0)
    assert b["cells"] == 4 * b["series"] * b["parallel"]
    assert b["cells"] * cell.MASS_KG * (1 + pack.OVERHEAD[1]) <= m["battery"]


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


def test_electrode_geometry_keeps_the_stock_cell_and_saturates():
    q, a, kg = electrode.geometry(1.0)
    assert (q, a) == (1.0, 1.0) and abs(kg - 0.070) < 1e-12
    assert abs(electrode.geometry(1.5)[0] - 1.5 * 114.2 / 159.7) < 1e-9
    assert electrode.geometry(1e6)[0] < 1.26  # only foil and separator can be displaced


@pytest.mark.skipif(not (electrode.DATA / "nmc622_loading.zip").exists(), reason="run.py fetch first")
def test_thick_electrode_results_stay_locked():
    low, high = electrode.load_groups([1])[0], electrode.load_groups([14])[0]
    assert abs(low["ret"]["5C"] - 76.6) < 0.1 and "ret" not in high and 55e-6 < high["L"] < 70e-6


def test_transfer_gate_needs_more_than_ohmic_scaling():
    meas = np.tile([-1.0, -2.0, -8.0, -20.0, -40.0], (9, 1))
    assert electrode.score(meas, {"DFN": meas + 1, "SPM": meas + 6})["passed"]
    assert not electrode.score(meas, {"DFN": meas + 1, "SPM": meas + 1})["passed"]


def test_worn_battery_on_a_hot_day_is_flown_together():
    """Phase 2 flew each stress alone. Emergencies are flown worn and hot too, and cost more than the normal landing."""
    d = dict(layout="multicopter", gross=280, D=2.0, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="peak")
    pack.use("P60B", 90)
    t = lambda *c: run._robust([d], 1, list(c))[0]
    assert 0 < t("worn hot") <= min(t("worn"), t("hot day")) and t("pack out") < t("worn hot") - 1
    pack.use()


def test_cell_selection_resets_cleanly():
    pack.use("P50B", 90)
    assert pack.CASES["worn hot"]["q"] == 0.9 and pack._AVERAGE.params(0.2, 45.0)[1] < cell.ECM().params(0.2, 45.0)[1] - 0.1
    pack.use()
    assert pack.CELL["r"] == 1.0 and pack.CASES["worn"]["r"] == 1.41
    assert np.allclose(pack._AVERAGE.tab, cell.ECM().tab)


def test_retirement_values_are_the_measured_medians():
    m = json.loads((run.OUT / "ageing.json").read_text())["summary"]
    for q, x in pack.RETIRE.items():
        assert abs(x["r"] - m[str(q)]["m_land"]["p50"]) < 0.006 and abs(x["r_takeoff"] - m[str(q)]["m_takeoff"]["p50"]) < 0.006
        assert all(pack.CASES[k][n] == pack.RETIRE[80][n] for k in pack.WORN for n in ("q", "r", "r_takeoff"))


def test_wear_fit_recovers_a_known_multiplier():
    """Fly a synthetic worn cell through the logger's format and get its resistance and landing charge back."""
    t = np.r_[np.arange(0, 80, 10.0), 75 + 1e-3, np.arange(85, 875, 10.0), 875 + 1e-3, np.arange(885, 981, 10.0)]
    t = np.unique(t[(t < 71) | (t > 74)])
    i, V = np.where((t < 75) | (t > 875), 15.0, 4.2), []
    l = int(np.argmax(t > 875))
    m = cell.ECM(2.0 * 1.6)
    m.q_ah = 2.4
    ocv = (m.soc, m.tab[3, :, 1].copy())
    m.tab[:, :, :2] = ocv[1][None, :, None]
    V = m.replay(t, np.full(len(t), 30.0), I=i)["V"]
    a, b, miss = ageing.multipliers(t, i, V, np.full(len(t), 30.0), 0, l, 2.4, ocv)
    assert abs(a / 3.2 - 1) < 0.02 and abs(b / 3.2 - 1) < 0.02 and abs(miss) < 5


def test_weight_model_does_not_flatter_real_drive_units():
    run.anchors()
    units = [x for x in json.loads((run.OUT / "anchors.json").read_text()) if isinstance(x.get("published"), float)]
    assert len(units) == 2 and all(x["model"][1] > 0.9 * x["published"] for x in units)


def test_part_errors_cancel_at_the_real_aircraft():
    """A heavier wing guess must not make the Helix heavier than its published weight; it only changes how weight scales."""
    d = mission.BODY_FROM["winged"]["d"]
    for w in (0.0, 1.0, 2.0):
        s = {"wing": w, "boom": 2 - w}
        p = mission._parts(d, s, 14.5)
        assert np.isclose(mission.body_kg("winged", 258, s) + sum(p.values()) + 9.5 + 5.0, 118.0)


def test_cabin_and_parachute_choices_change_only_their_own_mass():
    d = dict(layout="multicopter", gross=280, D=1.6, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="power")
    a = mission.masses(d, 1)
    mission.CHOICE.update(cabin="shell", chute=False)
    b = mission.masses(d, 1)
    mission.CHOICE.update(cabin="standard", chute=True)
    assert np.isclose(b["body"] - a["body"], 26) and np.isclose(b["battery"], a["battery"] - 26 + mission.CHUTE_KG) and "parachute" not in b


def test_pack_loss_can_happen_at_any_moment():
    """Fly the claimed flight step by step, lose a pack at the last allowed moment, divert 3 min and land. One minute later it must fail."""
    pack.use("P60B", 90)
    d = dict(layout="multicopter", gross=280, D=2.0, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="peak")
    b = run.fits(d, 1)
    row = run.rows_for([b], 1, ["pack out"])
    t = pack.longest(row)[0][0]
    assert t > 300 and np.isclose(row["land"][0], 4 / 3)

    def fly(cruise_s):
        x, dt = pack._Batch(row | {"r": row["r_takeoff"]}), 2.5  # the step of pack.longest
        hov, k = row["p_hover"], 4 / 3
        for power, secs in ((hov, 75), (row["p_cruise"], cruise_s), (hov * k, 15), (row["p_divert"] * k, 180), (hov * k, 105)):
            for _ in range(round(secs / dt)):
                why, _o = x.step(power, dt)
                if why[0]:
                    return why[0]
            x.row["r"] = row["r"]
        return ""
    assert fly(t - 180) == "" and fly(t - 180 + 60) != ""
    pack.use()


def test_second_landing_uses_only_the_last_reserve():
    c = pack.CASES["new"]
    row = {k: np.array([v]) for k, v in dict(p_hover=60.0, p_cruise=22.0, r_ext=2e-3, coolant_g=0, amb=0.5, t0=c["t0"], r=c["r"],
           q=c["q"], land=c["land"], goaround=True, t_max=c["t_max"], soc_min=c["soc_min"]).items()}
    a, b = pack.longest(row), pack.longest(row | {"goaround": np.array([False])})
    assert a[0][0] < b[0][0] and a[2]["soc_land"][0] > b[2]["soc_land"][0]


def test_every_layout_carries_the_parachute_and_the_decided_pilot():
    for d in (d for d in mission.candidates([280])):
        if d["trim"] == "power":
            m = mission.masses(d, 1)
            assert m["pilot"] == 95 and m["parachute"] == mission.CHUTE_KG


def test_parts_table_matches_the_x57_module():
    """320 cells of 48 g in a module of 22.7-23.1 kg: 22.9-24.3 g of housing per cell. The 18650 block and its spacing replace the 21700 ones;
    the fire liner and pilot shield are not part of that module."""
    old, pitch = dict(pack.PARTS), dict(pack.PITCH_MM)
    pack.PITCH_MM["block"] = 20.05
    pack.PARTS.update({"aluminium block": ((9.0, 11.0, 15.7), "cell", "block"), "mica wrap, base pad, glue": ((1.2, 1.8, 2.5), "cell", "block")})
    g = [sum(v for k, v in pack.housing("block", 1, 320, s).items() if "liner" not in k and "pilot" not in k) / 0.32 for s in range(3)]
    pack.PARTS.clear(), pack.PARTS.update(old), pack.PITCH_MM.update(pitch)
    assert g[0] < 22.9 and 24.3 < g[2] and abs(g[1] / 23.6 - 1) < 0.15


def test_housing_is_charged_in_full_and_changes_the_heat_path():
    d = dict(layout="multicopter", gross=280, D=2.0, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="peak")
    pack.use("P60B", 90)
    for c in pack.CONCEPTS:
        pack.HOUSING = c
        b = run.fits(d, 1)
        assert b["cells"] * pack.CELL["kg"] + sum(pack.housing(c, 4, b["cells"], 1).values()) <= mission.masses(d, 1)["battery"]
        row = run.rows_for([b], 1, ["worn hot"])
        assert np.isclose(row["amb"][0], pack.housing_heat(c, 4, b["cells"], 1)[0]) and np.isclose(row["c_extra"][0], dict(block=13.5, sleeve=6.8)[c])
        assert not {"aluminium block": "sleeve", "glass-fibre sleeve, glue": "block"}.items() & {k: c for k in pack.housing(c, 4, 800, 1)}.items()
    pack.HOUSING = None
    pack.use()


def test_new_cell_model_predicts_rates_it_was_not_fitted_to():
    fit, err = pack.fit_maker("SA88")
    entry = pack.CELLS["SA88"]
    assert abs(fit["r"] / entry["r"] - 1) < 0.02 and np.abs(np.subtract(fit["dv"], entry["dv"])).max() < 0.005 and abs(fit["q"] - entry["q"]) < 0.01
    for r in (6.0, 8.0):
        assert np.sqrt((err[r] ** 2).mean()) < 0.035
    assert entry["r"] * entry["q"] * entry["kg"] > 0


def test_new_cell_brings_its_own_limits_and_leaves_no_trace():
    pack.use("SA88", 90)
    assert pack.CELL["i_max"] == 102.0 and pack.CELL["heat"] > 1.3 and pack.CELL["copper"] < 0.6
    pack.use("P45B")
    assert pack.CELL == dict(q=1.0, r=1.0, kg=cell.MASS_KG, i_max=45.0, heat=1.0, copper=1.0, pouch=False)


def test_fixed_pitch_rotor_slows_down_as_nasa_measured():
    """3DR SOLO rotor, 0.825 lb hover thrust at 5700 rpm: NASA measured 1.0 lb at the same speed in 6.1 m/s of wind."""
    vtip, area = 5700 * np.pi / 30 * 0.127, np.pi * 0.127**2
    for loading in (0.07, 0.09, 0.11):
        extra = 1.0
        for _ in range(60):  # hover speed at which this rotor would carry the larger thrust; slowing() then brings it back to 5700 rpm
            up = vtip * extra**0.5
            extra *= (vtip / (up * mission.slowing(up, loading, extra * 0.825 * 4.448 / (2 * 1.2 * area), 6.1, 0.0))) ** 1.0
        assert 1.14 < extra < 1.26
    m = mission.LAYOUTS["multicopter"]
    assert mission.slowing(140.0, m["ct_sigma"], 45.0, 0.0, 0.0) == pytest.approx(1.0, abs=1e-6)


def test_wakes_of_other_rotors_cost_power_as_wing_theory_says():
    one = mission._wake_table(1, True, "edge", 0.0, 1e-6)[1]
    assert one[0] == pytest.approx(2.0, abs=1e-3)  # two rotors in one place carry like one rotor with twice the load
    edge, raised, corner = (mission._wake_table(4, True, h, up)[1][:8] for h, up in (("edge", 0.0), ("edge", 0.3), ("corner", 0.0)))
    assert (edge > raised).all() and (edge > corner).all() and edge.max() < 4.0
    d = dict(layout="multicopter", n=8, rotors="coax")
    assert float(mission.wake_factor(d, 0.0, 50.0, 0.0, 1.64)) == pytest.approx(1.64)


def test_model_flies_the_two_real_aircraft_about_as_far_as_their_makers_say():
    base = dict(n=8, trim="power", motor=1.0, gear=1.0)
    p = mission.powers(base | dict(layout="multicopter", gross=210, D=1.2, rotors="coax", span=0.0, wing_area=0.0, vtip=140.0), 1, 1.225)
    jetson = 2 + 60 * (10.7 - p["hover"] / 3e4) / (p["loiter"] / 1e3)  # 60 kg of battery at 0.2 kWh/kg, 90% used, 2 min of hover; maker: about 20
    assert 16 < jetson < 21
    old, mission.CL_FLIGHT = mission.CL_FLIGHT, (1.06,) * 3  # Helix cruises at 28 m/s, closer to its stall than we allow ourselves
    p = mission.powers(base | dict(layout="winged", gross=258, D=0.91, rotors="flat", span=4.14, wing_area=5.0, vtip=150.0), 1, 1.225)
    mission.CL_FLIGHT = old
    assert 25 < (6.4 - p["hover"] / 3e4) / (p["p"][22] / 1e3) * 28 * 3.6 < 36  # km on 80% of 8 kWh; maker: 32


def test_pouch_cell_is_refused_by_the_housing_for_cylinders():
    pack.use("SA88", 90)
    pack.HOUSING = "sleeve"
    try:
        assert pack.build(90.0, 1, 0) is None
        pack.HOUSING = None
        assert pack.build(90.0, 1, 0)["cells"] > 300
    finally:
        pack.HOUSING = None
        pack.use("P45B")


def test_filter_keeps_a_cooled_design_beside_an_equal_uncooled_one():
    d = dict(layout="multicopter", gross=280, D=1.8, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="peak", vtip=95.0, motor=1.0, gear=1.0,
             cells=448, series=112, parallel=1)
    assert len(mission.undominated([d | dict(coolant_g=0), d | dict(coolant_g=15)], 1)) == 2
    assert len(mission.undominated([d | dict(coolant_g=0), d | dict(coolant_g=0, cells=440)], 1)) == 1


def test_a_gearbox_costs_power_in_winged_cruise_too():
    d = dict(layout="winged", gross=280, D=1.5, rotors="flat", n=8, span=8.0, wing_area=14.0, trim="peak", vtip=120.0, motor=1.0)
    assert mission.powers(d | dict(gear=6.0), 1)["loiter"] > mission.powers(d | dict(gear=1.0), 1)["loiter"] + 1000


def test_wakes_agree_with_dlr_wind_tunnel_at_wide_spacing():
    """Signs only, and only at 1.2 D (at 1.05 D and below the theory disagrees with the tests): DLR quadrotor thrust, rotor planes tilted 10 deg forward, induced over free-stream speed about 0.23 (elib.dlr.de/207785 and /223961)."""
    def factor(heading, spacing, up=0.0):
        slope, table = mission._wake_table(4, False, heading, up, 0.25, spacing)
        return float(np.interp(1.5 * 0.23 + np.tan(np.radians(10)), slope, table))
    assert factor("corner", 1.2) < 1.0 < factor("edge", 1.2)                       # one arm in front gains, two lose
    assert factor("edge", 1.2, 0.26) < factor("edge", 1.2)                         # raised rear rotors help two in front


def test_design_choices_do_not_change_other_aircraft(monkeypatch):
    body = mission._body("multicopter", 1)
    heli = dict(layout="helicopter", gross=280, D=7.0, rotors="flat", n=1, span=0.0, wing_area=0.0, trim="power")
    loiter = mission.powers(heli, 1)["loiter"]
    monkeypatch.setattr(mission, "SPACING", 1.2)
    monkeypatch.setattr(mission, "REAR_UP", 0.3)
    mission._body.cache_clear()
    assert mission._body("multicopter", 1) == body and mission.powers(heli, 1)["loiter"] == loiter


def test_a_pouch_cell_in_a_cylinder_housing_is_refused():
    with ProcessPoolExecutor(1) as ex, pytest.raises(ValueError):  # own process: the job changes module settings
        ex.submit(run._uncertain, (range(1), 280, "SA88", 90, "measured", dict(housing="sleeve", packs=4))).result()


def test_stack_heat_check_ranks_the_sandia_stacks():
    """Warmest stack that did not spread < coolest that did, with the limit between them."""
    r = firecheck.sandia()
    none, spread = [t for t, seen in r.values() if seen == "none"], [t for t, seen in r.values() if seen in ("all", "one more")]
    assert firecheck.LIMIT_C < max(none) < min(spread)
    assert np.isclose(max(none), 189, atol=1) and np.isclose(min(spread), 204, atol=1)
    assert max(t for t, seen in r.values() if seen == "one more") < min(t for t, seen in r.values() if seen == "all")


def test_stack_housing_passes_its_own_heat_check_and_insulation_alone_does_not():
    assert firecheck.worst()[0] < firecheck.LIMIT_C           # every place the fire can start, not only the middle and the ends
    assert firecheck.sa88(fins=False) > firecheck.LIMIT_C


def test_stack_heat_check_conserves_heat():
    """No losses, long time, whole stack: the average rise is heat over heat capacity, so the hottest neighbour ends at least that warm."""
    t = firecheck.neighbour(5, 2, 100.0, 1.0, 50e3, 0.5, loss=0.0, t0=0.0, t_end=4000.0)
    assert 100.0 <= t < 250.0
    assert np.isclose(firecheck.neighbour(2, 0, 100.0, 1.0, 50e3, 0.01, loss=0.0, t0=0.0, t_end=4000.0, dt=0.5), 250.0, atol=3.0)


def test_stack_housing_fits_only_the_pouch_cell_and_agrees_with_the_ratio():
    pack.use("SA88", 90)
    pack.HOUSING, old = "stack", pack.PACKS
    pack.PACKS = 6
    try:
        b = pack.build(96.1, 1, 0)
        kg = b["cells"] * pack.CELL["kg"]
        parts = pack.housing("stack", 6, b["cells"], 1)
        assert kg + sum(parts.values()) + 2 * (pack.PACK_EXTRA_KG[1] - 0.6) <= 96.1
        assert not {"cell holders", "end shields", "aluminium block"} & set(parts)
        clamp = parts["two end plates, foam"] / kg
        assert 0.028 < clamp < 0.112                                     # two independent plate designs for stacks of 20 (battery-energy-density)
        assert abs(sum(parts.values()) / kg / (0.51 + clamp) - 1) < 0.1  # X-57 housing ratio plus the clamp it does not have
        pack.use("P60B", 90)
        assert pack.build(96.1, 1, 0) is None
    finally:
        pack.HOUSING, pack.PACKS = None, old
        pack.use("P45B")


def test_voltage_limit_holds_at_touchdown():
    """The last loaded voltage of the landing counts, not the one a step earlier."""
    pack.use("P60B", 90)
    d = dict(layout="multicopter", gross=280, D=1.8, rotors="coax", n=8, span=0.0, wing_area=0.0, trim="peak", cells=888, series=111, parallel=2, coolant_g=0)
    row = {k: v for k, v in run.rows_for([d], 1, ["pack out"]).items()}
    row["t_max"] = np.array([99.0])  # so that voltage ends the flight
    t, why, log = pack.longest(row)
    fine = pack.longest(row, dt=0.5)
    assert why[0] == "voltage" and log["vlow"][0] >= row["v_min"][0] and abs(fine[0][0] - t[0]) <= 10
    pack.use("P45B")


@pytest.mark.parametrize("outage, profile", [
    (True, [(15, 48.), (180, 26.4), (105, 52.8)]),
    (False, [(105, 44.), (60, 40.), (105, 44.)]),
])
def test_extra_landing_power_only_changes_approaches(outage, profile):
    """Independent replay of both endings, including loaded voltage at touchdown."""
    pack.use("P45B", 90)
    try:
        v = dict(p_hover=40., p_divert=22., r_ext=.001, coolant_g=0., amb=.5,
                 t0=25., t_air=35., c_extra=10., r=1.13, q=.9, land=1.2 if outage else 1.,
                 goaround=not outage, divert=outage, t_max=60., v_min=2.8,
                 soc_min=.05 if outage else .2, approach=1.1)
        row = {k: np.array([x]) for k, x in v.items()}
        why, log = pack._land(pack._Batch(row.copy()), 2.5)
        assert why[0] == ""
        manual = pack._Batch(row)
        vmin, peak = 9., 25.
        for seconds, power in profile:
            for _ in range(round(seconds/2.5)):
                _, o = manual.step(np.array([power]), 2.5)
                vmin, peak = min(vmin, o["V"][0]), max(peak, o["hot"][0])
            _, o = manual.step(np.array([power]), 0.)
            vmin = min(vmin, o["V"][0])
        np.testing.assert_allclose([log["vlow"][0], log["peak"][0]], [vmin, peak])
    finally:
        pack.use("P45B")


def test_stack_size_follows_the_parts():
    assert pack._faces(102, "stack", 2)[1] > pack._faces(102, "stack", 1)[1] > pack._faces(102, "stack", 0)[1]
    g = firecheck.stack_grams()
    assert np.isclose(g["walls"][1], 2700e3 * 2 * .125 * .00125 * firecheck.stack_length(35, .3e-3, 2.5e-3, .1) / 35)


def test_am40_recovers_both_isolated_rotor_maps():
    import am40_study as am

    am.check_tables()
    for table, pin in [(355, 4334.833333), (400, 4406.984615)]:
        case = am.Case(table=table, no_wake=True)
        bench = am.operating(case, case.density, [0.])
        np.testing.assert_allclose(bench["thrust_kgf"], 35.7)
        np.testing.assert_allclose(bench["dc_W"], pin)
        np.testing.assert_allclose(bench["rpm"], am.stand(table, 35.7)[2])
        # Changing the assumed profile split must preserve the measured total.
        high_drag = am.operating(am.replace(case, cd0=.012), case.density, [0.])
        np.testing.assert_allclose(high_drag["dc_W"], pin)
        with pytest.raises(ValueError):
            am.stand(table, 5.)


def test_am40_trim_and_existing_hub_positions():
    import am40_study as am

    c = am.Case()
    _, _, _, s, wake = am.geometry("coax", c.gap_m, None)
    ref = mission._wake_table(4, True, "corner", gap=c.gap_m/am.D, spacing=np.sqrt(2.)*am.ARM/am.D)
    np.testing.assert_allclose([s, wake], ref, atol=1e-9)
    for layout, kind in [("coax", "coax"), ("stagger", "flat")]:
        peak = mission.motor_out(kind, 8, "peak")[1]
        for i in range(8):
            w = am.trim(layout, i)
            assert w[i] == 0 and np.isclose(sum(w), 8)
            assert np.isclose(max(w), peak, rtol=.001)


def test_aero_reference_and_grazing_wake():
    import aero_study as a

    base, energy, _ = a.margin(*a.rows(0, 0, .60, .05, interpolate=True, n=200))
    np.testing.assert_allclose(base[0], a.BASE["bus_W"], atol=1e-5, rtol=0)
    # Only the landing propulsion is multiplied by 1.1. Loiter includes the hold.
    h, l = base[0, :2]
    duty = (75*h + (1320+180)*l + 105*(1.1*(h-500)+500)) / 3.6e6
    assert np.isclose(energy[0], duty)
    # Unsplit midpoint integration had given a spurious optimum near a tip.
    hot = [a.rows(37.5, -27.5, .4, .01, n=n)[0]["bus"][0, 1] for n in (48, 96)]
    assert abs(hot[0]-hot[1]) < .05
    np.testing.assert_allclose(a.influence([0., 1.3], [0., .1], n=64)[0], 1., atol=1e-7)


def test_aero_overlaps_and_single_losses():
    import aero_study as a

    assert a.coverage(0.) == pytest.approx(1.)
    d = 2*a.RING*np.sin(np.pi/8)/a.D
    # At 45 degrees two different upper neighbours contribute equal lenses.
    lens = 2*(np.arccos(d) - d*np.sqrt(1-d*d))/np.pi
    assert a.coverage(45.) == pytest.approx(2*lens)
    assert a.geometry_budget(22.5)["diameter_m"] <= 5.
    assert a.allocation(45., a.ALTERNATING)["peak_lp"] == pytest.approx(np.sqrt(2.))
    for delta in [-.1, 0., .1]:
        trim = a.allocation(22.5, a.COUNTER, delta)
        assert trim["peak_lp"] == pytest.approx(4/3)
        assert len(trim["failures"]) == 8 and trim["residual"] < 1e-7


def test_aero_array_preserves_isolated_mad_tables_and_rotation_symmetry():
    import aero_study as a

    for template in [355, 400]:
        x = a.am.Case(table=template, no_wake=True)
        array = a.mad_array(x, [0., 22.5], [0., -11.25], a.RING)
        solo = a.am.operating(x, a.ps.HOT, a.ps.SPEED)["total_W"]
        np.testing.assert_allclose(array, [solo, solo])
    h = a.rows(22.5, [-11.25, 78.75], n=64)[0]["bus"]
    np.testing.assert_allclose(h[0], h[1], rtol=1e-9)


def test_isolated_blade_force_and_energy_balance():
    import aero_study as a

    clean = a.blade_station("SD2030 (B)", "clean", 14., 7.12518, n=192)
    assert clean["valid"][0] and 1 < clean["effective_kappa"][0]
    assert np.isclose(clean["thrust_N"][0], 1.01 * 280 * mission.G / 8, rtol=.001)
    np.testing.assert_allclose(clean["shaft_W"], clean["axial_W"] + clean["swirl_W"] + clean["profile_W"])
    # Real polar bounds must be respected even when the numerical interpolation clips.
    curves = a.sections("SD2030 (B)", "clean")
    _, _, ok = a.polar_at(curves, np.array([50000., 250000., 600000.]), np.zeros(3))
    assert ok.tolist() == [False, True, False]



def test_fixed_installation_and_series_budget():
    import endurance as e

    proto = e.configure()
    q = e.loads(e.PRIOR, e.cost(e.PRIOR, legacy=True), "nominal")
    np.testing.assert_allclose(q["bus_W"], e.REFERENCE["centered"]["bus_W"], atol=1e-5)
    assert e.cost(e.PRIOR, legacy=True)["kg"] < 280 < e.cost(e.Layout())["kg"]
    assert e.battery(5, 105)["stacks_per_pack"] == 3
    assert e.battery(5, 106)["stacks_per_pack"] == 4
    for count, n in ((6, 84), (5, 101), (5, 105)):
        r = e.row_for(e.Layout(packs=count, series=n), q, proto)
        np.testing.assert_allclose(n*r["v_min"], max(290.88, n*2.88))
        j = e.ps.NAMES.index("pack out")
        out = r["p_hover"][j]*r["land"][j]*r["approach"][j]*n*(count-1)
        assert out == pytest.approx(1.10*q["hot_W"][0]+500.)


def test_gear_exposure_matches_electrical_work():
    import endurance as e
    from dataclasses import replace

    e.configure()
    x = e.Layout(motor=.65, tip=125., loading=.10, ratio=8.)
    got = e.loads(x, e.cost(x), "nominal")
    high = e.loads(replace(x, friction=.045), e.cost(x), "nominal")
    assert (high["hot_W"] - got["hot_W"]) @ e.ps.LOADS == pytest.approx(
        got["linear_J"] + got["quadratic_J"]
    )


def test_loaded_hover_balance_near_hub():
    import endurance as e
    import endurance_check as verify
    from dataclasses import replace

    e.configure()
    x = replace(e.final_options()["extra"], cross="debit")
    blade = e.tested_blade(x)
    points = {}
    for state in ("clean", "tripped"):
        old = blade["points"][state]
        check = verify.coupled_station(x, state, 96, old["rpm"])
        assert check["valid"] and check["shaft_W"] == pytest.approx(old["shaft_W"], abs=.01)
        # The previous fixed-point calculation could fail at one root annulus.
        q = verify.coupled_station(x, state, 192, old["rpm"])
        assert q["outside"] == 0 and q["valid"] and q["max_error_m2_s2"] < 1.e-7
        assert q["shaft_W"] == pytest.approx(q["profile_W"] + q["axial_plus_swirl_W"])
        points[state] = dict(shaft_W=old["shaft_W"]*1.01, rpm=old["rpm"])
    # A higher measured requirement must affect both mass and friction at fixed RPM.
    cost = e.cost(x)
    uprated = e.cost(x, hover_points=points)
    assert uprated["shaft_rating_W"] > cost["shaft_rating_W"]
    assert uprated["margin_kg"] < cost["margin_kg"]
    assert e.translate_hover(x, uprated, points["tripped"])["rated_shaft_margin_W"] >= -1.e-7


def test_power_gate_uses_stressed_accessories_and_fixed_reference():
    import endurance_check as c

    # A 20 W saving beyond each cap vanishes with 50 W of additional loads.
    base = c.a.CAP - 20.
    prop = base - 500.
    rows = {}
    for name, aux in (("interleaved", 500.), ("joint", 550.)):
        energy = (prop[0] * (75 + 105*1.10) + prop[1]*1500 + aux*1680) / 3.6e6
        rows[name] = dict(hot_W=prop[:3], fault_W=prop[3:], aux_W=aux, pass_17=True,
                          actual_bus_W=prop+aux, actual_duty_kWh=energy)
    gates = c.actual_gates({"trials":{"drive":{"conditions":rows}}})["drive"]
    assert gates["interleaved"]["pass_17"] and not gates["joint"]["pass_17"]
    np.testing.assert_allclose(gates["joint"]["margin_W"], -30.)

def test_paid_fork_cannot_veto_or_control_an_eligible_comparison():
    import endurance as e

    e.configure()
    history = json.loads((e.OUT/"endurance_finalists.json").read_text())["trials"]
    take = {name:history[name] for name in ("H", "centered", "extra_debit")}
    e.score_batch(take)
    candidate = take["extra_debit"]
    assert candidate["status"] == candidate["vs_H"]["both"]["status"] == "SHORTLIST"
    gap = candidate["vs_centered"]["both"]
    assert gap["status"] == "INFEASIBLE_BASELINE" and gap["reference_kg"] > 286.
    assert gap["descriptive_gap_s"] < 0
    with pytest.raises(ValueError, match="Ineligible incumbent"):
        e.score_batch(take, "centered")
    current = json.loads((e.OUT/"endurance_rated.json").read_text())["trials"]
    e.score_batch(current, "candidate")
    alternative = current["balanced_debit"]
    assert alternative["status"] == "REJECTED"
    assert alternative["vs_H"]["both"]["status"] == "SHORTLIST"
    assert alternative["vs_candidate"]["both"]["raw_gain"] == -25.
    q = current["candidate"]["conditions"]["envelope"]
    checked = dict(q, checked_s=1505.)
    assert e.case_seconds(checked)["pack out"] == 1505.
    assert e.case_seconds(q)["pack out"] == 1515.

def test_hover_keeps_speed_and_power_together():
    import endurance as e
    from dataclasses import replace

    e.configure()
    x = replace(e.final_options()["extra"], cross="")
    # The rotor at the higher shaft work has the lower speed-dependent loss.
    p = {"clean":dict(rpm=1340.,shaft_W=3900.), "tripped":dict(rpm=1310.,shaft_W=3901.)}
    h = e.cost(x, hover_points=p)
    curves = [e.translate_hover(x,h,t) for t in p.values()]
    assert curves[0]["bus_W"] != curves[1]["bus_W"]
    y = e.loads(x,h,"envelope",hover_points=p)
    j = int(np.argmax([t["bus_W"] for t in curves]))
    assert y["hot_W"][0]+500 == pytest.approx(curves[j]["bus_W"])
    assert y["rpm"][0,0] == pytest.approx(curves[j]["rpm"]*x.ratio)
    assert y["peak_Nm"] == pytest.approx(max(t["torque_Nm"] for t in curves))


def test_wing_and_rotors_pay_for_their_shared_wake():
    """A wing one rotor diameter wide must feel what aero_study.influence gives for a ninth rotor."""
    import rotor_screen as rs
    a, x = rs.a, rs.Layout(**rs.r5()["layout"])
    lift, weight, rho, v, slope = 100.0, 2700.0, 1.1, 19.0, 0.25
    hubs = a.positions(x.phase, x.yaw_offset - x.phase / 2).reshape(-1, 3)
    felt = a.influence(hubs[:, 1], hubs[:, 2] + 0.15 - hubs[:, 0] * slope, n=96).sum()
    own = weight / 8 / (2 * rho * a.DISC * v)
    got = rs.shared_wake_W(x, lift, weight, a.D, rho, v, slope)
    np.testing.assert_allclose(got, 2 * lift * own * felt, rtol=2e-3)
    assert got > 0
