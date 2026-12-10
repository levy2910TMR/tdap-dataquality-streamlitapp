import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest


PAGE = Path(__file__).resolve().parents[1] / "pages" / "4_Run_Tests.py"
TESTS = pd.DataFrame([
    {
        "TEST_ID": 11, "TEST_CODE": "DQ_ONE", "TEMPLATE_CODE": "NOT_NULL",
        "TEMPLATE_NAME": "Not null", "ASSET_ID": 1, "ASSET_CODE": "A",
        "DATABASE_NAME": "DP_{ENV}", "SCHEMA_NAME": "PUBLIC",
        "OBJECT_NAME": "CUSTOMERS",
    },
    {
        "TEST_ID": 12, "TEST_CODE": "DQ_TWO", "TEMPLATE_CODE": "UNIQUE",
        "TEMPLATE_NAME": "Unique", "ASSET_ID": 2, "ASSET_CODE": "B",
        "DATABASE_NAME": "DP_{ENV}", "SCHEMA_NAME": "PUBLIC",
        "OBJECT_NAME": "ORDERS",
    },
    {
        "TEST_ID": 13, "TEST_CODE": "DQ_THREE", "TEMPLATE_CODE": "UNIQUE",
        "TEMPLATE_NAME": "Unique", "ASSET_ID": 1, "ASSET_CODE": "A",
        "DATABASE_NAME": "DP_{ENV}", "SCHEMA_NAME": "PUBLIC",
        "OBJECT_NAME": "CUSTOMERS",
    },
    {
        "TEST_ID": 14, "TEST_CODE": "DQ_FOUR", "TEMPLATE_CODE": "NOT_NULL",
        "TEMPLATE_NAME": "Not null", "ASSET_ID": 2, "ASSET_CODE": "B",
        "DATABASE_NAME": "DP_{ENV}", "SCHEMA_NAME": "PUBLIC",
        "OBJECT_NAME": "ORDERS",
    },
])
RESULT_COLUMNS = [
    "TEST_ID", "TEST_CODE", "TEMPLATE_NAME", "DATABASE_NAME", "SCHEMA_NAME",
    "OBJECT_NAME", "JOB_ID", "JOB_STATUS", "TARGET_DATE", "RECORD_COUNT",
    "FAILURE_REASON", "DQ_OUTCOME", "METRIC_VALUE",
    "ERROR_MESSAGE", "GENERATED_SQL",
]


def read_test_data(query, connection, **kwargs):
    if "DQ_REQUEST_TEST RT" in query:
        return pd.DataFrame(columns=RESULT_COLUMNS)
    return TESTS.copy()


class FakeConnection:
    def __init__(self, events, fail_jobs=False, fail_run=False):
        self.events = events
        self.fail_jobs = fail_jobs
        self.fail_run = fail_run

    def cursor(self):
        return self

    def execute(self, query, params):
        self.events.append(("execute", query, params))
        if self.fail_jobs and "SP_CREATE_DQ_JOBS" in query:
            raise RuntimeError("Planning failed")
        if self.fail_run and "SP_RUN_DQ_JOBS" in query:
            raise RuntimeError("Execution failed")

    def fetchone(self):
        return (123,)

    def commit(self):
        self.events.append(("commit",))

    def close(self):
        pass


