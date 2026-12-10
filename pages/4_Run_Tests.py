import pandas as pd
import streamlit as st

from connection import get_connection
from parameter_controls import ENVIRONMENTS


def load_active_tests():
    conn = get_connection()
    try:
        return pd.read_sql(
            """
            SELECT T.TEST_ID, T.TEST_CODE, P.TEMPLATE_CODE, P.TEMPLATE_NAME,
                   S.ASSET_ID, S.ASSET_CODE, S.DATABASE_NAME,
                   S.SCHEMA_NAME, S.OBJECT_NAME
            FROM DP_DEV_MTD.DATA_QUALITY.DQ_TEST T
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE P
                ON T.TEMPLATE_ID = P.TEMPLATE_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_ASSET S
                ON T.ASSET_ID = S.ASSET_ID
            WHERE UPPER(T.STATUS) = 'ACTIVE'
            ORDER BY T.TEST_CODE, T.TEST_ID
            """,
            conn,
        )
    finally:
        conn.close()


def load_request_results(request_id):
    conn = get_connection()
    try:
        return pd.read_sql(
            """
            SELECT RT.TEST_ID, T.TEST_CODE, P.TEMPLATE_NAME,
                   S.DATABASE_NAME, S.SCHEMA_NAME, S.OBJECT_NAME,
                   J.JOB_ID, J.STATUS AS JOB_STATUS, J.GENERATED_SQL,
                   R.TARGET_DATE, R.RECORD_COUNT, R.FAILURE_REASON,
                   R.DQ_OUTCOME, R.METRIC_VALUE,
                   COALESCE(R.ERROR_MESSAGE, J.ERROR_MESSAGE) AS ERROR_MESSAGE
            FROM DP_DEV_MTD.DATA_QUALITY.DQ_REQUEST_TEST RT
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEST T
                ON RT.TEST_ID = T.TEST_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE P
                ON T.TEMPLATE_ID = P.TEMPLATE_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_ASSET S
                ON T.ASSET_ID = S.ASSET_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_JOB J
                ON J.REQUEST_ID = RT.REQUEST_ID AND J.TEST_ID = RT.TEST_ID
            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_RESULT R
                ON R.JOB_ID = J.JOB_ID
            WHERE RT.REQUEST_ID = %s
            ORDER BY T.TEST_CODE, RT.TEST_ID, J.JOB_ID
            """,
            conn,
            params=(request_id,),
        )
    finally:
        conn.close()


def plan_request(environment, test_ids):
    conn = get_connection()
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute(
            "CALL DP_DEV_MTD.DATA_QUALITY.SP_CREATE_DQ_REQUEST(%s, %s)",
            ("MANUAL", environment),
        )
        row = cursor.fetchone()
        if not row or row[0] is None:
            raise ValueError(
                "The request procedure did not return a request ID."
            )
        request_id = row[0]
        st.session_state["manual_request"] = {
            "request_id": request_id,
            "environment": environment,
            "test_count": len(test_ids),
            "status": "incomplete",
        }
        for test_id in test_ids:
            cursor.execute(
                """
                INSERT INTO DP_DEV_MTD.DATA_QUALITY.DQ_REQUEST_TEST
                    (REQUEST_ID, TEST_ID)
                VALUES (%s, %s)
                """,
                (request_id, int(test_id)),
            )
        conn.commit()
        cursor.execute(
            "CALL DP_DEV_MTD.DATA_QUALITY.SP_CREATE_DQ_JOBS(%s)",
            (request_id,),
        )
        cursor.fetchone()
        conn.commit()
        st.session_state["manual_request"]["status"] = "planned"
        cursor.execute(
            "CALL DP_DEV_MTD.DATA_QUALITY.SP_RUN_DQ_JOBS(%s)",
            (request_id,),
        )
        cursor.fetchone()
        conn.commit()
        st.session_state["manual_request"]["status"] = "run_called"
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


def select_matching_tests(test_ids):
    selected = st.session_state.get("manual_selected_tests", [])
    st.session_state["manual_selected_tests"] = list(
        dict.fromkeys([*selected, *test_ids])
    )
    for test_id in test_ids:
        st.session_state[f"manual_test_{test_id}"] = True


def clear_selected_tests():
    for test_id in st.session_state.get("manual_selected_tests", []):
        st.session_state[f"manual_test_{test_id}"] = False
    st.session_state["manual_selected_tests"] = []


def update_selected_test(test_id):
    selected = st.session_state.get("manual_selected_tests", [])
    if st.session_state[f"manual_test_{test_id}"]:
        st.session_state["manual_selected_tests"] = list(
            dict.fromkeys([*selected, test_id])
        )
    else:
        st.session_state["manual_selected_tests"] = [
            value for value in selected if value != test_id
        ]


