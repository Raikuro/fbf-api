"""Settings of the service, read from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict

_DEFAULT_PORT = 8765


class SettingsError(ValueError):
    """An environment variable is missing or invalid."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Settings of the server, the supervisor, and the workers."""

    # Not in repr(), because it may hold the password.
    database_url: str = field(repr=False)
    data_dir: Path
    memory_limit_bytes: int
    max_workers: int
    port: int

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] = os.environ) -> Settings:
        """Read the ``FBF_API_*`` variables, raising ``SettingsError`` for a wrong one."""
        return cls(
            database_url=_database_url(environment),
            data_dir=_data_dir(environment),
            memory_limit_bytes=_positive(
                environment, "FBF_API_MEMORY_LIMIT_MB", _physical_memory_bytes() // 2 // 2**20
            )
            * 2**20,
            max_workers=_positive(
                environment, "FBF_API_MAX_WORKERS", os.process_cpu_count() or 1
            ),
            port=_port(environment),
        )


def _physical_memory_bytes() -> int:
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")


def _required(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name, "")
    if not value:
        raise SettingsError(f"{name} is not set")
    return value


def _database_url(environment: Mapping[str, str]) -> str:
    url = _required(environment, "FBF_API_DATABASE_URL")
    try:
        conninfo_to_dict(url)
    except psycopg.Error:
        # The original error may quote the URL with its password.
        raise SettingsError(
            "FBF_API_DATABASE_URL is not a valid URL, such as "
            "postgresql://user:password@127.0.0.1:5432/database"
        ) from None
    return url


def _data_dir(environment: Mapping[str, str]) -> Path:
    path = Path(_required(environment, "FBF_API_DATA_DIR"))
    if not path.is_dir():
        raise SettingsError(f"FBF_API_DATA_DIR is not a directory: {path}")
    return path.resolve()


def _positive(environment: Mapping[str, str], name: str, default: int) -> int:
    text = environment.get(name, "")
    if not text:
        return default
    if not (text.isascii() and text.isdigit()) or int(text) == 0:
        raise SettingsError(f"{name} must be a positive whole number, not {text!r}")
    return int(text)


def _port(environment: Mapping[str, str]) -> int:
    port = _positive(environment, "FBF_API_PORT", _DEFAULT_PORT)
    if port > 65535:
        raise SettingsError(f"FBF_API_PORT must be at most 65535, not {port}")
    return port
