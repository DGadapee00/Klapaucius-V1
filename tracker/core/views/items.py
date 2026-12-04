"""List, quick-edit, create, detail and delete pages for every kind of item."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.forms.models import model_to_dict
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .. import models as m
from ..calc import compute_figures
from ..gates import baseline_diff
from ..links import STORED_KINDS, add_link, all_links, remove_link
from ..registry import KINDS, MODELS, url_for, url_for_ref
from ..ripple import open_flags
from ..forms import form_class_for
from .common import edit_context, error_messages, error_page, frozen_ref
from .display import cell, column_label


def _spec(slug):
    spec = KINDS.get(slug)
    if spec is None:
        raise Http404(f"No such page: {slug}")
    return spec


def _filtered(spec, params):
    qs = spec.model.objects.all()
    for key, value in params.items():
        try:
            f = spec.model._meta.get_field(key)
        except Exception:
            continue
        if f.is_relation:
            qs = qs.filter(**{f"{key}__{f.related_model.CODE_FIELD}": value})
        elif key != "deleted":
            qs = qs.filter(**{key: value})
    return qs


def row_context(spec, obj, fig):
    return {
        "obj": obj,
        "cells": [cell(obj, name, fig) for name in spec.list_fields],
        "frozen": obj.is_frozen(),
        "detail_url": url_for(obj),
        "edit_url": f"/{spec.slug}/{obj.pk}/edit/",
        "flags": open_flags(obj.ref).count(),
    }


def _fig_if_needed(spec):
    return compute_figures() if spec.computed else None


def list_view(request, slug):
    spec = _spec(slug)
    fig = _fig_if_needed(spec)
    rows = [row_context(spec, obj, fig) for obj in _filtered(spec, request.GET)]
    return render(request, "core/list.html", {
        "spec": spec, "rows": rows, "columns": [column_label(spec.model, c) for c in spec.list_fields],
        "filters": {k: v for k, v in request.GET.items()},
    })


def _row_field_names(spec):
    return [n for n in spec.list_fields if not n.startswith("=") and n in spec.form_fields]


def _initial_data(spec, obj):
    data = {}
    for name, value in model_to_dict(obj, fields=spec.form_fields).items():
        if isinstance(value, bool):
            if value:
                data[name] = "on"
        elif value is not None:
            data[name] = value
    return data


def _save_form(request, spec, form, was_frozen):
    """Validate and save; returns the saved object or None (errors added to the form)."""
    if not form.is_valid():
        return None
    reason = form.cleaned_data.get("reason", "").strip()
    if was_frozen and not reason:
        form.add_error("reason", "Give a reason: this item is frozen.")
        return None
    obj = form.save(commit=False)
    try:
        with edit_context(request, reason):
            obj.save()
    except ValidationError as exc:
        form.frozen_ref = frozen_ref(exc)
        for msg in error_messages(exc):
            form.add_error(None, msg)
        return None
    return obj


def _render_row_form(request, spec, obj, form, status=200):
    return render(request, "core/partials/row_form.html", {
        "spec": spec, "obj": obj, "form": form, "row_fields": [form[n] for n in _row_field_names(spec)],
        "colspan": len(spec.list_fields) + 1, "frozen_ref": getattr(form, "frozen_ref", None),
        "cr": request.GET.get("cr", ""),
    }, status=status)


def edit_view(request, slug, pk):
    spec = _spec(slug)
    obj = get_object_or_404(spec.model.objects, pk=pk)
    form_class = form_class_for(spec)
    row = request.GET.get("row") == "1"
    if request.method == "POST":
        was_frozen = obj.is_frozen()
        if row:
            data = _initial_data(spec, obj)
            data.update({k: v for k, v in request.POST.items() if k in spec.form_fields or k == "reason"})
        else:
            data = request.POST
        form = form_class(data, instance=obj)
        saved = _save_form(request, spec, form, was_frozen)
        if saved is None:
            obj = spec.model.objects.get(pk=pk)
            if row:
                return _render_row_form(request, spec, obj, form, status=400)
            return _render_form(request, spec, form, obj, status=400)
        if row:
            fig = _fig_if_needed(spec)
            return render(request, "core/partials/row.html", {"row": row_context(spec, saved, fig), "spec": spec})
        messages.success(request, f"Saved {saved.code}.")
        return redirect(url_for(saved))
    form = form_class(instance=obj)
    if row:
        return _render_row_form(request, spec, obj, form)
    return _render_form(request, spec, form, obj)


def _render_form(request, spec, form, obj=None, status=200):
    return render(request, "core/form.html", {
        "spec": spec, "form": form, "obj": obj, "frozen_ref": getattr(form, "frozen_ref", None),
        "cr": request.GET.get("cr", ""),
    }, status=status)


def create_view(request, slug):
    spec = _spec(slug)
    form_class = form_class_for(spec)
    if request.method == "POST":
        form = form_class(request.POST)
        saved = _save_form(request, spec, form, was_frozen=False)
        if saved is None:
            return _render_form(request, spec, form, status=400)
        messages.success(request, f"Added {saved.code}.")
        return redirect(url_for(saved))
    return _render_form(request, spec, form_class(initial=request.GET.dict()))


def _link_rows(ref):
    rows = {"upstream": [], "downstream": []}
    for v in all_links(ref):
        rows[v.direction].append({"view": v, "url": url_for_ref(v.other_ref)})
    return rows


def detail_view(request, slug, pk):
    spec = _spec(slug)
    obj = get_object_or_404(spec.model.all_objects, pk=pk)
    fields = []
    for f in spec.model.logged_fields():
        if f.name == "deleted":
            continue
        html, css = cell(obj, f.name, None) if not f.name.startswith("=") else ("", "")
        fields.append((str(f.verbose_name), html, css))
    baselines = []
    for b in m.Baseline.objects.all():
        if obj.ref in b.snapshot:
            baselines.append((b, baseline_diff(b, obj)))
    all_refs = [o.ref for model in MODELS.values() if model is not m.Evidence for o in model.objects.all()]
    context = {
        "spec": spec, "obj": obj, "fields": fields, "links": _link_rows(obj.ref),
        "flags": m.ReviewFlag.objects.filter(target_ref=obj.ref),
        "history": m.ChangeEntry.objects.filter(ref=obj.ref).select_related("change_request")[:200],
        "baselines": baselines, "link_kinds": STORED_KINDS, "all_refs": all_refs,
        "evidence": obj.evidence.filter(deleted=False) if isinstance(obj, m.Requirement) else None,
    }
    if isinstance(obj, m.Requirement):
        from ..rules import requirement_warnings

        context["warnings"] = requirement_warnings(obj)
    return render(request, "core/detail.html", context)


@require_POST
def delete_view(request, slug, pk):
    spec = _spec(slug)
    obj = get_object_or_404(spec.model.objects, pk=pk)
    try:
        with edit_context(request, request.POST.get("reason", "")):
            obj.soft_delete()
    except ValidationError as exc:
        return error_page(request, f"Can't delete {obj.code}", exc, url_for(obj))
    messages.success(request, f"Deleted {obj.code}. Its ID stays reserved.")
    return redirect(f"/{spec.slug}/")


@require_POST
def link_add_view(request, slug, pk):
    spec = _spec(slug)
    obj = get_object_or_404(spec.model.objects, pk=pk)
    other = request.POST.get("other", "").strip()
    source, target = (obj.ref, other) if request.POST.get("direction") != "downstream" else (other, obj.ref)
    try:
        with edit_context(request, request.POST.get("reason", "")):
            add_link(request.POST.get("kind", ""), source, target, note=request.POST.get("note", ""))
    except ValidationError as exc:
        return error_page(request, "Couldn't add the link", exc, url_for(obj))
    messages.success(request, f"Linked {source} {request.POST.get('kind')} {target}.")
    return redirect(url_for(obj))


@require_POST
def link_remove_view(request, link_id):
    link = get_object_or_404(m.Link, pk=link_id)
    with edit_context(request, request.POST.get("reason", "")):
        remove_link(link)
    messages.success(request, f"Removed link {link}.")
    return redirect(request.POST.get("next") or url_for_ref(link.source_ref) or "/")


@require_POST
def evidence_add_view(request, slug, pk):
    obj = get_object_or_404(m.Requirement.objects, pk=pk)
    try:
        with edit_context(request, request.POST.get("reason", "")):
            m.Evidence(requirement=obj, title=request.POST.get("title", "").strip(),
                       url=request.POST.get("url", "").strip()).save()
    except ValidationError as exc:
        return error_page(request, "Couldn't add the evidence", exc, url_for(obj))
    return redirect(url_for(obj))


@require_POST
def operator_view(request):
    request.session["operator"] = request.POST.get("name", "").strip() or "Operator"
    return redirect(request.POST.get("next") or "/")
