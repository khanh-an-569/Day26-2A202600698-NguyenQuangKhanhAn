import os
import sqlite3
from abc import ABC, abstractmethod


class ValidationError(ValueError):
    """Raised when validation fails for database inputs."""
    pass


class DatabaseAdapter(ABC):
    @abstractmethod
    def connect(self):
        """Returns a database connection."""
        pass

    @abstractmethod
    def list_tables(self):
        """Returns a list of tables in the database."""
        pass

    @abstractmethod
    def get_table_schema(self, table):
        """Returns schema metadata for the given table."""
        pass

    @abstractmethod
    def search(self, table, columns=None, filters=None, limit=20, offset=0, order_by=None, descending=False):
        """Searches records with sorting, filtering, and pagination."""
        pass

    @abstractmethod
    def insert(self, table, values):
        """Inserts a record and returns the inserted row."""
        pass

    @abstractmethod
    def aggregate(self, table, metric, column=None, filters=None, group_by=None):
        """Runs aggregation metrics on the table."""
        pass


class SQLiteAdapter(DatabaseAdapter):
    def __init__(self, db_path):
        self.db_path = db_path

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # Enable foreign key support
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def list_tables(self):
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            return [row['name'] for row in cursor.fetchall()]

    def _resolve_table(self, table):
        tables = self.list_tables()
        for t in tables:
            if t.lower() == table.lower():
                return t
        raise ValidationError(f"Table '{table}' does not exist. Available tables: {', '.join(tables)}")

    def get_table_schema(self, table):
        resolved_table = self._resolve_table(table)
        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(f"PRAGMA table_info({resolved_table});")
            rows = cursor.fetchall()
            schema = {}
            for row in rows:
                schema[row['name']] = {
                    "cid": row['cid'],
                    "type": row['type'],
                    "notnull": bool(row['notnull']),
                    "dflt_value": row['dflt_value'],
                    "pk": bool(row['pk'])
                }
            return schema

    def _validate_columns(self, resolved_table, columns):
        schema = self.get_table_schema(resolved_table)
        valid_cols = set(schema.keys())
        for col in columns:
            if col not in valid_cols:
                raise ValidationError(f"Column '{col}' does not exist in table '{resolved_table}'. Valid columns: {', '.join(valid_cols)}")

    def _build_where_clause(self, resolved_table, filters):
        if not filters:
            return "", []

        schema = self.get_table_schema(resolved_table)
        valid_cols = set(schema.keys())
        allowed_operators = {"=", "!=", ">", "<", ">=", "<=", "like", "in"}

        clauses = []
        params = []

        # Standardize filters to a list of dicts
        filter_list = []
        if isinstance(filters, dict):
            for col, val in filters.items():
                filter_list.append({"column": col, "operator": "=", "value": val})
        elif isinstance(filters, list):
            for f in filters:
                if not isinstance(f, dict):
                    raise ValidationError("Filter must be a dictionary or a list of dictionaries.")
                if "column" not in f or "value" not in f:
                    raise ValidationError("Filter dictionary must contain 'column' and 'value' keys.")
                operator = f.get("operator", "=")
                filter_list.append({
                    "column": f["column"],
                    "operator": operator,
                    "value": f["value"]
                })
        else:
            raise ValidationError("Filters must be a dictionary or a list of dictionaries.")

        for item in filter_list:
            col = item["column"]
            op = item["operator"].lower()
            val = item["value"]

            if col not in valid_cols:
                raise ValidationError(f"Invalid filter column '{col}' for table '{resolved_table}'.")

            if op not in allowed_operators:
                raise ValidationError(f"Unsupported filter operator '{op}'. Allowed operators: {', '.join(allowed_operators)}")

            if op == "in":
                if not isinstance(val, (list, tuple)):
                    raise ValidationError("Value for 'IN' operator must be a list or tuple.")
                if not val:
                    raise ValidationError("Value list for 'IN' operator cannot be empty.")
                placeholders = ", ".join("?" for _ in val)
                clauses.append(f"{col} IN ({placeholders})")
                params.extend(val)
            else:
                clauses.append(f"{col} {op} ?")
                params.append(val)

        where_clause = " WHERE " + " AND ".join(clauses)
        return where_clause, params

    def search(self, table, columns=None, filters=None, limit=20, offset=0, order_by=None, descending=False):
        resolved_table = self._resolve_table(table)

        # Validate columns to select
        if columns:
            if not isinstance(columns, (list, tuple)):
                raise ValidationError("Columns must be a list of strings.")
            self._validate_columns(resolved_table, columns)
            select_cols = ", ".join(columns)
        else:
            select_cols = "*"

        # Build where clause
        where_clause, params = self._build_where_clause(resolved_table, filters)

        # Build order by
        order_clause = ""
        if order_by:
            self._validate_columns(resolved_table, [order_by])
            direction = "DESC" if descending else "ASC"
            order_clause = f" ORDER BY {order_by} {direction}"

        # Validate limit and offset
        try:
            limit = int(limit)
            offset = int(offset)
        except (ValueError, TypeError):
            raise ValidationError("Limit and offset must be integers.")

        if limit < 0 or offset < 0:
            raise ValidationError("Limit and offset must be non-negative integers.")

        sql = f"SELECT {select_cols} FROM {resolved_table}{where_clause}{order_clause} LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def insert(self, table, values):
        resolved_table = self._resolve_table(table)

        if not isinstance(values, dict) or not values:
            raise ValidationError("Insert values must be a non-empty dictionary.")

        self._validate_columns(resolved_table, list(values.keys()))

        cols = list(values.keys())
        placeholders = ", ".join("?" for _ in cols)
        sql = f"INSERT INTO {resolved_table} ({', '.join(cols)}) VALUES ({placeholders})"

        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, [values[col] for col in cols])
            row_id = cursor.lastrowid
            conn.commit()

            # Retrieve the inserted row using rowid
            cursor.execute(f"SELECT * FROM {resolved_table} WHERE rowid = ?", (row_id,))
            new_row = cursor.fetchone()
            return dict(new_row) if new_row else values

    def aggregate(self, table, metric, column=None, filters=None, group_by=None):
        resolved_table = self._resolve_table(table)

        metric = metric.lower()
        allowed_metrics = {"count", "avg", "sum", "min", "max"}
        if metric not in allowed_metrics:
            raise ValidationError(f"Unsupported aggregate metric '{metric}'. Allowed: {', '.join(allowed_metrics)}")

        # Column validation
        if column:
            if metric == "count" and column == "*":
                col_expr = "*"
            else:
                self._validate_columns(resolved_table, [column])
                col_expr = column
        else:
            if metric == "count":
                col_expr = "*"
            else:
                raise ValidationError(f"Metric '{metric}' requires a column name.")

        # Group By validation
        group_clause = ""
        select_fields = f"{metric.upper()}({col_expr}) AS value"
        if group_by:
            self._validate_columns(resolved_table, [group_by])
            group_clause = f" GROUP BY {group_by}"
            select_fields = f"{group_by}, {select_fields}"

        where_clause, params = self._build_where_clause(resolved_table, filters)

        sql = f"SELECT {select_fields} FROM {resolved_table}{where_clause}{group_clause}"

        with self.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
