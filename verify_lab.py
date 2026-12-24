"""Execute the actual lab SQL in isolated, in-memory SQLite databases.

This is a portable sample-result smoke test, not a MySQL compatibility test.
Each SELECT is compared to an independent expected result. Only queries with
explicit ORDER BY must produce a particular row order.
"""
import re
import sqlite3
import unittest
from collections import Counter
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


def statements(script):
    """Split complete SQLite statements, respecting quoted semicolons."""
    pending = ""
    for char in script:
        pending += char
        if char == ";" and sqlite3.complete_statement(pending):
            yield pending
            pending = ""
    # Current scripts require terminators; trailing comment/whitespace is fine.
    if re.sub(r"--[^\n]*", "", pending).strip():
        raise ValueError("Incomplete SQL statement at end of file")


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
                db = sqlite3.connect(":memory:")
                try:
                    results = []
                    for statement in statements(path.read_text(encoding="utf-8-sig")):
                        cursor = db.execute(statement)
                        if cursor.description:
                            sql = re.sub(r"--[^\n]*", "", statement)
                            ordered = bool(re.search(r"\bORDER\s+BY\b", sql, re.I))
                            results.append((ordered, cursor.fetchall()))
                    self.assertEqual(len(results), len(expected), "SELECT result count")
                    for task, ((ordered, actual), wanted) in enumerate(zip(results, expected), 1):
                        with self.subTest(result_set=task):
                            if ordered:
                                self.assertEqual(actual, wanted)
                            else:
                                # Counter keeps duplicate rows, unlike a set.
                                self.assertEqual(Counter(actual), Counter(wanted))
                    if number == 15:
                        indexes = db.execute("PRAGMA index_list(customer)").fetchall()
                        self.assertIn("idx_city", [row[1] for row in indexes])
                        self.assertEqual(db.execute("PRAGMA index_info(idx_city)").fetchall(),
                                         [(0, 2, "city")])
                finally:
                    db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
