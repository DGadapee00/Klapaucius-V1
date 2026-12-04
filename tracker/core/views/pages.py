"""Dashboard and the cross-cutting views: requirements tree, BOM, N², risk grid."""
from collections import OrderedDict

from django.shortcuts import render

from .. import models as m
from ..calc import compute_figures, part_buy_qty, part_flight_mass, part_total_cost
from ..registry import url_for, url_for_ref
from ..ripple import open_flags
from ..rules import parent_codes
from ..snapshot import last_snapshot_age_days
from ..warnings import dashboard_warnings
from .display import fmt_money, fmt_number, fmt_pct


def _of(a, b):
    return f"{a} of {b}"


def dashboard_tiles(f):
    return [
        [("Total cost ($)", fmt_money(f.total_cost, 0)), ("Cost budget ($)", fmt_money(f.cost_budget, 0)),
         ("Remaining ($)", fmt_money(f.cost_remaining, 0)), ("Parts received", _of(f.parts_received, f.parts_total)),
         ("Spacecraft mass (g)", fmt_number(f.spacecraft_mass_g, 0))],
        [("Mass margin vs limit", fmt_pct(f.mass_margin)),
         ("Detumble estimate (min)", fmt_number(f.detumble_time_min, 1)),
         ("Energy per run (mWh)", fmt_number(f.energy_per_run_mwh, 0)),
         ("Runs per charge", fmt_number(f.runs_per_charge)), ("Data per run (kB)", fmt_number(f.data_per_run_kb, 0))],
        [("Requirements", str(f.requirements_count)), ("Verified", str(f.verified_count)),
         ("Interfaces agreed", _of(f.interfaces_agreed, f.interfaces_total)), ("Open risks", str(f.open_risks)),
         ("High risks (score ≥ 15)", str(f.high_risks))],
        [("Software tools ready", _of(f.tools_ready, f.tools_total)),
         ("Cage power, 3 axes (W)", fmt_number(f.cage_power_total_w, 1)),
         ("Cage current per axis (A)", fmt_number(f.cage_current_a, 2)),
         ("Torquer dipole (A·m²)", fmt_number(f.dipole_am2, 3)), ("Next milestone", f.next_milestone)],
    ]


def dashboard(request):
    fig = compute_figures()
    grouped = OrderedDict()
    for flag in open_flags().order_by("target_ref", "-created"):
        grouped.setdefault(flag.target_ref, []).append(flag)
    review = [{"ref": ref, "url": url_for_ref(ref), "flags": flags} for ref, flags in grouped.items()]
    warnings = [{"w": w, "url": url_for_ref(w.ref) if w.ref else None} for w in dashboard_warnings(fig)]
    objective = m.Requirement.objects.filter(type="Objective").order_by("id").first()
    age = last_snapshot_age_days()
    return render(request, "core/dashboard.html", {
        "tiles": dashboard_tiles(fig), "review": review, "warnings": warnings,
        "open_crs": m.ChangeRequest.objects.filter(state__in=("Submitted", "Approved")),
        "objective": objective, "snapshot_age": age,
    })


def requirements_tree(request):
    reqs = list(m.Requirement.objects.all())
    by_code = {r.code: r for r in reqs}
    children = {r.code: [] for r in reqs}
    roots = []
    for r in reqs:
        parents = [c for c in parent_codes(r) if c in by_code]
        for c in parents:
            children[c].append(r)
        if not parents:
            roots.append(r)
    nodes = []

    def visit(req, depth, parent_code, path):
        others = [c for c in parent_codes(req) if c != parent_code and c in by_code]
        nodes.append({"req": req, "depth": depth, "indent": depth * 22, "url": url_for(req), "also": others})
        for child in children[req.code]:
            if child.code not in path:
                visit(child, depth + 1, req.code, path | {child.code})

    for root in roots:
        visit(root, 0, None, {root.code})
    return render(request, "core/req_tree.html", {"nodes": nodes})


def bom(request):
    fig = compute_figures()
    groups = []
    subsystems = sorted(m.Subsystem.objects.all(), key=lambda s: (not s.is_flight, s.id))
    for s in subsystems:
        parts = list(m.Part.objects.filter(subsystem=s))
        if not parts:
            continue
        rows = [{"part": p, "url": url_for(p), "buy_qty": part_buy_qty(p, fig),
                 "cost": part_total_cost(p, fig), "mass": part_flight_mass(p)} for p in parts]
        groups.append({
            "subsystem": s, "rows": rows,
            "cost": sum(r["cost"] or 0 for r in rows), "mass": sum(r["mass"] for r in rows),
        })
    return render(request, "core/bom.html", {"groups": groups, "fig": fig})


def n2(request):
    interfaces = list(m.Interface.objects.select_related("from_subsystem", "to_subsystem"))
    used = {i.from_subsystem_id for i in interfaces} | {i.to_subsystem_id for i in interfaces}
    names = [s.name for s in m.Subsystem.objects.filter(id__in=used).order_by("id")]
    matrix = {a: {b: 0 for b in names} for a in names}
    for i in interfaces:
        matrix[i.from_subsystem.name][i.to_subsystem.name] += 1
    rows = [{"name": a, "cells": [{"to": b, "count": matrix[a][b],
                                   "url": f"/interfaces/?from_subsystem={a}&to_subsystem={b}"} for b in names]}
            for a in names]
    return render(request, "core/n2.html", {"names": names, "rows": rows, "matrix": matrix})


def risk_grid(request):
    risks = list(m.Risk.objects.all())
    grid = []
    for likelihood in range(5, 0, -1):
        cells = []
        for consequence in range(1, 6):
            score = likelihood * consequence
            css = "risk-high" if score >= 15 else "risk-med" if score >= 8 else "risk-low"
            here = [r for r in risks if r.likelihood == likelihood and r.consequence == consequence]
            cells.append({"consequence": consequence, "risks": [r.code for r in here],
                          "items": [(r.code, url_for(r), r.status) for r in here], "css": css})
        grid.append({"likelihood": likelihood, "cells": cells})
    return render(request, "core/risk_grid.html", {"grid": grid})
