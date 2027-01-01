"""Execute the actual lab SQL in isolated, in-memory SQLite databases.

This is a portable sample-result smoke test, not a MySQL compatibility test.
Each SELECT is compared to an independent expected result. Only queries with
explicitly required ordering must produce a particular row order.
"""
import re
import sqlite3
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    1: [[(101, "Asha", 78), (102, "Rohan", 64), (103, "Neha", 88)]],
    2: [
        [(1, "Notebook", 80), (2, "Pen", 120), (3, "Bag", 0)],
        [(1, "Notebook", 80), (2, "Pen", 130), (3, "Bag", 0)],
        [(1, "Notebook", 80), (2, "Pen", 130)],
    ],
    3: [
        [("Asha", 78), ("Rohan", 64), ("Neha", 88), ("Deepak", 52)],
        [(101, "Asha", 78), (102, "Rohan", 64), (103, "Neha", 88)],
        [("Neha",)],
    ],
    4: [
        [("Asha", 45)], [("Asha", 45), ("Meera", 72)],
        [("Meera", "Tigers"), ("Kiran", "Lions")],
    ],
    5: [[("Database Systems",), ("Data Structures in C",)],
        [("Data Structures in C",)], [("Short Stories",)]],
    6: [
        [("Calculator", 850), ("Bag", 500), ("Notebook", 60), ("Pen", 15)],
        [("Electronics",), ("Office",), ("Stationery",)],
        [("Calculator", 850), ("Bag", 500)],
    ],
    7: [[(4,)], [(41000,)], [(12000,)]],
    8: [
        [("North", 2), ("South", 2)],
        [("North", 23000), ("South", 18000)],
        [("North", 23000)],
    ],
    9: [
        [("Asha", 92), ("Rohan", 47), ("Neha", 68), ("Meera", 33)],
        [("Asha", "Pass"), ("Rohan", "Pass"), ("Neha", "Pass"), ("Meera", "Fail")],
        [("Asha", 97), ("Rohan", 52), ("Neha", 73), ("Meera", 38)],
    ],
    10: [
        [("Anita", "Accounts"), ("Deepak", "Accounts"), ("Lata", "Sales"), ("Pooja", "Sales")],
        [("Lata",), ("Pooja",)],
        [("Anita", "Accounts", 90000), ("Deepak", "Accounts", 60000),
         ("Lata", "Sales", 55000), ("Pooja", "Sales", 42000)],
    ],
    11: [
        [("Eagles", "Asha"), ("Eagles", "Meera"), ("Lions", None), ("Tigers", "Arjun")],
        [(team, player) for team in ("Eagles", "Lions", "Tigers") for player in ("Arjun", "Asha", "Meera")],
        [("Arjun", "Tigers"), ("Asha", "Eagles"), ("Meera", "Eagles")],
    ],
    12: [[("Neha",)], [(3,)], [("Asha",), ("Neha",), ("Rohan",)]],
    13: [
        [("Asha",), ("Meera",), ("Neha",), ("Pooja",), ("Rohan",)],
        [("Neha",)],
        [("Asha",), ("Meera",), ("Neha",), ("Neha",), ("Pooja",), ("Rohan",)],
    ],
    14: [[("Asha", 78), ("Neha", 88)], [("Asha",), ("Neha",)]],
    15: [
        [("Asha",), ("Deepak",)],
        [(1, "Kiran", "Kochi"), (2, "Deepak", "Delhi"), (3, "Lata", "Mumbai"),
         (4, "Asha", "Delhi"), (5, "Arjun", "Pune")],
    ],
}


# Existing sample tasks that require ordered output. These are independent
# of the statement being tested: removing ORDER BY must not silently switch
# an exercise from an ordered result assertion to a multiset assertion.
# Indices are 1-based SELECT result-set positions, not worksheet task numbers.
ORDERED_RESULTS = {
    6: {1, 2, 3}, 8: {1, 2, 3}, 10: {1, 2, 3}, 11: {1, 2, 3},
    12: {3}, 13: {1, 2, 3}, 14: {2}, 15: {1, 2},
}


# Column labels are part of the existing aggregate/alias exercises, not merely
# the numerical row values. Keep these expectations separate from the running
# SELECT text so a deleted or misspelled AS alias cannot pass unnoticed.
EXPECTED_COLUMNS = {
    7: {1: ("num_sales",), 2: ("total",), 3: ("highest",)},
    8: {1: ("region", "num_sales"), 2: ("region", "total"),
        3: ("region", "total")},
    9: {1: ("student_name", "score"), 2: ("name", "result"),
        3: ("name", "with_bonus")},
    12: {2: ("members",)},
}


