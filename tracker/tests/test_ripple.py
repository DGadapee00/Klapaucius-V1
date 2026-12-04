from core.links import add_link, all_links
from core.models import ChangeEntry, Part, ReviewFlag, Subsystem
from core.ripple import clear_flag, open_flags

P07_TARGETS = {
    "requirement:EPS-1", "interface:IF-01", "interface:IF-02",
    "parameter:battery_capacity_mah", "parameter:battery_voltage_v",
    "risk:R-05", "risk:R-07", "subsystem:EPS",
}


def _set_p07(**fields):
    p = Part.objects.get(code="P-07")
    for k, v in fields.items():
        setattr(p, k, v)
    p.save()


def test_seed_creates_no_flags(seeded):
    assert ReviewFlag.objects.count() == 0


def test_p07_acceptance(seeded):
    _set_p07(unit_mass_g=48)
    flags = list(open_flags())
    assert {f.target_ref for f in flags} == P07_TARGETS
    assert all(f.source_ref == "part:P-07" for f in flags)
    assert all("46" in f.message and "48" in f.message for f in flags)


def test_notes_change_flags_nothing(seeded):
    _set_p07(notes="Found a protected cell at another supplier.")
    assert open_flags().count() == 0


def test_one_hop(seeded):
    _set_p07(unit_mass_g=48)
    assert open_flags("requirement:SYS-P2").count() == 0


def test_subsystem_does_not_pass_on(seeded):
    s = Subsystem.objects.get(name="EPS")
    s.mass_allocation_g = 120
    s.save()
    assert open_flags().count() == 0


def test_dedupe(seeded):
    _set_p07(unit_mass_g=48)
    _set_p07(unit_mass_g=50)
    flags = open_flags("requirement:EPS-1")
    assert flags.count() == 1
    assert "50" in flags.first().message


def test_clear(seeded):
    _set_p07(unit_mass_g=48)
    from core.context import change_context

    with change_context(operator="Dalton"):
        clear_flag(open_flags("requirement:EPS-1").first(), note="checked, no change needed")
    assert open_flags("requirement:EPS-1").count() == 0
    f = ReviewFlag.objects.get(target_ref="requirement:EPS-1")
    assert (f.cleared_by, f.clear_note) == ("Dalton", "checked, no change needed")


def test_add_link_flags_both_ends(seeded):
    add_link("affects", "part:P-02", "risk:R-03")
    assert open_flags("part:P-02").count() == 1
    assert open_flags("risk:R-03").count() == 1
    assert ChangeEntry.objects.first().action == "link"


def test_all_links_directions(seeded):
    views = all_links("requirement:SYS-F1")
    up = {v.other_ref for v in views if v.direction == "upstream"}
    down = {v.other_ref for v in views if v.direction == "downstream"}
    assert "requirement:MIS-1" in up
    assert {"requirement:SYS-P1", "requirement:FSW-1", "part:P-01"} <= down


def test_seed_links_loaded(seeded):
    from core.models import Link

    assert Link.objects.count() == 43
