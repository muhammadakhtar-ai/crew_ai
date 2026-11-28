# 🧠 Natural Language → SQL Query with Gemini

Ask questions about a student database in **plain English** — Google Gemini converts your question into a SQL query, runs it on a SQLite database, and shows the results instantly.

**Example:** *"Show students with CGPA above 3.5"* → `SELECT * FROM STUDENT WHERE CGPA > 3.5;`

## ✨ Features
- Plain-English question → SQL query generation with Google Gemini
- Automatic selection of a Gemini model that supports content generation
- Live query execution on SQLite with results in a clean table
- Handles Gemini quota limits with an automatic wait-and-retry

## 🛠️ Tech Stack
Python • Streamlit • Google Gemini API • SQLite • pandas • python-dotenv

## 🗄️ Database
Table `STUDENT` — ROLL_NO, NAME, DEPARTMENT, SECTION, SEMESTER, CGPA, EMAIL, PHONE, ADDRESS
- `student_db.py` — creates the table and inserts sample data
- `database.py` — helper functions to update and delete student records
- `student.db` — sample SQLite database included for demo

## 🚀 Run Locally
```bash
pip install -r requirements.txt
```
Create a `.env` file in the project folder (never commit it):
```
GOOGLE_API_KEY=your_key_here
```
Then:
```bash
streamlit run app.py
```

## ☁️ Deployment
Deploy free on **Streamlit Community Cloud**: select this repo, set the main file to `app.py`, and add `GOOGLE_API_KEY` under **Advanced settings → Secrets**.

## 👤 Author
**Muhammad Akhtar** — Aspiring AI Engineer | Generative AI & Agentic AI
LinkedIn: https://www.linkedin.com/in/ai-engineer-muhammad-akhtar
GitHub: https://github.com/muhammadakhtar-ai
