"""Every figure the Sheet computed, ported from its formulas (revision 12).

Each figure is None when an input is missing or a division by zero makes it
undefined; pages show "—" for None.
"""
import math
from dataclasses import dataclass, field

from . import models as m

MU0 = 4 * math.pi * 1e-7
MODES = ("Idle", "Detumble", "Downlink")
FORM_FACTOR_MASS_KG = {1.0: 2, 1.5: 3, 2.0: 4}


def _f(fn):
    """Evaluate fn(); undefined arithmetic (None inputs, /0) gives None."""
    try:
        return fn()
    except (ZeroDivisionError, TypeError, ValueError, OverflowError):
        return None


@dataclass(frozen=True)
class MassRow:
    name: str
    allocation_g: float | None
    estimate_g: float
    margin_g: float | None
    margin_pct: float | None


@dataclass(frozen=True)
class PowerRow:
    component: str
    subsystem: str
    idle: float | None
    detumble: float | None
    downlink: float | None
    note: str


@dataclass(frozen=True)
class PhaseRow:
    mode: str
    duration_min: float
    power_mw: float | None
    energy_mwh: float | None


@dataclass(frozen=True)
class Figures:
    params: dict
    mass_limit_g: float | None
    cost_budget: float | None
    total_cost: float | None
    cost_remaining: float | None
    parts_received: int
    parts_total: int
    cost_by_subsystem: list
    spacecraft_mass_g: float
    mass_margin: float | None
    mass_rows: list
    allocation_total_g: float
    unallocated_reserve_g: float | None
    reserve_pct: float | None
    coil_area_m2: float | None
    torquer_wire_length_m: float | None
    torquer_resistance_ohm: float | None
    torquer_current_a: float | None
    torquer_power_w: float | None
    dipole_am2: float | None
    torquer_wire_mass_g: float | None
    inertia_kgm2: float | None
    max_torque_nm: float | None
    effective_torque_nm: float | None
    delta_omega_rad_s: float | None
    detumble_time_s: float | None
    detumble_time_min: float | None
    power_rows: list
    load_subtotal_mw: dict
    conversion_losses_mw: dict
    battery_total_mw: dict
    phase_rows: list
    run_minutes: float
    energy_per_run_mwh: float | None
    usable_energy_mwh: float | None
    energy_margin: float | None
    runs_per_charge: int | None
    data_rate_bps: float
    data_per_run_kb: float | None
    lora_bps: float | None
    downlink_time_min: float | None
    cage_spacing_m: float | None
    cage_field_per_amp: float | None
    cage_current_a: float | None
    cage_wire_length_m: float | None
    cage_resistance_ohm: float | None
    cage_voltage_v: float | None
    cage_power_axis_w: float | None
    cage_wire_mass_kg: float | None
    cage_wire_lb: float | None
    cage_power_total_w: float | None
    requirements_count: int
    verified_count: int
    interfaces_agreed: int
    interfaces_total: int
    open_risks: int
    high_risks: int
    tools_ready: int
    tools_total: int
    next_milestone: str
    part_costs: dict = field(default_factory=dict)


def _buy_qty(part, cage_wire_lb):
    if part.buy_qty_formula == "cage_wire_lb_roundup":
        return _f(lambda: math.ceil(cage_wire_lb))
    return part.buy_qty


def part_buy_qty(part, fig):
    return _buy_qty(part, fig.cage_wire_lb)


def part_total_cost(part, fig):
    return fig.part_costs.get(part.code) if part.code in fig.part_costs else _f(
        lambda: _buy_qty(part, fig.cage_wire_lb) * part.unit_cost)


def part_flight_mass(part):
    return part.flight_qty * part.unit_mass_g