def assert_result_columns(test, number, task, actual):
    """Validate the named columns for the explicitly recorded exercises."""
    wanted = EXPECTED_COLUMNS.get(number, {}).get(task)
    if wanted is not None:
        test.assertEqual(actual, wanted, "Result column labels")


# This is a small scanner for SQLite smoke-test ordering, not a general SQL
# parser. Quoted literals/identifiers remain single tokens; comments disappear.
SQL_TOKEN = re.compile(
    r"--[^\n]*|/\*[\s\S]*?\*/|"
    r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\]|"
    r"[A-Za-z_][A-Za-z0-9_$]*|[^\s]"
)


def sql_tokens(script):
    for match in SQL_TOKEN.finditer(script):
        token = match.group()
        if not token.startswith(("--", "/*")):
            yield token


def has_outer_order_by(statement):
    """Require ORDER BY on the outer result, not a literal or a subquery."""
    depth = 0
    previous = ""
    for token in sql_tokens(statement):
        if token == "(":
            depth += 1
            previous = ""
        elif token == ")":
            depth = max(0, depth - 1)
            previous = ""
        elif depth == 0:
            word = token.upper()
            if previous == "ORDER" and word == "BY":
                return True
            previous = word
    return False


def statements(script):
    """Split complete SQLite statements, respecting quoted semicolons."""
    pending = ""
    for char in script:
        pending += char
        if char == ";" and sqlite3.complete_statement(pending):
            yield pending
            pending = ""
    # Current scripts require terminators; trailing comment/whitespace is fine.
    if any(sql_tokens(pending)):
        raise ValueError("Incomplete SQL statement at end of file")


def assert_result_rows(test, number, task, ordered, actual, wanted):
    """Compare rows under the independently recorded ordering contract."""
    if task in ORDERED_RESULTS.get(number, ()):
        test.assertTrue(ordered, "Required outer ORDER BY is missing")
        test.assertEqual(actual, wanted)
    else:
        # Counter keeps duplicate rows, unlike a set.
        test.assertEqual(Counter(actual), Counter(wanted))


def check_result(test, number, task, statement, cursor, wanted):
    """Read at most one row beyond the independent sample expectation.

    A mistaken SELECT can return many large rows within the SQL VM budget.
    Do not accumulate them all before comparing the tiny sample result.
    """
    columns = tuple(column[0] for column in cursor.description)
    assert_result_columns(test, number, task, columns)
    actual = cursor.fetchmany(len(wanted) + 1)
    test.assertLessEqual(len(actual), len(wanted), "Unexpected extra result rows")
    assert_result_rows(test, number, task, has_outer_order_by(statement),
                       actual, wanted)


def sample_database(*, instruction_budget=2_000_000):
    """Open a sample-only connection; reject file-backed database attachment.

    This protects the local fixtures from common disk side effects, but is
    not a sandbox for arbitrary untrusted SQL.
    """
    if type(instruction_budget) is not int or instruction_budget < 1_000:
        raise ValueError("Provide an integer instruction budget of at least 1000")
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA temp_store = MEMORY")
    # VM instructions alone do not cap one cell or the amount of SQL text:
    # a single zeroblob() could allocate a huge value in very few steps.
    # Python 3.11+ exposes SQLite's per-connection runtime length limits.
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1024 * 1024)
    db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 128 * 1024)

    # A deliberately generous cumulative verifier budget helps prevent a
    # mistaken recursive CTE from running indefinitely. It is approximate
    # SQLite VM work, not a wall-clock or security sandbox guarantee.
    remaining = instruction_budget
    def progress():
        nonlocal remaining
        remaining -= 1_000
        return int(remaining <= 0)
    db.set_progress_handler(progress, 1_000)

    def authorize(action, arg1, arg2, _database, _source):
        if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA:
            # The existing verifier reads index metadata and needs no other
            # PRAGMA commands. Avoid changing connection/process settings.
            if (arg1 or "").casefold() not in ("index_list", "index_info"):
                return sqlite3.SQLITE_DENY
        # SQLite normally disables dynamic extension loading here anyway.
        # Explicitly deny the SQL function as well as new virtual tables.
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").casefold() == "load_extension":
            return sqlite3.SQLITE_DENY
        if action in (sqlite3.SQLITE_CREATE_VTABLE, sqlite3.SQLITE_DROP_VTABLE):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    db.set_authorizer(authorize)
    return db


