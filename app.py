from __future__ import annotations

import io
import os
import re
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from google import genai
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY", "").strip().strip('"').strip("'")
if not API_KEY:
    API_KEY = st.secrets.get("GOOGLE_API_KEY", "").strip() if hasattr(st, "secrets") else ""

st.session_state.setdefault("runtime_api_key", "")
st.session_state.setdefault("current_db_path", None)

if API_KEY:
    client = genai.Client(api_key=API_KEY)
    st.session_state.runtime_api_key = API_KEY
    st.session_state.genai_client = client


st.set_page_config(
    page_title="Text to SQL Studio",
    page_icon=":bar_chart:",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=BMW+Type+Next:wght@300;400;700;900&display=swap');

    :root {
        --bg: #ffffff;
        --surface: #ffffff;
        --dark-bg: #1c1c1c;
        --border: #e5e5e5;
        --text: #262626;
        --muted: #757575;
        --accent: #1c69d4;
        --accent-focus: #0653b6;
        --silver: #bbbbbb;
    }

    * {
        border-radius: 0 !important;
    }

    .stApp {
        background: var(--bg);
        color: var(--text);
        font-family: 'BMW Type Next', Helvetica, Arial, sans-serif;
        font-feature-settings: "calt", "rlig";
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1280px;
    }

    h1, h2, h3, h4, h5, h6 {
        font-family: 'BMW Type Next', Helvetica, Arial, sans-serif !important;
        font-weight: 300;
        text-transform: uppercase;
        letter-spacing: -0.02em;
        line-height: 1.30;
    }

    .hero {
        padding: 3rem 2rem;
        background: var(--dark-bg);
        margin-bottom: 2rem;
    }

    .hero h1 {
        font-size: clamp(2rem, 5vw, 3.75rem);
        color: #ffffff;
        margin: 0 0 1rem 0;
    }

    .hero p {
        color: var(--silver);
        font-size: 1rem;
        line-height: 1.5;
        max-width: 65ch;
        text-transform: none;
        font-weight: 400;
    }

    .metric-card {
        border: 1px solid var(--border);
        padding: 1.5rem;
        background: var(--surface);
    }

    .metric-label {
        color: var(--muted);
        font-size: 0.875rem;
        text-transform: uppercase;
        font-weight: 700;
    }

    .metric-value {
        font-size: 2rem;
        font-weight: 300;
        color: var(--text);
        margin-top: 0.5rem;
    }

    .sql-box {
        border: 1px solid var(--accent);
        background: var(--surface);
        padding: 1rem;
        margin: 1rem 0;
    }

    .stTextInput input, .stTextArea textarea {
        background: var(--surface) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
    }

    .stTextInput input:focus, .stTextArea textarea:focus {
        border-color: var(--accent-focus) !important;
        outline: 2px solid var(--accent-focus);
    }

    .stButton button {
        background: var(--dark-bg);
        color: #ffffff;
        border: none;
        padding: 0.75rem 1.5rem;
        font-weight: 700;
        text-transform: uppercase;
    }

    .stButton button:hover {
        background: var(--accent);
    }

    .stSidebar {
        background: #f5f5f5;
        border-right: 1px solid var(--border);
    }

    code, pre {
        font-family: 'BMW Type Next', monospace;
    }

    .stDataFrame {
        border: 1px solid var(--border);
    }

    div[data-testid="stExpander"] {
        border: 1px solid var(--border);
    }

    .db-tabs {
        display: flex;
        gap: 1rem;
        margin-bottom: 1.5rem;
    }

    .db-tab {
        padding: 0.75rem 1.5rem;
        border: 1px solid var(--border);
        background: var(--surface);
        cursor: pointer;
        font-weight: 400;
    }

    .db-tab.active {
        background: var(--dark-bg);
        color: #ffffff;
        border-color: var(--dark-bg);
    }

    .db-tab:hover {
        border-color: var(--accent);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_connection(db_path: Path | str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


def get_schema_text(db_path: Path | str) -> str:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        lines: list[str] = []
        for row in cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ):
            table_name = row[0]
            lines.append(f"Table: {table_name}")
            for column in cursor.execute(f"PRAGMA table_info({table_name})"):
                lines.append(f"  - {column[1]} ({column[2]})")
            foreign_keys = list(cursor.execute(f"PRAGMA foreign_key_list({table_name})"))
            if foreign_keys:
                lines.append("  Foreign keys:")
                for fk in foreign_keys:
                    lines.append(f"    - {fk[3]} -> {fk[2]}.{fk[4]}")
            lines.append("")
        return "\n".join(lines).strip()


def get_database_overview(db_path: Path | str) -> list[dict[str, int]]:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        overview = []
        for row in cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ):
            table_name = row[0]
            count = cursor.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            overview.append({"table": table_name, "rows": count})
        return overview


def execute_read_only_query(sql: str, db_path: Path | str) -> tuple[list[str], list[dict]]:
    with get_connection(db_path) as connection:
        cursor = connection.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        return columns, [dict(row) for row in rows]


def _model():
    client = st.session_state.get("genai_client") or genai.Client(api_key=st.session_state.get("runtime_api_key") or API_KEY)
    for model_name in ("gemini-2.0-flash", "gemini-1.5-flash"):
        try:
            return client.models.generate_content
        except Exception:
            continue
    return client.models.generate_content


def _clean_sql(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.replace("```", "").strip()
    cleaned = cleaned.split(";\n")[0].strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    return cleaned


def _extract_query(text: str) -> str:
    cleaned = _clean_sql(text)
    upper = cleaned.upper()
    for keyword in ("SELECT", "WITH"):
        index = upper.find(keyword)
        if index != -1:
            return cleaned[index:].strip()
    return cleaned


def generate_sql(question: str, schema_text: str) -> str:
    prompt = f"""
You write SQLite queries for any database.

Rules:
- Return SQL only.
- Use only the tables and columns in the schema.
- Write a single read-only query.
- Prefer explicit column names.
- Use SQLite syntax.
- Never wrap the answer in markdown fences.

Schema:
{schema_text}

Question:
{question}
""".strip()

    generate_content = _model()
    response = generate_content(
        model="gemini-2.0-flash",
        contents=prompt
    )
    return _extract_query(response.text)


def is_safe_select(sql_text: str) -> bool:
    candidate = sql_text.strip().upper()
    return candidate.startswith("SELECT") or candidate.startswith("WITH")


def to_csv(rows: list[dict]) -> bytes:
    if not rows:
        return b""

    import csv

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def render_metrics(db_path: Path) -> None:
    overview = get_database_overview(db_path)
    cols = st.columns(len(overview))
    for col, item in zip(cols, overview, strict=False):
        with col:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">{item['table']}</div>
                    <div class="metric-value">{item['rows']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def handle_question(question: str, db_path: Path) -> None:
    if not st.session_state.get("runtime_api_key"):
        st.error("Gemini API key is missing. Add GOOGLE_API_KEY in .env or paste it in the sidebar.")
        return

    schema_text = get_schema_text(db_path)
    try:
        generated_sql = generate_sql(question, schema_text)
        if not is_safe_select(generated_sql):
            st.error("The model returned a non-read-only statement. Please try a different question.")
            return

        columns, rows = execute_read_only_query(generated_sql, db_path)
        st.markdown('<div class="sql-box">', unsafe_allow_html=True)
        st.caption("Generated SQL")
        st.code(generated_sql, language="sql")
        st.markdown("</div>", unsafe_allow_html=True)

        if rows:
            import pandas as pd
            import altair as alt

            st.success(f"Returned {len(rows)} row(s).")
            st.dataframe(rows, use_container_width=True, hide_index=True)

            df = pd.DataFrame(rows)
            numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
            categorical_cols = df.select_dtypes(include=['object']).columns.tolist()

            if len(df) > 0:
                chart_type = st.selectbox("Visualization", ["None", "Bar Chart", "Line Chart", "Scatter Plot"])

                if chart_type != "None" and len(df) > 1:
                    if numeric_cols and categorical_cols:
                        col1, col2 = st.columns(2)
                        with col1:
                            x_axis = st.selectbox("X Axis", df.columns)
                        with col2:
                            y_axis = st.selectbox("Y Axis", numeric_cols)

                        if chart_type == "Bar Chart":
                            chart = (
                                alt.Chart(df)
                                .mark_bar(color="#1c69d4")
                                .encode(x=alt.X(x_axis, type="nominal", title=x_axis), y=alt.Y(y_axis, title=y_axis))
                                .properties(title=f"{y_axis} by {x_axis}", height=300)
                            )
                            st.altair_chart(chart, use_container_width=True)

                        elif chart_type == "Line Chart":
                            chart = (
                                alt.Chart(df)
                                .mark_line(color="#1c69d4", point=True)
                                .encode(x=alt.X(x_axis, type="ordinal", title=x_axis), y=alt.Y(y_axis, title=y_axis))
                                .properties(title=f"{y_axis} by {x_axis}", height=300)
                            )
                            st.altair_chart(chart, use_container_width=True)

                        elif chart_type == "Scatter Plot":
                            chart = (
                                alt.Chart(df)
                                .mark_circle(size=60, color="#1c69d4")
                                .encode(x=alt.X(x_axis, type="quantitative"), y=alt.Y(y_axis, type="quantitative"))
                                .properties(title=f"{x_axis} vs {y_axis}", height=300)
                            )
                            st.altair_chart(chart, use_container_width=True)

                    else:
                        st.info("Numeric and categorical columns needed for charts")

            st.download_button(
                "Download CSV",
                data=to_csv(rows),
                file_name=f"text_to_sql_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )
        else:
            st.info("The query ran successfully but did not return any rows.")

        st.session_state.history.append(
            {
                "question": question,
                "sql": generated_sql,
                "rows": rows,
                "columns": columns,
            }
        )
    except sqlite3.Error as exc:
        st.error(f"SQLite could not run the query: {exc}")
    except Exception as exc:
        st.error(f"Model or app error: {exc}")


st.session_state.setdefault("history", [])


with st.sidebar:
    st.markdown("### Database")

    db_source = st.radio("Select database source", ["Use sample student.db", "Upload new database"])

    if db_source == "Use sample student.db":
        default_db = Path(__file__).parent / "student.db"
        if default_db.exists():
            current_db = default_db
            st.success(f"Loaded: student.db")
        else:
            st.warning("student.db not found in project folder")
            current_db = None
    else:
        uploaded_file = st.file_uploader("Upload SQLite database", type=["db", "sqlite", "sqlite3"])
        if uploaded_file:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
                tmp.write(uploaded_file.getvalue())
                current_db = Path(tmp.name)
        else:
            current_db = None

    if current_db and current_db.exists():
        st.session_state.current_db_path = current_db
    else:
        current_db = st.session_state.get("current_db_path")
        if current_db and Path(current_db).exists():
            current_db = Path(current_db)
        else:
            current_db = None

    st.markdown("---")

    st.markdown("### Controls")
    if API_KEY:
        st.success("Gemini API key loaded")
    else:
        st.warning("GOOGLE_API_KEY is missing")
        runtime_key = st.text_input("Paste API key", type="password", placeholder="AIza...")
        if runtime_key:
            cleaned = runtime_key.strip().strip('"').strip("'")
            st.session_state.genai_client = genai.Client(api_key=cleaned)
            st.session_state.runtime_api_key = cleaned
            st.success("API key loaded for this session")

    if st.button("Clear chat history"):
        st.session_state.history = []
        st.rerun()

    st.markdown("---")
    st.markdown("**Tips**")
    st.caption("Upload any SQLite database to query it.")
    st.caption("The AI will automatically detect the schema.")


st.markdown(
    """
    <div class="hero">
        <h1>Query your data</h1>
        <p>
            Generate read-only SQLite queries from natural language questions.
            Upload any database and start exploring your data instantly.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

if current_db:
    st.markdown(f"**Connected to:** `{current_db.name}`")
    render_metrics(current_db)

    schema_text = get_schema_text(current_db)
    with st.expander("Database schema", expanded=False):
        st.code(schema_text, language="sql")

    st.markdown("### Conversation")

    for item in st.session_state.history:
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            st.code(item["sql"], language="sql")
            st.write(f"Returned {len(item['rows'])} row(s).")
            if item["rows"]:
                st.table(item["rows"][:10])

    question = st.chat_input("Ask about your data...")
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            handle_question(question, current_db)
else:
    st.info("Please select or upload a database from the sidebar to begin.")