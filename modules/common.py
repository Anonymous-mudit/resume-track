import re
from pathlib import Path
from flask import abort, current_app, g
from database.db import get_db

SKILLS = [
    "Python", "Java", "C", "C++", "C#", "JavaScript", "TypeScript", "PHP", "Go", "Kotlin", "R",
    "HTML", "CSS", "Tailwind CSS", "Bootstrap", "React", "Next.js", "Vue", "Angular", "Node.js", "Express",
    "Flask", "Django", "FastAPI", "Spring Boot", "SQL", "SQLite", "MySQL", "PostgreSQL", "MongoDB", "Redis",
    "Git", "GitHub", "Docker", "Kubernetes", "Linux", "AWS", "Azure", "GCP", "REST API", "GraphQL",
    "Excel", "Power BI", "Tableau", "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "PyTorch",
    "Machine Learning", "Data Analysis", "Data Structures", "Algorithms", "OOP", "DBMS",
    "Operating Systems", "Computer Networks", "Testing", "Unit Testing", "CI/CD", "Figma",
    "Communication", "Teamwork", "Problem Solving", "Agile"
]

def find_skills(text):
    """Rule-based match on whole words. It only knows the names in SKILLS."""
    return [s for s in SKILLS if re.search(rf"(?<![\w+#]){re.escape(s)}(?![\w+#])", text or "", re.I)]

def owned(table, row_id):
    """Fetch a row only if it belongs to the signed-in user. 'table' is never user input."""
    row = get_db().execute(f"SELECT * FROM {table} WHERE id=? AND user_id=?", (row_id, g.user["id"])).fetchone()
    return row or abort(404)

def folder(name):
    path = Path(current_app.config["UPLOAD_DIR"]) / name
    path.mkdir(parents=True, exist_ok=True)
    return path

def confirmed_skills():
    row = get_db().execute("SELECT skills FROM profile WHERE user_id=?", (g.user["id"],)).fetchone()
    return row["skills"] if row else ""

def user_certifications(user_id):
    return get_db().execute("SELECT * FROM certifications WHERE user_id=? ORDER BY year DESC, id DESC", (user_id,)).fetchall()
