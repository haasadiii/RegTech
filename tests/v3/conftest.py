import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "src", ROOT / "app"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from regtech.v3.platform import Platform  # noqa: E402
from regtech.v3.settings import Settings  # noqa: E402


@pytest.fixture()
def pf(tmp_path) -> Platform:
    """A platform with an empty, isolated workspace (never touches var/)."""
    return Platform(Settings.from_env(workspace_db=tmp_path / "ws.db", evidence_dir=tmp_path / "evidence"))


@pytest.fixture(scope="module")
def pf_ro(tmp_path_factory) -> Platform:
    """Read-only platform shared within a module (tests must not write to it)."""
    d = tmp_path_factory.mktemp("ro")
    return Platform(Settings.from_env(workspace_db=d / "ws.db", evidence_dir=d / "evidence"))