class ManualRunTests(unittest.TestCase):
    def run_page(self, events, fail_jobs=False, fail_run=False):
        def connection():
            return FakeConnection(events, fail_jobs, fail_run)

        connection_patch = patch(
            "connection.get_connection", side_effect=connection
        )
        read_patch = patch("pandas.read_sql", side_effect=read_test_data)
        with connection_patch, read_patch:
            app = AppTest.from_file(str(PAGE)).run()
            app.selectbox[0].select("UAT").run()
            app.checkbox(key="manual_test_11").check().run()
            app.checkbox(key="manual_test_12").check().run()
            app.button(key="plan_manual_request").click().run()
        return app

    def test_runs_selected_tests_for_environment(self):
        events = []
        app = self.run_page(events)
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(len(app.success), 1)
        calls = [event for event in events if event[0] == "execute"]
        self.assertEqual(len(calls), 5)
        self.assertIn("SP_CREATE_DQ_REQUEST", calls[0][1])
        self.assertEqual(calls[0][2], ("MANUAL", "UAT"))
        self.assertEqual(
            [call[2] for call in calls[1:3]], [(123, 11), (123, 12)]
        )
        self.assertIn("SP_CREATE_DQ_JOBS", calls[3][1])
        self.assertEqual(calls[3][2], (123,))
        self.assertIn("SP_RUN_DQ_JOBS", calls[4][1])
        self.assertEqual(calls[4][2], (123,))
        self.assertLess(events.index(("commit",)), events.index(calls[3]))
        self.assertEqual(
            app.session_state["manual_request"]["status"], "run_called"
        )

    def test_failed_planning_keeps_request_id(self):
        events = []
        app = self.run_page(events, fail_jobs=True)
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertTrue(app.warning)
        self.assertEqual(
            app.session_state["manual_request"]["request_id"], 123
        )
        self.assertEqual(
            app.session_state["manual_request"]["status"], "incomplete"
        )
        self.assertFalse(any(
            event[0] == "execute" and "SP_RUN_DQ_JOBS" in event[1]
            for event in events
        ))

    def test_failed_execution_keeps_planned_request_id(self):
        events = []
        app = self.run_page(events, fail_run=True)
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertTrue(app.warning)
        self.assertEqual(
            app.session_state["manual_request"]["request_id"], 123
        )
        self.assertEqual(
            app.session_state["manual_request"]["status"], "planned"
        )
        self.assertEqual(
            sum(event[0] == "execute" and "SP_RUN_DQ_JOBS" in event[1]
                for event in events),
            1,
        )

    def test_request_results_and_refresh_do_not_run_jobs_again(self):
        events = []
        result_queries = []
        results = pd.DataFrame([
            [11, "ONE", "Rule", "DB", "S", "A", 1, "DONE", None, 100,
             None, "PASS", 0, None, "SELECT 1"],
            [12, "TWO", "Rule", "DB", "S", "B", 2, "DONE", "2026-12-08",
             0, "Required daily data missing", "FAIL", 2, None, "SELECT 2"],
            [13, "THREE", "Rule", "DB", "S", "A", 3, "ERROR", None, None,
             None, None, None, "Failed", None],
            [14, "FOUR", "Rule", "DB", "S", "B", None, None, None, None,
             None, None, None, None, None],
        ], columns=RESULT_COLUMNS)

        def read_sql(query, connection, **kwargs):
            if "DQ_REQUEST_TEST RT" in query:
                result_queries.append((query, kwargs.get("params")))
                return results.copy()
            return TESTS.copy()

        connection_patch = patch(
            "connection.get_connection", return_value=FakeConnection(events)
        )
        with connection_patch, patch("pandas.read_sql", side_effect=read_sql):
            app = AppTest.from_file(str(PAGE)).run()
            app.checkbox(key="manual_test_11").check().run()
            app.button(key="plan_manual_request").click().run()
            self.assertFalse(app.error)
            metrics = {metric.label: metric.value for metric in app.metric}
            self.assertEqual(metrics["Jobs"], "3")
            self.assertEqual(metrics["Pass"], "1")
            self.assertEqual(metrics["Fail"], "1")
            self.assertEqual(metrics["Error"], "1")
            self.assertEqual(metrics["Other / pending"], "1")
            self.assertEqual(len(app.dataframe[0].value), 4)
            self.assertEqual([code.value for code in app.code],
                             ["SELECT 1", "SELECT 2"])
            self.assertTrue(any("No generated SQL" in item.value
                                for item in app.info))
            self.assertEqual(
                app.dataframe[0].value.iloc[3]["JOB_STATUS"], "No job"
            )
            self.assertEqual(
                app.dataframe[0].value.iloc[3]["DQ_OUTCOME"], "No outcome"
            )
            self.assertEqual(
                app.dataframe[0].value.iloc[0]["TARGET_DATE"], "Full Table"
            )
            self.assertEqual(
                app.dataframe[0].value.iloc[1]["FAILURE_REASON"],
                "Required daily data missing",
            )
            self.assertEqual(
                app.dataframe[0].value.iloc[1]["RECORD_COUNT"], 0
            )
            self.assertEqual(result_queries[-1][1], (123,))
            self.assertIn("J.GENERATED_SQL", result_queries[-1][0])
            self.assertIn("R.TARGET_DATE", result_queries[-1][0])
            self.assertIn("R.RECORD_COUNT", result_queries[-1][0])
            self.assertIn("R.FAILURE_REASON", result_queries[-1][0])
            self.assertIn("DQ_TEST T", result_queries[-1][0])
            call_count = len([
                event for event in events if event[0] == "execute"
            ])
            app.button(key="refresh_manual_results").click().run()
            self.assertEqual(len(result_queries), 2)
            self.assertEqual(
                len([event for event in events if event[0] == "execute"]),
                call_count,
            )

    def test_results_error_does_not_hide_request(self):
        events = []

        def read_sql(query, connection, **kwargs):
            if "DQ_REQUEST_TEST RT" in query:
                raise RuntimeError("Results unavailable")
            return TESTS.copy()

        connection_patch = patch(
            "connection.get_connection", return_value=FakeConnection(events)
        )
        with connection_patch, patch("pandas.read_sql", side_effect=read_sql):
            app = AppTest.from_file(str(PAGE)).run()
            app.checkbox(key="manual_test_11").check().run()
            app.button(key="plan_manual_request").click().run()
            self.assertEqual(
                app.session_state["manual_request"]["request_id"], 123
            )
            self.assertTrue(any("Results unavailable" in item.value
                                for item in app.error))
            self.assertEqual(
                app.session_state["manual_request"]["status"], "run_called"
            )

    def test_search_and_asset_filter(self):
        connection = patch(
            "connection.get_connection", return_value=FakeConnection([])
        )
        read_tests = patch("pandas.read_sql", side_effect=read_test_data)
        with connection, read_tests as read_sql:
            app = AppTest.from_file(str(PAGE)).run()
            self.assertTrue(app.button(key="plan_manual_request").disabled)
            app.text_input[0].set_value("unique").run()
            self.assertEqual(len(app.checkbox), 2)
            app.multiselect[0].select("DP_{ENV}.PUBLIC.CUSTOMERS").run()
            self.assertEqual(len(app.checkbox), 1)
            app.multiselect[0].select("DP_{ENV}.PUBLIC.ORDERS").run()
            self.assertEqual(len(app.checkbox), 2)
            self.assertIn(
                "UPPER(T.STATUS) = 'ACTIVE'", read_sql.call_args[0][0]
            )

    def test_bulk_selection_retains_pairs_across_filters(self):
        events = []
        connection = patch(
            "connection.get_connection", return_value=FakeConnection(events)
        )
        read_tests = patch("pandas.read_sql", side_effect=read_test_data)
        with connection, read_tests:
            app = AppTest.from_file(str(PAGE)).run()
            app.multiselect[0].select("DP_{ENV}.PUBLIC.CUSTOMERS").run()
            app.button(key="select_matching_tests").click().run()
            self.assertEqual(
                set(app.session_state["manual_selected_tests"]),
                {11, 13},
            )
            app.multiselect[0].unselect("DP_{ENV}.PUBLIC.CUSTOMERS").run()
            app.multiselect[1].select("NOT_NULL").run()
            app.button(key="select_matching_tests").click().run()
            self.assertEqual(
                set(app.session_state["manual_selected_tests"]),
                {11, 13, 14},
            )
            app.button(key="remove_manual_test_13").click().run()
            self.assertEqual(
                set(app.session_state["manual_selected_tests"]), {11, 14}
            )
            app.button(key="plan_manual_request").click().run()
            self.assertFalse(app.error)
            inserted = [
                event[2][1] for event in events
                if event[0] == "execute" and "INSERT INTO" in event[1]
            ]
            self.assertEqual(set(inserted), {11, 14})
            self.assertEqual(len(inserted), 2)
            clear_button = next(
                button for button in app.button
                if button.label == "Clear selection"
            )
            clear_button.click().run()
            self.assertEqual(app.session_state["manual_selected_tests"], [])
            self.assertTrue(app.button(key="plan_manual_request").disabled)


if __name__ == "__main__":
    unittest.main()
