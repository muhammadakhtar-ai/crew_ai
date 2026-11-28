from dotenv import load_dotenv
import os
import google.generativeai as genai
import streamlit as st
import sqlite3
import time
import pandas as pd
import google.api_core.exceptions as gexc

# -------------------
# Page Config (must be first Streamlit call)
# -------------------
st.set_page_config(
    page_title="Natural Language → SQL with Gemini",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------
# Load API Key
# -------------------
load_dotenv()
try:
    API_KEY = os.getenv("GOOGLE_API_KEY") or st.secrets.get("GOOGLE_API_KEY", "")
except Exception:
    API_KEY = os.getenv("GOOGLE_API_KEY", "")
if not API_KEY:
    st.error("❌ GOOGLE_API_KEY not found. Add it in Streamlit Secrets (GOOGLE_API_KEY) or a local .env file.")
genai.configure(api_key=API_KEY)

# -------------------
# Custom UI Styling
# -------------------
st.markdown(
    """
    <style>
    .hero {
        background: linear-gradient(120deg, #1e3a8a 0%, #2563eb 55%, #06b6d4 100%);
        padding: 2rem 2.2rem;
        border-radius: 16px;
        color: #ffffff;
        margin-bottom: 1.2rem;
        box-shadow: 0 8px 24px rgba(30, 58, 138, 0.35);
    }
    .hero h1 { color: #ffffff; font-size: 2.1rem; margin: 0 0 0.4rem 0; padding: 0; }
    .hero p { color: #dbeafe; font-size: 1.02rem; margin: 0; }
    .hero .badge {
        display: inline-block; background: rgba(255,255,255,0.18);
        border: 1px solid rgba(255,255,255,0.35); color: #ffffff;
        padding: 0.15rem 0.6rem; border-radius: 999px; font-size: 0.78rem; margin-top: 0.7rem;
    }
    div[data-testid="stMetric"] {
        background: rgba(37, 99, 235, 0.07);
        border: 1px solid rgba(37, 99, 235, 0.18);
        border-radius: 12px; padding: 0.7rem 0.9rem;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(120deg, #2563eb, #06b6d4);
        border: none; font-weight: 600; border-radius: 10px;
    }
    .footer { text-align: center; color: #94a3b8; font-size: 0.85rem; margin-top: 2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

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
# Function: Gemini Response (bounded retries — never hangs forever)
# -------------------
def get_gemini_response(question, prompt, model_name, max_retries=2):
    """Generate SQL query using a supported Gemini model.

    Retries at most max_retries times on rate-limit errors, then returns a
    clear error message instead of looping forever.
    """
    full_prompt = f"{prompt}\nQ: {question}\nSQL:"
    attempt = 0
    while True:
        try:
            gm = genai.GenerativeModel(model_name)
            response = gm.generate_content([full_prompt])
            sql = response.text.strip()
            # Clean Markdown fences if the model adds them anyway
            if sql.startswith("```"):
                sql = sql.strip("`").strip()
                if sql.lower().startswith("sql"):
                    sql = sql[3:].strip()
            return sql
        except gexc.ResourceExhausted:
            attempt += 1
            if attempt > max_retries:
                return "❌ Error: Gemini API rate limit / quota reached. Please wait about a minute and try again."
            st.warning(f"🚨 Gemini API rate limit hit. Retrying in 20 seconds... (attempt {attempt} of {max_retries})")
            time.sleep(20)
        except Exception as e:
            return f"❌ Error: {e}"

# -------------------
# Function: Execute SQL Query (returns column names + rows)
# -------------------
def read_sql_query(sql, db="student.db"):
    try:
        conn = sqlite3.connect(db)
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        conn.commit()
        conn.close()
        return columns, rows
    except Exception as e:
        return f"SQL Error: {e}"

# -------------------
# Function: Live database statistics for the dashboard cards
# -------------------
def get_db_stats(db="student.db"):
    try:
        conn = sqlite3.connect(db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM STUDENT")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(DISTINCT DEPARTMENT) FROM STUDENT")
        departments = cursor.fetchone()[0]
        cursor.execute("SELECT ROUND(AVG(CGPA), 2) FROM STUDENT")
        avg_cgpa = cursor.fetchone()[0]
        cursor.execute("SELECT ROUND(MAX(CGPA), 2) FROM STUDENT")
        max_cgpa = cursor.fetchone()[0]
        conn.close()
        return total, departments, avg_cgpa, max_cgpa
    except Exception:
        return None

# -------------------
# Prompt Template for the STUDENT Database
# -------------------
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

SAMPLE_QUESTIONS = [
    "Show all students",
    "How many students are in the database?",
    "List students from AI department",
    "Show students with CGPA above 3.5",
    "Which student has the highest CGPA?",
    "Show average CGPA by department",
]

SCHEMA_ROWS = [
    ("ROLL_NO", "INTEGER", "Primary key"),
    ("NAME", "TEXT", "Student name"),
    ("DEPARTMENT", "TEXT", "e.g. AI, CS, SE"),
    ("SECTION", "TEXT", "Class section"),
    ("SEMESTER", "INTEGER", "Current semester"),
    ("CGPA", "REAL", "Grade point average"),
    ("EMAIL", "TEXT", "Email address"),
    ("PHONE", "TEXT", "Phone number"),
    ("ADDRESS", "TEXT", "Home address"),
]

# -------------------
# Session state
# -------------------
if "history" not in st.session_state:
    st.session_state.history = []
if "run_query" not in st.session_state:
    st.session_state.run_query = False

def use_sample(q):
    st.session_state.question_input = q
    st.session_state.run_query = True

# -------------------
# Sidebar
# -------------------
with st.sidebar:
    st.markdown("### 🧠 Text-to-SQL Assistant")
    st.write(
        "Ask questions about the **STUDENT** database in plain English. "
        "Google Gemini converts your question into SQL and runs it live on SQLite."
    )
    st.divider()
    st.markdown("#### 📋 Table: STUDENT")
    st.dataframe(
        pd.DataFrame(SCHEMA_ROWS, columns=["Column", "Type", "Notes"]),
        hide_index=True,
        use_container_width=True,
    )
    st.divider()
    st.markdown("#### 💡 Try a sample question")
    for q in SAMPLE_QUESTIONS:
        st.button(q, key=f"sample_{q}", on_click=use_sample, args=(q,), use_container_width=True)
    st.divider()
    st.caption("Built with Streamlit • Google Gemini • SQLite")
    st.caption("By Muhammad Akhtar — Aspiring AI Engineer")

# -------------------
# Hero Header
# -------------------
st.markdown(
    """
    <div class="hero">
        <h1>🧠 Natural Language → SQL Query with Gemini</h1>
        <p>Type a question in plain English — Gemini writes the SQL, and it runs instantly on the student database.</p>
        <span class="badge">Powered by Google Gemini</span>
        <span class="badge">SQLite • student.db</span>
        <span class="badge">Streamlit</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# -------------------
# Live Stats Cards
# -------------------
stats = get_db_stats()
if stats:
    total, departments, avg_cgpa, max_cgpa = stats
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("👨‍🎓 Total Students", total)
    c2.metric("🏫 Departments", departments)
    c3.metric("📊 Average CGPA", avg_cgpa)
    c4.metric("🏆 Highest CGPA", max_cgpa)

st.divider()

# -------------------
# Question Input
# -------------------
question = st.text_input(
    "Ask your question in plain English:",
    key="question_input",
    placeholder="e.g. Show students with CGPA above 3.5",
)
submit_button = st.button("⚡ Generate SQL & Execute", type="primary", use_container_width=True)

trigger = submit_button or st.session_state.run_query
if st.session_state.run_query:
    st.session_state.run_query = False

if trigger:
    if not question or not question.strip():
        st.warning("Please type a question first — or pick a sample question from the sidebar.")
    else:
        with st.spinner("Finding supported model..."):
            model_name = get_supported_model()
        if not model_name:
            st.error("❌ No supported model found for this API key.")
        else:
            st.info(f"🤖 Using model: **{model_name}**")

            with st.spinner("Generating SQL query using Gemini..."):
                sql_query = get_gemini_response(question, prompt_template, model_name)

            if sql_query.startswith("❌ Error"):
                st.error(sql_query)
            else:
                st.subheader("📝 Generated SQL Query")
                st.code(sql_query, language="sql")

                with st.spinner("Executing SQL query..."):
                    results = read_sql_query(sql_query)

                st.subheader("📊 Query Results")
                if isinstance(results, str):  # "SQL Error: ..."
                    st.error(results)
                else:
                    columns, rows = results
                    if len(rows) == 0:
                        st.info("No records found for this question.")
                    else:
                        df = pd.DataFrame(rows, columns=columns if columns else None)
                        st.dataframe(df, use_container_width=True, hide_index=True)
                        r1, r2 = st.columns([1, 3])
                        r1.metric("Rows returned", len(rows))
                        csv_data = df.to_csv(index=False).encode("utf-8")
                        r2.download_button(
                            "⬇️ Download results as CSV",
                            data=csv_data,
                            file_name="query_results.csv",
                            mime="text/csv",
                        )
                        st.session_state.history.insert(
                            0, {"question": question, "sql": sql_query, "rows": len(rows)}
                        )

# -------------------
# History
# -------------------
if st.session_state.history:
    st.divider()
    with st.expander(f"🕘 Query history this session ({len(st.session_state.history)})"):
        for item in st.session_state.history:
            st.markdown(f"**Q:** {item['question']}  •  **Rows:** {item['rows']}")
            st.code(item["sql"], language="sql")

st.markdown(
    '<div class="footer">Made by Muhammad Akhtar • Natural Language → SQL with Google Gemini</div>',
    unsafe_allow_html=True,
)
