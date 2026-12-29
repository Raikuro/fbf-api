from __future__ import annotations

import os
from pathlib import Path

import pytest

from fbf.api.settings import Settings, SettingsError


def _environment(tmp_path: Path, **changes: str) -> dict[str, str]:
    return {
        "FBF_API_DATABASE_URL": "postgresql://fbf:secret@127.0.0.1/fbf",
        "FBF_API_DATA_DIR": str(tmp_path),
    } | changes


def test_every_setting_is_read(tmp_path: Path) -> None:
    settings = Settings.from_environment(
        _environment(
            tmp_path,
            FBF_API_MEMORY_LIMIT_MB="300",
            FBF_API_MAX_WORKERS="3",
            FBF_API_PORT="9000",
        )
    )

    assert settings.data_dir == tmp_path
    assert settings.memory_limit_bytes == 300 * 2**20
    assert settings.max_workers == 3
    assert settings.port == 9000


def test_defaults_come_from_this_computer(tmp_path: Path) -> None:
    settings = Settings.from_environment(_environment(tmp_path))

    physical = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    assert 0.49 * physical < settings.memory_limit_bytes <= physical / 2
    assert settings.max_workers == len(os.sched_getaffinity(0))


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("FBF_API_DATABASE_URL", "", "FBF_API_DATABASE_URL is not set"),
        ("FBF_API_DATA_DIR", "", "FBF_API_DATA_DIR is not set"),
        ("FBF_API_DATA_DIR", "/does/not/exist", "FBF_API_DATA_DIR is not a directory"),
        ("FBF_API_MEMORY_LIMIT_MB", "0", "FBF_API_MEMORY_LIMIT_MB must be a positive"),
        ("FBF_API_MEMORY_LIMIT_MB", "2GB", "FBF_API_MEMORY_LIMIT_MB must be a positive"),
        ("FBF_API_MAX_WORKERS", "-1", "FBF_API_MAX_WORKERS must be a positive"),
        ("FBF_API_PORT", "65536", "FBF_API_PORT must be at most 65535"),
    ],
)
def test_a_wrong_setting_is_named(tmp_path: Path, name: str, value: str, message: str) -> None:
    with pytest.raises(SettingsError, match=message):
        Settings.from_environment(_environment(tmp_path, **{name: value}))


@pytest.mark.parametrize(
    "url", ["postgresql://fbf:secret@[::1/fbf", "mysql://fbf:secret@host/fbf", "fbf:secret"]
)
def test_the_password_is_never_shown(tmp_path: Path, url: str) -> None:
    assert "secret" not in repr(Settings.from_environment(_environment(tmp_path)))
    with pytest.raises(SettingsError, match="not a valid URL") as raised:
        Settings.from_environment(_environment(tmp_path, FBF_API_DATABASE_URL=url))
    assert "secret" not in str(raised.value)
    assert raised.value.__suppress_context__
