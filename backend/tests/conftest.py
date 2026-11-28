"""Isolate default repositories before test modules import the ASGI app."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

_workspace = TemporaryDirectory(prefix="fieldnote-tests-")
_setting = "WRA_RESEARCH_DATABASE_PATH"
_previous_path = os.environ.get(_setting)
os.environ[_setting] = str(Path(_workspace.name) / "jobs.sqlite3")


def pytest_unconfigure() -> None:
    if _previous_path is None:
        os.environ.pop(_setting, None)
    else:
        os.environ[_setting] = _previous_path
    _workspace.cleanup()
