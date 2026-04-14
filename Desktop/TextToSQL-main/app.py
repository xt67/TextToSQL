import streamlit as st
import sqlite3
import pandas as pd
import tempfile
import os
import re
from datetime import datetime

# Import helper functions from database.py
from database import get_schema_text, get_database_overview, execute_read_only_query

def safe_unicode_string(text: str) -> str:
    """Convert string to ASCII-safe version by removing non-ASCII characters."""
    if not isinstance(text, str):
        text = str(text)
    return ''.join(c for c in text if ord(c) < 128)

# Helper functions for tests
def is_safe_select(sql: str) -> bool:
    """Check if SQL query is safe (only SELECT and WITH allowed)."""
    sql = sql.strip().upper()
    return sql.startswith("SELECT") or sql.startswith("WITH")

def to_csv(rows: list[dict]) -> bytes:
    """Convert list of dicts to CSV bytes."""
    if not rows:
        return b""
    df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode('utf-8')

def _clean_sql(sql: str) -> str:
    """Clean SQL string from markdown and extra formatting."""
    try:
        sql = sql.strip()
        if sql.startswith("```sql"):
            sql = sql[6:]
        if sql.endswith("```"):
            sql = sql[:-3]
        sql = sql.strip()
        if sql.endswith(";"):
            sql = sql[:-1]
        return sql.strip()
    except Exception:
        # If cleaning fails, return a safe default
        return "SELECT 'Error processing response' as message;"

