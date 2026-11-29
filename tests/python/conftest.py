import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope='session')
def shared_cases():
    """Expected results shared with the browser tests (tests/web)."""
    return json.loads((ROOT / 'shared' / 'test-cases.json').read_text(encoding='utf-8'))
