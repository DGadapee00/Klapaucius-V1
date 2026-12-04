from .models import ReviewFlag, Role


def nav(request):
    return {
        "operator": request.session.get("operator", "Operator"),
        "role_names": list(Role.objects.values_list("name", flat=True)),
        "open_flag_count": ReviewFlag.objects.filter(cleared_at=None).count(),
    }
