from django.conf import settings
from django.http import HttpResponseForbidden

from .context import change_context


class OperatorMiddleware:
    """Records the session's operator name on every change made in a request.
    In read-only mode (the static site build) every change is refused."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "TRACKER_READ_ONLY", False) and request.method not in ("GET", "HEAD"):
            return HttpResponseForbidden("This is a read-only copy of the tracker.")
        with change_context(operator=request.session.get("operator", "Operator")):
            return self.get_response(request)
