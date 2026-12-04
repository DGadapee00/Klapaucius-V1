"""Requirement-writing rules from docs/requirements/README.md."""
import re

FIXED_PATTERNS = [r"MO-\d+", r"MIS-\d+", r"SYS-[FP]\d+"]
SYSTEMS_PREFIXES = {"MO-", "MIS-", "SYS-"}
_SHALL = re.compile(r"\bshall\b", re.IGNORECASE)


def ID_PATTERN_FOR(prefixes):
    alternatives = FIXED_PATTERNS + [re.escape(p) + r"\d+" for p in prefixes if p not in SYSTEMS_PREFIXES]
    return re.compile(r"^(?:" + "|".join(alternatives) + r")$")


def _all_prefixes():
    from .models import Subsystem

    return [p for s in Subsystem.objects.all() for p in s.prefixes()]


def valid_code(code):
    return bool(ID_PATTERN_FOR(_all_prefixes()).match(code))


def parent_codes(req):
    return [c.strip() for c in req.traced_from.split(";") if c.strip()]


def shall_count(text):
    return len(_SHALL.findall(text))


def requirement_warnings(req):
    warnings = []
    if "[TBD]" in req.text:
        warnings.append("contains [TBD]")
    if shall_count(req.text) > 1:
        warnings.append("more than one 'shall'")
    return warnings
