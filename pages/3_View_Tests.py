import pandas as pd
import streamlit as st

from test_ui import test_header
from connection import get_connection


test_header(
    "Tests",
    "Explore the data quality tests configured for your assets.",
)


def load_tests():
    conn = None

    try:
        conn = get_connection()
        query = """
            SELECT
                T.TEST_ID,
                T.TEST_CODE,
                T.CREATED_TS,
                T.UPDATED_TS,
                T.STATUS,
                P.TEMPLATE_CODE,
                P.TEMPLATE_NAME AS TEST_NAME,
                S.ASSET_CODE,
                S.DATABASE_NAME,
                S.SCHEMA_NAME,
                S.OBJECT_NAME,
                T.DATE_COLUMN_NAME,
                T.REQUIRE_DAILY_DATA,
                T.PARAMETERS,
                T.FREQUENCY,
                T.RUN_DAY_OF_MONTH,
                T.RUN_MONTH_OF_YEAR,
                T.PASS_LOWER_BOUND,
                T.PASS_UPPER_BOUND
            FROM DP_DEV_MTD.DATA_QUALITY.DQ_TEST T
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE P
                ON T.TEMPLATE_ID = P.TEMPLATE_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_ASSET S
                ON T.ASSET_ID = S.ASSET_ID
            ORDER BY T.TEST_CODE, T.TEST_ID
        """
        return pd.read_sql(query, conn)
    finally:
        if conn is not None:
            conn.close()


def filter_tests(df, search):
    search = search.strip()
    if not search:
        return df

    columns = [
        "TEST_CODE",
        "TEMPLATE_CODE",
        "TEST_NAME",
        "ASSET_CODE",
        "DATABASE_NAME",
        "SCHEMA_NAME",
        "OBJECT_NAME",
    ]
    searchable = df[columns].fillna("").astype(str)
    asset_name = searchable["DATABASE_NAME"].str.cat(
        [searchable["SCHEMA_NAME"], searchable["OBJECT_NAME"]],
        sep=".",
    )
    matches = asset_name.str.contains(search, case=False, regex=False)
    for column in columns:
        matches |= searchable[column].str.contains(
            search, case=False, regex=False
        )
    return df.loc[matches]


search_column, refresh_column = st.columns([5, 1], vertical_alignment="bottom")
with search_column:
    search = st.text_input(
        "Search tests",
        placeholder="Test code, rule, asset or object name",
    )
with refresh_column:
    if st.button("Refresh", use_container_width=True):
        st.rerun()

try:
    tests = load_tests()
    tests.columns = [
        column.upper() for column in tests.columns
    ]

    if tests.empty:
        st.info("No tests are configured yet.")
    else:
        filtered = filter_tests(tests, search)
        st.caption(
            f"Showing {len(filtered)} of "
            f"{len(tests)} tests"
        )
        if filtered.empty:
            st.info("No tests match your search.")
        else:
            st.dataframe(filtered, hide_index=True, use_container_width=True)
except Exception as error:
    st.error(
        f"Failed to load tests: {error}"
    )