class HarnessCases(unittest.TestCase):
    def test_sample_database_rejects_disk_backed_operations(self):
        with tempfile.TemporaryDirectory() as directory, closing(sample_database()) as db:
            destination = Path(directory) / "unexpected.sqlite"
            db.execute("CREATE TABLE demo (n INT)")
            db.execute("CREATE INDEX idx_demo ON demo(n)")
            db.execute("INSERT INTO demo VALUES (1)")
            db.commit()
            for statement, parameters in (
                ("ATTACH DATABASE ? AS unintended", (str(destination),)),
                ("VACUUM INTO ?", (str(destination),)),
                ("PRAGMA temp_store = FILE", ()),
                ("SELECT load_extension(?)", (str(destination),)),
            ):
                with self.subTest(statement=statement):
                    with self.assertRaises(sqlite3.DatabaseError):
                        db.execute(statement, parameters)
                    self.assertFalse(destination.exists())
            # Normal sample operations and read-only index inspection still work.
            self.assertEqual(db.execute("SELECT n FROM demo").fetchall(), [(1,)])
            self.assertIn("idx_demo", [row[1] for row in db.execute("PRAGMA index_list(demo)")])
            self.assertEqual(db.execute("PRAGMA index_info(idx_demo)").fetchall(), [(0, 0, "n")])

    def test_sample_database_interrupts_excessive_recursive_work(self):
        # A finite but deliberately expensive fictional query reproduces an
        # accidental runaway lab statement without hanging the test runner.
        with closing(sample_database(instruction_budget=10_000)) as db:
            db.execute("CREATE TABLE demo (n INT)")
            db.execute("INSERT INTO demo VALUES (4)")
            self.assertEqual(db.execute("SELECT n FROM demo").fetchone(), (4,))
            with self.assertRaisesRegex(sqlite3.OperationalError, "interrupted"):
                db.execute(
                    "WITH RECURSIVE count(n) AS (SELECT 1 UNION ALL "
                    "SELECT n + 1 FROM count WHERE n < 100000) "
                    "SELECT sum(n) FROM count"
                ).fetchone()
        # The exhausted verification connection does not poison a new exercise.
        with closing(sample_database()) as fresh:
            self.assertEqual(fresh.execute("SELECT 3 + 4").fetchone(), (7,))

    def test_sample_database_bounds_single_values_and_statement_size(self):
        with closing(sample_database()) as db:
            # These finite synthetic queries cost very few VM instructions
            # but would otherwise allocate oversized inputs or output cells.
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("SELECT zeroblob(2 * 1024 * 1024)").fetchone()
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("SELECT 1 /*" + "x" * (129 * 1024) + "*/").fetchone()
            self.assertEqual(db.execute("SELECT length(zeroblob(4096))").fetchone(), (4096,))
            self.assertEqual(db.execute("SELECT 1").fetchone(), (1,))

    def test_result_reader_stops_after_first_unexpected_row(self):
        with closing(sample_database()) as db:
            query = ("WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL "
                     "SELECT n + 1 FROM seq WHERE n < 1000) SELECT n FROM seq")
            with closing(db.execute(query)) as cursor:
                with self.assertRaisesRegex(AssertionError, "Unexpected extra result rows"):
                    check_result(self, 1, 1, query, cursor, [(1,), (2,)])
                # The remainder was not fetched into Python.
                self.assertEqual(cursor.fetchone(), (4,))
            for query, wanted in (
                ("SELECT 1 UNION ALL SELECT 1", [(1,), (1,)]),
                ("SELECT 1 WHERE 0", []),
            ):
                with self.subTest(query=query), closing(db.execute(query)) as cursor:
                    check_result(self, 1, 1, query, cursor, wanted)
                    self.assertIsNone(cursor.fetchone())
            with closing(db.execute("SELECT 1")) as cursor:
                with self.assertRaises(AssertionError):
                    check_result(self, 1, 1, "SELECT 1", cursor, [(1,), (2,)])
            with closing(db.execute("SELECT 1")) as cursor:
                with self.assertRaisesRegex(AssertionError, "Unexpected extra result rows"):
                    check_result(self, 1, 1, "SELECT 1", cursor, [])

    def test_alias_contract_detects_renamed_column(self):
        # A row comparison alone cannot distinguish a changed column label.
        with closing(sqlite3.connect(":memory:")) as db:
            cursor = db.execute("SELECT 1 AS num_sales;")
            wanted_rows = cursor.fetchall()
            assert_result_columns(self, 7, 1,
                                  tuple(col[0] for col in cursor.description))
            for query in ("SELECT 1 AS sales;", "SELECT 1;"):
                with self.subTest(query=query):
                    cursor = db.execute(query)
                    self.assertEqual(cursor.fetchall(), wanted_rows)
                    with self.assertRaisesRegex(AssertionError, "Result column labels"):
                        assert_result_columns(self, 7, 1,
                                              tuple(col[0] for col in cursor.description))
            # Unspecified column labels intentionally have no contract.
            assert_result_columns(self, 1, 1, ("sample",))


    def test_ordering_contract_detects_removed_clause(self):
        # Fictional rows happen to be returned in the desired order. The
        # deleted clause itself is still a regression on an ordered task.
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE demo (n INT)")
            db.executemany("INSERT INTO demo VALUES (?)", [(2,), (1,)])
            ordered = "SELECT n FROM demo ORDER BY n DESC;"
            unordered = "SELECT n FROM demo;"
            expected = [(2,), (1,)]
            self.assertEqual(db.execute(unordered).fetchall(), expected)
            assert_result_rows(self, 6, 1, has_outer_order_by(ordered),
                               db.execute(ordered).fetchall(), expected)
            with self.assertRaisesRegex(AssertionError, "Required outer ORDER BY"):
                assert_result_rows(self, 6, 1, has_outer_order_by(unordered),
                                   db.execute(unordered).fetchall(), expected)
            # An unordered sample can still compare the same rows as a multiset.
            assert_result_rows(self, 1, 1, False, [(1,), (2,)], expected)


    def test_sqlite_outer_ordering(self):
        queries = (
            ("SELECT '--' AS value ORDER BY value;", True),
            ("SELECT 1 ORDER /* separator */ BY 1;", True),
            ("SELECT 'ORDER BY' AS value;", False),
            ('SELECT 1 AS "ORDER BY";', False),
            ("SELECT 1 AS [ORDER BY];", False),
            ("SELECT 1 AS `ORDER BY`;", False),
            ("SELECT * FROM (SELECT 1 ORDER BY 1);", False),
            ("SELECT 1 /* ORDER BY */;", False),
            ("SELECT 1 -- ORDER BY\n;", False),
            ("WITH t AS (SELECT 1 ORDER BY 1) SELECT * FROM t ORDER BY 1;", True),
            ("SELECT ROW_NUMBER() OVER (ORDER BY 1);", False),
        )
        with closing(sqlite3.connect(":memory:")) as db:
            for query, ordered in queries:
                with self.subTest(query=query):
                    self.assertIsNotNone(db.execute(query).description)
                    self.assertEqual(has_outer_order_by(query), ordered)

    def test_statement_terminators(self):
        script = "SELECT ';--' AS val; /* trailing comment; ORDER BY */\n-- end"
        chunks = list(statements(script))
        self.assertEqual(len(chunks), 1)
        with closing(sqlite3.connect(":memory:")) as db:
            self.assertEqual(db.execute(chunks[0]).fetchall(), [(";--",)])
        self.assertEqual(list(statements("/* comments only */\n-- end")), [])
        for incomplete in ("SELECT 1", "SELECT 'unfinished", "SELECT 1; /* unfinished"):
            with self.subTest(incomplete=incomplete):
                with self.assertRaisesRegex(ValueError, "Incomplete SQL"):
                    list(statements(incomplete))


