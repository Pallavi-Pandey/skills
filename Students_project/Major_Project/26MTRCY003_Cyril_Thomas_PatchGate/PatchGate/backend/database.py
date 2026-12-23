import os
import struct
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


def utcnow() -> datetime:
    """Naive UTC timestamp (consistent across database round-trips)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


_is_sqlite = settings.database_url.startswith("sqlite")
_is_azure_sql = settings.database_url == "azure-sql"

if _is_azure_sql:
    import pyodbc
    from azure.identity import AzureCliCredential, ManagedIdentityCredential

    server = os.environ.get("PATCHGATE_AZURE_SQL_SERVER", "").strip()
    database = os.environ.get("PATCHGATE_AZURE_SQL_DATABASE", "").strip()

    if not server or not database:
        raise RuntimeError(
            "Set PATCHGATE_AZURE_SQL_SERVER and PATCHGATE_AZURE_SQL_DATABASE."
        )

    connection_string = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;"
        f"Database={database};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=20;"
    )

    url = URL.create(
        "mssql+pyodbc",
        query={"odbc_connect": connection_string},
    )

    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=3000,
    )

    auth_mode = os.environ.get("PATCHGATE_AZURE_AUTH", "cli").lower()

    if auth_mode == "cli":
        credential = AzureCliCredential()
    elif auth_mode == "managed_identity":
        credential = ManagedIdentityCredential()
    else:
        raise RuntimeError(
            "PATCHGATE_AZURE_AUTH must be 'cli' or 'managed_identity'."
        )

    @event.listens_for(engine, "do_connect")
    def provide_azure_token(dialect, conn_rec, cargs, cparams):
        token = credential.get_token(
            "https://database.windows.net/.default"
        ).token

        token_bytes = token.encode("utf-16-le")
        token_struct = struct.pack(
            f"<I{len(token_bytes)}s",
            len(token_bytes),
            token_bytes,
        )

        cparams["attrs_before"] = {
            1256: token_struct,
        }

elif _is_sqlite:
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

else:
    engine = create_engine(settings.database_url)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


_SQL_SERVER_AUDIT_TRIGGERS = [
    """
    CREATE OR ALTER TRIGGER dbo.audit_events_no_update
    ON dbo.audit_events
    INSTEAD OF UPDATE
    AS
    BEGIN
        THROW 51000, 'audit_events is append-only', 1;
    END;
    """,
    """
    CREATE OR ALTER TRIGGER dbo.audit_events_no_delete
    ON dbo.audit_events
    INSTEAD OF DELETE
    AS
    BEGIN
        THROW 51000, 'audit_events is append-only', 1;
    END;
    """,
]


_SQLITE_AUDIT_TRIGGERS = [
    """
    CREATE TRIGGER IF NOT EXISTS audit_events_no_update
    BEFORE UPDATE ON audit_events
    BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
    BEFORE DELETE ON audit_events
    BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END;
    """,
]


def init_db() -> None:
    from models import database_models  # noqa: F401

    # Azure SQL schema and audit triggers are managed separately.
    # The hosted application's runtime identity should not need DDL permissions.
    if _is_azure_sql:
        return

    Base.metadata.create_all(engine)

    if _is_sqlite:
        with engine.begin() as conn:
            for sql in _SQLITE_AUDIT_TRIGGERS:
                conn.exec_driver_sql(sql)