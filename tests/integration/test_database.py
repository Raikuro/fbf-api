from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from fbf.api.database import SCHEMA_VERSION, SchemaError, connect
from fbf.api.settings import Settings


def _open_and_close(settings: Settings) -> None:
    connect(settings.database_url).close()


def test_processes_that_start_at_once_create_the_schema_once(settings: Settings) -> None:
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(_open_and_close, [settings] * 8))

    with connect(settings.database_url) as connection:
        versions = connection.execute("SELECT version FROM schema_version").fetchall()
    assert versions == [(SCHEMA_VERSION,)]


def test_another_schema_version_is_refused(settings: Settings) -> None:
    with connect(settings.database_url) as connection:
        connection.execute("UPDATE schema_version SET version = version + 1")

    with pytest.raises(SchemaError, match=f"has schema version {SCHEMA_VERSION + 1}"):
        connect(settings.database_url)


def test_a_database_of_another_program_is_refused_and_not_changed(settings: Settings) -> None:
    with psycopg.connect(settings.database_url, autocommit=True) as connection:
        connection.execute("CREATE TABLE runs (id int)")

        with pytest.raises(SchemaError, match="was not created by fbf-api"):
            connect(settings.database_url)

        tables = connection.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        assert tables.fetchall() == [("runs",)]
