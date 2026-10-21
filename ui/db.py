import os
from datetime import date, timedelta
from typing import Any, List, Optional, Sequence

import mysql.connector
import pandas as pd
from mysql.connector import Error

HOST: str = os.environ.get("INTSTAT_DB_HOST", "127.0.0.1")
PORT: int = int(os.environ.get("INTSTAT_DB_PORT", "3306"))
DATABASE: str = os.environ.get("INTSTAT_DB_NAME", "intstat2")


class Database:
    """One connection per browser session, logged in as the person using the app."""

    def __init__(self, user: str, password: str):
        self.user = user
        # Every procedure manages its own transaction, and without autocommit
        # REPEATABLE READ would keep showing an old snapshot of the data.
        self.connection = mysql.connector.connect(
            host=HOST,
            port=PORT,
            user=user,
            password=password,
            database=DATABASE,
            autocommit=True,
        )
        grants = [row[0] for row in self._execute("SHOW GRANTS;")]
        self.can_write = any("ALL PRIVILEGES" in g or "EXECUTE" in g for g in grants)
        # may manage other users: needs CREATE USER, which none of the roles in users.json has (e.g. root)
        self.is_admin = any("CREATE USER" in g or ("ALL PRIVILEGES ON *.*" in g) for g in grants)
        if self.is_admin:
            self.role = "admin"
        elif any("ALL PRIVILEGES" in g for g in grants):
            self.role = "super"
        else:
            self.role = "write" if self.can_write else "read"

    def _execute(self, sql: str, params: Optional[Sequence[Any]] = None) -> List[tuple]:
        self.connection.ping(reconnect=True)
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, params)
            return cursor.fetchall()
        finally:
            cursor.close()

    def execute(self, sql: str, params: Optional[Sequence[Any]] = None) -> None:
        """A statement without a result, e.g. CREATE USER (only for administrators)."""
        self.connection.ping(reconnect=True)
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, params)
        finally:
            cursor.close()

    def rows(self, sql: str, params: Optional[Sequence[Any]] = None) -> List[tuple]:
        return self._execute(sql, params)

    def fetch_df(self, sql: str, params: Optional[Sequence[Any]] = None) -> pd.DataFrame:
        self.connection.ping(reconnect=True)
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, params)
            columns = [c[0] for c in cursor.description]
            return pd.DataFrame(cursor.fetchall(), columns=columns)
        finally:
            cursor.close()

    def call_proc(self, name: str, args: Sequence[Any]) -> tuple:
        self.connection.ping(reconnect=True)
        cursor = self.connection.cursor()
        try:
            return cursor.callproc(name, list(args))
        finally:
            cursor.close()

    def close(self) -> None:
        try:
            self.connection.close()
        except Error:
            pass

    # versioned reads

    def current(self, table: str) -> pd.DataFrame:
        return self.fetch_df(f"SELECT * FROM view_{table}_aktuell;")

    def as_of(self, table: str, day: date) -> pd.DataFrame:
        """The table as it was at the end of `day`."""
        return self.fetch_df(
            f"""
            SELECT t.*
            FROM tab_{table} t
            INNER JOIN (
                SELECT {table}_id, MAX(gueltig_seit) AS max_gueltig_seit
                FROM tab_{table}
                WHERE gueltig_seit < %s
                GROUP BY {table}_id
            ) latest
            ON t.{table}_id = latest.{table}_id
            AND t.gueltig_seit = latest.max_gueltig_seit
            WHERE t.ist_aktiv;
            """,
            [day + timedelta(days=1)],
        )

    def deleted(self, table: str) -> pd.DataFrame:
        """Rows whose newest version is a tombstone (it still carries the last values)."""
        return self.fetch_df(
            f"""
            SELECT t.*
            FROM tab_{table} t
            INNER JOIN (
                SELECT {table}_id, MAX(gueltig_seit) AS max_gueltig_seit
                FROM tab_{table}
                GROUP BY {table}_id
            ) latest
            ON t.{table}_id = latest.{table}_id
            AND t.gueltig_seit = latest.max_gueltig_seit
            WHERE NOT t.ist_aktiv;
            """
        )

    def history(self, table: str, id_: int) -> pd.DataFrame:
        return self.fetch_df(
            f"""
            SELECT t.*, n.name AS nutzer_name
            FROM tab_{table} t
            LEFT JOIN view_nutzer_aktuell n ON n.nutzer_id = t.ersteller_nutzer_id
            WHERE t.{table}_id = %s
            ORDER BY t.gueltig_seit;
            """,
            [id_],
        )


def error_message(error: Exception) -> str:
    """The message a procedure signalled (SQLSTATE 45000), or the driver's message."""
    if isinstance(error, Error) and error.msg:
        return error.msg
    return str(error)
