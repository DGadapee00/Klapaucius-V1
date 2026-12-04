"""How values look on pages."""
from django.db import models
from django.utils.html import format_html

from ..calc import part_flight_mass, part_total_cost


def fmt_number(value, digits=None):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "✓" if value else ""
    if isinstance(value, int):
        return f"{value:,}" if abs(value) >= 10000 else str(value)
    if isinstance(value, float):
        if digits is not None:
            return f"{value:.{digits}f}"
        if value.is_integer():
            return str(int(value))
        return f"{value:.6g}"
    return str(value)


def fmt_money(value, decimals=2):
    return "—" if value is None else f"${value:,.{decimals}f}"


def fmt_pct(value):
    return "—" if value is None else f"{value:.0%}"


def fmt_sig(value, sig=3):
    """Significant figures, as the Sheet's dashboard shows them."""
    if value is None:
        return "—"
    if value == 0:
        return "0"
    return f"{value:.{sig}g}" if abs(value) < 1e-3 or abs(value) >= 1e4 else _sig_fixed(value, sig)


def _sig_fixed(value, sig):
    import math

    digits = max(sig - int(math.floor(math.log10(abs(value)))) - 1, 0)
    return f"{value:.{digits}f}"


def status_class(value):
    return "st-" + str(value).lower().replace(" ", "-") if value else ""


COMPUTED = {
    "total_cost": ("Total cost ($)", lambda item, fig: fmt_number(part_total_cost(item, fig), 2)),
    "flight_mass": ("Flight mass (g)", lambda item, fig: fmt_number(part_flight_mass(item))),
    "score": ("Score", lambda item, fig: str(item.score)),
    "evidence": ("Evidence", lambda item, fig: ", ".join(e.title for e in item.evidence.filter(deleted=False))),
    "subsystem_cost": ("Cost ($)", lambda item, fig: fmt_number(
        next((c for n, c, _s in fig.cost_by_subsystem if n == item.name), None), 2)),
    "subsystem_mass": ("Flight mass (g)", lambda item, fig: fmt_number(
        next((r.estimate_g for r in fig.mass_rows if r.name == item.name), None))),
    "detumble_power": ("Detumble (mW)", lambda item, fig: fmt_number(
        next((r.detumble for r in fig.power_rows if r.component == item.component), None), 1)
        if item.formula else fmt_number(item.detumble_mw)),
    "data_rate": ("Data rate (bit/s)", lambda item, fig: fmt_number(item.channels * item.bits * item.rate_hz)),
}


def column_label(model, name):
    if name.startswith("="):
        return COMPUTED[name[1:]][0]
    return str(model._meta.get_field(name).verbose_name)


def cell(item, name, fig):
    """(html, css class) for one table cell."""
    if name.startswith("="):
        return COMPUTED[name[1:]][1](item, fig), "num"
    f = item._meta.get_field(name)
    if f.is_relation:
        related = getattr(item, name)
        return ("" if related is None else str(related.code)), ""
    value = getattr(item, name)
    if isinstance(f, models.URLField) and value:
        return format_html('<a href="{}" target="_blank" rel="noopener">link</a>', value), ""
    if name == "status":
        return str(value), status_class(value)
    if f.get_internal_type() == "DateField":
        return (value.isoformat() if value else ""), ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return fmt_number(value), "num"
    if value is None:
        return "", ""
    return fmt_number(value), ""