# Only run Streamlit app when executed directly, not when imported for testing
if __name__ == "__main__":
    st.set_page_config(page_title="Text to SQL", layout="centered")
    st.title("Text to SQL Studio")

    # Initialize session state
    if "db_loaded" not in st.session_state:
        st.session_state.db_loaded = False
    if "db_path" not in st.session_state:
        st.session_state.db_path = None
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Sidebar
    with st.sidebar:
        st.header("1. Database Upload")
        uploaded_file = st.file_uploader("Choose SQLite database", type=["db", "sqlite", "sqlite3"])
        
        if uploaded_file is not None:
            # Save uploaded file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp:
                tmp.write(uploaded_file.getvalue())
                st.session_state.db_path = tmp.name
            st.session_state.db_loaded = True
            st.session_state.db_name = uploaded_file.name
            st.success(f"Loaded: {uploaded_file.name}")
        
        st.divider()
        
        st.header("2. Gemini API Key")
        api_key_input = st.text_input(
            "Enter your Gemini API Key", 
            type="password",
            placeholder="AIza..."
        )
        
        if api_key_input:
            st.session_state.api_key = api_key_input.strip()
            st.success("API Key set")

        # Optional model override + model discovery helper
        st.session_state.model_override = st.text_input(
            "Model (optional)",
            value=st.session_state.get("model_override", ""),
            placeholder="e.g. gemini-2.0-flash",
            help="Leave blank to auto-select. If you keep seeing model 404 errors, use 'Refresh available models' below and paste one that supports generateContent.",
        ).strip()

        with st.expander("Troubleshooting: available models", expanded=False):
            st.caption("If you see 404 'model not found', refresh this list and pick a model that supports generateContent.")
            if st.button("Refresh available models"):
                if "api_key" not in st.session_state or not st.session_state.api_key:
                    st.error("Enter your API key above first.")
                else:
                    try:
                        import google.generativeai as genai

                        genai.configure(api_key=st.session_state.api_key)
                        models = []
                        for m in genai.list_models():
                            methods = getattr(m, "supported_generation_methods", []) or []
                            if "generateContent" in methods:
                                models.append(m.name)
                        st.session_state.available_models = models
                        if models:
                            st.success(f"Found {len(models)} model(s) that support generateContent.")
                        else:
                            st.warning("No models with generateContent were returned for this key.")
                    except Exception as e:
                        st.error(f"Could not list models: {e}")

            models = st.session_state.get("available_models", [])
            if models:
                st.code("\n".join(models))
        
        st.divider()
        
        if st.button("Clear Chat"):
            st.session_state.messages = []
            st.rerun()

    # Main content
    if not st.session_state.db_loaded:
        st.info("**Step 1**: Upload a SQLite database from the sidebar")
        st.markdown("""
        ### How to use:
        1. Upload your SQLite database (.db, .sqlite, .sqlite3)
        2. Enter your Gemini API key in the sidebar
        3. Ask questions in plain English
        """)
    else:
        st.success(f"**Database**: {st.session_state.db_name}")
        
        # Show database info
        try:
            conn = sqlite3.connect(st.session_state.db_path)
            
            # Get tables
            tables_query = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            tables_df = pd.read_sql(tables_query, conn)
            
            if len(tables_df) > 0:
                st.subheader("Tables")
                cols = st.columns(min(3, len(tables_df)))
                for i, (_, row) in enumerate(tables_df.iterrows()):
                    with cols[i % 3]:
                        count_query = f"SELECT COUNT(*) as cnt FROM [{row['name']}]"
                        count = pd.read_sql(count_query, conn).iloc[0]['cnt']
                        st.metric(label=row['name'], value=count)
                
                # Show schema
                with st.expander("View Database Schema"):
                    schema_query = "SELECT sql FROM sqlite_master WHERE type='table' ORDER BY name"
                    schema_df = pd.read_sql(schema_query, conn)
                    schema_text = "\n\n".join(schema_df['sql'].tolist())
                    safe_schema = safe_unicode_string(schema_text)
                    try:
                        st.code(safe_schema, language="sql")
                    except Exception:
                        st.code("Error displaying schema", language="sql")
            
            conn.close()
            
        except Exception as e:
            error_msg = f"Database error: {str(e)}"
            error_msg = safe_unicode_string(error_msg)
            st.error(error_msg)
        
        st.divider()
        st.subheader("Ask Your Question")
        
        # Display chat history
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                safe_content = safe_unicode_string(message["content"])
                try:
                    st.markdown(safe_content)
                except Exception:
                    st.markdown("Error displaying message")
        
        # Chat input
        if prompt := st.chat_input("Ask about your data..."):
            # Add user message
            safe_prompt = safe_unicode_string(prompt)
            st.session_state.messages.append({"role": "user", "content": safe_prompt})
            with st.chat_message("user"):
                st.markdown(safe_prompt)
            
            # Process response
            with st.chat_message("assistant"):
                # Check API key
                if "api_key" not in st.session_state or not st.session_state.api_key:
                    st.error("**Please enter your Gemini API key in the sidebar**")
                else:
                    with st.spinner("Thinking with Gemini..."):
                        try:
                            import google.generativeai as genai
                            
                            # Configure Gemini with the API key from session state
                            genai.configure(api_key=st.session_state.api_key)
                            
                            # Get database schema for context
                            conn = sqlite3.connect(st.session_state.db_path)
                            schema_query = "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
                            schema_df = pd.read_sql(schema_query, conn)
                            
                            if len(schema_df) == 0:
                                st.error("No tables found in database")
                                conn.close()
                            else:
                                # Build schema description
                                schema_parts = []
                                for _, row in schema_df.iterrows():
                                    schema_parts.append(f"Table {row['name']}: {row['sql']}")
                                schema_context = "\n\n".join(schema_parts)
                                
                                # Create prompt for Gemini
                                full_prompt = f"""You are an expert SQLite developer. Convert the user's question to a SQLite SELECT query.

DATABASE SCHEMA:
{schema_context}

RULES:
1. Return ONLY a valid SQLite SELECT query
2. Do NOT include any explanations, markdown, or extra text
3. Do NOT use INSERT, UPDATE, DELETE, DROP, CREATE, or ALTER statements
4. If the question cannot be answered with a SELECT query, return: SELECT 'Question cannot be answered with available data' as message;
5. Use proper SQLite syntax for table and column names (use [name] if needed)

USER QUESTION:
{prompt}

SQL QUERY:"""
                                
                                # Generate SQL with Gemini
                                # Prefer a currently supported model; fall back if the API rejects it.
                                preferred_models = []
                                if st.session_state.get("model_override"):
                                    preferred_models.append(st.session_state.model_override)
                                preferred_models.extend(
                                    [
                                        "gemini-2.0-flash",
                                        "gemini-2.0-flash-lite",
                                        "gemini-1.5-flash-latest",
                                    ]
                                )
                                # Dedupe while preserving order
                                preferred_models = list(dict.fromkeys([m for m in preferred_models if m]))
                                last_model_error = None
                                response = None
                                for model_name in preferred_models:
                                    try:
                                        model = genai.GenerativeModel(model_name)
                                        response = model.generate_content(full_prompt)
                                        last_model_error = None
                                        break
                                    except Exception as e:
                                        last_model_error = e

                                if response is None:
                                    raise last_model_error
                                try:
                                    raw_sql = response.text or ''
                                    raw_sql = safe_unicode_string(raw_sql)
                                except Exception:
                                    raw_sql = "SELECT 'Error getting response text' as message;"
                                
                                # Clean up the SQL
                                sql_query = _clean_sql(raw_sql)
                                
                                # Basic validation
                                if not sql_query.upper().startswith("SELECT"):
                                    sql_query = f"SELECT 'Invalid query generated' as error;"
                                
                                # Display the SQL
                                try:
                                    st.code(sql_query, language="sql")
                                except Exception:
                                    st.code("SELECT 'Error displaying SQL' as message;", language="sql")
                                
                                # Execute the query
                                df = pd.read_sql(sql_query, conn)
                                conn.close()
                                
                                # Show results
                                if len(df) > 0:
                                    st.success(f"Returned {len(df)} row(s)")
                                    st.dataframe(df, use_container_width=True, hide_index=True)
                                    
                                    # Download button
                                    csv_data = to_csv(df.to_dict('records'))
                                    st.download_button(
                                        label="Download Results as CSV",
                                        data=csv_data,
                                        file_name=f"query_result_{datetime.now():%Y%m%d_%H%M%S}.csv",
                                        mime="text/csv",
                                        key=f"download_{len(st.session_state.messages)}"
                                    )
                                    
                                    # Add to chat history
                                    success_msg = f"I've executed your query and found {len(df)} result(s)."
                                    success_msg = safe_unicode_string(success_msg)
                                    st.session_state.messages.append({
                                        "role": "assistant",
                                        "content": success_msg
                                    })
                                else:
                                    st.info("The query executed successfully but returned no results.")
                                    no_results_msg = "The query executed successfully but returned no results."
                                    no_results_msg = safe_unicode_string(no_results_msg)
                                    st.session_state.messages.append({
                                        "role": "assistant",
                                        "content": no_results_msg
                                    })
                        
                        except Exception as e:
                            error_msg = f"Error: {str(e)}"
                            error_msg = safe_unicode_string(error_msg)
                            st.error(error_msg)
                            st.session_state.messages.append({
                                "role": "assistant",
                                "content": error_msg
                            })
