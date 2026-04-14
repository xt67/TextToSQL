import streamlit as st
import sqlite3
import pandas as pd
import tempfile
import os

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
        st.success(f"✅ Loaded: {uploaded_file.name}")
    
    st.divider()
    
    st.header("2. Gemini API Key")
    api_key_input = st.text_input(
        "Enter your Gemini API Key", 
        type="password",
        placeholder="AIza..."
    )
    
    if api_key_input:
        st.session_state.api_key = api_key_input.strip()
        st.success("✅ API Key set")
    
    st.divider()
    
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# Main content
if not st.session_state.db_loaded:
    st.info("👆 **Step 1**: Upload a SQLite database from the sidebar")
    st.markdown("""
    ### How to use:
    1. Upload your SQLite database (.db, .sqlite, .sqlite3)
    2. Enter your Gemini API key in the sidebar
    3. Ask questions in plain English
    """)
else:
    st.success(f"📊 **Database**: {st.session_state.db_name}")
    
    # Show database info
    try:
        conn = sqlite3.connect(st.session_state.db_path)
        
        # Get tables
        tables_query = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        tables_df = pd.read_sql(tables_query, conn)
        
        if len(tables_df) > 0:
            st.subheader("📋 Tables")
            cols = st.columns(min(3, len(tables_df)))
            for i, (_, row) in enumerate(tables_df.iterrows()):
                with cols[i % 3]:
                    count_query = f"SELECT COUNT(*) as cnt FROM [{row['name']}]"
                    count = pd.read_sql(count_query, conn).iloc[0]['cnt']
                    st.metric(label=row['name'], value=count)
            
            # Show schema
            with st.expander("📖 View Database Schema"):
                schema_query = "SELECT sql FROM sqlite_master WHERE type='table' ORDER BY name"
                schema_df = pd.read_sql(schema_query, conn)
                schema_text = "\n\n".join(schema_df['sql'].tolist())
                st.code(schema_text, language="sql")
        
        conn.close()
        
    except Exception as e:
        st.error(f"Database error: {str(e)}")
    
    st.divider()
    st.subheader("💬 Ask Your Question")
    
    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # Chat input
    if prompt := st.chat_input("Ask about your data..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Process response
        with st.chat_message("assistant"):
            # Check API key
            if "api_key" not in st.session_state or not st.session_state.api_key:
                st.error("🔑 **Please enter your Gemini API key in the sidebar**")
            else:
                with st.spinner("🤖 Thinking with Gemini..."):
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
                            model = genai.GenerativeModel('gemini-1.5-flash')
                            response = model.generate_content(full_prompt)
                            raw_sql = response.text.strip()
                            
                            # Clean up the SQL
                            sql_query = raw_sql.strip()
                            if sql_query.startswith("```sql"):
                                sql_query = sql_query[6:]
                            if sql_query.endswith("```"):
                                sql_query = sql_query[:-3]
                            sql_query = sql_query.strip()
                            
                            # Basic validation
                            if not sql_query.upper().startswith("SELECT"):
                                sql_query = f"SELECT 'Invalid query generated' as error;"
                            
                            # Display the SQL
                            st.code(sql_query, language="sql")
                            
                            # Execute the query
                            df = pd.read_sql(sql_query, conn)
                            conn.close()
                            
                            # Show results
                            if len(df) > 0:
                                st.success(f"✅ Returned {len(df)} row(s)")
                                st.dataframe(df, use_container_width=True, hide_index=True)
                                
                                # Download button
                                csv_data = df.to_csv(index=False)
                                st.download_button(
                                    label="💾 Download Results as CSV",
                                    data=csv_data,
                                    file_name=f"query_result_{pd.Timestamp.now():%Y%m%d_%H%M%S}.csv",
                                    mime="text/csv",
                                    key=f"download_{len(st.session_state.messages)}"
                                )
                                
                                # Add to chat history
                                st.session_state.messages.append({
                                    "role": "assistant",
                                    "content": f"I've executed your query and found {len(df)} result(s)."
                                })
                            else:
                                st.info("ℹ️ The query executed successfully but returned no results.")
                                st.session_state.messages.append({
                                    "role": "assistant",
                                    "content": "The query executed successfully but returned no results."
                                })
                                
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": f"Sorry, I encountered an error: {str(e)}"
                        })