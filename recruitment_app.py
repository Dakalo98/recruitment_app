from flask import Flask, render_template, request, redirect, session, send_from_directory
from werkzeug.utils import secure_filename
import sqlite3, os

app = Flask(__name__)
app.secret_key = "change_this_secret"

DB_NAME = "recruitment.db"
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

# -------------------- Database --------------------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY,
                    job_id INTEGER,
                    name TEXT,
                    email TEXT,
                    resume TEXT,
                    FOREIGN KEY(job_id) REFERENCES jobs(id)
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )''')
    # Sample jobs
    c.execute("SELECT COUNT(*) FROM jobs")
    if c.fetchone()[0] == 0:
        jobs = [(1, "IT Technician", "PSIRA"),
                (2, "Web Developer", "ROAD ACCIDENT FUND"),
                (3, "System Administrator", "FOSCHINI")]
        c.executemany("INSERT INTO jobs VALUES (?, ?, ?)", jobs)
    # Default admin
    try:
        c.execute("INSERT INTO admins (email, password) VALUES (?, ?)", 
                  ("ntikana2018@gmail.com", "admin123"))
    except sqlite3.IntegrityError:
        pass
    conn.commit()
    conn.close()

init_db()

# -------------------- Helpers --------------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# -------------------- Routes --------------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/jobs")
def job_list():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM jobs")
    jobs = [{"id": row[0], "title": row[1], "company": row[2]} for row in c.fetchall()]
    conn.close()
    return render_template("jobs.html", jobs=jobs)

@app.route("/apply/<int:job_id>", methods=["GET", "POST"])
def apply(job_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
    row = c.fetchone()
    job = {"id": row[0], "title": row[1], "company": row[2]} if row else None

    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        file = request.files.get("resume")
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(file_path)
            c.execute("INSERT INTO applications (job_id, name, email, resume) VALUES (?, ?, ?, ?)",
                      (job_id, name, email, filename))
            conn.commit()
            conn.close()
            return f"✅ Application received from {name} ({email}) for {job['title']}. Resume uploaded."
        else:
            conn.close()
            return "❌ Invalid file type. Please upload PDF, DOC, or DOCX."
    conn.close()
    return render_template("apply.html", job=job)

# -------------------- Admin Login --------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM admins WHERE email=? AND password=?", (email, password))
        admin = c.fetchone()
        conn.close()
        if admin:
            session["admin_logged_in"] = True
            return redirect("/admin")
        else:
            error = "Invalid email or password"
    return render_template("admin_login.html", error=error)

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect("/admin/login")

# -------------------- Admin Dashboard --------------------
@app.route("/admin")
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect("/admin/login")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        SELECT applications.id, jobs.title, applications.name, applications.email, applications.resume
        FROM applications
        JOIN jobs ON applications.job_id = jobs.id
    """)
    applications = [
        {"id": row[0], "job_title": row[1], "name": row[2], "email": row[3], "resume": row[4]}
        for row in c.fetchall()
    ]
    conn.close()
    return render_template("admin.html", applications=applications)

@app.route("/admin/delete/<int:app_id>", methods=["POST"])
def delete_application(app_id):
    if not session.get("admin_logged_in"):
        return redirect("/admin/login")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM applications WHERE id=?", (app_id,))
    conn.commit()
    conn.close()
    return redirect("/admin")

# -------------------- Serve uploaded resumes --------------------
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

# -------------------- Run --------------------
if __name__ == "__main__":
    app.run(debug=True)
