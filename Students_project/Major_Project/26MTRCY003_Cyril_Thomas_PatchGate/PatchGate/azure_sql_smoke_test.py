import struct
import sys

import pyodbc
from azure.identity import AzureCliCredential

SERVER = "patchgate-sql-cyril.database.windows.net"
DATABASE = "patchgate-db"

try:
    credential = AzureCliCredential()
    access_token = credential.get_token(
        "https://database.windows.net/.default"
    ).token

    token_bytes = access_token.encode("utf-16-le")
    token_struct = struct.pack(
        f"<I{len(token_bytes)}s",
        len(token_bytes),
        token_bytes,
    )

    connection_string = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{SERVER},1433;"
        f"Database={DATABASE};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
        "Connection Timeout=20;"
    )

    connection = pyodbc.connect(
        connection_string,
        attrs_before={1256: token_struct},
    )

    cursor = connection.cursor()
    cursor.execute(
        "SELECT DB_NAME(), SUSER_SNAME(), SYSUTCDATETIME()"
    )

    row = cursor.fetchone()
    print("Azure SQL connection: SUCCESS")
    print("Database:", row[0])
    print("Authenticated identity:", row[1])
    print("SQL Server UTC time:", row[2])
    cursor.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """)
    print("Existing tables:", cursor.fetchall())

    connection.close()

except Exception as exc:
    print("Azure SQL connection: FAILED")
    print("Error type:", type(exc).__name__)
    print("Error:", str(exc))
    sys.exit(1)