def compute_figures() -> Figures:
    p = {x.key: x.value for x in m.Parameter.objects.all()}
    g = p.get
    subsystems = list(m.Subsystem.objects.select_related("lead"))
    parts = list(m.Part.objects.select_related("subsystem"))

    # Torquer coil
    coil_area = _f(lambda: g("torquer_side_m") ** 2)
    t_len = _f(lambda: g("torquer_turns") * 4 * g("torquer_side_m"))
    t_res = _f(lambda: t_len * g("torquer_wire_ohm_per_m"))
    t_cur = _f(lambda: g("torquer_drive_v") / t_res)
    t_pow = _f(lambda: g("torquer_drive_v") * t_cur)
    dipole = _f(lambda: g("torquer_turns") * t_cur * coil_area)
    t_mass = _f(lambda: t_len * g("torquer_wire_g_per_m"))

    # Helmholtz cage (square coils)
    a = g("cage_side_m")
    spacing = _f(lambda: 0.5445 * a)
    fpa = _f(lambda: 2 * MU0 * g("cage_turns") * a ** 2
             / (2 * math.pi * ((spacing / 2) ** 2 + a ** 2 / 4) * math.sqrt((spacing / 2) ** 2 + a ** 2 / 2)))
    c_cur = _f(lambda: g("cage_target_field_ut") * 1e-6 / fpa)
    c_len = _f(lambda: 2 * g("cage_turns") * 4 * a)
    c_res = _f(lambda: c_len * g("cage_wire_ohm_per_m"))
    c_volt = _f(lambda: c_cur * c_res)
    c_pow = _f(lambda: c_cur * c_volt)
    c_wire_kg = _f(lambda: 3 * c_len * g("cage_wire_g_per_m") / 1000)
    c_wire_lb = _f(lambda: c_wire_kg / 0.4536)

    # Parts: cost and mass
    part_costs = {pt.code: _f(lambda pt=pt: _buy_qty(pt, c_wire_lb) * pt.unit_cost) for pt in parts}
    total_cost = _f(lambda: sum(part_costs.values()))
    cost_budget = g("cost_budget")
    cost_by_subsystem = []
    for s in subsystems:
        cost = _f(lambda s=s: sum(part_costs[pt.code] for pt in parts if pt.subsystem_id == s.id))
        cost_by_subsystem.append((s.name, cost, _f(lambda c=cost: c / total_cost)))

    flight_ids = {s.id for s in subsystems if s.is_flight}
    mass = sum(part_flight_mass(pt) for pt in parts if pt.subsystem_id in flight_ids)
    mass_limit = _f(lambda: FORM_FACTOR_MASS_KG.get(float(g("form_factor_u")), 6) * 1000)
    mass_rows = []
    for s in subsystems:
        if not s.is_flight:
            continue
        est = sum(part_flight_mass(pt) for pt in parts if pt.subsystem_id == s.id)
        alloc = s.mass_allocation_g
        margin = _f(lambda alloc=alloc, est=est: alloc - est)
        pct = None if not alloc else _f(lambda: margin / alloc)
        mass_rows.append(MassRow(s.name, alloc, est, margin, pct))
    alloc_total = sum(r.allocation_g or 0 for r in mass_rows)
    reserve = _f(lambda: mass_limit - alloc_total)

    # Detumble
    inertia = _f(lambda: (mass / 1000) * g("cube_side_m") ** 2 / 6)
    max_torque = _f(lambda: dipole * g("field_ut") * 1e-6)
    eff_torque = _f(lambda: max_torque * g("torquer_duty") * g("geometry_factor"))
    d_omega = _f(lambda: (g("initial_rate_dps") - g("final_rate_dps")) * math.pi / 180)
    det_s = _f(lambda: inertia * d_omega / eff_torque)

    # Power by mode
    power_rows = []
    for pl in m.PowerLoad.objects.select_related("subsystem"):
        det = pl.detumble_mw
        if pl.formula == "torquers_detumble":
            det = _f(lambda: 3 * t_pow * 1000 * g("torquer_duty"))
        power_rows.append(PowerRow(pl.component, pl.subsystem.name, pl.idle_mw, det, pl.downlink_mw, pl.note))
    keys = {"Idle": "idle", "Detumble": "detumble", "Downlink": "downlink"}
    subtotal = {mode: _f(lambda k=k: sum(getattr(r, k) for r in power_rows)) for mode, k in keys.items()}
    losses = {mode: _f(lambda v=v: v * (1 / g("regulator_efficiency") - 1)) for mode, v in subtotal.items()}
    battery = {mode: _f(lambda mode=mode: subtotal[mode] + losses[mode]) for mode in keys}

    # Energy per run
    phases = list(m.ModePhase.objects.all())
    phase_rows = []
    for ph in phases:
        pw = battery.get(ph.mode)
        phase_rows.append(PhaseRow(ph.mode, ph.duration_min, pw, _f(lambda ph=ph, pw=pw: ph.duration_min / 60 * pw)))
    run_minutes = sum(ph.duration_min for ph in phases)
    energy = _f(lambda: sum(r.energy_mwh for r in phase_rows))
    usable = _f(lambda: g("battery_capacity_mah") * g("battery_voltage_v") * g("usable_dod"))
    e_margin = _f(lambda: 1 - energy / usable)
    runs = _f(lambda: math.floor(usable / energy))

    # Data
    rate = sum(d.channels * d.bits * d.rate_hz for d in m.DataSource.objects.all())
    detumble_min = next((ph.duration_min for ph in phases if ph.mode == "Detumble"), None)
    kb = _f(lambda: rate * detumble_min * 60 / 8 / 1000)
    lora = g("lora_throughput_bps")
    dl = _f(lambda: kb * 1000 * 8 / lora / 60)

    # Counts
    reqs = m.Requirement.objects
    ifs = m.Interface.objects
    risks = list(m.Risk.objects.all())
    tools = m.SoftwareTool.objects
    next_ms = m.Milestone.objects.exclude(status="Done").order_by("order", "id").first()

    return Figures(
        params=p,
        mass_limit_g=mass_limit,
        cost_budget=cost_budget,
        total_cost=total_cost,
        cost_remaining=_f(lambda: cost_budget - total_cost),
        parts_received=sum(1 for pt in parts if pt.status == "Received"),
        parts_total=len(parts),
        cost_by_subsystem=cost_by_subsystem,
        spacecraft_mass_g=mass,
        mass_margin=_f(lambda: 1 - mass / mass_limit),
        mass_rows=mass_rows,
        allocation_total_g=alloc_total,
        unallocated_reserve_g=reserve,
        reserve_pct=_f(lambda: reserve / mass_limit),
        coil_area_m2=coil_area,
        torquer_wire_length_m=t_len,
        torquer_resistance_ohm=t_res,
        torquer_current_a=t_cur,
        torquer_power_w=t_pow,
        dipole_am2=dipole,
        torquer_wire_mass_g=t_mass,
        inertia_kgm2=inertia,
        max_torque_nm=max_torque,
        effective_torque_nm=eff_torque,
        delta_omega_rad_s=d_omega,
        detumble_time_s=det_s,
        detumble_time_min=_f(lambda: det_s / 60),
        power_rows=power_rows,
        load_subtotal_mw=subtotal,
        conversion_losses_mw=losses,
        battery_total_mw=battery,
        phase_rows=phase_rows,
        run_minutes=run_minutes,
        energy_per_run_mwh=energy,
        usable_energy_mwh=usable,
        energy_margin=e_margin,
        runs_per_charge=runs,
        data_rate_bps=rate,
        data_per_run_kb=kb,
        lora_bps=lora,
        downlink_time_min=dl,
        cage_spacing_m=spacing,
        cage_field_per_amp=fpa,
        cage_current_a=c_cur,
        cage_wire_length_m=c_len,
        cage_resistance_ohm=c_res,
        cage_voltage_v=c_volt,
        cage_power_axis_w=c_pow,
        cage_wire_mass_kg=c_wire_kg,
        cage_wire_lb=c_wire_lb,
        cage_power_total_w=_f(lambda: 3 * c_pow),
        requirements_count=reqs.count(),
        verified_count=reqs.filter(status="Verified").count(),
        interfaces_agreed=ifs.filter(status="Agreed").count(),
        interfaces_total=ifs.count(),
        open_risks=sum(1 for r in risks if r.status == "Open"),
        high_risks=sum(1 for r in risks if r.score >= 15 and r.status != "Closed"),
        tools_ready=tools.filter(status="Ready").count(),
        tools_total=tools.count(),
        next_milestone=next_ms.name if next_ms else "All done",
        part_costs=part_costs,
    )
