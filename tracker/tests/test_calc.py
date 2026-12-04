from pytest import approx

from core.calc import compute_figures, part_buy_qty
from core.models import Parameter, Part


def _torquer_row(fig):
    return next(r for r in fig.power_rows if r.component == "Torquers (3 coils)")


def test_matches_sheet_rev12(seeded):
    f = compute_figures()
    a = lambda x: approx(x, rel=1e-6)  # noqa: E731
    assert f.total_cost == a(662.66)
    assert f.cost_remaining == a(337.34)
    assert f.spacecraft_mass_g == a(354)
    assert f.mass_margin == a(0.823)
    assert f.unallocated_reserve_g == a(1040)
    assert f.torquer_power_w == a(0.6317373006497343)
    assert f.dipole_am2 == a(0.2185469580626108)
    assert f.detumble_time_s == a(42.405981809341036)
    assert _torquer_row(f).detumble == a(947.6059509746016)
    assert f.battery_total_mw["Detumble"] == a(1225.4187658524725)
    assert f.energy_per_run_mwh == a(732.7093829262362)
    assert f.runs_per_charge == 8
    assert f.data_per_run_kb == a(298.8)
    assert f.downlink_time_min == a(7.283363802559415)
    assert f.cage_field_per_amp == a(8.143717876529194e-05)
    assert f.cage_current_a == a(1.2279403770630057)
    assert f.cage_power_total_w == a(13.64653314010366)
    assert f.cage_wire_lb == a(7.019047619047619)
    assert part_buy_qty(Part.objects.get(code="P-17"), f) == 8
    assert f.energy_margin == a(0.8874832028675927)
    assert (f.requirements_count, f.verified_count) == (9, 0)
    assert (f.interfaces_agreed, f.interfaces_total) == (0, 12)
    assert (f.open_risks, f.high_risks) == (7, 1)
    assert (f.tools_ready, f.tools_total) == (0, 31)
    assert (f.parts_received, f.parts_total) == (0, 23)
    assert f.next_milestone == "SRR — System Requirements Review"


def test_zero_inputs_give_none(seeded):
    Parameter.objects.filter(key__in=["torquer_duty", "regulator_efficiency", "battery_capacity_mah"]).update(value=0)
    f = compute_figures()
    assert f.detumble_time_s is None
    assert f.runs_per_charge is None
    assert f.battery_total_mw["Idle"] is None
