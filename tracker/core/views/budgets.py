"""Budgets and calculators: editable inputs beside the computed figures."""
from django.shortcuts import render

from .. import models as m
from ..calc import compute_figures
from ..registry import KINDS
from .display import column_label, fmt_number, fmt_pct, fmt_sig
from .items import row_context


def _table(slug, queryset, fig):
    spec = KINDS[slug]
    return {"spec": spec, "columns": [column_label(spec.model, c) for c in spec.list_fields],
            "rows": [row_context(spec, obj, fig) for obj in queryset]}


def budgets(request):
    f = compute_figures()
    mass_rows = [{"name": r.name, "allocation": fmt_number(r.allocation_g), "estimate": fmt_number(r.estimate_g),
                  "margin": fmt_number(r.margin_g), "pct": fmt_pct(r.margin_pct),
                  "sub": m.Subsystem.objects.get(name=r.name)} for r in f.mass_rows]
    totals = {k: {mode: fmt_number(v, 0) for mode, v in d.items()}
              for k, d in (("subtotal", f.load_subtotal_mw), ("losses", f.conversion_losses_mw),
                           ("battery", f.battery_total_mw))}
    phases = [{"mode": p.mode, "duration": fmt_number(p.duration_min), "power": fmt_number(p.power_mw, 0),
               "energy": fmt_number(p.energy_mwh, 1)} for p in f.phase_rows]
    cost_rows = [{"name": n, "cost": fmt_number(c, 2), "share": fmt_pct(s)} for n, c, s in f.cost_by_subsystem if c]
    return render(request, "core/budgets.html", {
        "f": f,
        "inputs": _table("parameters", m.Parameter.objects.filter(group="budget"), f),
        "mass_rows": mass_rows,
        "mass_total": {"allocation": fmt_number(f.allocation_total_g), "estimate": fmt_number(f.spacecraft_mass_g),
                       "margin": fmt_number(None if f.allocation_total_g is None else f.allocation_total_g - f.spacecraft_mass_g),
                       "pct": fmt_pct((f.allocation_total_g - f.spacecraft_mass_g) / f.allocation_total_g
                                      if f.allocation_total_g else None),
                       "reserve": fmt_number(f.unallocated_reserve_g), "reserve_pct": fmt_pct(f.reserve_pct),
                       "limit": fmt_number(f.mass_limit_g)},
        "loads": _table("power-loads", m.PowerLoad.objects.all(), f),
        "power_totals": totals,
        "phases_table": _table("mode-phases", m.ModePhase.objects.all(), f),
        "phases": phases,
        "energy": {"total": fmt_number(f.energy_per_run_mwh, 1), "minutes": fmt_number(f.run_minutes),
                   "usable": fmt_number(f.usable_energy_mwh, 0), "margin": fmt_pct(f.energy_margin),
                   "runs": fmt_number(f.runs_per_charge)},
        "data_table": _table("data-sources", m.DataSource.objects.all(), f),
        "data": {"rate": fmt_number(f.data_rate_bps), "kb": fmt_number(f.data_per_run_kb, 1),
                 "lora": fmt_number(f.lora_bps), "downlink": fmt_number(f.downlink_time_min, 2)},
        "cost_rows": cost_rows,
        "cost": {"total": fmt_number(f.total_cost, 2), "budget": fmt_number(f.cost_budget, 2),
                 "remaining": fmt_number(f.cost_remaining, 2)},
    })


def _out(label, value, unit, note=""):
    return {"label": label, "value": fmt_sig(value, 4), "unit": unit, "note": note}


def calculators(request):
    f = compute_figures()
    sections = [
        {"title": "Torquer coil design (one coil)", "group": "torquer", "outputs": [
            _out("Coil area, A", f.coil_area_m2, "m²"),
            _out("Wire length", f.torquer_wire_length_m, "m"),
            _out("Resistance, R", f.torquer_resistance_ohm, "Ω"),
            _out("Current, I", f.torquer_current_a, "A", "Must stay under the DRV8833's 1.2 A per channel"),
            _out("Power per coil", f.torquer_power_w, "W", "Feeds the power budget"),
            _out("Dipole moment, m = NIA", f.dipole_am2, "A·m²"),
            _out("Wire mass per coil", f.torquer_wire_mass_g, "g"),
        ]},
        {"title": "Detumble time estimate", "group": "detumble", "outputs": [
            _out("Spacecraft mass", f.spacecraft_mass_g / 1000, "kg", "From Budgets (current estimate)"),
            _out("Moment of inertia, I", f.inertia_kgm2, "kg·m²", "Solid-cube approximation"),
            _out("Max torque, τ = mB", f.max_torque_nm, "N·m"),
            _out("Effective torque", f.effective_torque_nm, "N·m"),
            _out("Rate change, Δω", f.delta_omega_rad_s, "rad/s"),
            _out("Detumble time", f.detumble_time_s, "s", "Ideal; string torsion and air drag will lengthen it"),
            _out("Detumble time", f.detumble_time_min, "min"),
        ]},
        {"title": "Helmholtz cage (one axis pair, square coils)", "group": "cage", "outputs": [
            _out("Coil spacing", f.cage_spacing_m, "m", "Optimal spacing for a square Helmholtz pair"),
            _out("Field per amp (pair)", f.cage_field_per_amp, "T/A", "Field at the center from both coils"),
            _out("Required current", f.cage_current_a, "A", "Check against the DRV8871's ~2 A default limit"),
            _out("Wire length (pair)", f.cage_wire_length_m, "m"),
            _out("Resistance (pair, in series)", f.cage_resistance_ohm, "Ω"),
            _out("Voltage needed", f.cage_voltage_v, "V"),
            _out("Power per axis", f.cage_power_axis_w, "W"),
            _out("Wire mass, 3 axes", f.cage_wire_mass_kg, "kg", "Approximate: assumes all three pairs are the same size"),
            _out("Wire needed, 3 axes", f.cage_wire_lb, "lb", "Sets the buy quantity of P-17 on Parts"),
            _out("Total power, 3 axes", f.cage_power_total_w, "W", "Compare with the 12 V 5 A (60 W) supply"),
        ]},
    ]
    for s in sections:
        s["inputs"] = _table("parameters", m.Parameter.objects.filter(group=s["group"]), f)
    thresholds = _table("parameters", m.Parameter.objects.filter(group="threshold"), f)
    return render(request, "core/calculators.html", {"sections": sections, "thresholds": thresholds})