class LabResults(unittest.TestCase):
    def test_assignment_files(self):
        paths = sorted(ROOT.glob("Assignment_*/solution.sql"))
        self.assertEqual([p.parent.name for p in paths],
                         [f"Assignment_{i:02}" for i in EXPECTED])
        for path in paths:
            with self.subTest(path=path.parent.name):
                self.assertTrue((path.parent / "output.txt").is_file())
                self.assertTrue((path.parent / f"{path.parent.name}.pdf").is_file())

    def test_sample_results(self):
        for number, expected in EXPECTED.items():
            path = ROOT / f"Assignment_{number:02}" / "solution.sql"
            with self.subTest(assignment=number):
                db = sample_database()
                try:
                    task = 0
                    for statement in statements(path.read_text(encoding="utf-8-sig")):
                        with closing(db.execute(statement)) as cursor:
                            if cursor.description:
                                task += 1
                                self.assertLessEqual(task, len(expected), "Unexpected extra SELECT result")
                                with self.subTest(result_set=task):
                                    check_result(self, number, task, statement, cursor, expected[task - 1])
                    self.assertEqual(task, len(expected), "SELECT result count")
                    if number == 15:
                        indexes = db.execute("PRAGMA index_list(customer)").fetchall()
                        self.assertIn("idx_city", [row[1] for row in indexes])
                        self.assertEqual(db.execute("PRAGMA index_info(idx_city)").fetchall(),
                                         [(0, 2, "city")])
                finally:
                    db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
