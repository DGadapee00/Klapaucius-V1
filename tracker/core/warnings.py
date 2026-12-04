"""Live warnings for the dashboard: budget thresholds and requirement-register health."""
from dataclasses import dataclass

from . import models as m
from .rules import parent_codes, requirement_warnings

WATCHED = [
    ("total_cost", "Total cost"),
    ("mass_margin", "Mass margin"),
    ("energy_margin", "Energy margin"),
    ("runs_per_charge", "Runs per charge"),
    ("detumble_time_s", "Detumble time"),
    ("torquer_current_a", "Torquer current"),
    ("cage_current_a", "Cage current"),
    ("cage_power_total_w", "Cage power"),
    ("downlink_time_min", "Downlink time"),
]


@dataclass(frozen=True)
class Warning:
    kind: str
    ref: str | None
    message: str


def _threshold_warnings(fig):
    p = fig.params
    out = []

    def check(condition, message):
        if condition:
            out.append(Warning("threshold", None, message))

    for attr, label in WATCHED:
        check(getattr(fig, attr) is None, f"{label} can't be computed (check inputs)")
    if fig.mass_margin is not None and p.get("min_mass_margin") is not None:
        check(fig.mass_margin < p["min_mass_margin"],
              f"Mass margin {fig.mass_margin:.0%} is below {p['min_mass_margin']:.0%}")
    if fig.total_cost is not None and fig.cost_budget is not None:
        check(fig.total_cost > fig.cost_budget,
              f"Total cost ${fig.total_cost:,.2f} is over the ${fig.cost_budget:,.0f} cost budget")
    if fig.energy_margin is not None and p.get("min_energy_margin") is not None:
        check(fig.energy_margin < p["min_energy_margin"],
              f"Energy margin {fig.energy_margin:.0%} is below {p['min_energy_margin']:.0%}")
    if fig.torquer_current_a is not None and p.get("torquer_driver_max_a") is not None:
        check(fig.torquer_current_a > p["torquer_driver_max_a"],
              f"Torquer current {fig.torquer_current_a:.2f} A is above the torquer driver's "
              f"{p['torquer_driver_max_a']:g} A per channel")
    if fig.cage_current_a is not None and p.get("cage_driver_max_a") is not None:
        check(fig.cage_current_a > p["cage_driver_max_a"],
              f"Cage current {fig.cage_current_a:.2f} A is above the cage driver's {p['cage_driver_max_a']:g} A limit")
    if fig.cage_power_total_w is not None and p.get("cage_supply_max_w") is not None:
        check(fig.cage_power_total_w > p["cage_supply_max_w"],
              f"Cage power {fig.cage_power_total_w:.1f} W is above the {p['cage_supply_max_w']:g} W supply")
    downlink = next((r.duration_min for r in fig.phase_rows if r.mode == "Downlink"), None)
    if fig.downlink_time_min is not None and downlink is not None:
        check(fig.downlink_time_min > downlink,
              f"Downlinking one run takes {fig.downlink_time_min:.1f} min, longer than the {downlink:g} min downlink phase")
    return out


def _requirement_warnings():
    out = []
    reqs = list(m.Requirement.objects.all())
    live = {r.code for r in reqs}
    satisfied = set(m.Link.objects.filter(kind__in=("satisfies", "implements", "constrains"))
                    .values_list("target_ref", flat=True))
    parents_in_use = {c for r in reqs for c in parent_codes(r)}
    for r in reqs:
        parents = parent_codes(r)
        if r.type != "Objective" and not any(c in live for c in parents):
            out.append(Warning("orphan", r.ref, f"{r.code} has no parent"))
        if r.code not in parents_in_use and r.ref not in satisfied:
            out.append(Warning("gap", r.ref, f"{r.code}: nothing satisfies it and nothing traces from it"))
        out += [Warning("requirement", r.ref, f"{r.code} {w}") for w in requirement_warnings(r)]
    return out


def dashboard_warnings(fig):
    return _threshold_warnings(fig) + _requirement_warnings()
