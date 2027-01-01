BCS552 - DBMS & SQL Lab: Solved Assignments

Each Assignment_XX folder contains:
- solution.sql: setup statements and all task queries
- output.txt: expected result tables for the tasks

Run each assignment separately in a fresh database/schema, because several assignments reuse table names.
SQL is written primarily for MySQL. Assignment 6 uses LIMIT; Assignment 13 INTERSECT requires PostgreSQL or MySQL 8.0.31+.
The output files show expected results, not screenshots from a live SQL execution.

## Assignment index

| Lab | Topic | Existing reference files |
| --- | --- | --- |
| 01 | Creating a Table and Adding Rows | [SQL](Assignment_01/solution.sql) · [Expected output](Assignment_01/output.txt) · [Worksheet](Assignment_01/Assignment_01.pdf) |
| 02 | Updating and Deleting Rows | [SQL](Assignment_02/solution.sql) · [Expected output](Assignment_02/output.txt) · [Worksheet](Assignment_02/Assignment_02.pdf) |
| 03 | Selecting Columns and Rows with WHERE | [SQL](Assignment_03/solution.sql) · [Expected output](Assignment_03/output.txt) · [Worksheet](Assignment_03/Assignment_03.pdf) |
| 04 | Combining Conditions | [SQL](Assignment_04/solution.sql) · [Expected output](Assignment_04/output.txt) · [Worksheet](Assignment_04/Assignment_04.pdf) |
| 05 | Pattern Matching with LIKE | [SQL](Assignment_05/solution.sql) · [Expected output](Assignment_05/output.txt) · [Worksheet](Assignment_05/Assignment_05.pdf) |
| 06 | Sorting Rows and Removing Repeats | [SQL](Assignment_06/solution.sql) · [Expected output](Assignment_06/output.txt) · [Worksheet](Assignment_06/Assignment_06.pdf) |
| 07 | Using Aggregate Functions | [SQL](Assignment_07/solution.sql) · [Expected output](Assignment_07/output.txt) · [Worksheet](Assignment_07/Assignment_07.pdf) |
| 08 | Grouping Rows and Using HAVING | [SQL](Assignment_08/solution.sql) · [Expected output](Assignment_08/output.txt) · [Worksheet](Assignment_08/Assignment_08.pdf) |
| 09 | Aliases and CASE | [SQL](Assignment_09/solution.sql) · [Expected output](Assignment_09/output.txt) · [Worksheet](Assignment_09/Assignment_09.pdf) |
| 10 | INNER JOIN | [SQL](Assignment_10/solution.sql) · [Expected output](Assignment_10/output.txt) · [Worksheet](Assignment_10/Assignment_10.pdf) |
| 11 | Other Kinds of Joins | [SQL](Assignment_11/solution.sql) · [Expected output](Assignment_11/output.txt) · [Worksheet](Assignment_11/Assignment_11.pdf) |
| 12 | Using a Subquery | [SQL](Assignment_12/solution.sql) · [Expected output](Assignment_12/output.txt) · [Worksheet](Assignment_12/Assignment_12.pdf) |
| 13 | UNION and INTERSECT | [SQL](Assignment_13/solution.sql) · [Expected output](Assignment_13/output.txt) · [Worksheet](Assignment_13/Assignment_13.pdf) |
| 14 | Creating and Using a View | [SQL](Assignment_14/solution.sql) · [Expected output](Assignment_14/output.txt) · [Worksheet](Assignment_14/Assignment_14.pdf) |
| 15 | Indexes and Adding a Row | [SQL](Assignment_15/solution.sql) · [Expected output](Assignment_15/output.txt) · [Worksheet](Assignment_15/Assignment_15.pdf) |

Use the worksheets and checked-in references to revise concepts and compare your own practice queries. The repository does not establish that an individual answer was assessed or graded.

## Verify the sample queries locally

With Python 3.11 or newer installed, run this command from the repository root:

```sh
python verify_lab.py
```

No packages, server, credentials or database setup are needed. The standard-library
SQLite engine runs all 15 actual `solution.sql` files in separate in-memory
databases and compares all 41 SELECT result sets with independent expected rows.
The test handles duplicate rows (UNION ALL), NULLs from LEFT JOIN, explicit
outer result ordering, and verifies that Assignment 15 actually creates its city index.
The verifier also self-checks SQLite statement boundaries and ignores ORDER BY
inside quotes, comments, subqueries or window expressions. The 19 ordered
result sets are specified separately from the running SQL: accidentally
removing an outer ORDER BY now fails even if SQLite happens to return the
same rows.
Ten aggregate and alias result sets also check their column labels, so an
accidentally deleted or renamed alias fails even when the row values match.

This is a portable sample-data smoke test, not a certification of MySQL or
PostgreSQL syntax or performance. Use the intended database engine for those
checks. In particular, SQLite supports INTERSECT; MySQL versions before 8.0.31
need a different query. Results without ORDER BY are compared without assuming
row order. Results in the handwritten output.txt files remain examples; the
test uses its own expected values.
The sample connections also reject database attachment, file-export operations
that require attachment, connection-setting PRAGMAs and extension loading.
This is a local fixture safeguard, not a sandbox for untrusted SQL.


Made By Ayush Sharma

The SQLite sample verifier also applies a generous approximate instruction budget (2 million VM instructions per exercise connection). An accidentally runaway recursive query is interrupted; this is not a wall-clock deadline or a sandbox for arbitrary SQL. Use a fresh connection for each isolated exercise. Existing sample SQL and expected outputs are unchanged.

The verifier also caps a single SQLite value/row at 1 MiB and SQL statement text at 128 KiB, using Python 3.11+ per-connection limits. This prevents some low-instruction but memory-heavy sample expressions; it is not a process memory limit or security sandbox. For each known sample result the verifier reads at most the expected row count plus one, rejects extra result sets, and closes the cursor promptly instead of storing every returned row. This does not bound SQLite internal query memory.
