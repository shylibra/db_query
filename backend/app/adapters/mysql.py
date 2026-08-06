"""MySQL database adapter."""

import asyncio
import pymysql
import pymysql.cursors
from typing import Dict, List, Any, Tuple, Optional
from urllib.parse import urlparse
from datetime import datetime

from app.adapters.base import (
    DatabaseAdapter,
    ConnectionConfig,
    QueryResult,
    MetadataResult,
)


class MySQLAdapter(DatabaseAdapter):
    """MySQL database adapter using PyMySQL."""

    def _parse_url(self, url: str) -> Dict[str, Any]:
        """Parse MySQL connection URL."""
        parsed = urlparse(url)
        return {
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or 3306,
            'user': parsed.username or 'root',
            'password': parsed.password or '',
            'db': parsed.path.lstrip('/') if parsed.path else None,
        }

    def _get_connection(self) -> pymysql.Connection:
        """Get or create pymysql connection."""
        if self._pool is None:
            params = self._parse_url(self.config.url)
            self._pool = pymysql.connect(
                host=params['host'],
                port=params['port'],
                user=params['user'],
                password=params['password'],
                db=params['db'],
                cursorclass=pymysql.cursors.DictCursor,
            )
        return self._pool  # type: ignore

    async def test_connection(self) -> Tuple[bool, Optional[str]]:
        """Test MySQL connection using PyMySQL."""
        try:
            conn = await asyncio.to_thread(self._get_connection)
            cur = self._pool.cursor()  # type: ignore
            cur.execute("SELECT 1")
            cur.close()
            return True, None
        except Exception as e:
            self._pool = None
            return False, str(e)

    async def close_connection_pool(self) -> None:
        """Close MySQL connection."""
        if self._pool is not None:
            try:
                self._pool.close()  # type: ignore
            except Exception:
                pass
            self._pool = None

    async def get_connection_pool(self):
        """Get or create pymysql connection."""
        return self._get_connection()

    async def extract_metadata(self) -> MetadataResult:
        """Extract MySQL metadata from INFORMATION_SCHEMA."""
        conn = await self.get_connection_pool()
        db_name = self._parse_url(self.config.url)['db']

        if not db_name:
            return MetadataResult(tables=[], views=[])

        tables: List[Dict[str, Any]] = []
        views: List[Dict[str, Any]] = []

        # Get all tables and views
        tables_query = """
            SELECT
                TABLE_SCHEMA as schemaname,
                TABLE_NAME as tablename,
                TABLE_TYPE as type
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA = %s
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """
        rows = await asyncio.to_thread(self._fetch_all, conn, tables_query)

        for row in rows:
            schema_name = row["schemaname"]
            table_name = row["tablename"]
            table_type = "table" if row["type"] == "BASE TABLE" else "view"

            # Get columns for this table/view
            columns = await self._get_columns(conn, schema_name, table_name)

            # Get row count for tables (not views)
            row_count = None
            if table_type == "table":
                row_count = await self._get_row_count(conn, schema_name, table_name)

            table_meta = {
                "name": table_name,
                "type": table_type,
                "schemaName": schema_name,
                "columns": columns,
            }
            if row_count is not None:
                table_meta["rowCount"] = row_count

            if table_type == "table":
                tables.append(table_meta)
            else:
                views.append(table_meta)

        return MetadataResult(tables=tables, views=views)

    @staticmethod
    def _fetch_all(conn, query, args=None):
        """Execute query and fetch all rows."""
        cur = conn.cursor()
        cur.execute(query, args or ())
        rows = cur.fetchall()
        cur.close()
        return rows

    @staticmethod
    def _fetch_one(conn, query, args=None):
        """Execute query and fetch one row."""
        cur = conn.cursor()
        cur.execute(query, args or ())
        row = cur.fetchone()
        cur.close()
        return row

    async def _get_columns(
        self, conn, schema_name: str, table_name: str
    ) -> List[Dict[str, Any]]:
        """Get column metadata for a table/view."""
        columns_query = """
            SELECT
                c.COLUMN_NAME as column_name,
                c.DATA_TYPE as data_type,
                c.CHARACTER_MAXIMUM_LENGTH as character_maximum_length,
                c.IS_NULLABLE as is_nullable,
                c.COLUMN_DEFAULT as column_default,
                c.ORDINAL_POSITION as ordinal_position,
                c.COLUMN_KEY as column_key,
                c.EXTRA as extra
            FROM INFORMATION_SCHEMA.COLUMNS c
            WHERE c.TABLE_SCHEMA = %s
                AND c.TABLE_NAME = %s
            ORDER BY c.ORDINAL_POSITION
        """
        columns_rows = await asyncio.to_thread(
            self._fetch_all, conn, columns_query, (schema_name, table_name)
        )

        # Get primary key and unique constraints
        constraints_query = """
            SELECT
                kcu.COLUMN_NAME,
                tc.CONSTRAINT_TYPE
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
                ON tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
                AND tc.TABLE_SCHEMA = kcu.TABLE_SCHEMA
                AND tc.TABLE_NAME = kcu.TABLE_NAME
            WHERE tc.TABLE_SCHEMA = %s
                AND tc.TABLE_NAME = %s
                AND tc.CONSTRAINT_TYPE IN ('PRIMARY KEY', 'UNIQUE')
        """
        constraints_rows = await asyncio.to_thread(
            self._fetch_all, conn, constraints_query, (schema_name, table_name)
        )

        # Build constraint maps
        primary_keys = set()
        unique_cols = set()
        for constraint in constraints_rows:
            if constraint["CONSTRAINT_TYPE"] == "PRIMARY KEY":
                primary_keys.add(constraint["COLUMN_NAME"])
            elif constraint["CONSTRAINT_TYPE"] == "UNIQUE":
                unique_cols.add(constraint["COLUMN_NAME"])

        # Build column metadata
        columns: List[Dict[str, Any]] = []
        for col_row in columns_rows:
            data_type = col_row["data_type"]
            if col_row["character_maximum_length"]:
                data_type = f"{data_type}({col_row['character_maximum_length']})"

            column_meta = {
                "name": col_row["column_name"],
                "dataType": data_type,
                "nullable": col_row["is_nullable"] == "YES",
                "primaryKey": col_row["column_name"] in primary_keys,
                "unique": col_row["column_name"] in unique_cols,
                "defaultValue": col_row["column_default"],
            }
            columns.append(column_meta)

        return columns

    async def _get_row_count(
        self, conn, schema_name: str, table_name: str
    ) -> Optional[int]:
        """Get row count for a table."""
        try:
            count_query = f"SELECT COUNT(*) as count FROM `{schema_name}`.`{table_name}`"
            count_result = await asyncio.to_thread(self._fetch_one, conn, count_query)
            if count_result:
                return count_result["count"]
        except Exception:
            pass
        return None

    async def execute_query(self, sql: str) -> QueryResult:
        """Execute query against MySQL."""
        conn = await self.get_connection_pool()

        def _execute():
            cur = conn.cursor(pymysql.cursors.DictCursor)
            cur.execute(sql)
            rows = cur.fetchall()
            description = cur.description
            cur.close()
            return rows, description

        rows, description = await asyncio.to_thread(_execute)

        # Get column metadata from cursor description
        columns: List[Dict[str, str]] = []
        if description:
            for desc in description:
                column_name = desc[0]
                type_code = desc[1]
                data_type = self._map_mysql_type(type_code)
                columns.append({"name": column_name, "dataType": data_type})

        # Convert rows to list of dictionaries
        result_rows: List[Dict[str, Any]] = []
        for row in rows:
            processed_row = {}
            for key, value in row.items():
                if isinstance(value, datetime):
                    processed_row[key] = value.isoformat()
                else:
                    processed_row[key] = value
            result_rows.append(processed_row)

        return QueryResult(
            columns=columns,
            rows=result_rows,
            row_count=len(result_rows)
        )

    def get_dialect_name(self) -> str:
        """Get MySQL dialect name."""
        return "mysql"

    def get_identifier_quote_char(self) -> str:
        """MySQL uses backticks."""
        return "`"

    @staticmethod
    def _map_mysql_type(type_code: int) -> str:
        """Map MySQL type codes to human-readable type names."""
        type_map = {
            0: "DECIMAL",
            1: "TINY",
            2: "SHORT",
            3: "LONG",
            4: "FLOAT",
            5: "DOUBLE",
            6: "NULL",
            7: "TIMESTAMP",
            8: "LONGLONG",
            9: "INT24",
            10: "DATE",
            11: "TIME",
            12: "DATETIME",
            13: "YEAR",
            14: "NEWDATE",
            15: "VARCHAR",
            16: "BIT",
            245: "JSON",
            246: "NEWDECIMAL",
            247: "ENUM",
            248: "SET",
            249: "TINY_BLOB",
            250: "MEDIUM_BLOB",
            251: "LONG_BLOB",
            252: "BLOB",
            253: "VAR_STRING",
            254: "STRING",
            255: "GEOMETRY",
        }
        return type_map.get(type_code, f"UNKNOWN({type_code})")
