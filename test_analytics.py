"""Автоматизированные проверки СР5: SQLite и аналитический поиск."""
import tempfile
import unittest
from pathlib import Path
import json
import create_database
import analytics

BASE = Path(__file__).resolve().parent

class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"
        data = json.loads((BASE / "elective_system_data.json").read_text(encoding="utf-8"))
        create_database.sync_database(data, self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_database_created_and_counts(self):
        counts = create_database.database_summary(self.db)
        self.assertEqual(counts["Студенты"], 4)
        self.assertEqual(counts["Факультативы"], 4)
        self.assertEqual(counts["Оценки"], 5)

    def test_empty_criteria_returns_all_students(self):
        self.assertEqual(len(analytics.search_students([], db_path=self.db)), 4)

    def test_group_filter(self):
        rows = analytics.search_students([{"field":"Группа","operator":"Равно","value":"ИФ-21"}], db_path=self.db)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["group_name"] == "ИФ-21" for row in rows))

    def test_numeric_course_count(self):
        rows = analytics.search_students([{"field":"Количество факультативов","operator":"Не меньше","value":"2"}], db_path=self.db)
        self.assertEqual([r["last_name"] for r in rows], ["Козлова"])

    def test_average_grade_filter(self):
        rows = analytics.search_students([{"field":"Средний балл","operator":"Больше","value":"4"}], db_path=self.db)
        self.assertEqual([r["last_name"] for r in rows], ["Козлова"])

    def test_elective_contains(self):
        rows = analytics.search_students([{"field":"Факультатив","operator":"Текст содержит","value":"Python"}], db_path=self.db)
        self.assertEqual([r["last_name"] for r in rows], ["Козлова"])

    def test_and_or_logic(self):
        conditions = [
            {"field":"Группа","operator":"Равно","value":"ИФ-21"},
            {"field":"Количество факультативов","operator":"Не меньше","value":"2"},
        ]
        self.assertEqual(len(analytics.search_students(conditions,"AND",self.db)), 1)
        self.assertEqual(len(analytics.search_students(conditions,"OR",self.db)), 2)

    def test_sql_injection_is_parameterized(self):
        rows = analytics.search_students([{"field":"Фамилия","operator":"Равно","value":"' OR 1=1 --"}], db_path=self.db)
        self.assertEqual(rows, [])

    def test_invalid_numeric_value(self):
        with self.assertRaises(ValueError):
            analytics.search_students([{"field":"Средний балл","operator":"Больше","value":"abc"}], db_path=self.db)

    def test_invalid_join(self):
        with self.assertRaises(ValueError):
            analytics.search_students([], "XOR", self.db)

if __name__ == "__main__":
    unittest.main(verbosity=2)
