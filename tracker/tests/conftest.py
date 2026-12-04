from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "sheet_rev12.json"


@pytest.fixture
def seeded(db):
    from core.seed import load_seed

    load_seed(FIXTURE)
    return FIXTURE
