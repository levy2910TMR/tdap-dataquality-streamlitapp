import html
import json
from datetime import date, datetime, time, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from connection import get_connection


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.title("Automation Results")

st.caption(
    "Monitor automated data quality outcomes, investigate failed tests, "
    "and review execution health."
)


# ============================================================
# COLOURS AND PAGE STYLING
# ============================================================

STATUS_COLOURS = {
    "PASS": "#16A34A",
    "FAIL": "#DC2626",
    "ERROR": "#D97706",
    "UNKNOWN": "#64748B",
}

STATUS_BACKGROUND_COLOURS = {
    "PASS": "#DCFCE7",
    "FAIL": "#FEE2E2",
    "ERROR": "#FEF3C7",
    "UNKNOWN": "#F1F5F9",
}


st.markdown(
    """
    <style>
    .dq-summary-card {
        border-radius: 12px;
        padding: 18px 20px;
        min-height: 110px;
        border: 1px solid #E2E8F0;
        background-color: white;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
    }

    .dq-summary-label {
        color: #475569;
        font-size: 0.90rem;
        font-weight: 600;
        margin-bottom: 8px;
    }

    .dq-summary-value {
        font-size: 1.85rem;
        font-weight: 700;
        line-height: 1.1;
    }

    .dq-card-total {
        border-top: 5px solid #2563EB;
    }

    .dq-card-total .dq-summary-value {
        color: #2563EB;
    }

    .dq-card-pass {
        border-top: 5px solid #16A34A;
    }

    .dq-card-pass .dq-summary-value {
        color: #16A34A;
    }

    .dq-card-fail {
        border-top: 5px solid #DC2626;
    }

    .dq-card-fail .dq-summary-value {
        color: #DC2626;
    }

    .dq-card-error {
        border-top: 5px solid #D97706;
    }

    .dq-card-error .dq-summary-value {
        color: #D97706;
    }

    .dq-card-rate {
        border-top: 5px solid #7C3AED;
    }

    .dq-card-rate .dq-summary-value {
        color: #7C3AED;
    }

    .dq-status-pass {
        color: #166534;
        background-color: #DCFCE7;
        border: 1px solid #86EFAC;
        border-left: 6px solid #16A34A;
        border-radius: 8px;
        padding: 12px 15px;
        font-weight: 600;
        margin-bottom: 15px;
    }

    .dq-status-fail {
        color: #991B1B;
        background-color: #FEE2E2;
        border: 1px solid #FCA5A5;
        border-left: 6px solid #DC2626;
        border-radius: 8px;
        padding: 12px 15px;
        font-weight: 600;
        margin-bottom: 15px;
    }

    .dq-status-error {
        color: #92400E;
        background-color: #FEF3C7;
        border: 1px solid #FCD34D;
        border-left: 6px solid #D97706;
        border-radius: 8px;
        padding: 12px 15px;
        font-weight: 600;
        margin-bottom: 15px;
    }

    .dq-status-unknown {
        color: #334155;
        background-color: #F1F5F9;
        border: 1px solid #CBD5E1;
        border-left: 6px solid #64748B;
        border-radius: 8px;
        padding: 12px 15px;
        font-weight: 600;
        margin-bottom: 15px;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def render_summary_card(column, label, value, card_class):
    column.markdown(
        f"""
        <div class="dq-summary-card {card_class}">
            <div class="dq-summary-label">{html.escape(str(label))}</div>
            <div class="dq-summary-value">{html.escape(str(value))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_banner(outcome):
    status_config = {
        "PASS": (
            "dq-status-pass",
            "PASS",
            "The data quality rule completed and met the configured "
            "expectation.",
        ),
        "FAIL": (
            "dq-status-fail",
            "FAIL",
            "The rule completed but detected a data quality issue.",
        ),
        "ERROR": (
            "dq-status-error",
            "TECHNICAL ERROR",
            "The rule did not complete successfully.",
        ),
        "UNKNOWN": (
            "dq-status-unknown",
            "UNKNOWN",
            "No recognised result outcome is available.",
        ),
    }

    css_class, title, description = status_config.get(
        outcome,
        status_config["UNKNOWN"],
    )

    st.markdown(
        f"""
        <div class="{css_class}">
            {html.escape(title)} &nbsp;·&nbsp; {html.escape(description)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def safe_display_value(value, fallback="Not recorded"):
    if value is None:
        return fallback

    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass

    value_text = str(value).strip()

    if not value_text:
        return fallback

    return value_text


def format_timestamp(value):
    if pd.notna(value):
        return value.strftime("%Y-%m-%d %H:%M:%S")

    return "Not recorded"


def format_expected_range(row):
    lower = row["PASS_LOWER_BOUND"]
    upper = row["PASS_UPPER_BOUND"]

    has_lower = pd.notna(lower)
    has_upper = pd.notna(upper)

    if has_lower and has_upper:
        return f"{lower} to {upper}"

    if has_lower:
        return f">= {lower}"

    if has_upper:
        return f"<= {upper}"

    return "Not configured"


def get_outcome_count(frame, outcome):
    return int(
        frame.loc[
            frame["OUTCOME"] == outcome,
            "RESULT_ID",
        ].nunique()
    )


def parse_execution_parameters(value):
    if isinstance(value, (dict, list)):
        return value

    if value is None:
        return {}

    try:
        if pd.isna(value):
            return {}
    except (TypeError, ValueError):
        pass

    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value

    return value


# ============================================================
# LOAD DATA
# ============================================================

@st.cache_data(ttl=60)
def load_reconciliation(start_date, end_date):
    conn = get_connection()

    try:
        return pd.read_sql(
            """
            SELECT
                J.JOB_ID AS EXECUTION_RECORD_ID,
                R.RESULT_ID,
                COALESCE(J.REQUEST_ID, R.REQUEST_ID) AS REQUEST_ID,
                COALESCE(J.JOB_ID, R.JOB_ID) AS EXECUTION_ID,

                COALESCE(
                    J.TEST_ID,
                    R.TEST_ID
                ) AS CONFIGURED_TEST_ID,

                T.TEST_CODE AS CONFIGURED_TEST_CODE,

                COALESCE(J.TEST_ID, R.TEST_ID) AS TEST_ID,

                P.TEMPLATE_CODE AS TEST_CODE,
                P.TEMPLATE_NAME AS TEST_NAME,

                COALESCE(J.ASSET_ID, R.ASSET_ID) AS ASSET_ID,

                S.ASSET_CODE,
                S.DATABASE_NAME,
                S.SCHEMA_NAME,
                S.OBJECT_NAME,

                J.PARAMETERS AS EXECUTION_PARAMETERS,

                R.METRIC_VALUE,
                R.RECORD_COUNT,
                R.FAILURE_REASON,
                R.TARGET_DATE,

                COALESCE(
                    R.PASS_LOWER_BOUND,
                    J.PASS_LOWER_BOUND
                ) AS PASS_LOWER_BOUND,

                COALESCE(
                    R.PASS_UPPER_BOUND,
                    J.PASS_UPPER_BOUND
                ) AS PASS_UPPER_BOUND,

                J.STATUS AS EXECUTION_STATUS,
                R.DQ_OUTCOME AS RESULT_OUTCOME,

                J.ERROR_MESSAGE AS EXECUTION_ERROR,
                R.ERROR_MESSAGE AS RESULT_ERROR,

                J.GENERATED_SQL,

                COALESCE(J.START_TS, Q.START_TS) AS EXECUTION_START_TS,
                COALESCE(J.END_TS, Q.END_TS) AS EXECUTION_END_TS,
                COALESCE(J.CREATED_TS, Q.REQUEST_TS) AS EXECUTION_CREATED_TS,

                R.START_TS AS RESULT_START_TS,
                R.END_TS AS RESULT_END_TS,
                R.CREATED_TS AS RESULT_CREATED_TS

            FROM DP_DEV_MTD.DATA_QUALITY.DQ_JOB J

            FULL OUTER JOIN DP_DEV_MTD.DATA_QUALITY.DQ_RESULT R
                ON J.JOB_ID = R.JOB_ID

            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_REQUEST Q
                ON COALESCE(J.REQUEST_ID, R.REQUEST_ID) = Q.REQUEST_ID

            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEST T
                ON COALESCE(
                    J.TEST_ID,
                    R.TEST_ID
                ) = T.TEST_ID

            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_TEMPLATE P
                ON T.TEMPLATE_ID = P.TEMPLATE_ID

            LEFT JOIN DP_DEV_MTD.DATA_QUALITY.DQ_ASSET S
                ON COALESCE(
                    J.ASSET_ID,
                    R.ASSET_ID
                ) = S.ASSET_ID

                        WHERE UPPER(Q.REQUEST_TYPE) = 'AUTO'
                            AND COALESCE(
                    J.START_TS,
                    Q.START_TS,
                    J.CREATED_TS,
                    Q.REQUEST_TS,
                    R.START_TS,
                    R.CREATED_TS
                  ) >= %s

              AND COALESCE(
                    J.START_TS,
                    Q.START_TS,
                    J.CREATED_TS,
                    Q.REQUEST_TS,
                    R.START_TS,
                    R.CREATED_TS
                  ) < %s

            ORDER BY
                COALESCE(
                    J.START_TS,
                    Q.START_TS,
                    J.CREATED_TS,
                    Q.REQUEST_TS,
                    R.START_TS,
                    R.CREATED_TS
                ) DESC,

                COALESCE(
                    J.JOB_ID,
                    R.JOB_ID
                ) DESC,

                R.RESULT_ID DESC
            """,
            conn,
            params=(start_date, end_date),
        )

    finally:
        conn.close()


# ============================================================
# DATE FILTER AND REFRESH
# ============================================================

today = date.today()

date_columns = st.columns([1, 1, 2, 1])

with date_columns[0]:
    start_day = st.date_input(
        "From",
        value=today - timedelta(days=29),
        max_value=today,
        key="results_start_date",
    )

with date_columns[1]:
    end_day = st.date_input(
        "To",
        value=today,
        min_value=start_day,
        max_value=today,
        key="results_end_date",
    )

with date_columns[3]:
    st.write("")
    st.write("")

    if st.button(
        "Refresh Results",
        use_container_width=True,
    ):
        load_reconciliation.clear()
        st.rerun()


# ============================================================
# MAIN PAGE
# ============================================================

try:
    results = load_reconciliation(
        datetime.combine(start_day, time.min),
        datetime.combine(
            end_day + timedelta(days=1),
            time.min,
        ),
    )

    results.columns = [
        column.upper()
        for column in results.columns
    ]

    if results.empty:
        st.info(
            "No executions or results were recorded "
            "in this date range."
        )

    else:
        # ====================================================
        # PREPARE DATA
        # ====================================================

        timestamp_columns = [
            "EXECUTION_START_TS",
            "EXECUTION_END_TS",
            "EXECUTION_CREATED_TS",
            "RESULT_START_TS",
            "RESULT_END_TS",
            "RESULT_CREATED_TS",
        ]

        for column in timestamp_columns:
            results[column] = pd.to_datetime(
                results[column],
                errors="coerce",
            )

        results["RESULT_TS"] = (
            results["EXECUTION_START_TS"]
            .fillna(results["EXECUTION_CREATED_TS"])
            .fillna(results["RESULT_START_TS"])
            .fillna(results["RESULT_CREATED_TS"])
        )

        results["TARGET_DATE_DISPLAY"] = (
            pd.to_datetime(results["TARGET_DATE"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
            .fillna("Full Table")
        )

        results["START_TS"] = (
            results["EXECUTION_START_TS"]
            .fillna(results["RESULT_START_TS"])
        )

        results["END_TS"] = (
            results["EXECUTION_END_TS"]
            .fillna(results["RESULT_END_TS"])
        )

        results["EXECUTION_FOUND"] = (
            results["EXECUTION_RECORD_ID"].notna()
        )

        results["RESULT_FOUND"] = (
            results["RESULT_ID"].notna()
        )

        results["COVERAGE_STATUS"] = "COMPLETE"

        results.loc[
            results["EXECUTION_FOUND"]
            & ~results["RESULT_FOUND"],
            "COVERAGE_STATUS",
        ] = "MISSING OUTCOME"

        results.loc[
            ~results["EXECUTION_FOUND"]
            & results["RESULT_FOUND"],
            "COVERAGE_STATUS",
        ] = "ORPHAN OUTCOME"

        results["ASSET"] = (
            results[
                [
                    "SCHEMA_NAME",
                    "OBJECT_NAME",
                ]
            ]
            .fillna("")
            .agg(".".join, axis=1)
            .str.strip(".")
        )

        results["DURATION_SECONDS"] = (
            results["END_TS"] - results["START_TS"]
        ).dt.total_seconds().round(2)

        # Normalise the result outcome once for the whole page.
        results["OUTCOME"] = (
            results["RESULT_OUTCOME"]
            .fillna("UNKNOWN")
            .astype(str)
            .str.strip()
            .str.upper()
            .replace(
                {
                    "PASSED": "PASS",
                    "FAILED": "FAIL",
                    "SUCCESS": "PASS",
                    "TECHNICAL ERROR": "ERROR",
                    "TECHNICAL_ERROR": "ERROR",
                }
            )
        )

        # A recorded execution error takes precedence.
        execution_error_present = (
            results["EXECUTION_ERROR"]
            .fillna("")
            .astype(str)
            .str.strip()
            .ne("")
        )

        results.loc[
            execution_error_present,
            "OUTCOME",
        ] = "ERROR"

        results["EXPECTED_RANGE"] = results.apply(
            format_expected_range,
            axis=1,
        )

        # ====================================================
        # TABS
        # ====================================================

        (
            overview_tab,
            explorer_tab,
            trends_tab,
            monitoring_tab,
        ) = st.tabs(
            [
                "Overview",
                "Results Explorer",
                "Table Trends",
                "Technical Monitoring",
            ]
        )

        # ====================================================
        # TAB 1: OVERVIEW
        # ====================================================

        with overview_tab:
            st.subheader("Data Quality Overview")

            st.caption(
                "Summary of the data quality results recorded "
                "during the selected period."
            )

            overview_results = results.loc[
                results["RESULT_FOUND"]
            ].copy()

            if overview_results.empty:
                st.info(
                    "No data quality results were recorded "
                    "in this period."
                )

            else:
                total_count = int(
                    overview_results["RESULT_ID"].nunique()
                )

                pass_count = get_outcome_count(
                    overview_results,
                    "PASS",
                )

                fail_count = get_outcome_count(
                    overview_results,
                    "FAIL",
                )

                error_count = get_outcome_count(
                    overview_results,
                    "ERROR",
                )

                pass_rate = (
                    pass_count / total_count * 100
                    if total_count
                    else 0
                )

                summary_columns = st.columns(5)

                render_summary_card(
                    summary_columns[0],
                    "Total Results",
                    f"{total_count:,}",
                    "dq-card-total",
                )

                render_summary_card(
                    summary_columns[1],
                    "Passed",
                    f"{pass_count:,}",
                    "dq-card-pass",
                )

                render_summary_card(
                    summary_columns[2],
                    "Failed",
                    f"{fail_count:,}",
                    "dq-card-fail",
                )

                render_summary_card(
                    summary_columns[3],
                    "Technical Errors",
                    f"{error_count:,}",
                    "dq-card-error",
                )

                render_summary_card(
                    summary_columns[4],
                    "Pass Rate",
                    f"{pass_rate:.1f}%",
                    "dq-card-rate",
                )

                st.write("")

                overview_left, overview_right = st.columns(
                    [1, 2]
                )

                # --------------------------------------------
                # OUTCOME CHART
                # --------------------------------------------

                with overview_left:
                    st.markdown("#### Outcome Distribution")

                    outcome_summary = (
                        overview_results
                        .groupby(
                            "OUTCOME",
                            dropna=False,
                        )
                        .agg(
                            RESULTS=(
                                "RESULT_ID",
                                "nunique",
                            )
                        )
                        .reset_index()
                    )

                    outcome_order = [
                        "PASS",
                        "FAIL",
                        "ERROR",
                        "UNKNOWN",
                    ]

                    outcome_chart = (
                        alt.Chart(outcome_summary)
                        .mark_bar(
                            cornerRadiusTopLeft=5,
                            cornerRadiusTopRight=5,
                        )
                        .encode(
                            x=alt.X(
                                "OUTCOME:N",
                                title=None,
                                sort=outcome_order,
                            ),
                            y=alt.Y(
                                "RESULTS:Q",
                                title="Number of results",
                            ),
                            color=alt.Color(
                                "OUTCOME:N",
                                title="Outcome",
                                scale=alt.Scale(
                                    domain=outcome_order,
                                    range=[
                                        STATUS_COLOURS["PASS"],
                                        STATUS_COLOURS["FAIL"],
                                        STATUS_COLOURS["ERROR"],
                                        STATUS_COLOURS["UNKNOWN"],
                                    ],
                                ),
                                legend=None,
                            ),
                            tooltip=[
                                alt.Tooltip(
                                    "OUTCOME:N",
                                    title="Outcome",
                                ),
                                alt.Tooltip(
                                    "RESULTS:Q",
                                    title="Results",
                                ),
                            ],
                        )
                        .properties(height=300)
                    )

                    st.altair_chart(
                        outcome_chart,
                        use_container_width=True,
                    )

                # --------------------------------------------
                # REQUIRES ATTENTION
                # --------------------------------------------

                with overview_right:
                    st.markdown("#### Requires Attention")

                    st.caption(
                        "Latest failed checks and technical errors."
                    )

                    attention_rows = (
                        overview_results.loc[
                            overview_results["OUTCOME"].isin(
                                ["FAIL", "ERROR"]
                            )
                        ]
                        .sort_values(
                            ["RESULT_TS", "RESULT_ID"],
                            ascending=False,
                            na_position="last",
                        )
                        .copy()
                    )

                    if attention_rows.empty:
                        st.success(
                            "No failed tests or technical errors "
                            "were recorded in this period."
                        )

                    else:
                        attention_display = attention_rows.rename(
                            columns={
                                "RESULT_TS": "TIME",
                                "OUTCOME": "STATUS",
                                "TEST_NAME": "TEST",
                                "TARGET_DATE_DISPLAY": "TARGET DATE",
                                "METRIC_VALUE": "METRIC",
                                "RECORD_COUNT": "RECORD COUNT",
                                "FAILURE_REASON": "FAILURE REASON",
                                "EXECUTION_ID": "EXECUTION ID",
                            }
                        )

                        st.dataframe(
                            attention_display[
                                [
                                    "STATUS",
                                    "TIME",
                                    "TEST",
                                    "TARGET DATE",
                                    "ASSET",
                                    "METRIC",
                                    "RECORD COUNT",
                                    "FAILURE REASON",
                                    "EXECUTION ID",
                                ]
                            ].head(10),
                            hide_index=True,
                            use_container_width=True,
                            column_config={
                                "STATUS": st.column_config.TextColumn(
                                    "Status",
                                    width="small",
                                ),
                                "TIME": st.column_config.DatetimeColumn(
                                    "Time",
                                    format="YYYY-MM-DD HH:mm",
                                ),
                                "TEST": st.column_config.TextColumn(
                                    "Test",
                                    width="medium",
                                ),
                                "ASSET": st.column_config.TextColumn(
                                    "Asset",
                                    width="large",
                                ),
                                "METRIC": st.column_config.NumberColumn(
                                    "Metric",
                                ),
                                "EXECUTION ID": (
                                    st.column_config.NumberColumn(
                                        "Execution ID",
                                        format="%d",
                                    )
                                ),
                            },
                        )

                # --------------------------------------------
                # RECENT RESULTS
                # --------------------------------------------

                st.divider()
                st.markdown("#### Recent Results")

                recent_results = (
                    overview_results
                    .sort_values(
                        ["RESULT_TS", "RESULT_ID"],
                        ascending=False,
                        na_position="last",
                    )
                    .head(10)
                    .copy()
                )

                recent_display = recent_results.rename(
                    columns={
                        "RESULT_TS": "TIME",
                        "OUTCOME": "STATUS",
                        "TEST_NAME": "TEST",
                        "TARGET_DATE_DISPLAY": "TARGET DATE",
                        "METRIC_VALUE": "METRIC",
                        "RECORD_COUNT": "RECORD COUNT",
                        "FAILURE_REASON": "FAILURE REASON",
                        "EXPECTED_RANGE": "EXPECTED",
                        "DURATION_SECONDS": "DURATION",
                    }
                )

                st.dataframe(
                    recent_display[
                        [
                            "STATUS",
                            "TIME",
                            "TEST",
                            "TARGET DATE",
                            "ASSET",
                            "METRIC",
                            "RECORD COUNT",
                            "FAILURE REASON",
                            "EXPECTED",
                            "DURATION",
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "STATUS": st.column_config.TextColumn(
                            "Status",
                            width="small",
                        ),
                        "TIME": st.column_config.DatetimeColumn(
                            "Time",
                            format="YYYY-MM-DD HH:mm:ss",
                        ),
                        "TEST": st.column_config.TextColumn(
                            "Test",
                            width="medium",
                        ),
                        "ASSET": st.column_config.TextColumn(
                            "Asset",
                            width="large",
                        ),
                        "METRIC": st.column_config.NumberColumn(
                            "Metric",
                        ),
                        "EXPECTED": st.column_config.TextColumn(
                            "Expected",
                            width="small",
                        ),
                        "DURATION": st.column_config.NumberColumn(
                            "Duration (seconds)",
                            format="%.2f",
                        ),
                    },
                )

        # ====================================================
        # TAB 2: RESULTS EXPLORER
        # ====================================================

        with explorer_tab:
            st.subheader("Results Explorer")

            st.caption(
                "Filter results and investigate an individual "
                "data quality execution."
            )

            result_rows = results.loc[
                results["RESULT_FOUND"]
            ].copy()

            if result_rows.empty:
                st.info(
                    "No result records were found "
                    "in this date range."
                )

            else:
                latest_only = st.checkbox(
                    "Show latest result per test",
                    value=False,
                    key="results_latest_only",
                )

                if latest_only:
                    result_rows = (
                        result_rows
                        .sort_values(
                            ["RESULT_TS", "RESULT_ID"],
                            ascending=False,
                            na_position="last",
                        )
                        .drop_duplicates(
                            "CONFIGURED_TEST_ID",
                            keep="first",
                        )
                    )

                test_codes = sorted(
                    result_rows["TEST_CODE"]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )

                assets = sorted(
                    result_rows.loc[
                        result_rows["ASSET"] != "",
                        "ASSET",
                    ]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )

                with st.expander(
                    "Filters",
                    expanded=True,
                ):
                    filter_columns = st.columns(
                        [1, 1, 1, 2]
                    )

                    with filter_columns[0]:
                        selected_outcome = st.selectbox(
                            "Outcome",
                            options=[
                                "All",
                                "PASS",
                                "FAIL",
                                "ERROR",
                                "UNKNOWN",
                            ],
                            key="results_outcome_filter",
                        )

                    with filter_columns[1]:
                        selected_test = st.selectbox(
                            "Test",
                            options=["All", *test_codes],
                            key="results_test_filter",
                        )

                    with filter_columns[2]:
                        selected_asset = st.selectbox(
                            "Asset",
                            options=["All", *assets],
                            key="results_asset_filter",
                        )

                    with filter_columns[3]:
                        search = st.text_input(
                            "Search",
                            placeholder=(
                                "Test, execution or asset"
                            ),
                            key="results_search",
                        )

                filtered_results = result_rows.copy()

                if selected_outcome != "All":
                    filtered_results = filtered_results.loc[
                        filtered_results["OUTCOME"]
                        == selected_outcome
                    ]

                if selected_test != "All":
                    filtered_results = filtered_results.loc[
                        filtered_results["TEST_CODE"]
                        .astype(str)
                        == selected_test
                    ]

                if selected_asset != "All":
                    filtered_results = filtered_results.loc[
                        filtered_results["ASSET"]
                        == selected_asset
                    ]

                if search.strip():
                    searchable = (
                        filtered_results[
                            [
                                "CONFIGURED_TEST_CODE",
                                "EXECUTION_ID",
                                "TEST_CODE",
                                "TEST_NAME",
                                "ASSET_CODE",
                                "ASSET",
                            ]
                        ]
                        .fillna("")
                        .astype(str)
                    )

                    matches = searchable.apply(
                        lambda column: column.str.contains(
                            search.strip(),
                            case=False,
                            regex=False,
                        )
                    ).any(axis=1)

                    filtered_results = filtered_results.loc[
                        matches
                    ]

                result_count = int(
                    filtered_results["RESULT_ID"].nunique()
                )

                execution_count = int(
                    filtered_results["EXECUTION_ID"].nunique()
                )

                passed_count = get_outcome_count(
                    filtered_results,
                    "PASS",
                )

                failed_count = get_outcome_count(
                    filtered_results,
                    "FAIL",
                )

                error_count = get_outcome_count(
                    filtered_results,
                    "ERROR",
                )

                pass_rate = (
                    passed_count / result_count * 100
                    if result_count
                    else 0
                )

                explorer_metrics = st.columns(6)

                explorer_metrics[0].metric(
                    "Executions",
                    f"{execution_count:,}",
                )

                explorer_metrics[1].metric(
                    "Results",
                    f"{result_count:,}",
                )

                explorer_metrics[2].metric(
                    "Passed",
                    f"{passed_count:,}",
                )

                explorer_metrics[3].metric(
                    "Failed",
                    f"{failed_count:,}",
                )

                explorer_metrics[4].metric(
                    "Technical Errors",
                    f"{error_count:,}",
                )

                explorer_metrics[5].metric(
                    "Pass Rate",
                    f"{pass_rate:.1f}%",
                )

                st.write("")

                if filtered_results.empty:
                    st.info(
                        "No results match the selected filters."
                    )

                else:
                    display = filtered_results.rename(
                        columns={
                            "RESULT_TS": "TIME",
                            "EXECUTION_ID": "EXECUTION ID",
                            "TEST_NAME": "TEST",
                            "TARGET_DATE_DISPLAY": "TARGET DATE",
                            "OUTCOME": "STATUS",
                            "METRIC_VALUE": "METRIC",
                            "RECORD_COUNT": "RECORD COUNT",
                            "FAILURE_REASON": "FAILURE REASON",
                            "EXPECTED_RANGE": "EXPECTED",
                            "DURATION_SECONDS": "DURATION",
                        }
                    )

                    st.dataframe(
                        display[
                            [
                                "STATUS",
                                "TIME",
                                "TEST",
                                "TARGET DATE",
                                "ASSET",
                                "METRIC",
                                "RECORD COUNT",
                                "FAILURE REASON",
                                "EXPECTED",
                                "DURATION",
                                "EXECUTION ID",
                            ]
                        ],
                        hide_index=True,
                        use_container_width=True,
                        column_config={
                            "STATUS": st.column_config.TextColumn(
                                "Status",
                                width="small",
                            ),
                            "TIME": st.column_config.DatetimeColumn(
                                "Time",
                                format="YYYY-MM-DD HH:mm:ss",
                            ),
                            "TEST": st.column_config.TextColumn(
                                "Test",
                                width="medium",
                            ),
                            "ASSET": st.column_config.TextColumn(
                                "Asset",
                                width="large",
                            ),
                            "METRIC": st.column_config.NumberColumn(
                                "Metric",
                            ),
                            "EXPECTED": st.column_config.TextColumn(
                                "Expected",
                                width="small",
                            ),
                            "DURATION": (
                                st.column_config.NumberColumn(
                                    "Duration (seconds)",
                                    format="%.2f",
                                )
                            ),
                            "EXECUTION ID": (
                                st.column_config.NumberColumn(
                                    "Execution ID",
                                    format="%d",
                                )
                            ),
                        },
                    )

                    # ========================================
                    # EXECUTION DETAILS
                    # ========================================

                    st.divider()
                    st.subheader("Execution Details")

                    execution_ids = (
                        filtered_results["EXECUTION_ID"]
                        .dropna()
                        .drop_duplicates()
                        .tolist()
                    )

                    execution_ids.sort(
                        key=lambda execution_id: (
                            filtered_results.loc[
                                filtered_results["EXECUTION_ID"]
                                == execution_id,
                                "RESULT_TS",
                            ].max(),
                            execution_id,
                        ),
                        reverse=True,
                    )

                    execution_labels = {}

                    for execution_id in execution_ids:
                        execution_result = (
                            filtered_results.loc[
                                filtered_results["EXECUTION_ID"]
                                == execution_id
                            ]
                            .iloc[0]
                        )

                        configured_test_code = safe_display_value(
                            execution_result[
                                "CONFIGURED_TEST_CODE"
                            ],
                            "No test",
                        )

                        execution_labels[execution_id] = (
                            f"Execution {int(execution_id)} · "
                            f"{configured_test_code} · "
                            f"{execution_result['OUTCOME']}"
                        )

                    selected_execution_id = st.selectbox(
                        "Select an execution",
                        options=execution_ids,
                        format_func=lambda execution_id: (
                            execution_labels[execution_id]
                        ),
                        key="results_execution_detail_id",
                    )

                    selected_detail = (
                        filtered_results.loc[
                            filtered_results["EXECUTION_ID"]
                            == selected_execution_id
                        ]
                        .iloc[0]
                    )

                    render_status_banner(
                        selected_detail["OUTCOME"]
                    )

                    execution_error = selected_detail[
                        "EXECUTION_ERROR"
                    ]

                    result_error = selected_detail[
                        "RESULT_ERROR"
                    ]

                    if (
                        pd.notna(execution_error)
                        and str(execution_error).strip()
                    ):
                        st.error(
                            "Execution error: "
                            f"{execution_error}"
                        )

                    if (
                        pd.notna(result_error)
                        and str(result_error).strip()
                    ):
                        st.error(
                            f"Result error: {result_error}"
                        )

                    detail_metrics = st.columns(5)

                    detail_metrics[0].metric(
                        "Metric",
                        safe_display_value(
                            selected_detail["METRIC_VALUE"]
                        ),
                    )

                    detail_metrics[1].metric(
                        "Record Count",
                        safe_display_value(
                            selected_detail["RECORD_COUNT"]
                        ),
                    )

                    detail_metrics[2].metric(
                        "Lower Bound",
                        safe_display_value(
                            selected_detail[
                                "PASS_LOWER_BOUND"
                            ],
                            "None",
                        ),
                    )

                    detail_metrics[3].metric(
                        "Upper Bound",
                        safe_display_value(
                            selected_detail[
                                "PASS_UPPER_BOUND"
                            ],
                            "None",
                        ),
                    )

                    duration_value = selected_detail[
                        "DURATION_SECONDS"
                    ]

                    detail_metrics[4].metric(
                        "Duration",
                        (
                            f"{duration_value:.2f} seconds"
                            if pd.notna(duration_value)
                            else "Not recorded"
                        ),
                    )

                    st.markdown("#### Context")

                    st.write(
                        "**Target date:** "
                        f"{selected_detail['TARGET_DATE_DISPLAY']}"
                    )

                    failure_reason = selected_detail["FAILURE_REASON"]
                    if (
                        pd.notna(failure_reason)
                        and str(failure_reason).strip()
                    ):
                        st.info(f"Failure reason: {failure_reason}")

                    context_columns = st.columns(3)

                    context_columns[0].write(
                        "**Test**"
                    )
                    context_columns[0].write(
                        safe_display_value(
                            selected_detail["TEST_NAME"]
                        )
                    )
                    context_columns[0].code(
                        safe_display_value(
                            selected_detail["TEST_CODE"]
                        ),
                        language=None,
                    )

                    context_columns[1].write(
                        "**Asset**"
                    )
                    context_columns[1].code(
                        safe_display_value(
                            selected_detail["ASSET"]
                        ),
                        language=None,
                    )

                    context_columns[2].write(
                        "**Configured Test Code**"
                    )
                    context_columns[2].code(
                        safe_display_value(
                            selected_detail[
                                "CONFIGURED_TEST_CODE"
                            ]
                        ),
                        language=None,
                    )

                    metadata_columns = st.columns(3)
                    execution_id_label = safe_display_value(
                        selected_detail["EXECUTION_ID"]
                    )
                    execution_status_label = safe_display_value(
                        selected_detail["EXECUTION_STATUS"]
                    )

                    metadata_columns[0].write(
                        "**Execution ID:** "
                        f"{execution_id_label}"
                    )

                    metadata_columns[1].write(
                        "**Request ID:** "
                        f"{safe_display_value(selected_detail['REQUEST_ID'])}"
                    )

                    metadata_columns[2].write(
                        "**Execution status:** "
                        f"{execution_status_label}"
                    )

                    execution_parameters = (
                        parse_execution_parameters(
                            selected_detail[
                                "EXECUTION_PARAMETERS"
                            ]
                        )
                    )

                    with st.expander(
                        "Executed Parameters",
                        expanded=False,
                    ):
                        if isinstance(
                            execution_parameters,
                            (dict, list),
                        ):
                            st.json(execution_parameters)
                        else:
                            st.code(
                                str(execution_parameters)
                            )

                    generated_sql = selected_detail[
                        "GENERATED_SQL"
                    ]

                    with st.expander(
                        "Generated SQL",
                        expanded=False,
                    ):
                        if (
                            pd.notna(generated_sql)
                            and str(generated_sql).strip()
                        ):
                            st.code(
                                str(generated_sql),
                                language="sql",
                            )
                        else:
                            st.info(
                                "No generated SQL is stored "
                                "for this execution."
                            )

                    with st.expander(
                        "Execution Timing and Metadata",
                        expanded=False,
                    ):
                        timing_columns = st.columns(3)

                        timing_columns[0].write(
                            "**Started**"
                        )
                        timing_columns[0].write(
                            format_timestamp(
                                selected_detail[
                                    "EXECUTION_START_TS"
                                ]
                            )
                        )

                        timing_columns[1].write(
                            "**Ended**"
                        )
                        timing_columns[1].write(
                            format_timestamp(
                                selected_detail[
                                    "EXECUTION_END_TS"
                                ]
                            )
                        )

                        timing_columns[2].write(
                            "**Recorded**"
                        )
                        timing_columns[2].write(
                            format_timestamp(
                                selected_detail[
                                    "EXECUTION_CREATED_TS"
                                ]
                            )
                        )

        # ====================================================
        # TAB 3: TABLE TRENDS
        # ====================================================

        with trends_tab:
            st.subheader("Table Trends")

            st.caption(
                "Review numeric data quality metrics "
                "over time for a selected asset and test."
            )

            trend_results = results.loc[
                results["RESULT_FOUND"]
                & results["ASSET_ID"].notna()
            ].copy()

            if trend_results.empty:
                st.info(
                    "No table results were recorded "
                    "in this date range."
                )

            else:
                asset_labels = {}

                for _, row in trend_results.iterrows():
                    asset_id = row["ASSET_ID"]
                    asset_name = safe_display_value(
                        row["ASSET"],
                        f"Asset {asset_id}",
                    )

                    asset_labels[asset_id] = (
                        f"{asset_name} (ID {asset_id})"
                    )

                selected_asset_id = st.selectbox(
                    "Asset",
                    options=sorted(
                        asset_labels,
                        key=lambda item: asset_labels[item],
                    ),
                    format_func=lambda item: (
                        asset_labels[item]
                    ),
                    key="trend_asset_id",
                )

                table_results = trend_results.loc[
                    trend_results["ASSET_ID"]
                    == selected_asset_id
                ].copy()

                table_results["METRIC_VALUE"] = pd.to_numeric(
                    table_results["METRIC_VALUE"],
                    errors="coerce",
                )

                table_results = table_results.dropna(
                    subset=[
                        "RESULT_TS",
                        "METRIC_VALUE",
                    ]
                )

                if table_results.empty:
                    st.info(
                        "No numeric metrics are available "
                        "for this asset."
                    )

                else:
                    table_results["TEST_GROUP"] = (
                        table_results["TEST_ID"]
                        .apply(
                            lambda value: (
                                str(value)
                                if pd.notna(value)
                                else "Unknown"
                            )
                        )
                    )

                    test_labels = {}

                    for _, row in table_results.iterrows():
                        test_name = safe_display_value(
                            row["TEST_NAME"],
                            "Unknown test",
                        )

                        test_code = safe_display_value(
                            row["TEST_CODE"],
                            "",
                        )

                        label = test_name

                        if test_code:
                            label = (
                                f"{label} ({test_code})"
                            )

                        test_labels[
                            row["TEST_GROUP"]
                        ] = (
                            f"{label} - "
                            f"ID {row['TEST_GROUP']}"
                        )

                    selected_test_group = st.selectbox(
                        "Test type",
                        options=[
                            "All",
                            *sorted(
                                test_labels,
                                key=lambda item: (
                                    test_labels[item]
                                ),
                            ),
                        ],
                        format_func=lambda item: (
                            "All"
                            if item == "All"
                            else test_labels[item]
                        ),
                        key="trend_test_group",
                    )

                    chart_type = st.selectbox(
                        "Chart type",
                        options=["Points", "Line"],
                        key="trend_chart_type",
                    )

                    table_results[
                        "CONFIGURED_TEST_LABEL"
                    ] = table_results.apply(
                        lambda row: (
                            f"{row['CONFIGURED_TEST_CODE']} "
                            f"(ID {row['CONFIGURED_TEST_ID']})"
                            if (
                                pd.notna(
                                    row["CONFIGURED_TEST_ID"]
                                )
                                and pd.notna(
                                    row[
                                        "CONFIGURED_TEST_CODE"
                                    ]
                                )
                                and str(
                                    row[
                                        "CONFIGURED_TEST_CODE"
                                    ]
                                ).strip()
                            )
                            else (
                                f"Test "
                                f"{row['CONFIGURED_TEST_ID']}"
                                if pd.notna(
                                    row["CONFIGURED_TEST_ID"]
                                )
                                else (
                                    f"Unlinked result "
                                    f"{row['RESULT_ID']}"
                                )
                            )
                        ),
                        axis=1,
                    )

                    groups = (
                        sorted(
                            test_labels,
                            key=lambda item: (
                                test_labels[item]
                            ),
                        )
                        if selected_test_group == "All"
                        else [selected_test_group]
                    )

                    for test_group in groups:
                        st.markdown(
                            f"#### {test_labels[test_group]}"
                        )

                        chart_data = (
                            table_results.loc[
                                table_results["TEST_GROUP"]
                                == test_group
                            ]
                            .sort_values("RESULT_TS")
                        )

                        chart = alt.Chart(chart_data)
                        if chart_type == "Line":
                            chart = chart.mark_line(point=True)
                        else:
                            chart = chart.mark_circle(size=70)

                        chart = chart.encode(
                                x=alt.X(
                                    "RESULT_TS:T",
                                    title="Run time",
                                ),
                                y=alt.Y(
                                    "METRIC_VALUE:Q",
                                    title="Metric value",
                                ),
                                color=alt.Color(
                                    "CONFIGURED_TEST_LABEL:N",
                                    title="Test",
                                ),
                                tooltip=[
                                    alt.Tooltip(
                                        "CONFIGURED_TEST_LABEL:N",
                                        title="Test",
                                    ),
                                    alt.Tooltip(
                                        "RESULT_TS:T",
                                        title="Run time",
                                    ),
                                    alt.Tooltip(
                                        "METRIC_VALUE:Q",
                                        title="Metric",
                                    ),
                                    alt.Tooltip(
                                        "OUTCOME:N",
                                        title="Outcome",
                                    ),
                                    alt.Tooltip(
                                        "RESULT_ID:N",
                                        title="Result ID",
                                    ),
                                ],
                        )

                        st.altair_chart(
                            chart,
                            use_container_width=True,
                        )

        # ====================================================
        # TAB 4: TECHNICAL MONITORING
        # ====================================================

        with monitoring_tab:
            st.subheader("Technical Monitoring")

            st.caption(
                "Monitor execution-to-result coverage and "
                "identify missing or orphaned records."
            )

            execution_rows = results.loc[
                results["EXECUTION_FOUND"]
            ]

            result_rows = results.loc[
                results["RESULT_FOUND"]
            ]

            execution_count = int(
                execution_rows[
                    "EXECUTION_RECORD_ID"
                ].nunique()
            )

            covered_execution_count = int(
                execution_rows.loc[
                    execution_rows["RESULT_FOUND"],
                    "EXECUTION_RECORD_ID",
                ].nunique()
            )

            missing_outcome_count = int(
                execution_rows.loc[
                    ~execution_rows["RESULT_FOUND"],
                    "EXECUTION_RECORD_ID",
                ].nunique()
            )

            orphan_outcome_count = int(
                result_rows.loc[
                    ~result_rows["EXECUTION_FOUND"],
                    "RESULT_ID",
                ].nunique()
            )

            result_count = int(
                result_rows["RESULT_ID"].nunique()
            )

            coverage_percent = (
                covered_execution_count
                / execution_count
                * 100
                if execution_count
                else 0
            )

            coverage_metrics = st.columns(5)

            coverage_metrics[0].metric(
                "Executions",
                execution_count,
            )

            coverage_metrics[1].metric(
                "Result Records",
                result_count,
            )

            coverage_metrics[2].metric(
                "Execution Coverage",
                f"{coverage_percent:.1f}%",
            )

            coverage_metrics[3].metric(
                "Missing Results",
                missing_outcome_count,
            )

            coverage_metrics[4].metric(
                "Orphan Results",
                orphan_outcome_count,
            )

            if (
                missing_outcome_count == 0
                and orphan_outcome_count == 0
            ):
                st.success(
                    "Execution reconciliation is healthy. "
                    "No missing or orphaned results were found."
                )
            else:
                st.warning(
                    "Execution reconciliation found records "
                    "that require investigation."
                )

            st.caption(
                "An execution is covered when at least one result "
                "shares its execution ID. An orphan result has no "
                "matching execution record."
            )

            st.divider()

            coverage_statuses = sorted(
                results["COVERAGE_STATUS"]
                .dropna()
                .unique()
                .tolist()
            )

            monitoring_filters = st.columns([1, 2])

            with monitoring_filters[0]:
                selected_coverage = st.selectbox(
                    "Coverage status",
                    options=[
                        "All",
                        *coverage_statuses,
                    ],
                    key="coverage_status_filter",
                )

            with monitoring_filters[1]:
                coverage_search = st.text_input(
                    "Search",
                    placeholder=(
                        "Execution, test or asset"
                    ),
                    key="coverage_search",
                )

            coverage_rows = results.copy()

            if selected_coverage != "All":
                coverage_rows = coverage_rows.loc[
                    coverage_rows["COVERAGE_STATUS"]
                    == selected_coverage
                ]

            if coverage_search.strip():
                searchable = (
                    coverage_rows[
                        [
                            "EXECUTION_ID",
                            "RESULT_ID",
                            "CONFIGURED_TEST_CODE",
                            "TEST_CODE",
                            "ASSET_CODE",
                            "ASSET",
                        ]
                    ]
                    .fillna("")
                    .astype(str)
                )

                matches = searchable.apply(
                    lambda column: column.str.contains(
                        coverage_search.strip(),
                        case=False,
                        regex=False,
                    )
                ).any(axis=1)

                coverage_rows = coverage_rows.loc[
                    matches
                ]

            if coverage_rows.empty:
                st.info(
                    "No technical monitoring records "
                    "match the selected filters."
                )

            else:
                coverage_display = coverage_rows.rename(
                    columns={
                        "EXECUTION_ID": "EXECUTION ID",
                        "RESULT_ID": "RESULT ID",
                        "REQUEST_ID": "REQUEST ID",
                        "COVERAGE_STATUS": "COVERAGE STATUS",
                        "EXECUTION_STATUS": "EXECUTION STATUS",
                        "OUTCOME": "RESULT OUTCOME",
                        "TARGET_DATE_DISPLAY": "TARGET DATE",
                        "CONFIGURED_TEST_CODE": "TEST CODE",
                        "TEST_CODE": "RULE TEMPLATE",
                        "START_TS": "STARTED",
                        "EXECUTION_ERROR": "EXECUTION ERROR",
                        "RESULT_ERROR": "RESULT ERROR",
                    }
                )

                st.dataframe(
                    coverage_display[
                        [
                            "COVERAGE STATUS",
                            "EXECUTION STATUS",
                            "RESULT OUTCOME",
                            "TARGET DATE",
                            "STARTED",
                            "EXECUTION ID",
                            "RESULT ID",
                            "REQUEST ID",
                            "TEST CODE",
                            "RULE TEMPLATE",
                            "ASSET",
                            "EXECUTION ERROR",
                            "RESULT ERROR",
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "COVERAGE STATUS": (
                            st.column_config.TextColumn(
                                "Coverage",
                                width="small",
                            )
                        ),
                        "EXECUTION STATUS": (
                            st.column_config.TextColumn(
                                "Execution Status",
                                width="small",
                            )
                        ),
                        "RESULT OUTCOME": (
                            st.column_config.TextColumn(
                                "Result",
                                width="small",
                            )
                        ),
                        "STARTED": (
                            st.column_config.DatetimeColumn(
                                "Started",
                                format="YYYY-MM-DD HH:mm:ss",
                            )
                        ),
                        "EXECUTION ERROR": (
                            st.column_config.TextColumn(
                                "Execution Error",
                                width="large",
                            )
                        ),
                        "RESULT ERROR": (
                            st.column_config.TextColumn(
                                "Result Error",
                                width="large",
                            )
                        ),
                    },
                )

except Exception as error:
    st.error(
        "Failed to load data quality results: "
        f"{error}"
    )
