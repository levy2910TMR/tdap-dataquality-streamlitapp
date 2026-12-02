import hashlib

import pandas as pd
import streamlit as st

from test_ui import test_header
from connection import get_connection


test_header(
    "Delete Test",
    "Remove an existing data quality test.",
)
st.warning(
    "Deletion is permanent. Confirm the selected test carefully."
)


def load_tests():
    conn = get_connection()
    try:
        return pd.read_sql(
            """
            SELECT
                T.TEST_ID,
                T.TEST_CODE,
                P.TEMPLATE_CODE,
                S.DATABASE_NAME,
                S.SCHEMA_NAME,
                S.OBJECT_NAME
            FROM DP_DEV_MTD.DATA_QUALITY.DQ_TEST T
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE P
                ON T.TEMPLATE_ID = P.TEMPLATE_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_ASSET S
                ON T.ASSET_ID = S.ASSET_ID
            ORDER BY T.CREATED_TS DESC, T.TEST_ID DESC
            """,
            conn,
        )
    finally:
        conn.close()


try:
    tests = load_tests()
    tests.columns = [
        column.upper() for column in tests.columns
    ]

    if tests.empty:
        st.info("There are no tests to delete.")
    else:
        records = {
            int(row["TEST_ID"]): row
            for row in tests.to_dict("records")
        }
        test_ids = list(records)
        selection_signature = "|".join(
            f"{item_id}:{records[item_id]['TEST_CODE']}"
            for item_id in test_ids
        )
        selection_key = "delete_test_" + hashlib.sha1(
            selection_signature.encode("utf-8")
        ).hexdigest()
        selected_id = st.selectbox(
            "Test",
            options=test_ids,
            format_func=lambda item_id: (
                f"{records[item_id]['TEST_CODE']} · ID {item_id}"
            ),
            key=selection_key,
        )
        record = records[selected_id]
        asset_name = ".".join(
            str(record[column] or "")
            for column in (
                "DATABASE_NAME",
                "SCHEMA_NAME",
                "OBJECT_NAME",
            )
        )
        detail_columns = st.columns(2)
        detail_columns[0].caption("RULE TEMPLATE")
        detail_columns[0].write(record["TEMPLATE_CODE"] or "Unknown")
        detail_columns[1].caption("ASSET")
        detail_columns[1].write(asset_name)

        confirmation = st.text_input(
            "Type DELETE to confirm",
            key=f"delete_confirmation_{selected_id}",
        )
        if st.button(
            "Delete Test",
            type="primary",
            disabled=confirmation.strip().casefold() != "delete",
        ):
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    DELETE FROM DP_DEV_MTD.DATA_QUALITY.DQ_TEST
                    WHERE TEST_ID = %s
                    """,
                    (selected_id,),
                )
                conn.commit()
                st.success("Test deleted.")
                st.rerun()
            except Exception as error:
                conn.rollback()
                st.error(f"Failed to delete test: {error}")
            finally:
                conn.close()
except Exception as error:
    st.error(f"Failed to load test deletion page: {error}")
