from flask import Flask, render_template, request, redirect, url_for, session, send_file
import sqlite3
import pdfplumber
import re

from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = "resume_analyzer_secret_key"


# ---------------- HOME ----------------
@app.route('/')
def home():
    return render_template('index.html')


# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        try:
            cursor.execute("INSERT INTO users(name,email,password) VALUES (?,?,?)",
                           (name, email, password))
            conn.commit()
            conn.close()

            return "Registration Successful ✅"

        except:
            return "User already exists ❌"

    return render_template('register.html')


# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE email=? AND password=?",
                       (email, password))

        user = cursor.fetchone()
        conn.close()

        if user:
            session['user'] = email
            return redirect(url_for('dashboard'))
        else:
            return "Invalid Email or Password ❌"

    return render_template('login.html')


# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():

    if 'user' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT filename, score
        FROM resumes
        WHERE user_email=?
    """, (session['user'],))

    resumes = cursor.fetchall()

    conn.close()

    return render_template(
        'dashboard.html',
        user=session['user'],
        resumes=resumes
    )


# ---------------- SKILLS ----------------
SKILLS = [
    "python", "java", "c", "c++",
    "machine learning", "ai",
    "sql", "mysql",
    "flask", "django",
    "html", "css", "javascript",
    "data science"
]


def extract_skills(text):
    text = text.lower()
    found_skills = []

    for skill in SKILLS:
        if skill in text:
            found_skills.append(skill)

    return found_skills


def calculate_ats_score(found_skills):
    total_skills = len(SKILLS)

    if total_skills == 0:
        return 0

    score = (len(found_skills) / total_skills) * 100
    return round(score, 2)


# ---------------- UPLOAD ----------------
@app.route('/upload', methods=['GET', 'POST'])
def upload():

    if request.method == 'POST':

        file = request.files['resume']

        text = ""

        try:
            with pdfplumber.open(file) as pdf:
                for page in pdf.pages:
                    text += page.extract_text() or ""

            skills = extract_skills(text)
            score = calculate_ats_score(skills)

            missing_skills = list(set(SKILLS) - set(skills))

            # AI suggestion
            if score < 40:
                suggestion = "❌ Weak resume - add more technical skills"
            elif score < 70:
                suggestion = "⚠ Good resume - improve missing skills"
            else:
                suggestion = "✅ Excellent resume - job ready"
            session['score'] = score
            session['skills'] = ", ".join(skills)
            session['missing'] = ", ".join(missing_skills)
            session['suggestion'] = suggestion

            # SAVE TO DATABASE
            conn = sqlite3.connect("database.db")
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO resumes(user_email, filename, skills, score)
            VALUES (?, ?, ?, ?)
            """, (
                session['user'],
                file.filename,
                str(skills),
                score
            ))

            conn.commit()
            conn.close()

            return render_template("result.html",
                                   skills=skills,
                                   score=score,
                                   missing=missing_skills,
                                   suggestion=suggestion)

        except Exception as e:
            return f"<h2>Invalid PDF ❌</h2><p>{e}</p>"

    return render_template('upload.html')


# ---------------- DOWNLOAD REPORT ----------------
@app.route('/download_report')
def download_report():

    file_path = "resume_report.pdf"

    doc = SimpleDocTemplate(file_path)
    styles = getSampleStyleSheet()

    content = []

    content.append(
        Paragraph("AI Resume Analysis Report", styles["Title"])
    )

    content.append(
        Paragraph(f"ATS Score: {session.get('score',0)}%", styles["Normal"])
    )

    content.append(
        Paragraph(f"Skills Found: {session.get('skills','')}", styles["Normal"])
    )

    content.append(
        Paragraph(f"Missing Skills: {session.get('missing','')}", styles["Normal"])
    )

    content.append(
        Paragraph(f"AI Feedback: {session.get('suggestion','')}", styles["Normal"])
    )

    doc.build(content)

    return send_file(file_path, as_attachment=True)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))


# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(debug=True)