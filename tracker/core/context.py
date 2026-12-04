"""Who is making the current edit, why, and under which change request."""
import contextvars
from contextlib import contextmanager
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class ChangeCtx:
    operator: str = "system"
    reason: str = ""
    change_request: object = None
    suppress_ripple: bool = False


_current = contextvars.ContextVar("change_ctx", default=ChangeCtx())


def current() -> ChangeCtx:
    return _current.get()


@contextmanager
def change_context(operator=None, reason=None, change_request=None, suppress_ripple=None):
    overrides = {
        k: v for k, v in dict(operator=operator, reason=reason, change_request=change_request,
                              suppress_ripple=suppress_ripple).items() if v is not None
    }
    token = _current.set(replace(_current.get(), **overrides))
    try:
        yield _current.get()
    finally:
        _current.reset(token)
