import os
import json
from init_db import create_database
from db import SQLiteAdapter, ValidationError


def test_queries():
    DB_DIR = os.path.dirname(os.path.abspath(__file__))
    DB_PATH = os.path.join(DB_DIR, "school.db")

    print("--- 1. Initializing Database ---")
    create_database(DB_PATH)

    adapter = SQLiteAdapter(DB_PATH)

    print("\n--- 2. Listing Tables ---")
    tables = adapter.list_tables()
    print("Tables:", tables)

    print("\n--- 3. Fetching Table Schema (students) ---")
    schema = adapter.get_table_schema("students")
    print(json.dumps(schema, indent=2))

    print("\n--- 4. Searching Cohort A1 ---")
    results = adapter.search("students", filters={"cohort": "A1"})
    print("Results:")
    for row in results:
        print(row)

    print("\n--- 5. Safe Insertion ---")
    inserted = adapter.insert("students", {"name": "Frank", "cohort": "B2"})
    print("Inserted Row:", inserted)

    print("\n--- 6. Aggregating scores ---")
    aggr = adapter.aggregate("enrollments", "avg", "score")
    print("Average enrollment score:", aggr)

    print("\n--- 7. Aggregating scores grouped by course_id ---")
    aggr_grouped = adapter.aggregate("enrollments", "avg", "score", group_by="course_id")
    print("Average scores by course:", aggr_grouped)

    print("\n--- 8. Testing Validation Failure (Unknown Table) ---")
    try:
        adapter.search("non_existent_table")
    except ValidationError as e:
        print("Success! Caught expected error:", e)

    print("\n--- 9. Testing Validation Failure (Unknown Column) ---")
    try:
        adapter.search("students", filters={"invalid_column": "value"})
    except ValidationError as e:
        print("Success! Caught expected error:", e)

    print("\n--- 10. Testing Validation Failure (SQL Injection Attempt) ---")
    try:
        adapter.search("students; DROP TABLE enrollments; --")
    except ValidationError as e:
        print("Success! Caught expected error:", e)


if __name__ == "__main__":
    test_queries()
