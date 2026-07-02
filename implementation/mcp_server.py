import os
import json
from typing import Any, Optional
from fastmcp import FastMCP
from db import SQLiteAdapter, ValidationError

# Create FastMCP server
mcp = FastMCP("SQLite Lab MCP Server")

# Configure database path dynamically relative to this script
DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "school.db")
adapter = SQLiteAdapter(DB_PATH)


def parse_json_param(param: Any) -> Any:
    """
    Helper to robustly parse parameters that might be JSON strings or native python objects.
    This facilitates compatibility with various MCP clients that serialize arrays or objects.
    """
    if isinstance(param, str):
        cleaned = param.strip()
        if (cleaned.startswith('[') and cleaned.endswith(']')) or (cleaned.startswith('{') and cleaned.endswith('}')):
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                pass
    return param


@mcp.tool(name="search")
def search(
    table: str,
    filters: Optional[Any] = None,
    columns: Optional[Any] = None,
    limit: int = 20,
    offset: int = 0,
    order_by: Optional[str] = None,
    descending: bool = False
) -> str:
    """
    Search rows in a database table with support for filters, sorting, and pagination.

    Parameters:
    - table: Name of the table to search (e.g. students, courses, enrollments).
    - filters: Filter conditions. Can be a dict like {"cohort": "A1"} or list of dicts like [{"column": "score", "operator": ">=", "value": 80}].
    - columns: List of columns to select (e.g. ["name", "cohort"]). Defaults to all columns.
    - limit: Maximum number of rows to return (default 20).
    - offset: Number of rows to skip (default 0).
    - order_by: Column to sort by (e.g. "name").
    - descending: Set to True for descending sort order, False for ascending.
    """
    try:
        filters = parse_json_param(filters)
        columns = parse_json_param(columns)
        results = adapter.search(
            table=table,
            columns=columns,
            filters=filters,
            limit=limit,
            offset=offset,
            order_by=order_by,
            descending=descending
        )
        return json.dumps({"status": "success", "data": results}, indent=2, ensure_ascii=False)
    except ValidationError as e:
        return json.dumps({"status": "error", "error_type": "ValidationError", "message": str(e)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "error_type": "DatabaseError", "message": str(e)}, indent=2)


@mcp.tool(name="insert")
def insert(table: str, values: Any) -> str:
    """
    Insert a new row into the specified database table.

    Parameters:
    - table: Name of the table to insert into.
    - values: A dictionary of key-value pairs representing column names and their values.
    """
    try:
        values = parse_json_param(values)
        result = adapter.insert(table=table, values=values)
        return json.dumps({"status": "success", "inserted": result}, indent=2, ensure_ascii=False)
    except ValidationError as e:
        return json.dumps({"status": "error", "error_type": "ValidationError", "message": str(e)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "error_type": "DatabaseError", "message": str(e)}, indent=2)


@mcp.tool(name="aggregate")
def aggregate(
    table: str,
    metric: str,
    column: Optional[str] = None,
    filters: Optional[Any] = None,
    group_by: Optional[str] = None
) -> str:
    """
    Perform aggregate queries on a database table (e.g. count, avg, sum, min, max).

    Parameters:
    - table: Name of the table.
    - metric: The aggregate function (count, avg, sum, min, max).
    - column: Column name to aggregate (optional for count, required for others).
    - filters: Filter conditions. Can be a dict or list of dicts.
    - group_by: Column to group results by (optional).
    """
    try:
        filters = parse_json_param(filters)
        results = adapter.aggregate(
            table=table,
            metric=metric,
            column=column,
            filters=filters,
            group_by=group_by
        )
        return json.dumps({"status": "success", "data": results}, indent=2, ensure_ascii=False)
    except ValidationError as e:
        return json.dumps({"status": "error", "error_type": "ValidationError", "message": str(e)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "error_type": "DatabaseError", "message": str(e)}, indent=2)


@mcp.resource("schema://database")
def get_database_schema() -> str:
    """
    Exposes the full database schema containing all tables, columns, and types.
    """
    try:
        tables = adapter.list_tables()
        full_schema = {}
        for t in tables:
            full_schema[t] = adapter.get_table_schema(t)
        return json.dumps(full_schema, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, indent=2)


@mcp.resource("schema://table/{table_name}")
def get_table_schema(table_name: str) -> str:
    """
    Exposes the schema for a specific database table.
    """
    try:
        schema = adapter.get_table_schema(table_name)
        return json.dumps({table_name: schema}, indent=2)
    except ValidationError as e:
        return json.dumps({"error": f"Validation failed: {str(e)}"}, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, indent=2)


if __name__ == "__main__":
    mcp.run()
