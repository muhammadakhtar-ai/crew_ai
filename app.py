from dotenv import load_dotenv
import os
import google.generativeai as genai
import streamlit as st
import sqlite3
import time
import google.api_core.exceptions as gexc

# -------------------
# Load API Key
# -------------------
load_dotenv()
try:
    API_KEY = os.getenv("GOOGLE_API_KEY") or st.secrets.get("GOOGLE_API_KEY", "")
except Exception:
    API_KEY = os.getenv("GOOGLE_API_KEY", "")
if not API_KEY:
    st.error("❌ GOOGLE_API_KEY not found in environment variables.")
genai.configure(api_key=API_KEY)

# -------------------
# Function: Get Supported Model
# -------------------
def get_supported_model():
    """Pick a model this API key can actually use.

    New Google accounts cannot use gemini-2.5-flash (404 error), even though
    it appears first in the model list. So prefer the latest Flash model
    that Google recommends for new users, then fall back safely.
    """
    preferred = [
        "models/gemini-3.8-flash",
        "models/gemini-3-flash",
        "models/gemini-2.0-flash",
    ]
    try:
        available = [
            m.name
            for m in genai.list_models()
            if "generateContent" in m.supported_generation_methods
        ]
        for name in preferred:
            if name in available:
                return name
        for name in available:
            if "2.5-flash" not in name:
                return name
        return available[0] if available else None
    except Exception as e:
        st.error(f"Error listing models: {e}")
        return None

# -------------------
# Function: Gemini Response
# -------------------
def get_gemini_response(question, prompt, model_name):
    """Generate SQL query using a supported Gemini model"""
    full_prompt = f"{prompt}\nQ: {question}\nSQL:"
    while True:
        try:
            gm = genai.GenerativeModel(model_name)
            response = gm.generate_content([full_prompt])
            return response.text.strip()
        except gexc.ResourceExhausted:
            st.warning("🚨 Gemini API quota exceeded. Waiting 60 seconds...")
            time.sleep(60)
        except Exception as e:
            return f"❌ Error: {e}"

# -------------------
# Function: Execute SQL Query
# -------------------
def read_sql_query(sql, db="student.db"):
    try:
        conn = sqlite3.connect(db)
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        conn.commit()
        conn.close()
        return rows
    except Exception as e:
        return f"SQL Error: {e}"

# -------------------
# Streamlit UI
# -------------------
st.set_page_config(page_title="Natural Language → SQL Query", layout="wide")

st.title("🧠 Natural Language → SQL Query with Gemini")
st.markdown("Convert plain English questions into SQL queries and execute them on a SQLite database.")

# User input
question = st.text_input("Enter your question in plain English:")

# Updated Prompt Template for Your Latest STUDENT Database
prompt_template = """
You are an expert AI converting English questions into SQL queries.

Table Name: STUDENT
Columns:
- ROLL_NO (INTEGER, PRIMARY KEY)
- NAME (TEXT)
- DEPARTMENT (TEXT)
- SECTION (TEXT)
- SEMESTER (INTEGER)
- CGPA (REAL)
- EMAIL (TEXT)
- PHONE (TEXT)
- ADDRESS (TEXT)

Rules:
1. Only output the SQL query.
2. Never include backticks or Markdown.
3. Use correct column names.
4. Use WHERE for filtering.
5. Use COUNT(), AVG(), MAX(), ORDER BY, LIMIT when required.
6. Important: DO NOT guess columns not in the table.

Examples:

Q: How many students are in the database?
SQL: SELECT COUNT(*) FROM STUDENT;

Q: List students from AI department.
SQL: SELECT * FROM STUDENT WHERE DEPARTMENT='AI';

Q: Show students with CGPA above 3.5.
SQL: SELECT * FROM STUDENT WHERE CGPA > 3.5;

Q: Get names of students from semester 2.
SQL: SELECT NAME FROM STUDENT WHERE SEMESTER = 2;
"""

# Submit Button
submit_button = st.button("Generate SQL & Execute")

if submit_button and question:
    with st.spinner("Finding supported model..."):
        model_name = get_supported_model()
        if not model_name:
            st.error("❌ No supported model found.")
        else:
            st.info(f"Using model: {model_name}")

            with st.spinner("Generating SQL query using Gemini..."):
                sql_query = get_gemini_response(question, prompt_template, model_name)

                st.subheader("Generated SQL Query")
                st.code(sql_query, language="sql")

            with st.spinner("Executing SQL query..."):
                results = read_sql_query(sql_query)

                st.subheader("Query Results")
                if isinstance(results, str) and results.startswith("SQL Error"):
                    st.error(results)
                elif len(results) == 0:
                    st.info("No records found.")
                else:
                    st.table(results)
