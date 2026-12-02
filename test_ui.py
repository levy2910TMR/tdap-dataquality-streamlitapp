from html import escape

import streamlit as st


TEST_PAGES = (
    ("Tests", "pages/3_View_Tests.py", "Overview"),
    ("Configure Test", "pages/1_Configure_Test.py", "Configure"),
    ("Edit Test", "pages/5_Edit_Test.py", "Edit"),
    ("Delete Test", "pages/6_Delete_Test.py", "Delete"),
    ("Test Guide", "pages/4_Test_Guide.py", "Guide"),
)


def test_header(title, description):
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
        .stApp { font-family: 'DM Sans', sans-serif; }
        [data-testid="stMainBlockContainer"] { max-width: 1440px; padding-top: 5rem !important; }
        .test-header { background: #e8f4ef; border-left: 4px solid #16836d; padding: 1.4rem 1.6rem; margin-bottom: 0.75rem; }
        .test-eyebrow { color: #176650; font-size: 0.72rem; font-weight: 700; text-transform: uppercase; margin-bottom: 0.45rem; }
        .test-title { color: #173c36; font-family: 'Manrope', sans-serif; font-size: 2rem; font-weight: 800; line-height: 1.2; margin: 0; }
        .test-description { color: #385e55; font-size: 0.95rem; margin: 0.55rem 0 0; }
        h2, h3 { font-family: 'Manrope', sans-serif; }
        div[data-testid="stExpander"] { border-radius: 6px; }
        div[data-testid="stDataFrame"] { border-radius: 6px; overflow: hidden; }
        div.stButton > button { border-radius: 6px; font-weight: 600; }
        [data-testid="stHorizontalBlock"]:has([data-testid="stPageLink"]) { flex-wrap: wrap; gap: 0.25rem 1.25rem; }
        [data-testid="stHorizontalBlock"]:has([data-testid="stPageLink"]) > [data-testid="stColumn"] { width: auto !important; flex: 0 0 auto !important; min-width: 0 !important; }
        div[data-testid="stPageLink"] a { border-bottom: 2px solid transparent; font-weight: 600; }
        div[data-testid="stPageLink"] a:hover { color: #16836d; border-bottom-color: #16836d; }
        [data-testid="stColumn"]:nth-child(4) [data-testid="stPageLink"] a:hover { color: #ad413e; border-bottom-color: #ad413e; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        '<header class="test-header">'
        '<div class="test-eyebrow">Data quality / Tests</div>'
        f'<h1 class="test-title">{escape(title)}</h1>'
        f'<p class="test-description">{escape(description)}</p>'
        '</header>',
        unsafe_allow_html=True,
    )
    navigation_columns = st.columns(len(TEST_PAGES))
    for column, (page_title, path, label) in zip(
        navigation_columns, TEST_PAGES
    ):
        with column:
            st.page_link(path, label=label, disabled=title == page_title)
    st.divider()