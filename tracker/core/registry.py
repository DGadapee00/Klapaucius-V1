"""Kinds of tracked item, and refs like "part:P-07"."""
from . import models as m

MODELS = {
    cls.KIND: cls
    for cls in (
        m.Role, m.Subsystem, m.MissionItem, m.Requirement, m.Evidence, m.Part,
        m.Interface, m.Risk, m.Milestone, m.SoftwareTool, m.Resource,
        m.Parameter, m.PowerLoad, m.ModePhase, m.DataSource,
    )
}


def parse_ref(ref):
    kind, sep, code = ref.partition(":")
    if not sep or kind not in MODELS or not code:
        raise ValueError(f"Not a valid item reference: {ref!r}")
    return kind, code


def resolve(ref, include_deleted=False):
    try:
        kind, code = parse_ref(ref)
    except ValueError:
        return None
    model = MODELS[kind]
    manager = model.all_objects if include_deleted else model.objects
    field = "pk" if model.CODE_FIELD == "pk" else model.CODE_FIELD
    try:
        return manager.get(**{field: code})
    except (model.DoesNotExist, ValueError):
        return None
