import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regtech.engine import assess_dataset  # noqa: E402
from regtech.loaders import load_dataset  # noqa: E402


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def base_ds():
    return load_dataset(ROOT)


@pytest.fixture()
def ds(base_ds):
    """A fresh deep copy each test, safe to mutate for what-if scenarios."""
    return copy.deepcopy(base_ds)


@pytest.fixture(scope="session")
def result(base_ds):
    return assess_dataset(copy.deepcopy(base_ds))
