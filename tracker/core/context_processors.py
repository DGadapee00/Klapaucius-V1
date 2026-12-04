from django.conf import settings
from django.utils import timezone

from .models import ChangeEntry, ReviewFlag, Role


def nav(request):
    read_only = getattr(settings, "TRACKER_READ_ONLY", False)
    context = {
        "read_only": read_only,
        "operator": request.session.get("operator", "Operator"),
        "role_names": list(Role.objects.values_list("name", flat=True)),
        "open_flag_count": ReviewFlag.objects.filter(cleared_at=None).count(),
    }
    if read_only:
        latest = ChangeEntry.objects.order_by("-timestamp").values_list("timestamp", flat=True).first()
        context["data_as_of"] = timezone.localtime(latest).strftime("%Y-%m-%d") if latest else None
    return context
