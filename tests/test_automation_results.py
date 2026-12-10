import ast
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock


PAGE = Path(__file__).resolve().parents[1] / "pages" / "2_View_Results.py"


class AutomationResultsTests(unittest.TestCase):
    def test_query_filters_request_type_before_loading_results(self):
        tree = ast.parse(PAGE.read_text(encoding="utf-8"))
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "load_reconciliation"
        )
        function.decorator_list = []
        module = ast.Module(body=[function], type_ignores=[])
        connection = Mock()
        pandas = Mock()
        namespace = {"get_connection": lambda: connection, "pd": pandas}
        exec(compile(module, str(PAGE), "exec"), namespace)
        start = datetime(2026, 1, 1)
        end = datetime(2026, 2, 1)

        namespace["load_reconciliation"](start, end)

        query = pandas.read_sql.call_args.args[0]
        self.assertIn("UPPER(Q.REQUEST_TYPE) = 'AUTO'", query)
        self.assertIn("R.TARGET_DATE", query)
        self.assertIn("R.RECORD_COUNT", query)
        self.assertIn("R.FAILURE_REASON", query)
        self.assertIn(
            "ON COALESCE(J.REQUEST_ID, R.REQUEST_ID) = Q.REQUEST_ID", query
        )
        self.assertEqual(
            pandas.read_sql.call_args.kwargs["params"], (start, end)
        )
        connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
