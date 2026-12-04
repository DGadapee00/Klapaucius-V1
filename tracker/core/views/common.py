from django.core.exceptions import ValidationError
from django.shortcuts import render

from ..context import change_context
from ..models import ChangeRequest, FrozenError


def approved_cr(request):
    code = request.GET.get("cr") or request.POST.get("cr")
    return ChangeRequest.objects.filter(code=code, state="Approved").first() if code else None


def edit_context(request, reason):
    return change_context(reason=reason or "", change_request=approved_cr(request))


def error_messages(exc):
    if isinstance(exc, ValidationError) and hasattr(exc, "message_dict"):
        return [f"{k}: {m}" if k != "__all__" else m for k, msgs in exc.message_dict.items() for m in msgs]
    return list(getattr(exc, "messages", [str(exc)]))


def frozen_ref(exc):
    return exc.ref if isinstance(exc, FrozenError) else None


def error_page(request, title, exc, back_url):
    return render(request, "core/error.html", {
        "title": title, "messages_list": error_messages(exc), "frozen_ref": frozen_ref(exc), "back_url": back_url,
    }, status=400)
