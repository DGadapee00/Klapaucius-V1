"""Workflow pages: needs review, change requests, change log, schedule and gates, interface agreement."""
import datetime
import re
from collections import OrderedDict

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .. import control, gates
from .. import models as m
from ..context import change_context
from ..registry import MODELS, SPEC_FOR_KIND, parse_ref, resolve, url_for, url_for_ref
from ..ripple import clear_flag, open_flags
from ..rules import valid_code
from .budgets import _table
from .common import error_page


def _safe_next(request, default):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return default


# --- Needs review -------------------------------------------------------------------------------

def review_list(request):
    role = request.GET.get("role", "")
    groups = OrderedDict()
    for f in open_flags().order_by("target_ref", "-created"):
        groups.setdefault(f.target_ref, []).append(f)
    rows = []
    for ref, flags in groups.items():
        item = resolve(ref, include_deleted=True)
        owner = item.owner_role_name() if item is not None else ""
        if role and owner != role:
            continue
        rows.append({"ref": ref, "url": url_for(item) if item is not None else None, "owner": owner,
                     "flags": flags})
    return render(request, "core/review.html", {
        "rows": rows, "role": role, "roles": m.Role.objects.values_list("name", flat=True)})


@require_POST
def review_clear(request, flag_id):
    flag = get_object_or_404(m.ReviewFlag, pk=flag_id, cleared_at=None)
    clear_flag(flag, request.POST.get("note", "").strip())
    messages.success(request, f"Cleared the flag on {flag.target_ref}.")
    return redirect(_safe_next(request, "/review/"))


# --- Change requests ----------------------------------------------------------------------------

def cr_list(request):
    return render(request, "core/cr_list.html", {"crs": m.ChangeRequest.objects.all()})


def _shape(code):
    return re.sub(r"\d+", "#", code)


def _well_formed_new(kind, code):
    """A code that could name a new item: requirements follow the ID rules; other kinds follow
    the shape of their existing codes (P-07 → P-#). Kinds whose codes are names accept any name."""
    if kind == "requirement":
        return valid_code(code)
    model = MODELS[kind]
    if model.CODE_FIELD == "pk":
        return False
    existing = [str(c) for c in model.all_objects.values_list(model.CODE_FIELD, flat=True)]
    if not any(re.search(r"\d", c) for c in existing):
        return bool(code.strip())
    return _shape(code) in {_shape(c) for c in existing}


def _parse_refs(text):
    refs, errors = [], []
    for line in text.splitlines():
        ref = line.strip()
        if not ref or ref in refs:
            continue
        try:
            kind, code = parse_ref(ref)
        except ValueError:
            errors.append(f"{ref!r} isn't an item reference; write it as kind:code, e.g. part:P-07.")
            continue
        if resolve(ref) is None and not _well_formed_new(kind, code):
            errors.append(f"{ref} doesn't exist and isn't a well-formed ID for a new {kind}.")
            continue
        refs.append(ref)
    if not refs and not errors:
        errors.append("List at least one affected item.")
    return refs, errors


def cr_new(request):
    if request.method == "POST":
        data = {k: request.POST.get(k, "").strip() for k in ("title", "reason", "refs")}
        refs, errors = _parse_refs(data["refs"])
        if not data["title"]:
            errors.insert(0, "Give the change request a title.")
        if not errors:
            with change_context(reason=data["reason"]):
                cr = control.create_cr(data["title"], data["reason"], refs)
            messages.success(request, f"Created {cr.code} as a Draft. Submit it when the list is complete.")
            return redirect(f"/cr/{cr.code}/")
        return render(request, "core/cr_form.html", {"data": data, "errors": errors}, status=400)
    data = {"title": "", "reason": "", "refs": request.GET.get("ref", "")}
    return render(request, "core/cr_form.html", {"data": data, "errors": []})


def _edit_url(ref, cr):
    item = resolve(ref)
    if item is None:
        kind, _code = parse_ref(ref)
        spec = SPEC_FOR_KIND.get(kind)
        return f"/{spec.slug}/new/?cr={cr.code}" if spec else None
    url = url_for(item)
    if isinstance(item, m.Evidence) or url is None:
        return url
    return f"{url}edit/?cr={cr.code}"


def cr_detail(request, code):
    cr = get_object_or_404(m.ChangeRequest, code=code)
    affected = []
    for ref in cr.affected_refs:
        item = resolve(ref)
        affected.append({
            "ref": ref, "exists": item is not None, "url": url_for_ref(ref),
            "edit_url": _edit_url(ref, cr) if cr.state == "Approved" else None,
        })
    signoffs = list(cr.signoffs.select_related("role"))
    signed = {s.role.name for s in signoffs if s.decision == "Approve"}
    roles = [{"name": r, "signoff": next((s for s in signoffs if s.role.name == r), None)}
             for r in cr.required_roles]
    entries = cr.entries.exclude(ref=cr.ref).order_by("timestamp", "id")
    return render(request, "core/cr_detail.html", {
        "cr": cr, "affected": affected, "roles": roles, "signoffs": signoffs,
        "unsigned": [r for r in cr.required_roles if r not in signed],
        "entries": [{"e": e, "url": url_for_ref(e.ref)} for e in entries],
        "history": cr.entries.filter(ref=cr.ref).order_by("timestamp", "id"),
    })