def remove_selected_test(test_id):
    st.session_state[f"manual_test_{test_id}"] = False
    st.session_state["manual_selected_tests"] = [
        value for value in st.session_state.get("manual_selected_tests", [])
        if value != test_id
    ]


st.markdown(
    """
    <style>
    @import url(
        'https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap'
    );
    @import url(
        'https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&display=swap'
    );
    .stApp { font-family: 'DM Sans', sans-serif; }
    [data-testid="stMainBlockContainer"] {
        max-width: 1440px;
        padding-top: 5rem;
    }
    [data-testid="stHeading"] h1 {
        color: #173c36;
        font-family: 'Manrope', sans-serif;
        background: #e8f4ef;
        border-left: 4px solid #16836d;
        padding: 1.2rem 1.5rem;
    }
    [data-testid="stHeading"] h2,
    [data-testid="stHeading"] h3 {
        color: #173c36;
        font-family: 'Manrope', sans-serif;
    }
    [data-testid="stExpander"] {
        border: 1px solid #b8dcd1;
        border-radius: 6px;
        background: #f7fbf9;
    }
    [data-testid="stExpander"] summary:hover {
        color: #0b765f;
        background: #e8f4ef;
    }
    [data-testid="stCheckbox"] label:hover { color: #0b765f; }
    [data-testid="stMetric"] {
        border-left: 3px solid #16836d;
        padding: 0.25rem 0.8rem;
    }
    [data-testid="stMetricValue"] { color: #176650; }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2)
    [data-testid="stMetricValue"] { color: #16836d; }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(3)
    [data-testid="stMetricValue"] { color: #ba4442; }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(4)
    [data-testid="stMetricValue"] { color: #a45b0b; }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(5)
    [data-testid="stMetricValue"] { color: #356c91; }
    div.stButton > button { border-radius: 6px; font-weight: 600; }
    div.stButton > button[kind="primary"] {
        background: #167c69;
        border-color: #167c69;
        color: white;
    }
    div.stButton > button[kind="primary"]:hover:enabled {
        background: #106451;
        border-color: #106451;
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Manual Run")

try:
    tests = load_active_tests()
    tests.columns = [column.upper() for column in tests.columns]

    if tests.empty:
        st.info("No active tests are available.")
    else:
        tests["ASSET"] = (
            tests["DATABASE_NAME"].fillna("").astype(str) + "."
            + tests["SCHEMA_NAME"].fillna("").astype(str) + "."
            + tests["OBJECT_NAME"].fillna("").astype(str)
        )
        records = {
            int(row["TEST_ID"]): row for row in tests.to_dict("records")
        }
        selected = [
            test_id for test_id in st.session_state.get(
                "manual_selected_tests", []
            ) if test_id in records
        ]
        st.session_state["manual_selected_tests"] = selected
        browser_column, request_column = st.columns([3, 2], gap="large")

        with browser_column:
            st.subheader("Choose tests")
            search = st.text_input(
                "Search", placeholder="Test, template, or asset"
            )
            asset_column, template_column = st.columns(2)
            with asset_column:
                assets = sorted(tests["ASSET"].unique())
                selected_assets = st.multiselect("Assets", assets)
            with template_column:
                templates = sorted(tests["TEMPLATE_CODE"].dropna().unique())
                selected_templates = st.multiselect("Templates", templates)

            filtered = tests
            if search.strip():
                matches = pd.Series(False, index=tests.index)
                for column in (
                    "TEST_CODE", "TEMPLATE_CODE", "TEMPLATE_NAME", "ASSET"
                ):
                    matches |= (
                        tests[column].fillna("").astype(str).str.contains(
                            search.strip(), case=False, regex=False
                        )
                    )
                filtered = filtered.loc[matches]
            if selected_assets:
                filtered = filtered.loc[
                    filtered["ASSET"].isin(selected_assets)
                ]
            if selected_templates:
                filtered = filtered.loc[
                    filtered["TEMPLATE_CODE"].isin(selected_templates)
                ]

            matching_ids = [int(test_id) for test_id in filtered["TEST_ID"]]
            st.caption(f"{len(matching_ids)} tests match")
            st.button(
                "Select all matching",
                disabled=not matching_ids,
                on_click=select_matching_tests,
                args=(matching_ids,),
                key="select_matching_tests",
            )
            if filtered.empty:
                st.info("No active tests match the current filters.")
            for asset, asset_tests in filtered.groupby("ASSET", sort=True):
                asset_count = sum(
                    int(test_id) in selected
                    for test_id in asset_tests["TEST_ID"]
                )
                with st.expander(
                    f"{asset}  |  {asset_count}/{len(asset_tests)} selected",
                    expanded=True,
                ):
                    for row in asset_tests.to_dict("records"):
                        test_id = int(row["TEST_ID"])
                        checkbox_key = f"manual_test_{test_id}"
                        st.session_state[checkbox_key] = test_id in selected
                        st.checkbox(
                            f"{row['TEST_CODE']}  |  {row['TEMPLATE_NAME']}",
                            key=checkbox_key,
                            on_change=update_selected_test,
                            args=(test_id,),
                        )

        with request_column:
            st.subheader("Request")
            environment = st.selectbox("Target environment", ENVIRONMENTS)
            st.metric("Selected tests", len(selected))
            if selected:
                with st.expander("Review selection", expanded=True):
                    for test_id in selected:
                        row = records[test_id]
                        label_column, remove_column = st.columns([5, 1])
                        with label_column:
                            st.write(f"**{row['TEST_CODE']}**")
                            st.caption(
                                f"{row['TEMPLATE_NAME']} | {row['ASSET']}"
                            )
                        with remove_column:
                            st.button(
                                "Remove",
                                key=f"remove_manual_test_{test_id}",
                                on_click=remove_selected_test,
                                args=(test_id,),
                            )
                    st.button(
                        "Clear selection", on_click=clear_selected_tests
                    )
            if st.button(
                "Create request and run tests",
                type="primary",
                disabled=not selected,
                key="plan_manual_request",
            ):
                st.session_state.pop("manual_request", None)
                try:
                    with st.spinner("Creating request and running jobs..."):
                        plan_request(environment, selected)
                except Exception as error:
                    st.error(f"Request processing failed: {error}")
                    if "manual_request" not in st.session_state:
                        st.warning(
                            "No request ID was returned. Check Snowflake "
                            "before retrying; the request may still have "
                            "been created."
                        )

    request = st.session_state.get("manual_request")
    if request:
        st.subheader("Latest request")
        st.write(f"Request ID: {request['request_id']}")
        st.write(f"Target environment: {request['environment']}")
        st.write(f"Selected tests: {request['test_count']}")
        if request["status"] == "run_called":
            st.success("The job execution procedure returned successfully.")
        elif request["status"] == "planned":
            st.warning(
                "Jobs were planned, but the execution call did not complete "
                "successfully. Check this request in Snowflake before "
                "retrying."
            )
        else:
            st.warning(
                "Planning did not complete. Check this request in Snowflake "
                "before retrying."
            )
        st.subheader("Results")
        st.button("Refresh results", key="refresh_manual_results")
        try:
            results = load_request_results(request["request_id"])
            results.columns = [column.upper() for column in results.columns]
            if results.empty:
                st.info(
                    "No tests or results are available for this request yet."
                )
            else:
                outcomes = (
                    results["DQ_OUTCOME"].fillna("").astype(str)
                    .str.strip().str.upper()
                )
                job_status = (
                    results["JOB_STATUS"].fillna("").astype(str)
                    .str.strip().str.upper()
                )
                errors = outcomes.eq("ERROR") | (
                    outcomes.eq("") & job_status.isin(["ERROR", "FAILED"])
                )
                other = ~outcomes.isin(["PASS", "FAIL"]) & ~errors
                summary = st.columns(5)
                summary[0].metric("Jobs", int(results["JOB_ID"].notna().sum()))
                summary[1].metric("Pass", int(outcomes.eq("PASS").sum()))
                summary[2].metric("Fail", int(outcomes.eq("FAIL").sum()))
                summary[3].metric("Error", int(errors.sum()))
                summary[4].metric("Other / pending", int(other.sum()))
                display_results = results.copy()
                display_results["JOB_STATUS"] = display_results[
                    "JOB_STATUS"
                ].fillna("No job")
                display_results["DQ_OUTCOME"] = display_results[
                    "DQ_OUTCOME"
                ].fillna("No outcome")
                display_results["TARGET_DATE"] = (
                    pd.to_datetime(
                        display_results["TARGET_DATE"], errors="coerce"
                    )
                    .dt.strftime("%Y-%m-%d")
                    .fillna("Full Table")
                )
                st.dataframe(
                    display_results.drop(columns=["GENERATED_SQL"]),
                    hide_index=True,
                    use_container_width=True,
                )
                st.subheader("Generated SQL")
                for row in results.to_dict("records"):
                    job_id = row["JOB_ID"]
                    job_label = (
                        str(int(job_id)) if pd.notna(job_id) else "Not created"
                    )
                    test_code = row["TEST_CODE"]
                    test_label = (
                        str(test_code) if pd.notna(test_code) and test_code
                        else str(row["TEST_ID"])
                    )
                    with st.expander(f"{test_label} | Job {job_label}"):
                        generated_sql = row["GENERATED_SQL"]
                        if (
                            pd.notna(generated_sql)
                            and str(generated_sql).strip()
                        ):
                            st.code(str(generated_sql), language="sql")
                        else:
                            st.info(
                                "No generated SQL is available for this job."
                            )
        except Exception as error:
            st.error(f"Failed to load request results: {error}")
except Exception as error:
    st.error(f"Failed to load active tests: {error}")
