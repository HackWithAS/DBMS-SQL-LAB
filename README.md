BCS552 - DBMS & SQL Lab: Solved Assignments

Each Assignment_XX folder contains:
- solution.sql: setup statements and all task queries
- output.txt: expected result tables for the tasks

Run each assignment separately in a fresh database/schema, because several assignments reuse table names.
SQL is written primarily for MySQL. Assignment 6 uses LIMIT; Assignment 13 INTERSECT requires PostgreSQL or MySQL 8.0.31+.
The output files show expected results, not screenshots from a live SQL execution.

## Verify the sample queries locally

With Python 3 installed, run this command from the repository root:

```sh
python verify_lab.py
```

No packages, server, credentials or database setup are needed. The standard-library
SQLite engine runs all 15 actual `solution.sql` files in separate in-memory
databases and compares all 41 SELECT result sets with independent expected rows.
The test handles duplicate rows (UNION ALL), NULLs from LEFT JOIN, explicit
outer result ordering, and verifies that Assignment 15 actually creates its city index.
The verifier also self-checks SQLite statement boundaries and ignores ORDER BY
inside quotes, comments, subqueries or window expressions when deciding whether
the outer result must match row order.

This is a portable sample-data smoke test, not a certification of MySQL or
PostgreSQL syntax or performance. Use the intended database engine for those
checks. In particular, SQLite supports INTERSECT; MySQL versions before 8.0.31
need a different query. Results without ORDER BY are compared without assuming
row order. Results in the handwritten output.txt files remain examples; the
test uses its own expected values.


Made By Ayush Sharma
