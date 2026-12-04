from .context import change_context


class OperatorMiddleware:
    """Records the session's operator name on every change made in a request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        with change_context(operator=request.session.get("operator", "Operator")):
            return self.get_response(request)