def _cr_action(request, code, action, success):
    cr = get_object_or_404(m.ChangeRequest, code=code)
    try:
        action(cr)
    except ValidationError as exc:
        return error_page(request, f"Couldn't update {cr.code}", exc, f"/cr/{cr.code}/")
    cr.refresh_from_db()
    messages.success(request, success(cr))
    return redirect(f"/cr/{cr.code}/")


@require_POST
def cr_submit(request, code):
    return _cr_action(request, code, control.submit,
                      lambda cr: f"Submitted {cr.code}; it needs sign-off from {', '.join(cr.required_roles)}.")


@require_POST
def cr_sign(request, code):
    p = request.POST

    def do(cr):
        if not p.get("person", "").strip():
            raise ValidationError("Enter the name of the person signing.")
        control.sign(cr, p.get("role", ""), p.get("person", "").strip(), p.get("decision", ""),
                     p.get("comment", "").strip())

    return _cr_action(request, code, do, lambda cr: f"Recorded the sign-off. {cr.code} is {cr.state}.")


@require_POST
def cr_implement(request, code):
    return _cr_action(request, code, control.implement, lambda cr: f"{cr.code} is Implemented.")


# --- Change log ---------------------------------------------------------------------------------

def change_log(request):
    g = request.GET
    qs = m.ChangeEntry.objects.select_related("change_request")
    if g.get("kind"):
        qs = qs.filter(ref__startswith=f"{g['kind']}:")
    if g.get("cr"):
        qs = qs.filter(change_request__code=g["cr"])
    if g.get("since"):
        try:
            qs = qs.filter(timestamp__date__gte=datetime.date.fromisoformat(g["since"]))
        except ValueError:
            messages.error(request, f"'{g['since']}' isn't a date (use YYYY-MM-DD); showing all dates.")
    entries = list(qs)
    if g.get("subsystem"):
        cache = {}

        def sub_of(ref):
            if ref not in cache:
                item = resolve(ref, include_deleted=True)
                cache[ref] = item.subsystem_name() if item is not None else None
            return cache[ref]

        entries = [e for e in entries if sub_of(e.ref) == g["subsystem"]]
    page = Paginator(entries, 100).get_page(g.get("page"))
    rows = [{"e": e, "url": url_for_ref(e.ref)} for e in page.object_list]
    params = g.copy()
    params.pop("page", None)
    return render(request, "core/log.html", {
        "page": page, "rows": rows, "filters": g, "query": params.urlencode(),
        "kinds": sorted(MODELS), "subsystems": m.Subsystem.objects.values_list("name", flat=True),
    })


# --- Schedule and gates -------------------------------------------------------------------------

def schedule(request):
    frozen = set(m.Baseline.objects.values_list("review", flat=True))
    gate_links = [{"review": ms.review, "name": ms.name} for ms in m.Milestone.objects.all()
                  if ms.review in gates.FREEZABLE and ms.review not in frozen]
    return render(request, "core/schedule.html", {
        "table": _table("milestones", m.Milestone.objects.all(), None), "gate_links": gate_links,
        "baselines": m.Baseline.objects.all(),
    })


def gate(request, review):
    if review not in gates.FREEZABLE:
        return error_page(request, f"No gate for {review}",
                          ValidationError(f"{review} has nothing to freeze in the app; mark its milestone Done "
                                          "on the schedule instead."), "/schedule/")
    if m.Baseline.objects.filter(review=review).exists():
        return error_page(request, f"{review} is already frozen",
                          ValidationError(f"{review} was frozen already; changes now go through change requests."),
                          "/schedule/")
    waivers, unwaived, status = {}, set(), 200
    if request.method == "POST":
        waivers = {k[len("waiver:"):]: v.strip() for k, v in request.POST.items() if k.startswith("waiver:")}
        try:
            gates.freeze(review, waivers)
        except gates.GateBlocked as exc:
            unwaived = {b.key for b in exc.blockers}
            status = 400
            messages.error(request, f"{len(unwaived)} item(s) are neither resolved nor waived. "
                                    "Fix them, or give a waiver reason for each one that can be waived.")
        except ValidationError as exc:
            status = 400
            for msg in exc.messages:
                messages.error(request, f"The freeze was undone: {msg}")
        else:
            messages.success(request, f"Froze {review} and recorded its baseline.")
            return redirect("/schedule/")
    blockers = gates.gate_check(review)
    rows = [{"b": b, "url": url_for_ref(b.ref), "waiver": waivers.get(b.key, ""), "missing": b.key in unwaived}
            for b in blockers]
    return render(request, "core/gate.html", {
        "review": review, "rows": rows, "count": len(gates.items_frozen_by(review)),
    }, status=status)


# --- Interface agreement ------------------------------------------------------------------------

def interface_agree(request, pk):
    iface = get_object_or_404(m.Interface.objects, pk=pk)
    errors, data = [], {"person_from": "", "person_to": ""}
    if request.method == "POST":
        data = {k: request.POST.get(k, "").strip() for k in data}
        signoffs = [(iface.owner_from.name, data["person_from"]), (iface.owner_to.name, data["person_to"])]
        try:
            control.agree_interface(iface, signoffs)
        except ValidationError as exc:
            errors = list(exc.messages)
        else:
            messages.success(request, f"{iface.code} is Agreed; changes to it now need a change request.")
            return redirect(url_for(iface))
    return render(request, "core/agree.html", {"iface": iface, "data": data, "errors": errors},
                  status=400 if errors else 200)
