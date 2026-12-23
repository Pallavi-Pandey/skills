import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.harness import bootstrap_env  # noqa: E402

bootstrap_env()  # temp DB + secrets, before any backend import


@pytest.fixture()
def h():
    from scripts.harness import Harness

    return Harness()
