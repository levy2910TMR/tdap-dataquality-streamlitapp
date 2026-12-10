import json
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
PARAMETERS = [
    {"name": "COLUMN", "type": "COLUMN", "required": True},
    {"name": "VALUES", "type": "COLUMN_VALUES", "source_column": "COLUMN"},
]


class FakeCursor:
    def __init__(self, queries):
        self.queries = queries
        self.rows = []

    def execute(self, query, params=None, **kwargs):
        self.queries.append((query, params))
        if "FROM DP_DEV_MTD.DATA_QUALITY.DQ_ASSET" in query:
            self.rows = [(1, "ASSET", "DP_{ENV}", "PUBLIC", "ITEMS", "TABLE", None)]
        elif "FROM DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE" in query:
            self.rows = [(
                2, "RULE", "Rule", None, json.dumps(PARAMETERS),
                "SELECT 1 WHERE {{DATE_PREDICATE}}",
            )]
        elif "INFORMATION_SCHEMA.COLUMNS" in query:
            self.rows = [
                ("CATEGORY", "TEXT", 1),
                ("TRANSIT_DATE", "DATE", 2),
                ("EVENT_TS", "TIMESTAMP_NTZ", 3),
                ("LEGACY_TS", "TIMESTAMP", 4),
            ]
        elif "SELECT DISTINCT" in query:
            self.rows = [("A",)]
        elif "SELECT COUNT(*)" in query:
            self.rows = [(0,)]
        else:
            self.rows = []
        return self

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]

    def close(self):
        pass


class FakeConnection:
    def __init__(self, queries):
        self.queries = queries

    def cursor(self):
        return FakeCursor(self.queries)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class AutomationFlowTests(unittest.TestCase):
    def test_configure_saves_scheduled_test_and_uses_dev_for_previews(self):
        queries = []
        with patch("test_ui.test_header"), patch("connection.get_connection", side_effect=lambda: FakeConnection(queries)):
            app = AppTest.from_file(str(ROOT / "pages/1_Configure_Test.py")).run()
            app.selectbox(key="selected_asset_id").select(1).run()
            app.selectbox(key="selected_test").select("RULE").run()
            app.selectbox(key="dq_parameter_RULE_COLUMN").select("CATEGORY").run()
            date_column = app.selectbox(key="date_column_name")
            self.assertEqual(
                date_column.options,
                [
                    "None - run against the whole asset",
                    "TRANSIT_DATE",
                    "EVENT_TS",
                ],
            )
            date_column.select("TRANSIT_DATE").run()
            app.checkbox(key="require_daily_data").check().run()
            self.assertFalse(app.exception)
            self.assertNotIn("Execution Mode", [widget.label for widget in app.selectbox])
            app.button[0].click().run()
            self.assertFalse(app.error)
            app.button[1].click().run()
            self.assertFalse(app.error)

        inserts = [(query, params) for query, params in queries if "INSERT INTO" in query]
        self.assertEqual(len(inserts), 1)
        self.assertEqual(inserts[0][1][2], 1)
        self.assertEqual(inserts[0][1][3], "TRANSIT_DATE")
        self.assertTrue(inserts[0][1][4])
        self.assertEqual(inserts[0][1][6], "DAILY")
        self.assertNotIn("ENV", json.loads(inserts[0][1][5]))
        self.assertIn("DATE_COLUMN_NAME", inserts[0][0])
        self.assertIn("REQUIRE_DAILY_DATA", inserts[0][0])
        preview_queries = [query for query, _ in queries if "INFORMATION_SCHEMA.COLUMNS" in query or "SELECT DISTINCT" in query]
        self.assertTrue(any("SELECT DISTINCT" in query for query in preview_queries))
        self.assertTrue(all('"DP_DEV"' in query for query in preview_queries))

    def test_edit_resolves_template_database_for_previews(self):
        queries = []
        frames = [
            pd.DataFrame([{
                "TEST_ID": 3, "TEST_CODE": "TEST", "ASSET_ID": 1,
                "TEMPLATE_ID": 2, "PARAMETERS_JSON": json.dumps({"COLUMN": "CATEGORY", "VALUES": ["A"]}),
                "DATE_COLUMN_NAME": None, "REQUIRE_DAILY_DATA": False,
                "FREQUENCY": "DAILY",
                "RUN_DAY_OF_MONTH": None, "RUN_MONTH_OF_YEAR": None,
                "PASS_LOWER_BOUND": 0, "PASS_UPPER_BOUND": 0, "STATUS": "ACTIVE",
            }]),
            pd.DataFrame([{
                "ASSET_ID": 1, "ASSET_CODE": "ASSET", "DATABASE_NAME": "DP_{ENV}",
                "SCHEMA_NAME": "PUBLIC", "OBJECT_NAME": "ITEMS", "OBJECT_TYPE": "TABLE", "STATUS": "ACTIVE",
            }]),
            pd.DataFrame([{
                "TEMPLATE_ID": 2, "TEMPLATE_CODE": "RULE", "TEMPLATE_NAME": "Rule",
                "PARAMETER_DEFINITION": json.dumps(PARAMETERS),
                "SQL_TEMPLATE": "SELECT 1 WHERE {{DATE_PREDICATE}}",
            }]),
        ]
        with patch("test_ui.test_header"), patch("connection.get_connection", side_effect=lambda: FakeConnection(queries)), patch("pandas.read_sql", side_effect=frames):
            app = AppTest.from_file(str(ROOT / "pages/5_Edit_Test.py")).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)

        preview_queries = [query for query, _ in queries if "INFORMATION_SCHEMA.COLUMNS" in query or "SELECT DISTINCT" in query]
        self.assertTrue(any("SELECT DISTINCT" in query for query in preview_queries))
        self.assertTrue(all('"DP_DEV"' in query for query in preview_queries))


if __name__ == "__main__":
    unittest.main()