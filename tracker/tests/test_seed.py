import pytest
from django.core.management.base import CommandError

from core.models import (
    DataSource, Interface, Milestone, MissionItem, ModePhase, Parameter, Part,
    PowerLoad, Requirement, Resource, Risk, Role, SoftwareTool, Subsystem,
)
from core.registry import resolve
from core.seed import load_seed


def test_seed_counts(seeded):
    expected = {
        Role: 7, Subsystem: 10, MissionItem: 14, Requirement: 9, Part: 23,
        Interface: 12, Risk: 7, Parameter: 28, PowerLoad: 7, ModePhase: 3,
        DataSource: 3, Milestone: 7, SoftwareTool: 31, Resource: 15,
    }
    for model, count in expected.items():
        assert model.objects.count() == count, model.__name__


def test_refs_and_subsystem_names(seeded):
    assert resolve("part:P-07").item == "18650 Li-ion cell, 3.7 V 2200 mAh"
    assert resolve("requirement:FSW-1").subsystem_name() == "OBC"
    assert resolve("requirement:SYS-P2").subsystem_name() == "Systems"
    assert resolve("parameter:battery_capacity_mah").subsystem_name() == "EPS"
    assert resolve("interface:IF-01").owner_role_name() == "EPS lead"
    assert resolve("part:P-07").ref == "part:P-07"


def test_unicode_preserved(seeded):
    assert "A·m²" in Requirement.objects.get(code="SYS-P2").text
    assert "±[TBD] nT" in Requirement.objects.get(code="SYS-P1").text


def test_seed_refuses_non_empty(seeded):
    with pytest.raises(CommandError):
        load_seed(seeded)


def test_live_manager_hides_deleted(seeded):
    Part.all_objects.filter(code="P-13").update(deleted=True)
    assert Part.objects.count() == 22
    assert resolve("part:P-13") is None
    assert resolve("part:P-13", include_deleted=True) is not None
