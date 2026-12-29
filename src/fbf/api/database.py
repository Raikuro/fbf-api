"""Connection to the database, and creation or check of its tables."""

from __future__ import annotations

from importlib.resources import files

import psycopg

from fbf.api.settings import Settings

SCHEMA_VERSION = 1

# Keys of the advisory locks of this service. They are arbitrary, but must not change.
_SCHEMA_LOCK = 4_602_001
_SUPERVISOR_LOCK = 4_602_002


class SchemaError(Exception):
    """The database holds other tables, or those of another version."""


def connect(settings: Settings) -> psycopg.Connection:
    """Open an autocommit connection, creating or checking the tables."""
    connection = psycopg.connect(settings.database_url, autocommit=True, connect_timeout=10)
    try:
        prepare_schema(connection)
    except BaseException:
        connection.close()
        raise
    return connection


def prepare_schema(connection: psycopg.Connection) -> None:
    """Create the tables in an empty database, or check that their version is this one."""
    with connection.transaction():
        # Two processes may start at once with an empty database.
        connection.execute("SELECT pg_advisory_xact_lock(%s)", [_SCHEMA_LOCK])
        tables = {
            name
            for (name,) in connection.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = current_schema()"
            )
        }
        if not tables:
            schema = files("fbf.api").joinpath("schema.sql").read_bytes()
            connection.execute(schema)
            connection.execute("INSERT INTO schema_version VALUES (%s)", [SCHEMA_VERSION])
            return
        if "schema_version" not in tables:
            raise SchemaError("the database is not empty and was not created by fbf-api")
        found = [version for (version,) in connection.execute("SELECT version FROM schema_version")]
        if found != [SCHEMA_VERSION]:
            raise SchemaError(
                f"the database has schema version {', '.join(map(str, found)) or 'unknown'}, but "
                f"this fbf-api needs version {SCHEMA_VERSION}. There are no migrations: use "
                "another database and run the studies again"
            )


def take_supervisor_lock(connection: psycopg.Connection) -> bool:
    """Take the lock of the only supervisor, held until this connection closes."""
    row = connection.execute("SELECT pg_try_advisory_lock(%s)", [_SUPERVISOR_LOCK]).fetchone()
    return row == (True,)
