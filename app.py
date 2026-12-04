from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="DQ Platform MVP",
    page_icon="✅",
    layout="wide",
)


def home():
    st.title("Data Quality Platform")
    st.markdown(
        "Use the menu to configure tests, run them, and view results."
    )


def results_unavailable():
    st.title("Automation Results")
    st.info("The results page is not currently available in this workspace.")


def available_pages(page_definitions):
    root = Path(__file__).parent
    return [
        st.Page(path, title=title)
        for path, title in page_definitions
        if (root / path).is_file()
    ]


navigation = {"": [st.Page(home, title="Home", default=True)]}

test_pages = available_pages([
    ("pages/1_Create_Test.py", "Create Test"),
    ("pages/2_Create_Version.py", "Create Version"),
])
if test_pages:
    navigation["Test Management"] = test_pages

test_configuration_pages = available_pages([
    ("pages/1_Configure_Test.py", "Configure Test"),
    ("pages/3_View_Tests.py", "View Tests"),
    ("pages/5_Edit_Test.py", "Edit Test"),
    ("pages/6_Delete_Test.py", "Delete Test"),
    ("pages/4_Test_Guide.py", "Test Guide"),
])
if test_configuration_pages:
    navigation["Test Configuration"] = test_configuration_pages

execution_pages = available_pages([
    ("pages/4_Run_Tests.py", "Manual Run"),
])
if execution_pages:
    navigation["Execution"] = execution_pages

navigation["Results"] = available_pages([
    ("pages/2_View_Results.py", "Automation Results"),
]) or [st.Page(results_unavailable, title="Automation Results")]

st.navigation(navigation).run()
